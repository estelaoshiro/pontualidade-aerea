import glob
import unicodedata
import pandas as pd

RAW = "data/raw/[Vv][Rr][Aa]_*.csv"
OUT = "data/processed/voos.parquet"
SEP, ENC = ";", "utf-8-sig"

# Aeroportos brasileiros têm código ICAO começando por SB, SD, SI, SJ, SN, SS ou SW.
PADRAO_ICAO_BRASIL = r"^S[BDIJNSW]"


def norm(txt: str) -> str:
    txt = unicodedata.normalize("NFKD", str(txt)).encode("ascii", "ignore").decode()
    return txt.strip().lower().replace(" ", "_").replace("(", "").replace(")", "")


def imputar_tipo_linha(df: pd.DataFrame) -> pd.DataFrame:
    """Preenche tipo_linha == 'ND' usando registros válidos (!= 'ND'):
    1) mesma (cia, num_voo, origem, destino, ano, mes), se houver código único;
    2) se não houver nenhum válido no mês, mesma (cia, num_voo, origem, destino, ano), se código único;
    3) se não houver correspondência ou houver códigos conflitantes, mantém 'ND'.
    """
    nd_mask = df["tipo_linha"] == "ND"
    nd_antes = int(nd_mask.sum())
    if nd_antes == 0:
        print("Nenhum registro com tipo_linha = 'ND' para imputar.")
        return df

    validos = df.loc[~nd_mask]
    chave_mes = ["cia", "num_voo", "origem", "destino", "ano", "mes"]
    chave_ano = ["cia", "num_voo", "origem", "destino", "ano"]

    mapa_mes = (
        validos.groupby(chave_mes, dropna=False)["tipo_linha"]
        .agg(n_mes="nunique", cod_mes="first")
        .reset_index()
    )
    mapa_ano = (
        validos.groupby(chave_ano, dropna=False)["tipo_linha"]
        .agg(n_ano="nunique", cod_ano="first")
        .reset_index()
    )

    sub = df.loc[nd_mask, chave_mes].merge(mapa_mes, on=chave_mes, how="left")
    sub = sub.merge(mapa_ano, on=chave_ano, how="left")

    # 1) Código único no mesmo mês
    ok_mes = sub["n_mes"] == 1
    # Conflito já no mês -> mantém 'ND' sem cair para o ano
    conflito_mes = sub["n_mes"] > 1
    # 2) Sem nenhum registro válido no mês e código único no mesmo ano
    ok_ano = sub["n_mes"].isna() & (sub["n_ano"] == 1)

    novo = pd.Series("ND", index=sub.index, dtype="object")
    novo = novo.where(~ok_mes, sub["cod_mes"])
    novo = novo.where(~ok_ano, sub["cod_ano"])

    df = df.copy()
    df.loc[nd_mask, "tipo_linha"] = novo.to_numpy()

    qtd_mes = int(ok_mes.sum())
    qtd_ano = int(ok_ano.sum())
    qtd_conflito = int((conflito_mes | (sub["n_mes"].isna() & (sub["n_ano"] > 1))).sum())
    qtd_restante = int((df["tipo_linha"] == "ND").sum())

    print(f"Imputação de tipo_linha ('ND' antes): {nd_antes:,}")
    print(f"  preenchidos pelo mesmo mês (código único): {qtd_mes:,}")
    print(f"  preenchidos pelo mesmo ano (código único): {qtd_ano:,}")
    print(f"  mantidos 'ND' por conflito de códigos: {qtd_conflito:,}")
    print(f"  total restante 'ND': {qtd_restante:,}")
    return df


RENAME = {
    "icao_empresa_aerea": "cia",
    "numero_voo": "num_voo",  # usado na deduplicação e na imputação de tipo_linha; descartado antes de salvar
    "codigo_tipo_linha": "tipo_linha",
    "icao_aerodromo_origem": "origem",
    "icao_aerodromo_destino": "destino",
    "partida_prevista": "partida_prev",
    "partida_real": "partida_real",
    "chegada_prevista": "chegada_prev",
    "chegada_real": "chegada_real",
    "situacao_voo": "situacao",
}


