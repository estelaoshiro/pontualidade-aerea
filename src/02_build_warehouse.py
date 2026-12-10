import unicodedata
import pandas as pd
from db import engine
from pathlib import Path


def norm(txt: str) -> str:
    txt = unicodedata.normalize("NFKD", str(txt)).encode("ascii", "ignore").decode()
    return txt.strip().lower().replace(" ", "_").replace("(", "").replace(")", "")


def executar(sql: str) -> None:
    con = engine.raw_connection()
    try:
        con.cursor().execute(sql)
        con.commit()
    finally:
        con.close()


# 1) Cria schemas
executar(open("sql/00_schemas.sql", encoding="utf-8").read())

# 2) Carrega aerodromos publicos em stg.stg_aerodromos
aero = pd.read_csv(
    "data/raw/AerodromosPublicos.csv",
    sep=";",
    encoding="latin-1",
    skiprows=1,
    dtype=str,
)
aero.columns = [norm(c) for c in aero.columns]
aero = aero.loc[:, ~aero.columns.duplicated()].copy()

mapa_aero = {
    "codigo_oaci": "icao",
    "nome": "nome",
    "municipio": "municipio",
    "uf": "uf",
    "latgeopoint": "latitude",
    "longeopoint": "longitude",
}
faltando_aero = [c for c in mapa_aero if c not in aero.columns]
if faltando_aero:
    raise SystemExit(
        f"Colunas nao encontradas em AerodromosPublicos.csv: {faltando_aero}\n"
        f"Colunas disponiveis: {list(aero.columns)}"
    )

aero = aero.rename(columns=mapa_aero)[
    ["icao", "nome", "municipio", "uf", "latitude", "longitude"]
]
aero = aero.loc[:, ~aero.columns.duplicated()].copy()
aero["icao"] = aero["icao"].str.strip().str.upper()
aero = aero.dropna(subset=["icao"]).drop_duplicates(subset=["icao"])
aero.to_sql("stg_aerodromos", engine, schema="stg", if_exists="replace", index=False)
print("Linhas em stg.stg_aerodromos:", len(aero))

# 3) Carrega voos limpos em stg.stg_voos via COPY
df = pd.read_parquet("data/processed/voos.parquet")
for col_int in ["cancelado", "hora", "dia_semana", "mes", "ano"]:
    if col_int in df.columns:
        df[col_int] = df[col_int].astype("Int64")

df.to_csv("data/processed/voos_stg.csv", index=False)
colunas = ", ".join(df.columns)

executar(
    """
    DROP TABLE IF EXISTS stg.stg_voos;
    CREATE TABLE stg.stg_voos (
        cia TEXT,
        num_voo TEXT,
        tipo_linha TEXT,
        origem TEXT,
        destino TEXT,
        partida_prev TIMESTAMP,
        partida_real TIMESTAMP,
        chegada_prev TIMESTAMP,
        chegada_real TIMESTAMP,
        situacao TEXT,
        justificativa TEXT,
        cancelado INT,
        atraso_min NUMERIC(10, 2),
        data DATE,
        hora INT,
        dia_semana INT,
        mes INT,
        ano INT,
        rota TEXT
    );
    """
)

con = engine.raw_connection()
try:
    with open("data/processed/voos_stg.csv", encoding="utf-8") as f:
        con.cursor().copy_expert(
            f"COPY stg.stg_voos ({colunas}) FROM STDIN WITH CSV HEADER", f
        )
    con.commit()
finally:
    con.close()
print("Linhas em stg.stg_voos:", len(df))

# 4) Executa modelo em estrela, KPIs e benchmark
for arq in ["sql/01_schema.sql", "sql/02_kpis.sql", "sql/04_benchmark.sql"]:
    executar(open(arq, encoding="utf-8").read())
    print("Executado:", arq)

# 4.1) Enriquece core.dim_cia com nome_cia a partir de data/raw/cias_icao.csv
csv_cias = Path("data/raw/cias_icao.csv")
executar("ALTER TABLE core.dim_cia ADD COLUMN IF NOT EXISTS nome_cia TEXT;")

if csv_cias.exists():
    df_cias = pd.read_csv(csv_cias, dtype=str)
    df_cias["cia"] = df_cias["cia"].fillna("").str.strip().str.upper()
    df_cias["nome_cia"] = df_cias["nome_cia"].fillna("").str.strip()
    df_cias = df_cias[df_cias["cia"] != ""].drop_duplicates(subset=["cia"])

    df_cias[["cia", "nome_cia"]].to_sql(
        "_tmp_cias_icao", engine, schema="core", if_exists="replace", index=False
    )
    executar(
        """
        UPDATE core.dim_cia d
        SET nome_cia = COALESCE(NULLIF(TRIM(t.nome_cia), ''), d.cia)
        FROM core._tmp_cias_icao t
        WHERE d.cia = t.cia;

        UPDATE core.dim_cia
        SET nome_cia = cia
        WHERE nome_cia IS NULL OR TRIM(nome_cia) = '';

        DROP TABLE IF EXISTS core._tmp_cias_icao;
        """
    )
    print("dim_cia enriquecida via data/raw/cias_icao.csv")
else:
    executar("UPDATE core.dim_cia SET nome_cia = cia WHERE nome_cia IS NULL;")
    print("Aviso: data/raw/cias_icao.csv nao encontrado; usando codigo ICAO como fallback.")

# 5) Exporta tabelas finais para o Power BI
tabelas = [
    "core.fato_voos",
    "core.dim_aeroporto",
    "core.dim_cia",
    "core.dim_calendario",
    "mart.kpi_aeroporto_hora",
    "mart.pareto_justificativas",
    "mart.benchmark_aeroporto",
    "mart.segmento_risco",
]
con = engine.raw_connection()
try:
    cur = con.cursor()
    for t in tabelas:
        nome_csv = t.split(".")[1]
        with open(f"data/processed/{nome_csv}.csv", "w", encoding="utf-8") as f:
            cur.copy_expert(f"COPY {t} TO STDOUT WITH CSV HEADER", f)
finally:
    con.close()
print("CSVs exportados em data/processed/")
