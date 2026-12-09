import sys
sys.path.append("src")
from db import query


def valor(sql: str):
    return query(sql).iloc[0, 0]


def test_sem_voos_duplicados():
    assert valor("SELECT COUNT(*) - COUNT(DISTINCT id_voo) FROM core.fato_voos") == 0


def test_cancelados_nao_tem_atraso():
    assert valor("SELECT COUNT(*) FROM core.fato_voos WHERE cancelado = 1 AND atraso_min IS NOT NULL") == 0


def test_datas_dentro_do_periodo():
    assert valor("SELECT COUNT(*) FROM core.fato_voos WHERE data < DATE '2023-01-01' OR data > DATE '2025-12-31'") == 0


def test_atraso_em_faixa_plausivel():
    assert valor("SELECT COUNT(*) FROM core.fato_voos WHERE atraso_min > 1440 OR atraso_min < -180") == 0


def test_chaves_sem_nulos():
    assert valor("SELECT COUNT(*) FROM core.fato_voos WHERE origem IS NULL OR destino IS NULL OR partida_prev IS NULL") == 0


def test_taxa_de_cancelamento_plausivel():
    taxa = float(valor("SELECT AVG(cancelado) FROM core.fato_voos"))
    assert 0 <= taxa < 0.2


def test_dimensao_cobre_a_fato():
    assert valor("""
        SELECT COUNT(*)
        FROM core.fato_voos f
        LEFT JOIN core.dim_aeroporto a ON a.icao = f.origem
        WHERE a.icao IS NULL
    """) == 0
