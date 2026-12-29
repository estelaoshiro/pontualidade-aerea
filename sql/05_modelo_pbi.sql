-- sql/05_modelo_pbi.sql
-- Esquema em estrela final: 5 fatos (só contagens) + 4 dimensões compartilhadas
-- (core.dim_aeroporto, core.dim_calendario e core.dim_cia, do 01_schema.sql, e core.dim_hora,
-- criada aqui porque duas fatos usam a hora). Rótulos e ordem de dia da semana e faixas
-- ficam DENTRO da fato_segmento; o dia da semana da fato_voos_hora vem de dim_calendario.
--
-- Todas as fatos incluem tipo_linha para filtros no Power BI (ex.: N = nacional).
-- Todos os atrasos são calculados em relação à PARTIDA (partida_real - partida_prev).
--
-- Rode depois dos arquivos 01 a 04:   psql pontualidade -f sql/05_modelo_pbi.sql
-- Depois exporte para o Power BI:      python src/exportar_dados_bi.py
--
-- Regra de ouro: as fatos guardam CONTAGENS; as taxas (pontualidade, % de atraso)
-- nascem em medidas DAX, somando numerador e denominador.

-- Limpeza das tabelas de dimensão pequenas das versões anteriores (se existirem)
DROP TABLE IF EXISTS core.dim_dia_semana;
DROP TABLE IF EXISTS core.dim_faixa_congestionamento;
DROP TABLE IF EXISTS core.dim_faixa_risco;

-- =====================================================================
-- FATO 1: dia × aeroporto de origem × companhia × tipo de linha
-- Serve ao eixo de tempo, à comparação entre companhias e aos KPIs de monitoramento.
-- =====================================================================
DROP TABLE IF EXISTS mart.fato_voos_dia;
CREATE TABLE mart.fato_voos_dia AS
SELECT data, origem AS aeroporto, cia, tipo_linha,
       COUNT(*) AS voos_programados,
       SUM(realizado) AS voos_realizados,
       SUM(cancelado) AS voos_cancelados,
       SUM(pontual_15) AS voos_pontuais_15,
       SUM(pontual_30) AS voos_pontuais_30,
       SUM(atraso_longo) AS voos_atraso_longo,
       SUM(atraso_min) AS minutos_atraso_total,
       SUM(CASE WHEN atraso_min > 15 THEN atraso_min END) AS minutos_atraso_15
FROM core.fato_voos
GROUP BY data, origem, cia, tipo_linha;

-- =====================================================================
-- FATO 2: ano × origem × destino × tipo de linha  (H1: concentração por rota)
-- =====================================================================
DROP TABLE IF EXISTS mart.fato_rota;
CREATE TABLE mart.fato_rota AS
SELECT ano, origem, destino, rota, tipo_linha,
       COUNT(*) AS voos_programados,
       SUM(realizado) AS voos_realizados,
       SUM(realizado - pontual_15) AS voos_atrasados_15,
       SUM(atraso_longo) AS voos_atraso_longo,
       SUM(cancelado) AS voos_cancelados,
       SUM(CASE WHEN atraso_min > 15 THEN atraso_min END) AS minutos_atraso_15
FROM core.fato_voos
GROUP BY ano, origem, destino, rota, tipo_linha;

