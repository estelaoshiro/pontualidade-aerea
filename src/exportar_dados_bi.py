"""
Exporta o esquema em estrela (5 fatos + dimensões) do PostgreSQL para o Power BI.

Uso, a partir da raiz do projeto:
    python src/exportar_dados_bi.py                      # CSV e Parquet em data/bi/
    python src/exportar_dados_bi.py --formato parquet    # só Parquet (não gera o dim_cia.csv usado pelo .pbit)
    python src/exportar_dados_bi.py --legado             # inclui as marts antigas, se existirem

Pré-requisitos: warehouse montado (core.fato_voos etc.) e o modelo executado:
    psql pontualidade -f sql/05_modelo_pbi.sql

Modelo: 5 fatos + 4 dimensões (aeroporto, calendário, companhia e hora). Os rótulos e a ordem
de dia da semana e faixas ficam dentro de fato_segmento; o dia da semana da fato_voos_hora
vem de dim_calendario. Todas as fatos trazem tipo_linha para filtros no Power BI.

O script valida a integridade do modelo ANTES de gravar qualquer arquivo:
chaves únicas, chaves das fatos existentes nas dimensões, rótulos sem ambiguidade,
regras de negócio (origem != destino, sem rotas INT->INT, datas 2024-2025) e
totais iguais entre as fatos.
"""
import argparse
import getpass
import os
import sys
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

# ==============================================================================
# CONFIGURAÇÃO
# ==============================================================================
OUTPUT_DIR = Path("data/bi")

# Aeroportos brasileiros têm ICAO começando por SB, SD, SI, SJ, SN, SS ou SW.
# Confira esta regra na documentação da ANAC/OACI antes de publicar.
PADRAO_ICAO_BRASIL = r"^S[BDIJNSW]"

DATA_MIN = date(2024, 1, 1)
DATA_MAX = date(2025, 12, 31)

DIAS = {0: ("Segunda-feira", "Seg", "Dia Útil"), 1: ("Terça-feira", "Ter", "Dia Útil"),
        2: ("Quarta-feira", "Qua", "Dia Útil"), 3: ("Quinta-feira", "Qui", "Dia Útil"),
        4: ("Sexta-feira", "Sex", "Dia Útil"), 5: ("Sábado", "Sáb", "Fim de Semana"),
        6: ("Domingo", "Dom", "Fim de Semana")}

NOMES_MES = {1: "Jan", 2: "Fev", 3: "Mar", 4: "Abr", 5: "Mai", 6: "Jun",
             7: "Jul", 8: "Ago", 9: "Set", 10: "Out", 11: "Nov", 12: "Dez"}

# Colunas-chave que podem ter nulos: viram inteiro "anulável" para o tipo
# bater com o da dimensão (senão 1 vira 1.0 e o relacionamento do Power BI falha).
COLUNAS_INTEIRAS_NULAVEIS = ["faixa_risco_ex_ante", "faixa_volume"]