def main():
    arquivos = sorted(glob.glob(RAW))
    if not arquivos:
        raise SystemExit(f"Nenhum arquivo encontrado em {RAW}")

    frames = []
    for f in arquivos:
        d = pd.read_csv(f, sep=SEP, encoding=ENC, skiprows=1, dtype=str)
        d.columns = [norm(c) for c in d.columns]
        frames.append(d)

    df = pd.concat(frames, ignore_index=True)
    print("Colunas encontradas:", list(df.columns))

    faltando = [c for c in RENAME if c not in df.columns]
    if faltando:
        raise SystemExit(f"Ajuste o dicionario RENAME. Nao encontrei: {faltando}")

    # Exclui explicitamente colunas não usadas (codigo_autorizacao_di, codigo_justificativa, etc.)
    df = df[list(RENAME)].rename(columns=RENAME)

    for c in ["partida_prev", "partida_real", "chegada_prev", "chegada_real"]:
        df[c] = pd.to_datetime(df[c], format="%Y-%m-%d %H:%M:%S", errors="coerce")
    print("Datas não interpretadas (NaT):", {c: int(df[c].isna().sum()) for c in
          ["partida_prev", "partida_real", "chegada_prev", "chegada_real"]})

    df["situacao"] = df["situacao"].str.upper().str.strip()
    df["tipo_linha"] = df["tipo_linha"].fillna("").str.strip().str.upper()
    df.loc[df["tipo_linha"] == "", "tipo_linha"] = "ND"
    df["num_voo"] = df["num_voo"].fillna("").str.strip().str.upper()

    for c in ["cia", "origem", "destino"]:   # chaves de junção: maiúsculas e sem espaços
        df[c] = df[c].str.strip().str.upper()
    print("Valores de situacao:", df["situacao"].value_counts(dropna=False).to_dict())
    print("Valores de tipo_linha (antes da imputação):", df["tipo_linha"].value_counts(dropna=False).to_dict())
    df["cancelado"] = df["situacao"].str.contains("CANCEL", na=False).astype(int)

    # Consideração do projeto: atrasos sempre calculados em relação à PARTIDA (não chegada)
    df["atraso_min"] = (df["partida_real"] - df["partida_prev"]).dt.total_seconds() / 60
    df.loc[df["cancelado"] == 1, "atraso_min"] = float("nan")

    df["data"] = df["partida_prev"].dt.date
    df["hora"] = df["partida_prev"].dt.hour
    df["dia_semana"] = df["partida_prev"].dt.dayofweek
    df["mes"] = df["partida_prev"].dt.month
    df["ano"] = df["partida_prev"].dt.year
    df["rota"] = df["origem"].str.strip() + "-" + df["destino"].str.strip()

    total_bruto = len(df)

    # Regra 3: remover voos sem horário previsto de partida (ou sem origem/destino)
    sem_programacao = int(df["partida_prev"].isna().sum())
    df = df.dropna(subset=["partida_prev", "origem", "destino"]).drop_duplicates()

    # O mesmo voo pode aparecer em dois arquivos mensais vizinhos com valores diferentes:
    # mantém um registro por chave do voo.
    antes_chave = len(df)
    df = df.drop_duplicates(subset=["cia", "num_voo", "origem", "destino", "partida_prev"], keep="last")
    rem_chave = antes_chave - len(df)
    rem_nd = total_bruto - len(df)

    # Regra 4: remover voos com origem igual ao destino
    antes_igual = len(df)
    df = df[df["origem"] != df["destino"]].copy()
    rem_igual = antes_igual - len(df)

    # Regra 5 / Consideração 2: remover voos onde ORIGEM E DESTINO são ambos internacionais.
    # Mantém apenas BR->BR, BR->INT e INT->BR.
    orig_br = df["origem"].str.match(PADRAO_ICAO_BRASIL, na=False)
    dest_br = df["destino"].str.match(PADRAO_ICAO_BRASIL, na=False)
    ambos_int = ~(orig_br | dest_br)
    rem_int = int(ambos_int.sum())
    df = df[~ambos_int].copy()

    # Remover outliers absurdos de atraso na partida (-3h a +24h)
    absurdo = df["atraso_min"].notna() & (
        (df["atraso_min"] > 24 * 60) | (df["atraso_min"] < -3 * 60)
    )
    rem_abs = int(absurdo.sum())
    df = df[~absurdo].copy()

    # Regra 6: manter apenas voos com partida prevista entre 2024-01-01 e 2025-12-31 (inclusive)
    antes_periodo = len(df)
    data_inicio = pd.to_datetime("2024-01-01").date()
    data_fim = pd.to_datetime("2025-12-31").date()
    df = df[(df["data"] >= data_inicio) & (df["data"] <= data_fim)].copy()
    rem_per = antes_periodo - len(df)

    # Imputação de tipo_linha == 'ND' (usa num_voo antes de descartá-lo)
    df = imputar_tipo_linha(df)
    print("Valores de tipo_linha (após imputação):", df["tipo_linha"].value_counts(dropna=False).to_dict())

    # Regra 1: excluir definitivamente a coluna num_voo da base processada
    df = df.drop(columns=["num_voo"])

    df.to_parquet(OUT, index=False)
    print("Total bruto lido:", total_bruto)
    print("Removidos por nulos/duplicados:", rem_nd)
    print("  dos quais sem horário previsto de partida:", sem_programacao)
    print("  dos quais repetidos pela chave do voo entre arquivos:", rem_chave)
    print("Removidos por origem igual ao destino:", rem_igual)
    print("Removidos por origem E destino internacionais (INT->INT):", rem_int)
    print("Removidos por atraso na partida fora da faixa (-3h a +24h):", rem_abs)
    print("Removidos por estarem fora do período 2024-01-01 a 2025-12-31:", rem_per)
    print("Colunas finais salvas:", list(df.columns))
    print("Shape final:", df.shape, "salvo em", OUT)


if __name__ == "__main__":
    main()