-- =====================================================================
-- FATO 3: ano × aeroporto × dia da semana × hora × faixa de congestionamento × tipo de linha
-- Serve a H2 (congestionamento), H3 (concentração da cauda) e H4 (risco ex ante).
-- O risco ex ante é decidido SÓ com o primeiro ano da base (ano-base) e carimbado
-- nas linhas de todos os anos; o teste da H4 é feito nos anos seguintes.
--
-- Chaves usadas nos filtros e no DAX: hora (0 a 23), dia_semana (0 = segunda a 6 = domingo),
-- tipo_linha (código do tipo de voo), faixa_congestionamento (texto) e
-- faixa_risco_ex_ante (1 a 4, nulo = sem histórico).
-- Colunas *_label e ordem_* servem para exibir e ordenar (Classificar por coluna).
-- =====================================================================
DROP TABLE IF EXISTS mart.fato_segmento;
CREATE TABLE mart.fato_segmento AS
WITH base AS (
    SELECT ano, origem AS aeroporto, dia_semana, hora, tipo_linha,
           CASE WHEN voos_na_hora <= 5  THEN '01_ate_5'
                WHEN voos_na_hora <= 15 THEN '02_6_a_15'
                WHEN voos_na_hora <= 30 THEN '03_16_a_30'
                ELSE '04_acima_30' END AS faixa_congestionamento,
           realizado, cancelado, pontual_15, atraso_longo, atraso_min
    FROM core.fato_voos
),
ano_base AS (
    SELECT MIN(ano) AS ano FROM core.fato_voos
),
risco_base AS (
    SELECT origem AS aeroporto, dia_semana, hora,
           1 - SUM(pontual_15) * 1.0 / NULLIF(SUM(realizado), 0) AS taxa_atraso_base
    FROM core.fato_voos
    WHERE ano = (SELECT ano FROM ano_base) AND realizado = 1
    GROUP BY origem, dia_semana, hora
    HAVING COUNT(*) >= 100
),
faixas AS (
    SELECT aeroporto, dia_semana, hora,
           NTILE(4) OVER (ORDER BY taxa_atraso_base) AS faixa_risco_ex_ante
    FROM risco_base
),
agregado AS (
    SELECT b.ano, b.aeroporto, b.dia_semana, b.hora, b.tipo_linha, b.faixa_congestionamento,
           f.faixa_risco_ex_ante,
           COUNT(*) AS voos_programados,
           SUM(b.realizado) AS voos_realizados,
           SUM(b.realizado - b.pontual_15) AS voos_atrasados_15,
           SUM(b.atraso_longo) AS voos_atraso_longo,
           SUM(b.cancelado) AS voos_cancelados,
           SUM(CASE WHEN b.atraso_min > 15 THEN b.atraso_min END) AS minutos_atraso_15
    FROM base b
    LEFT JOIN faixas f USING (aeroporto, dia_semana, hora)
    GROUP BY b.ano, b.aeroporto, b.dia_semana, b.hora, b.tipo_linha, b.faixa_congestionamento,
             f.faixa_risco_ex_ante
)
SELECT ano, aeroporto, dia_semana, hora, tipo_linha, faixa_congestionamento, faixa_risco_ex_ante,
       -- hora
       LPAD(CAST(hora AS TEXT), 2, '0') || ':00' AS hora_label,
       CASE WHEN hora < 6 THEN 'Madrugada' WHEN hora < 12 THEN 'Manhã'
            WHEN hora < 18 THEN 'Tarde' ELSE 'Noite' END AS periodo_dia,
       CASE WHEN hora < 6 THEN 1 WHEN hora < 12 THEN 2
            WHEN hora < 18 THEN 3 ELSE 4 END AS ordem_periodo,
       -- dia da semana
       CASE dia_semana WHEN 0 THEN 'Segunda-feira' WHEN 1 THEN 'Terça-feira'
            WHEN 2 THEN 'Quarta-feira' WHEN 3 THEN 'Quinta-feira' WHEN 4 THEN 'Sexta-feira'
            WHEN 5 THEN 'Sábado' ELSE 'Domingo' END AS nome_dia,
       CASE dia_semana WHEN 0 THEN 'Seg' WHEN 1 THEN 'Ter' WHEN 2 THEN 'Qua'
            WHEN 3 THEN 'Qui' WHEN 4 THEN 'Sex' WHEN 5 THEN 'Sáb' ELSE 'Dom' END AS sigla_dia,
       dia_semana + 1 AS ordem_dia,
       CASE WHEN dia_semana >= 5 THEN 'Fim de Semana' ELSE 'Dia Útil' END AS tipo_dia,
       -- faixa de congestionamento (partidas programadas no mesmo aeroporto, data e hora)
       CASE faixa_congestionamento
            WHEN '01_ate_5' THEN 'Até 5 voos/h' WHEN '02_6_a_15' THEN '6 a 15 voos/h'
            WHEN '03_16_a_30' THEN '16 a 30 voos/h' ELSE 'Acima de 30 voos/h' END AS faixa_label,
       CAST(LEFT(faixa_congestionamento, 2) AS INT) AS ordem_faixa,
       -- faixa de risco ex ante
       CASE faixa_risco_ex_ante WHEN 1 THEN 'baixo' WHEN 2 THEN 'médio' WHEN 3 THEN 'alto'
            WHEN 4 THEN 'muito alto' ELSE 'sem histórico' END AS faixa_risco_label,
       COALESCE(faixa_risco_ex_ante, 0) AS ordem_risco,
       -- contagens
       voos_programados, voos_realizados, voos_atrasados_15,
       voos_atraso_longo, voos_cancelados, minutos_atraso_15