DIMENSOES = {
    "dim_calendario": "SELECT * FROM core.dim_calendario",
    "dim_cia": "SELECT * FROM core.dim_cia",
    "dim_hora": "SELECT * FROM core.dim_hora",
}
FATOS = {
    "fato_voos_dia": "SELECT * FROM mart.fato_voos_dia",
    "fato_segmento": "SELECT * FROM mart.fato_segmento",
    "fato_rota": "SELECT * FROM mart.fato_rota",
    "fato_voos_hora": "SELECT * FROM mart.fato_voos_hora",
    "fato_cia_rota": "SELECT * FROM mart.fato_cia_rota",
}
# Tabelas do desenho anterior: só são exportadas com --legado
LEGADO = {
    "mart_kpi_aeroporto_hora": "mart.kpi_aeroporto_hora",
    "mart_segmento_risco": "mart.segmento_risco",
    "mart_pareto_aeroporto": "mart.pareto_aeroporto",
    "mart_pareto_rota": "mart.pareto_rota",
    "mart_risco_ex_ante": "mart.risco_ex_ante",
}
OBRIGATORIAS = [
    "core.fato_voos", "core.dim_aeroporto", "core.dim_calendario", "core.dim_cia",
    "core.dim_hora", "mart.fato_voos_dia", "mart.fato_segmento", "mart.fato_rota",
    "mart.fato_voos_hora", "mart.fato_cia_rota",
]
# (tabela, coluna) que precisam ser únicas, como chave primária
CHAVES_UNICAS = [
    ("dim_aeroporto", "icao"), ("dim_cia", "cia"), ("dim_calendario", "data"),
    ("dim_hora", "hora"),
]
# (fato, coluna, dimensão, coluna da dimensão, aceita nulo)
LIGACOES = [
    ("fato_voos_dia", "data", "dim_calendario", "data", False),
    ("fato_voos_dia", "aeroporto", "dim_aeroporto", "icao", False),
    ("fato_voos_dia", "cia", "dim_cia", "cia", False),
    ("fato_segmento", "aeroporto", "dim_aeroporto", "icao", False),
    ("fato_segmento", "hora", "dim_hora", "hora", False),
    ("fato_rota", "origem", "dim_aeroporto", "icao", False),
    ("fato_rota", "destino", "dim_aeroporto", "icao", False),
    ("fato_voos_hora", "data", "dim_calendario", "data", False),
    ("fato_voos_hora", "aeroporto", "dim_aeroporto", "icao", False),
    ("fato_voos_hora", "hora", "dim_hora", "hora", False),
    ("fato_cia_rota", "cia", "dim_cia", "cia", False),
    ("fato_cia_rota", "origem", "dim_aeroporto", "icao", False),
    ("fato_cia_rota", "destino", "dim_aeroporto", "icao", False),
]


def montar_url():
    """Usa DATABASE_URL se existir; senão monta a URL com as variáveis PG*.
    Sem PGUSER, usa o usuário do sistema (padrão do PostgreSQL local do Homebrew)."""
    if os.getenv("DATABASE_URL"):
        return os.getenv("DATABASE_URL")
    return URL.create(
        "postgresql+psycopg2",
        username=os.getenv("PGUSER", getpass.getuser()),
        password=os.getenv("PGPASSWORD") or None,
        host=os.getenv("PGHOST", "localhost"),
        port=int(os.getenv("PGPORT", "5432")),
        database=os.getenv("PGDATABASE", "pontualidade"),
    )


# ==============================================================================
# LEITURA E TRATAMENTO
# ==============================================================================
def existe(conn, nome):
    """True se a tabela 'schema.tabela' existe."""
    return bool(conn.execute(text("SELECT to_regclass(:n) IS NOT NULL"), {"n": nome}).scalar())


def converter_decimais(df):
    """NUMERIC do PostgreSQL chega como Decimal (tipo 'object'); vira float."""
    for coluna in df.columns:
        if df[coluna].dtype == "object":
            amostra = df[coluna].dropna()
            if not amostra.empty and isinstance(amostra.iloc[0], Decimal):
                df[coluna] = df[coluna].astype(float)
    return df


def ler(conn, sql):
    df = pd.read_sql(text(sql), conn)
    df = converter_decimais(df)
    if "data" in df.columns:
        df["data"] = pd.to_datetime(df["data"]).dt.date
    for coluna in COLUNAS_INTEIRAS_NULAVEIS:
        if coluna in df.columns:
            df[coluna] = df[coluna].astype("Int64")
    return df


def sql_dim_aeroporto(tem_benchmark):
    """Dimensão de aeroporto enriquecida: benchmark entre pares e P90 do período
    viram colunas da dimensão (uma linha por aeroporto, valores do período completo)."""
    colunas_bm, join_bm = "", ""
    if tem_benchmark:
        colunas_bm = (", b.faixa_volume, b.voos AS voos_periodo, b.otp_padronizada,"
                      " b.mediana_da_faixa, b.diferenca_pp")
        join_bm = "LEFT JOIN mart.benchmark_aeroporto b ON b.origem = a.icao"
    return f"""
        SELECT a.*{colunas_bm}, p.atraso_p90_periodo, p.atraso_desvio_periodo
        FROM core.dim_aeroporto a
        {join_bm}
        LEFT JOIN (
            SELECT origem,
                   CAST(PERCENTILE_CONT(0.9) WITHIN GROUP (ORDER BY atraso_min)
                        AS NUMERIC(10, 1)) AS atraso_p90_periodo,
                   CAST(STDDEV(atraso_min) AS NUMERIC(10, 1)) AS atraso_desvio_periodo
            FROM core.fato_voos
            WHERE realizado = 1
            GROUP BY origem
        ) p ON p.origem = a.icao
    """


