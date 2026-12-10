# Dicionário de Dados e Métricas

## 1. Escopo e Regras de Qualidade
* **Período analisado:** `2024-01-01` a `2025-12-31` (baseado na data de partida prevista).
* **Fontes:** Voo Regular Ativo (VRA/ANAC) e Cadastro de Aeródromos Públicos (ANAC).
* **Filtros aplicados na ingestão:**
  * Remoção de registros com `partida_prev`, `origem` ou `destino` nulos e duplicatas exatas.
  * Remoção de outliers extremos de atraso na partida fora do intervalo de `-180` a `1440` minutos (`-3h` a `+24h`).
  * Voos cancelados recebem `cancelado = 1` e `atraso_min = NULL` para não distorcer métricas de pontualidade ou tempo de atraso.

---

## 2. Camada `core` (Modelo Dimensional)

### `core.fato_voos`
Tabela fato no grão de **1 linha por voo programado** (`id_voo`).

| Coluna | Tipo | Descrição / Regra de Cálculo |
| :--- | :--- | :--- |
| `id_voo` | `BIGINT` (PK) | Identificador técnico sequencial (`ROW_NUMBER()`) do registro na tabela fato; a deduplicação de linhas idênticas ocorre na ingestão. |
| `data` | `DATE` | Data da partida prevista (`partida_prev`). |
| `cia` | `TEXT` (FK) | Código ICAO da empresa aérea (`core.dim_cia`). |
| `num_voo` | `TEXT` | Número do voo informado pela companhia. |
| `tipo_linha` | `TEXT` | Código do tipo de linha aérea conforme classificação ANAC. |
| `origem` | `TEXT` (FK) | Código ICAO do aeródromo de origem (`core.dim_aeroporto`). |
| `destino` | `TEXT` (FK) | Código ICAO do aeródromo de destino (`core.dim_aeroporto`). |
| `rota` | `TEXT` | Par origem-destino concatenado no formato `ORIGEM-DESTINO`. |
| `hora` | `INT` | Hora cheia da partida prevista (`0` a `23`). |
| `dia_semana` | `INT` | Dia da semana da partida prevista (`0` = segunda-feira a `6` = domingo). |
| `mes` | `INT` | Mês numérico (`1` a `12`). |
| `ano` | `INT` | Ano (`2024` ou `2025`). |
| `partida_prev` | `TIMESTAMP` | Data e hora previstas de partida. |
| `partida_real` | `TIMESTAMP` | Data e hora reais de partida (`NULL` em voos cancelados). |
| `atraso_min` | `NUMERIC(10,2)` | Diferença em minutos entre `partida_real` e `partida_prev` (`NULL` se cancelado). |
| `cancelado` | `INT` | `1` se a situação do voo indica cancelamento (`CANCEL`); `0` caso contrário. |
| `justificativa` | `TEXT` | Código de justificativa ANAC para atraso ou cancelamento (`NULL` quando ausente/inválido). |
| `realizado` | `INT` | `1` quando `cancelado = 0` e `atraso_min IS NOT NULL`; `0` caso contrário. |
| `pontual_15` | `INT` | `1` quando `cancelado = 0` e `atraso_min <= 15` (critério padrão OTP-15); `0` caso contrário. |
| `pontual_30` | `INT` | `1` quando `cancelado = 0` e `atraso_min <= 30`; `0` caso contrário. |
| `atraso_longo` | `INT` | `1` quando `cancelado = 0` e `atraso_min > 60`; `0` caso contrário. |
| `voos_na_hora` | `INT` | Total de voos programados na mesma janela de `origem`, `data` e `hora` (proxy de congestionamento). |

