-- sql/06_analise_horarios.sql
-- Análise de volume e horários de pico com mart.fato_voos_hora.
-- Rode cada consulta separada (DBeaver, VS Code com SQLTools ou psql).
-- "Voos" aqui = partidas PROGRAMADAS (voos com horário previsto no VRA).
-- Médias por dia dividem pelos dias com voos na base; no Power BI use os dias do calendário.

-- 1) TOP 10 aeroportos pelo pico de partidas em UMA hora
--    pico_voos_hora    = maior número de partidas programadas numa única hora (aeroporto, data, hora)
--    p90_voos_hora     = em 9 de cada 10 horas com voos, o aeroporto teve até esse número
--    media_voos_hora_operada = média nas horas em que houve ao menos um voo
SELECT aeroporto,
       COUNT(*) AS horas_com_voos,
       MAX(voos_programados) AS pico_voos_hora,
       PERCENTILE_DISC(0.9) WITHIN GROUP (ORDER BY voos_programados) AS p90_voos_hora,
       ROUND(AVG(voos_programados), 2) AS media_voos_hora_operada,
       SUM(voos_programados) AS voos_total
FROM mart.fato_voos_hora
GROUP BY aeroporto
ORDER BY pico_voos_hora DESC, p90_voos_hora DESC
LIMIT 10;

-- 2) Que horas do dia concentram mais voos? (rede inteira)
--    media_voos_por_dia = partidas programadas naquela hora, em média, por dia
WITH dias AS (SELECT COUNT(DISTINCT data) AS n FROM mart.fato_voos_hora)
SELECT hora,
       SUM(voos_programados) AS voos_total,
       ROUND(SUM(voos_programados) * 1.0 / (SELECT n FROM dias), 1) AS media_voos_por_dia,
       ROUND(100.0 * SUM(voos_programados) / SUM(SUM(voos_programados)) OVER (), 1) AS pct_do_dia
FROM mart.fato_voos_hora
GROUP BY hora
ORDER BY media_voos_por_dia DESC;

-- 3) Que dias da semana têm mais voos? (0 = segunda ... 6 = domingo)
SELECT c.dia_semana,
       COUNT(DISTINCT h.data) AS dias_no_periodo,
       SUM(h.voos_programados) AS voos_total,
       ROUND(SUM(h.voos_programados) * 1.0 / COUNT(DISTINCT h.data), 0) AS media_voos_por_dia
FROM mart.fato_voos_hora h
JOIN core.dim_calendario c ON c.data = h.data
GROUP BY c.dia_semana
ORDER BY media_voos_por_dia DESC;

-- 4) Horários críticos por aeroporto (20 maiores).
--    indice_pico = média de voos da hora ÷ média das horas em que o aeroporto opera.
--    Critério de exemplo: indice_pico >= 1.5. DEFINA O CRITÉRIO ANTES de olhar os resultados.
WITH dias AS (SELECT COUNT(DISTINCT data) AS n FROM mart.fato_voos_hora),
grandes AS (
    SELECT aeroporto FROM mart.fato_voos_hora
    GROUP BY aeroporto ORDER BY SUM(voos_programados) DESC LIMIT 20
),
base AS (
    SELECT aeroporto, hora,
           SUM(voos_programados) * 1.0 / (SELECT n FROM dias) AS media_dia
    FROM mart.fato_voos_hora
    WHERE aeroporto IN (SELECT aeroporto FROM grandes)
    GROUP BY aeroporto, hora
),
medias AS (
    SELECT aeroporto, AVG(media_dia) AS media_aeroporto FROM base GROUP BY aeroporto
)
SELECT b.aeroporto, b.hora,
       ROUND(b.media_dia, 2) AS media_voos_por_dia,
       ROUND(b.media_dia / m.media_aeroporto, 2) AS indice_pico
FROM base b
JOIN medias m ON m.aeroporto = b.aeroporto
WHERE b.media_dia / m.media_aeroporto >= 1.5
ORDER BY b.aeroporto, b.hora;

-- 5) Mapa hora × dia da semana de um aeroporto (troque 'SBGR' pelo ICAO que quiser)
WITH dias AS (
    SELECT c.dia_semana, COUNT(*) AS n
    FROM core.dim_calendario c
    WHERE c.data IN (SELECT DISTINCT data FROM mart.fato_voos_hora)
    GROUP BY c.dia_semana
)
SELECT c.dia_semana, h.hora,
       ROUND(SUM(h.voos_programados) * 1.0 / MAX(d.n), 2) AS media_voos_por_dia
FROM mart.fato_voos_hora h
JOIN core.dim_calendario c ON c.data = h.data
JOIN dias d ON d.dia_semana = c.dia_semana
WHERE h.aeroporto = 'SBGR'
GROUP BY c.dia_semana, h.hora
ORDER BY c.dia_semana, h.hora;

-- 6) Os 3 aeroportos com mais voos em cada hora do dia
WITH dias AS (SELECT COUNT(DISTINCT data) AS n FROM mart.fato_voos_hora),
base AS (
    SELECT hora, aeroporto,
           ROUND(SUM(voos_programados) * 1.0 / (SELECT n FROM dias), 2) AS media_voos_por_dia
    FROM mart.fato_voos_hora
    GROUP BY hora, aeroporto
),
ranq AS (
    SELECT *, ROW_NUMBER() OVER (PARTITION BY hora ORDER BY media_voos_por_dia DESC) AS posicao
    FROM base
)
SELECT hora, posicao, aeroporto, media_voos_por_dia
FROM ranq
WHERE posicao <= 3
ORDER BY hora, posicao;