def tratar_dim_aeroporto(df):
    """Escopo pelo prefixo ICAO (e não só pela existência no cadastro): um aeroporto
    brasileiro sem cadastro fica 'Doméstico' + 'Sem cadastro', e não 'Internacional'."""
    brasil = df["icao"].astype("string").str.match(PADRAO_ICAO_BRASIL).fillna(False).astype(bool)
    nome = df["nome_aeroporto"].fillna("").astype(str).str.strip()
    uf = df["uf"].fillna("").astype(str).str.strip()
    df["nome_aeroporto_limpo"] = nome.where(nome != "", df["icao"])
    df["escopo_operacao"] = brasil.map({True: "Doméstico", False: "Internacional"})
    df["uf_limpa"] = uf.where(uf != "", brasil.map({True: "Sem cadastro", False: "Internacional"}))
    if "tem_cadastro" in df.columns:          # vem do 01_schema.sql
        df["tem_cadastro"] = df["tem_cadastro"].fillna(0).astype(int)
    else:                                     # alternativa: só o cadastro traz UF
        df["tem_cadastro"] = (uf != "").astype(int)
    return df


def completar_calendario(df):
    """Garante as colunas que o Power BI usa para agrupar e ordenar o tempo."""
    datas = pd.to_datetime(df["data"])
    if "ano" not in df.columns:
        df["ano"] = datas.dt.year
    if "mes" not in df.columns:
        df["mes"] = datas.dt.month
    if "trimestre" not in df.columns:
        df["trimestre"] = datas.dt.quarter
    if "nome_mes" not in df.columns:
        df["nome_mes"] = datas.dt.month.map(NOMES_MES)
    if "ano_mes" not in df.columns:
        df["ano_mes"] = datas.dt.strftime("%Y-%m")
    if "dia_semana" not in df.columns:
        df["dia_semana"] = datas.dt.dayofweek   # 0 = segunda, igual às fatos
    # rótulos e ordem do dia da semana (a fato_voos_hora usa o dia da semana do calendário)
    if "nome_dia" not in df.columns:
        df["nome_dia"] = df["dia_semana"].map({k: v[0] for k, v in DIAS.items()})
    if "sigla_dia" not in df.columns:
        df["sigla_dia"] = df["dia_semana"].map({k: v[1] for k, v in DIAS.items()})
    if "tipo_dia" not in df.columns:
        df["tipo_dia"] = df["dia_semana"].map({k: v[2] for k, v in DIAS.items()})
    if "ordem_dia" not in df.columns:
        df["ordem_dia"] = df["dia_semana"] + 1
    return df


