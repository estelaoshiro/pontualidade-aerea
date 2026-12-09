DROP TABLE IF EXISTS mart.kpi_aeroporto_hora;
CREATE TABLE mart.kpi_aeroporto_hora AS
SELECT
    origem AS aeroporto,
    hora,
    COUNT(*) AS voos_programados,
    SUM(realizado) AS voos_realizados,
    ROUND(100.0 * SUM(pontual_15) / NULLIF(SUM(realizado), 0), 1) AS otp_15,
    ROUND(100.0 * SUM(cancelado) / COUNT(*), 1) AS pct_cancelamento,
    ROUND(AVG(atraso_min), 1) AS atraso_medio,
    ROUND(CAST(PERCENTILE_CONT(0.9) WITHIN GROUP (ORDER BY atraso_min) AS NUMERIC), 1) AS atraso_p90,
    ROUND(STDDEV(atraso_min), 1) AS atraso_desvio
FROM core.fato_voos
GROUP BY origem, hora;

DROP TABLE IF EXISTS mart.pareto_justificativas;
CREATE TABLE mart.pareto_justificativas AS
WITH base AS (
    SELECT
        CASE WHEN cancelado = 1 THEN 'CANCELAMENTO' ELSE 'ATRASO' END AS tipo,
        COALESCE(justificativa, 'SEM JUSTIFICATIVA') AS justificativa,
        COUNT(*) AS qtd
    FROM core.fato_voos
    WHERE cancelado = 1 OR atraso_min > 15
    GROUP BY 1, 2
)
SELECT
    tipo,
    justificativa,
    qtd,
    ROUND(100.0 * qtd / SUM(qtd) OVER (PARTITION BY tipo), 1) AS pct,
    ROUND(100.0 * SUM(qtd) OVER (PARTITION BY tipo ORDER BY qtd DESC) / SUM(qtd) OVER (PARTITION BY tipo), 1) AS pct_acumulado
FROM base
ORDER BY tipo, qtd DESC;
