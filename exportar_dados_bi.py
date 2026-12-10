import os
from pathlib import Path
import pandas as pd
from sqlalchemy import create_engine

# ==============================================================================
# CONFIGURAÇÕES DE CONEXÃO (POSTGRESQL) E SAÍDA
# ==============================================================================
# Ajuste as credenciais abaixo ou defina a variável de ambiente DATABASE_URL
# Padrão confirmado no seu ambiente: banco 'pontualidade' e usuário 'estelaoshiro'
DB_USER = os.getenv("PGUSER", "estelaoshiro")
DB_PASS = os.getenv("PGPASSWORD", "")
DB_HOST = os.getenv("PGHOST", "localhost")
DB_PORT = os.getenv("PGPORT", "5432")
DB_NAME = os.getenv("PGDATABASE", "pontualidade")

default_url = (
    f"postgresql+psycopg2://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
    if DB_PASS
    else f"postgresql+psycopg2://{DB_USER}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
)
DATABASE_URL = os.getenv("DATABASE_URL", default_url)

# Pasta de destino para consumo no Power BI
OUTPUT_DIR = Path("data/bi")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def exportar_tabelas_bi():
    """
    Extrai, limpa e exporta as tabelas dimensão e mart do schema core/mart
    do PostgreSQL prontas para o Star Schema do Power BI (CSV e Parquet).
    """
    engine = create_engine(DATABASE_URL)

    with engine.connect() as conn:
        # 1. Dimensão Aeroporto (no schema 'core')
        # Se o nome da coluna de código ICAO for diferente de 'icao' (ex.: 'aeroporto'),
        # ajuste 'icao' abaixo após conferir as colunas de core.dim_aeroporto.
        dim_aeroporto = pd.read_sql(
            """
            SELECT
                *,
                COALESCE(NULLIF(TRIM(nome_aeroporto), ''), icao) AS nome_aeroporto_limpo,
                COALESCE(NULLIF(TRIM(uf), ''), 'Internacional') AS uf_limpa,
                CASE
                    WHEN uf IS NULL OR TRIM(uf) = '' THEN 'Internacional'
                    ELSE 'Doméstico'
                END AS escopo_operacao
            FROM core.dim_aeroporto
            """,
            conn,
        )

        # 2. Dimensões auxiliares já existentes no schema 'core'
        dim_calendario = pd.read_sql(
            """
            SELECT *
            FROM core.dim_calendario
            """,
            conn,
        )

        dim_cia = pd.read_sql(
            """
            SELECT *
            FROM core.dim_cia
            """,
            conn,
        )

        # 3. Mart KPI Aeroporto x Hora
        mart_kpi_aeroporto_hora = pd.read_sql(
            """
            SELECT *
            FROM mart.kpi_aeroporto_hora
            """,
            conn,
        )

        # 4. Mart Benchmark Aeroporto
        mart_benchmark_aeroporto = pd.read_sql(
            """
            SELECT *
            FROM mart.benchmark_aeroporto
            """,
            conn,
        )

        # 5. Mart Segmento de Risco
        mart_segmento_risco = pd.read_sql(
            """
            SELECT *
            FROM mart.segmento_risco
            """,
            conn,
        )

    # 6. Dimensões Auxiliares de Ordenação para o Power BI
    dim_hora = pd.DataFrame({
        "hora": list(range(24)),
        "hora_label": [f"{h:02d}:00" for h in range(24)],
        "periodo_dia": [
            "Madrugada" if h < 6 else
            "Manhã" if h < 12 else
            "Tarde" if h < 18 else
            "Noite"
            for h in range(24)
        ],
        "ordem_periodo": [
            1 if h < 6 else
            2 if h < 12 else
            3 if h < 18 else
            4
            for h in range(24)
        ],
    })

    dias_map = [
        (0, "Segunda-feira", "Seg", 1, "Dia Útil"),
        (1, "Terça-feira",   "Ter", 2, "Dia Útil"),
        (2, "Quarta-feira",  "Qua", 3, "Dia Útil"),
        (3, "Quinta-feira",  "Qui", 4, "Dia Útil"),
        (4, "Sexta-feira",   "Sex", 5, "Dia Útil"),
        (5, "Sábado",        "Sáb", 6, "Fim de Semana"),
        (6, "Domingo",       "Dom", 7, "Fim de Semana"),
    ]
    dim_dia_semana = pd.DataFrame(
        dias_map,
        columns=["dia_semana", "nome_dia", "sigla_dia", "ordem_dia", "tipo_dia"],
    )

    dim_faixa_congestionamento = pd.DataFrame([
        ("01_ate_5",    "Até 5 voos/h",     1),
        ("02_6_a_15",   "6 a 15 voos/h",    2),
        ("03_16_a_30",  "16 a 30 voos/h",   3),
        ("04_acima_30", "Acima de 30 voos/h", 4),
    ], columns=["faixa_congestionamento", "faixa_label", "ordem_faixa"])

    tabelas = {
        "dim_aeroporto": dim_aeroporto,
        "dim_calendario": dim_calendario,
        "dim_cia": dim_cia,
        "dim_hora": dim_hora,
        "dim_dia_semana": dim_dia_semana,
        "dim_faixa_congestionamento": dim_faixa_congestionamento,
        "mart_kpi_aeroporto_hora": mart_kpi_aeroporto_hora,
        "mart_benchmark_aeroporto": mart_benchmark_aeroporto,
        "mart_segmento_risco": mart_segmento_risco,
    }

    for nome, df in tabelas.items():
        csv_path = OUTPUT_DIR / f"{nome}.csv"
        parquet_path = OUTPUT_DIR / f"{nome}.parquet"

        df.to_csv(csv_path, sep=";", index=False, encoding="utf-8-sig")
        df.to_parquet(parquet_path, index=False)
        print(f"[OK] {nome}: {len(df):,} linhas exportadas -> {csv_path}")


if __name__ == "__main__":
    exportar_tabelas_bi()