# ==============================================================================
# VALIDAÇÃO (roda antes de gravar qualquer arquivo)
# ==============================================================================
def validar(t, total_core):
    erros, avisos = [], []

    # colunas repetidas fariam t[tabela][coluna] devolver um DataFrame em vez de uma Series
    for nome, df in t.items():
        repetidas = df.columns[df.columns.duplicated()].tolist()
        if repetidas:
            erros.append(f"{nome}: nomes de coluna repetidos {repetidas}")
    if erros:
        return erros, avisos

    for nome, coluna in CHAVES_UNICAS:
        repetidas = int(t[nome][coluna].duplicated().sum())
        if repetidas:
            erros.append(f"{nome}.{coluna}: {repetidas} chaves duplicadas")

    for fato, coluna, dim, coluna_dim, aceita_nulo in LIGACOES:
        nulos = int(t[fato][coluna].isna().sum())
        if nulos and not aceita_nulo:
            erros.append(f"{fato}.{coluna}: {nulos} valores nulos em coluna-chave")
        valores = t[fato][coluna].dropna()
        faltando = set(valores.unique()) - set(t[dim][coluna_dim].unique())
        if faltando:
            erros.append(f"{fato}.{coluna}: {len(faltando)} valores sem correspondência "
                         f"em {dim}.{coluna_dim} (ex.: {list(faltando)[:5]})")

    for medida in ["voos_programados", "voos_realizados", "voos_cancelados"]:
        totais = {n: int(t[n][medida].sum()) for n in FATOS}
        if len(set(totais.values())) > 1:
            erros.append(f"Totais de {medida} divergem entre as fatos: {totais}")
    programados = int(t["fato_voos_dia"]["voos_programados"].sum())
    if programados != int(total_core):
        erros.append(f"fato_voos_dia soma {programados:,} voos, mas core.fato_voos tem {int(total_core):,}")

    for fato in ["fato_segmento", "fato_rota", "fato_voos_hora", "fato_cia_rota"]:
        invalidas = int((t[fato]["voos_atrasados_15"] > t[fato]["voos_realizados"]).sum())
        if invalidas:
            erros.append(f"{fato}: {invalidas} linhas com mais atrasados do que realizados")

    # Regras de negócio: origem != destino, sem rotas INT->INT e período 2024-2025
    escopo = t["dim_aeroporto"].drop_duplicates("icao").set_index("icao")["escopo_operacao"]
    for fato_rota in ["fato_rota", "fato_cia_rota"]:
        df_r = t[fato_rota]
        iguais = int((df_r["origem"] == df_r["destino"]).sum())
        if iguais:
            erros.append(f"{fato_rota}: {iguais} linhas com origem igual ao destino")
        ambos_int = int((df_r["origem"].map(escopo).eq("Internacional")
                         & df_r["destino"].map(escopo).eq("Internacional")).sum())
        if ambos_int:
            erros.append(f"{fato_rota}: {ambos_int} linhas com origem E destino internacionais (INT->INT)")

    for fato_data in ["fato_voos_dia", "fato_voos_hora"]:
        fora_per = int(((t[fato_data]["data"] < DATA_MIN) | (t[fato_data]["data"] > DATA_MAX)).sum())
        if fora_per:
            erros.append(f"{fato_data}: {fora_per} linhas fora do período {DATA_MIN} a {DATA_MAX}")

    seg = t["fato_segmento"]

    # domínio das chaves de tempo
    for coluna, esperado in {"hora": range(24), "dia_semana": range(7)}.items():
        fora = set(seg[coluna].unique()) - set(esperado)
        if fora:
            erros.append(f"fato_segmento.{coluna}: valores fora do domínio esperado: {sorted(fora)[:5]}")

    # cada chave precisa ter um único rótulo e uma única ordem (senão o Power BI reclama
    # ao ordenar uma coluna por outra)
    pares = [("hora", "hora_label"), ("hora", "periodo_dia"), ("dia_semana", "nome_dia"),
             ("dia_semana", "ordem_dia"), ("dia_semana", "sigla_dia"), ("dia_semana", "tipo_dia"),
             ("faixa_congestionamento", "faixa_label"),
             ("faixa_congestionamento", "ordem_faixa"),
             ("faixa_risco_ex_ante", "faixa_risco_label")]
    for chave, rotulo in pares:
        ambiguas = int((seg.dropna(subset=[chave]).groupby(chave)[rotulo].nunique() > 1).sum())
        if ambiguas:
            erros.append(f"fato_segmento: {ambiguas} valores de {chave} com mais de um {rotulo}")

    sem_historico = 100 * seg["faixa_risco_ex_ante"].isna().mean()
    avisos.append(f"{sem_historico:.1f}% das linhas de fato_segmento estão sem faixa de risco "
                  "(segmentos sem histórico suficiente no ano-base): no Power BI aparecem como 'sem histórico'.")

    rota = t["fato_rota"]
    fora = rota["origem"].map(escopo).eq("Internacional")
    pct_fora = 100 * rota.loc[fora, "voos_programados"].sum() / max(rota["voos_programados"].sum(), 1)
    avisos.append(f"{pct_fora:.1f}% dos voos programados saem de aeroportos fora do Brasil "
                  "(rotas INT->BR; INT->INT foram removidas na limpeza).")

    # todo aeródromo do cadastro (que é brasileiro) deveria casar com o padrão de prefixos
    dim = t["dim_aeroporto"]
    cadastro = dim.loc[dim["tem_cadastro"] == 1, "icao"].astype(str)
    nao_batem = cadastro[~cadastro.str.match(PADRAO_ICAO_BRASIL)]
    if len(nao_batem):
        avisos.append(f"{len(nao_batem)} aeródromos do cadastro da ANAC não casam com PADRAO_ICAO_BRASIL "
                      f"(ex.: {nao_batem.head(5).tolist()}): revise o padrão ou o código ICAO.")
    return erros, avisos


