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
