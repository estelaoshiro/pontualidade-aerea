import os
import pandas as pd
from sqlalchemy import create_engine, text

URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg2://localhost:5432/pontualidade",
)
engine = create_engine(
    URL,
    connect_args={"options": "-csearch_path=core,mart,stg,public"},
)


def query(sql: str) -> pd.DataFrame:
    return pd.read_sql(text(sql), engine)