FROM agregado;

-- =====================================================================
-- DIMENSÃO HORA (24 linhas): compartilhada por fato_voos_hora e fato_segmento,
-- para uma única segmentação de hora filtrar as duas fatos.
-- =====================================================================
DROP TABLE IF EXISTS core.dim_hora;
CREATE TABLE core.dim_hora AS
SELECT h AS hora,
       LPAD(CAST(h AS TEXT), 2, '0') || ':00' AS hora_label,
       CASE WHEN h < 6 THEN 'Madrugada' WHEN h < 12 THEN 'Manhã'
            WHEN h < 18 THEN 'Tarde' ELSE 'Noite' END AS periodo_dia,
       CASE WHEN h < 6 THEN 1 WHEN h < 12 THEN 2
            WHEN h < 18 THEN 3 ELSE 4 END AS ordem_periodo
FROM generate_series(0, 23) AS t(h);
ALTER TABLE core.dim_hora ADD PRIMARY KEY (hora);

-- =====================================================================
-- FATO 4: data × aeroporto de origem × hora × tipo de linha  (volume e horários de pico)
-- Uma linha por hora/tipo_linha em que o aeroporto teve ao menos uma partida programada.
-- O dia da semana vem de dim_calendario[data]; médias por dia usam os dias do calendário.
-- =====================================================================
DROP TABLE IF EXISTS mart.fato_voos_hora;
CREATE TABLE mart.fato_voos_hora AS
SELECT data, origem AS aeroporto, hora, tipo_linha, voos_na_hora,
       COUNT(*) AS voos_programados,
       SUM(realizado) AS voos_realizados,
       SUM(cancelado) AS voos_cancelados,
       SUM(realizado - pontual_15) AS voos_atrasados_15,
       SUM(atraso_longo) AS voos_atraso_longo
FROM core.fato_voos
GROUP BY data, origem, hora, tipo_linha, voos_na_hora;

-- =====================================================================
-- FATO 5: ano × companhia × origem × destino × tipo de linha  (H3: comparar companhias nas MESMAS rotas)
-- O controle por aeroporto usa a fato_voos_dia; esta tabela permite o controle por rota.
-- =====================================================================
DROP TABLE IF EXISTS mart.fato_cia_rota;
CREATE TABLE mart.fato_cia_rota AS
SELECT ano, cia, origem, destino, rota, tipo_linha,
       COUNT(*) AS voos_programados,
       SUM(realizado) AS voos_realizados,
       SUM(cancelado) AS voos_cancelados,
       SUM(realizado - pontual_15) AS voos_atrasados_15,
       SUM(atraso_longo) AS voos_atraso_longo,
       SUM(CASE WHEN atraso_min > 15 THEN atraso_min END) AS minutos_atraso_15
FROM core.fato_voos
WHERE cia IS NOT NULL
GROUP BY ano, cia, origem, destino, rota, tipo_linha;