### Dimensões
* **`core.dim_aeroporto` (`icao` PK):** `icao`, `nome_aeroporto`, `municipio`, `uf`, `latitude`, `longitude` (enriquecida via `AerodromosPublicos.csv`).
* **`core.dim_cia` (`cia` PK):** `cia`, `nome_cia` (enriquecida via `cias_icao.csv`, com fallback para o próprio código ICAO `cia` quando não mapeado).
* **`core.dim_calendario` (`data` PK):** `data`, `ano`, `mes`, `dia_semana` (`0` = segunda a `6` = domingo) e `ano_mes` (`YYYY-MM`).

---

## 3. Camada `mart` (Tabelas Analíticas e KPIs)

### `mart.kpi_aeroporto_hora`
Indicadores operacionais consolidados por aeródromo de origem (`aeroporto`) e faixa horária (`hora`).

| Coluna | Descrição / Fórmula |
| :--- | :--- |
| `voos_programados` | Total de voos registrados na combinação `aeroporto` + `hora`. |
| `voos_realizados` | Soma de `realizado` (denominador das métricas de pontualidade). |
| `otp_15` | *On-Time Performance* (%): `100.0 * SUM(pontual_15) / SUM(realizado)`. |
| `pct_cancelamento` | Taxa de cancelamento (%): `100.0 * SUM(cancelado) / COUNT(*)`. |
| `atraso_medio` | Média aritmética de `atraso_min` (em minutos) entre voos realizados. |
| `atraso_p90` | Percentil 90 de `atraso_min` (em minutos) — mede a severidade da cauda de atrasos. |
| `atraso_desvio` | Desvio padrão de `atraso_min` (em minutos) — mede a variabilidade/previsibilidade operacional. |

### `mart.pareto_justificativas`
Distribuição de causas separada por tipo de ocorrência (`ATRASO` com `atraso_min > 15` vs. `CANCELAMENTO` com `cancelado = 1`).

| Coluna | Descrição / Fórmula |
| :--- | :--- |
| `tipo` | Categoria da ocorrência: `'ATRASO'` ou `'CANCELAMENTO'`. |
| `justificativa` | Código de justificativa ANAC (ou `'SEM JUSTIFICATIVA'` quando nulo). |
| `qtd` | Contagem de ocorrências no tipo. |
| `pct` | Participação percentual da justificativa dentro do respectivo `tipo`. |
| `pct_acumulado` | Percentual acumulado ordenado de forma decrescente por `qtd` (curva ABC/Pareto). |

### `mart.benchmark_aeroporto`
Comparação justa entre aeroportos de porte semelhante (mínimo de `1.000` voos no período), neutralizando o efeito de horários de pico.

| Coluna | Descrição / Fórmula |
| :--- | :--- |
| `origem` | Código ICAO do aeroporto de origem. |
| `faixa_volume` | Quartil de volume total de voos (`1` = menor volume a `4` = maiores hubs). |
| `voos` | Total de voos programados do aeroporto no período. |
| `otp_padronizada` | OTP-15 (%) recalculada aplicando o mix horário médio da `faixa_volume` sobre a OTP horária do aeroporto. |
| `mediana_da_faixa` | Mediana da `otp_padronizada` (%) dentro da respectiva `faixa_volume`. |
| `diferenca_pp` | Diferença em pontos percentuais (`otp_padronizada - mediana_da_faixa`); valores positivos indicam desempenho acima dos pares. |

### `mart.segmento_risco`
Classificação histórica de risco operacional por célula `aeroporto` + `dia_semana` + `hora` (mínimo de `100` voos realizados).

| Coluna | Descrição / Fórmula |
| :--- | :--- |
| `aeroporto` | Código ICAO do aeroporto de origem. |
| `dia_semana` | Dia da semana (`0` = segunda a `6` = domingo). |
| `hora` | Hora da partida prevista (`0` a `23`). |
| `voos_realizados` | Volume de voos realizados na célula. |
| `taxa_atraso` | Proporção de voos realizados com atraso > 15 min (`1 - SUM(pontual_15) / SUM(realizado)`). |
| `faixa_risco` | Quartil relativo da `taxa_atraso` na malha: `'baixo'`, `'medio'`, `'alto'` ou `'muito alto'`. |

