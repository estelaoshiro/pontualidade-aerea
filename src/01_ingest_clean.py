import glob
import unicodedata
import pandas as pd

RAW = "data/raw/[Vv][Rr][Aa]_*.csv"
OUT = "data/processed/voos.parquet"
SEP, ENC = ";", "utf-8-sig"


def norm(txt: str) -> str:
    txt = unicodedata.normalize("NFKD", str(txt)).encode("ascii", "ignore").decode()
    return txt.strip().lower().replace(" ", "_").replace("(", "").replace(")", "")


RENAME = {
    "icao_empresa_aerea": "cia",
    "numero_voo": "num_voo",
    "codigo_tipo_linha": "tipo_linha",
    "icao_aerodromo_origem": "origem",
    "icao_aerodromo_destino": "destino",
    "partida_prevista": "partida_prev",
    "partida_real": "partida_real",
    "chegada_prevista": "chegada_prev",
    "chegada_real": "chegada_real",
    "situacao_voo": "situacao",
}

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

df = df[list(RENAME)].rename(columns=RENAME)

for c in ["partida_prev", "partida_real", "chegada_prev", "chegada_real"]:
    df[c] = pd.to_datetime(df[c], format="%Y-%m-%d %H:%M:%S", errors="coerce")
print("Datas não interpretadas (NaT):", {c: int(df[c].isna().sum()) for c in
      ["partida_prev", "partida_real", "chegada_prev", "chegada_real"]})

df["situacao"] = df["situacao"].str.upper().str.strip()
for c in ["cia", "origem", "destino"]:   # chaves de junção: maiúsculas e sem espaços
    df[c] = df[c].str.strip().str.upper()
print("Valores de situacao:", df["situacao"].value_counts(dropna=False).to_dict())
df["cancelado"] = df["situacao"].str.contains("CANCEL", na=False).astype(int)

df["atraso_min"] = (df["partida_real"] - df["partida_prev"]).dt.total_seconds() / 60
df.loc[df["cancelado"] == 1, "atraso_min"] = float("nan")

df["data"] = df["partida_prev"].dt.date
df["hora"] = df["partida_prev"].dt.hour
df["dia_semana"] = df["partida_prev"].dt.dayofweek
df["mes"] = df["partida_prev"].dt.month
df["ano"] = df["partida_prev"].dt.year
df["rota"] = df["origem"].str.strip() + "-" + df["destino"].str.strip()

total_bruto = len(df)
# No VRA, voos sem horário previsto vêm com o texto 'null' (viram NaT): sem programação
# não há como medir pontualidade, então ficam fora desta análise.
sem_programacao = int(df["partida_prev"].isna().sum())
df = df.dropna(subset=["partida_prev", "origem", "destino"]).drop_duplicates()
# O mesmo voo pode aparecer em dois arquivos mensais vizinhos com valores diferentes:
# mantém um registro por chave do voo.
antes_chave = len(df)
df = df.drop_duplicates(subset=["cia", "num_voo", "origem", "destino", "partida_prev"], keep="last")
rem_chave = antes_chave - len(df)
rem_nd = total_bruto - len(df)

absurdo = df["atraso_min"].notna() & (
    (df["atraso_min"] > 24 * 60) | (df["atraso_min"] < -3 * 60)
)
rem_abs = int(absurdo.sum())
df = df[~absurdo].copy()
antes_periodo = len(df)
df = df[(df["data"] >= pd.to_datetime("2024-01-01").date()) & (df["data"] <= pd.to_datetime("2025-12-31").date())].copy()
rem_per = antes_periodo - len(df)

df.to_parquet(OUT, index=False)
print("Total bruto lido:", total_bruto)
print("Removidos por nulos/duplicados:", rem_nd)
print("  dos quais sem horário previsto (sem programação):", sem_programacao)
print("  dos quais repetidos pela chave do voo entre arquivos:", rem_chave)
print("Removidos por atraso fora da faixa (-3h a +24h):", rem_abs)
print("Removidos por estarem fora do período 2024-01-01 a 2025-12-31:", rem_per)
print("Shape final:", df.shape, "salvo em", OUT)
