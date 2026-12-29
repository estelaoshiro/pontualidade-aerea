DROP TABLE IF EXISTS mart.benchmark_aeroporto;
CREATE TABLE mart.benchmark_aeroporto AS
WITH vol AS (
    SELECT origem, COUNT(*) AS voos
    FROM core.fato_voos
    WHERE origem ~ '^S[BDIJNSW]'   -- só origens brasileiras: o volume de aeroportos estrangeiros no VRA é parcial
    GROUP BY origem
    HAVING COUNT(*) >= 1000
),
faixa AS (
    SELECT origem, voos, NTILE(4) OVER (ORDER BY voos) AS faixa_volume
    FROM vol
),
mix AS (
    SELECT
        fx.faixa_volume,
        f.hora,
        COUNT(*) * 1.0 / SUM(COUNT(*)) OVER (PARTITION BY fx.faixa_volume) AS peso
    FROM core.fato_voos f
    JOIN faixa fx ON fx.origem = f.origem
    GROUP BY fx.faixa_volume, f.hora
),
aero_hora AS (
    SELECT
        origem,
        hora,
        SUM(pontual_15) * 1.0 / NULLIF(SUM(realizado), 0) AS otp_hora
    FROM core.fato_voos
    GROUP BY origem, hora
),
padronizada AS (
    SELECT
        fx.origem,
        fx.faixa_volume,
        fx.voos,
        SUM(m.peso * a.otp_hora) / NULLIF(SUM(CASE WHEN a.otp_hora IS NOT NULL THEN m.peso END), 0) AS otp_padronizada
    FROM faixa fx
    JOIN mix m ON m.faixa_volume = fx.faixa_volume
    JOIN aero_hora a ON a.origem = fx.origem AND a.hora = m.hora
    GROUP BY fx.origem, fx.faixa_volume, fx.voos
),
mediana AS (
    SELECT
        faixa_volume,
        PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY otp_padronizada) AS med
    FROM padronizada
    GROUP BY faixa_volume
)
SELECT
    p.origem,
    p.faixa_volume,
    p.voos,
    ROUND(CAST(100 * p.otp_padronizada AS NUMERIC), 1) AS otp_padronizada,
    ROUND(CAST(100 * m.med AS NUMERIC), 1) AS mediana_da_faixa,
    ROUND(CAST(100 * (p.otp_padronizada - m.med) AS NUMERIC), 1) AS diferenca_pp
FROM padronizada p
JOIN mediana m ON m.faixa_volume = p.faixa_volume
ORDER BY p.faixa_volume, diferenca_pp;
