DROP TABLE IF EXISTS core.fato_voos;
CREATE TABLE core.fato_voos AS
SELECT
    ROW_NUMBER() OVER () AS id_voo,
    data,
    cia,
    COALESCE(NULLIF(TRIM(UPPER(tipo_linha)), ''), 'ND') AS tipo_linha,
    origem,
    destino,
    rota,
    hora,
    dia_semana,
    mes,
    ano,
    partida_prev,
    partida_real,
    -- atraso_min é sempre calculado pela PARTIDA (partida_real - partida_prev)
    atraso_min,
    cancelado,
    CASE WHEN cancelado = 0 AND atraso_min IS NOT NULL THEN 1 ELSE 0 END AS realizado,
    CASE WHEN cancelado = 0 AND atraso_min <= 15 THEN 1 ELSE 0 END AS pontual_15,
    CASE WHEN cancelado = 0 AND atraso_min <= 30 THEN 1 ELSE 0 END AS pontual_30,
    CASE WHEN cancelado = 0 AND atraso_min > 60 THEN 1 ELSE 0 END AS atraso_longo,
    COUNT(*) FILTER (WHERE tipo_linha IN ('N', 'I'))
        OVER (PARTITION BY origem, data, hora) AS voos_na_hora
FROM stg.stg_voos
WHERE partida_prev IS NOT NULL
  AND origem <> destino
  AND (origem ~ '^S[BDIJNSW]' OR destino ~ '^S[BDIJNSW]')
  AND partida_prev >= TIMESTAMP '2024-01-01 00:00:00'
  AND partida_prev <  TIMESTAMP '2026-01-01 00:00:00';

ALTER TABLE core.fato_voos ADD PRIMARY KEY (id_voo);
CREATE INDEX idx_fato_origem_hora ON core.fato_voos (origem, hora);
CREATE INDEX idx_fato_data ON core.fato_voos (data);
CREATE INDEX idx_fato_tipo_linha ON core.fato_voos (tipo_linha);

DROP TABLE IF EXISTS core.dim_aeroporto;
CREATE TABLE core.dim_aeroporto AS
WITH icaos AS (
    SELECT origem AS icao FROM core.fato_voos
    UNION
    SELECT destino AS icao FROM core.fato_voos
)
SELECT
    i.icao,
    COALESCE(a.nome, i.icao) AS nome_aeroporto,
    a.municipio,
    a.uf,
    CASE WHEN TRIM(a.latitude) ~ '^-?[0-9]+([.,][0-9]+)?$'
         THEN CAST(REPLACE(TRIM(a.latitude), ',', '.') AS DOUBLE PRECISION) END AS latitude,
    CASE WHEN TRIM(a.longitude) ~ '^-?[0-9]+([.,][0-9]+)?$'
         THEN CAST(REPLACE(TRIM(a.longitude), ',', '.') AS DOUBLE PRECISION) END AS longitude,
    CASE WHEN a.icao IS NOT NULL THEN 1 ELSE 0 END AS tem_cadastro
FROM icaos i
LEFT JOIN stg.stg_aerodromos a ON a.icao = i.icao;

ALTER TABLE core.dim_aeroporto ADD PRIMARY KEY (icao);

DROP TABLE IF EXISTS core.dim_cia;
CREATE TABLE core.dim_cia AS
SELECT DISTINCT cia
FROM core.fato_voos
WHERE cia IS NOT NULL;

ALTER TABLE core.dim_cia ADD PRIMARY KEY (cia);

DROP TABLE IF EXISTS core.dim_calendario;
CREATE TABLE core.dim_calendario AS
SELECT
    CAST(d AS DATE) AS data,
    CAST(EXTRACT(YEAR FROM d) AS INT) AS ano,
    CAST(EXTRACT(MONTH FROM d) AS INT) AS mes,
    CAST(EXTRACT(ISODOW FROM d) AS INT) - 1 AS dia_semana,
    TO_CHAR(d, 'YYYY-MM') AS ano_mes
FROM generate_series(TIMESTAMP '2024-01-01', TIMESTAMP '2025-12-31', INTERVAL '1 day') AS t(d);

ALTER TABLE core.dim_calendario ADD PRIMARY KEY (data);

ANALYZE core.fato_voos;