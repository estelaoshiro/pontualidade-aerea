DROP TABLE IF EXISTS mart.pareto_aeroporto;
CREATE TABLE mart.pareto_aeroporto AS
WITH base AS (
    SELECT
        origem AS aeroporto,
        COUNT(*) AS voos_programados,
        SUM(realizado) AS voos_realizados,
        SUM(CASE WHEN realizado = 1 AND pontual_15 = 0 THEN 1 ELSE 0 END) AS voos_atrasados_15,
        SUM(CASE WHEN realizado = 1 AND atraso_longo = 1 THEN 1 ELSE 0 END) AS voos_atraso_longo,
        ROUND(SUM(CASE WHEN realizado = 1 AND atraso_min > 15 THEN atraso_min ELSE 0 END), 1) AS minutos_atraso_total,
        ROUND(100.0 * SUM(pontual_15) / NULLIF(SUM(realizado), 0), 2) AS otp_15
    FROM core.fato_voos
    GROUP BY origem
),
calc AS (
    SELECT
        *,
        ROW_NUMBER() OVER (ORDER BY voos_atrasados_15 DESC) AS ranking_atrasos,
        ROUND(100.0 * voos_realizados / NULLIF(SUM(voos_realizados) OVER (), 0), 4) AS pct_volume_voos,
        ROUND(100.0 * voos_atrasados_15 / NULLIF(SUM(voos_atrasados_15) OVER (), 0), 4) AS pct_atrasos,
        ROUND(
            100.0 * SUM(voos_atrasados_15) OVER (
                ORDER BY voos_atrasados_15 DESC
                ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
            ) / NULLIF(SUM(voos_atrasados_15) OVER (), 0),
            2
        ) AS pct_acumulado_atrasos
    FROM base
)
SELECT
    ranking_atrasos,
    aeroporto,
    voos_programados,
    voos_realizados,
    voos_atrasados_15,
    voos_atraso_longo,
    minutos_atraso_total,
    otp_15,
    pct_volume_voos,
    pct_atrasos,
    pct_acumulado_atrasos,
    ROUND(pct_atrasos / NULLIF(pct_volume_voos, 0), 2) AS indice_concentracao
FROM calc
ORDER BY ranking_atrasos;

DROP TABLE IF EXISTS mart.pareto_rota;
CREATE TABLE mart.pareto_rota AS
WITH base AS (
    SELECT
        rota,
        origem,
        destino,
        COUNT(*) AS voos_programados,
        SUM(realizado) AS voos_realizados,
        SUM(CASE WHEN realizado = 1 AND pontual_15 = 0 THEN 1 ELSE 0 END) AS voos_atrasados_15,
        SUM(CASE WHEN realizado = 1 AND atraso_longo = 1 THEN 1 ELSE 0 END) AS voos_atraso_longo,
        ROUND(SUM(CASE WHEN realizado = 1 AND atraso_min > 15 THEN atraso_min ELSE 0 END), 1) AS minutos_atraso_total,
        ROUND(100.0 * SUM(pontual_15) / NULLIF(SUM(realizado), 0), 2) AS otp_15,
        ROUND(AVG(CASE WHEN realizado = 1 THEN atraso_min END), 2) AS atraso_medio
    FROM core.fato_voos
    GROUP BY rota, origem, destino
),
calc AS (
    SELECT
        *,
        ROW_NUMBER() OVER (ORDER BY voos_atrasados_15 DESC) AS ranking_atrasos,
        ROUND(100.0 * voos_realizados / NULLIF(SUM(voos_realizados) OVER (), 0), 4) AS pct_volume_voos,
        ROUND(100.0 * voos_atrasados_15 / NULLIF(SUM(voos_atrasados_15) OVER (), 0), 4) AS pct_atrasos,
        ROUND(
            100.0 * SUM(voos_atrasados_15) OVER (
                ORDER BY voos_atrasados_15 DESC
                ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
            ) / NULLIF(SUM(voos_atrasados_15) OVER (), 0),
            2
        ) AS pct_acumulado_atrasos
    FROM base
)
SELECT
    ranking_atrasos,
    rota,
    origem,
    destino,
    voos_programados,
    voos_realizados,
    voos_atrasados_15,
    voos_atraso_longo,
    minutos_atraso_total,
    otp_15,
    atraso_medio,
    pct_volume_voos,
    pct_atrasos,
    pct_acumulado_atrasos,
    ROUND(pct_atrasos / NULLIF(pct_volume_voos, 0), 2) AS indice_concentracao
FROM calc
ORDER BY ranking_atrasos;

DROP TABLE IF EXISTS mart.risco_ex_ante;
CREATE TABLE mart.risco_ex_ante AS
WITH base AS (
    SELECT
        cia,
        origem AS aeroporto,
        dia_semana,
        hora,
        CASE
            WHEN voos_na_hora <= 5 THEN '1. Muito Baixo (1-5)'
            WHEN voos_na_hora <= 15 THEN '2. Baixo (6-15)'
            WHEN voos_na_hora <= 30 THEN '3. Moderado (16-30)'
            WHEN voos_na_hora <= 50 THEN '4. Alto (31-50)'
            ELSE '5. Crítico (>50)'
        END AS faixa_congestionamento,
        SUM(realizado) AS voos_realizados,
        SUM(CASE WHEN realizado = 1 AND pontual_15 = 0 THEN 1 ELSE 0 END) AS voos_atrasados_15,
        ROUND(1.0 - (SUM(pontual_15)::numeric / NULLIF(SUM(realizado), 0)), 4) AS taxa_atraso,
        ROUND(AVG(CASE WHEN realizado = 1 THEN atraso_min END), 2) AS atraso_medio
    FROM core.fato_voos
    GROUP BY cia, origem, dia_semana, hora, faixa_congestionamento
    HAVING SUM(realizado) >= 30
)
SELECT
    *,
    CASE NTILE(4) OVER (ORDER BY taxa_atraso)
        WHEN 1 THEN 'baixo'
        WHEN 2 THEN 'medio'
        WHEN 3 THEN 'alto'
        WHEN 4 THEN 'muito alto'
    END AS faixa_risco
FROM base;