# ==============================================================================
# EXPORTAÇÃO
# ==============================================================================
def exportar(tabelas, formato):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    manifesto = []
    for nome, df in tabelas.items():
        if formato in ("csv", "ambos"):
            # ';' e UTF-8 com BOM. Se importar CSV no Power BI, use a localidade
            # 'Inglês (Estados Unidos)': os decimais saem com ponto.
            df.to_csv(OUTPUT_DIR / f"{nome}.csv", sep=";", index=False, encoding="utf-8-sig")
        if formato in ("parquet", "ambos"):
            df.to_parquet(OUTPUT_DIR / f"{nome}.parquet", index=False)
        manifesto.append({"tabela": nome, "linhas": len(df), "colunas": len(df.columns),
                          "gerado_em": datetime.now().strftime("%Y-%m-%d %H:%M:%S")})
        print(f"[OK] {nome}: {len(df):,} linhas, {len(df.columns)} colunas")
    pd.DataFrame(manifesto).to_csv(OUTPUT_DIR / "manifesto.csv", sep=";", index=False,
                                   encoding="utf-8-sig")


def ler_argumentos():
    ap = argparse.ArgumentParser(description="Exporta o esquema em estrela para o Power BI.")
    ap.add_argument("--formato", choices=["csv", "parquet", "ambos"], default="ambos")
    ap.add_argument("--legado", action="store_true",
                    help="exporta também as marts do desenho anterior, se existirem")
    ap.add_argument("--ignorar-validacao", action="store_true",
                    help="grava os arquivos mesmo com erros de integridade (não recomendado)")
    return ap.parse_args()


def main():
    args = ler_argumentos()
    engine = create_engine(montar_url())

    with engine.connect() as conn:
        faltando = [n for n in OBRIGATORIAS if not existe(conn, n)]
        if faltando:
            print("Tabelas que ainda não existem no banco:")
            for n in faltando:
                print(f"  - {n}")
            print("\nRode antes: psql pontualidade -f sql/05_modelo_pbi.sql")
            sys.exit(2)

        tem_benchmark = existe(conn, "mart.benchmark_aeroporto")
        if not tem_benchmark:
            print("[aviso] mart.benchmark_aeroporto não existe: dim_aeroporto sai sem as colunas de benchmark.")

        tabelas = {"dim_aeroporto": tratar_dim_aeroporto(ler(conn, sql_dim_aeroporto(tem_benchmark)))}
        for nome, sql in DIMENSOES.items():
            tabelas[nome] = ler(conn, sql)
        tabelas["dim_calendario"] = completar_calendario(tabelas["dim_calendario"])
        for nome, sql in FATOS.items():
            tabelas[nome] = ler(conn, sql)
        total_core = conn.execute(text("SELECT COUNT(*) FROM core.fato_voos")).scalar()

        legado = {}
        if args.legado:
            for arquivo, tabela in LEGADO.items():
                if existe(conn, tabela):
                    legado[arquivo] = ler(conn, f"SELECT * FROM {tabela}")
                else:
                    print(f"[aviso] {tabela} não existe: ignorada no --legado.")

    erros, avisos = validar(tabelas, total_core)
    for aviso in avisos:
        print(f"[aviso] {aviso}")
    if erros:
        print("\nERROS DE INTEGRIDADE:")
        for erro in erros:
            print(f"  - {erro}")
        if not args.ignorar_validacao:
            print("\nNenhum arquivo foi gravado. Corrija o modelo e rode de novo.")
            sys.exit(1)
        print("\n--ignorar-validacao ativo: gravando mesmo assim.")
    else:
        print("[OK] Validação de integridade passou.")

    exportar({**tabelas, **legado}, args.formato)
    print(f"\nArquivos em: {OUTPUT_DIR.resolve()}")


if __name__ == "__main__":
    main()