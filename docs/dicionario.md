# Dicionário de Dados e Métricas

## 1. Escopo e Regras de Qualidade
* **Período analisado:** `2024-01-01` a `2025-12-31` inclusive (baseado na data de **partida prevista**, `partida_prev`).
* **Critério de atraso:** em todo o projeto, o atraso é calculado exclusivamente em relação à **partida** (`partida_real - partida_prev`), nunca à chegada.
* **Escopo de rotas:** apenas rotas domésticas (`BR → BR`) ou internacionais ligadas ao Brasil (`BR → INT` e `INT → BR`). Aeroportos brasileiros são identificados pelo prefixo ICAO `^S[BDIJNSW]`.
* **Recorte de passageiros no Power BI:** filtro global travado em modo leitura (`isLockedInViewMode: true`) em `dim_tipo_linha[tipo_linha]` com **`N` e `I`** (`1.809.220` voos programados, `1.763.647` realizados, `45.573` cancelados). Ruído residual de cias cargueiras (`>80% C+G`) dentro de `N/I`: **`708` voos (`0,0391%`)**.
* **Fontes:** Voo Regular Ativo (VRA/ANAC), Cadastro de Aeródromos Públicos (`AerodromosPublicos.csv`) e tabela auxiliar de companhias (`cias_icao.csv`).
* **Colunas excluídas da base final:**
  * `num_voo` (`Número Voo`): utilizada apenas na deduplicação entre arquivos mensais vizinhos e na imputação de `tipo_linha = 'ND'`, sendo descartada antes da gravação de `voos.parquet`.
  * `codigo_autorizacao_di` (`Código Autorização (DI)`): não utilizada no projeto.
  * `codigo_justificativa` (`Código Justificativa`): descartada por estar preenchida com `N/A`.
* **Filtros aplicados na ingestão (`01_ingest_clean.py`) e reforçados em `01_schema.sql`:**
  * Remoção de registros com `partida_prev`, `origem` ou `destino` nulos/em branco (`129.874` sem `partida_prev`).
  * Remoção de duplicatas exatas e de duplicatas pela chave `(cia, num_voo, origem, destino, partida_prev)` mantendo `keep="last"` (`92` duplicatas).
  * Remoção de voos onde `origem = destino` (`12`).
  * Remoção de voos onde **origem E destino são ambos internacionais** (`INT → INT`, `12.102`).
  * Remoção de voos com `partida_prev` fora de `2024-01-01` a `2025-12-31` (`3`).
  * Remoção de outliers extremos de atraso na partida fora do intervalo de `-180` a `1440` minutos (`-3h` a `+24h`, `1.274`).
  * Imputação conservadora de `tipo_linha = 'ND'` por correspondência única `(cia, num_voo, origem, destino, ano, mes)` com *fallback* anual (`239 → 237` preenchidos, `2` mantidos como `ND`).
  * Voos cancelados recebem `cancelado = 1` e `atraso_min = NULL` para não distorcer métricas de pontualidade ou tempo de atraso.

---

## 2. Camada `core` (Modelo Dimensional — `01_schema.sql`)

### `core.fato_voos`
Tabela fato no grão de **1 linha por voo programado** (`id_voo`). Índices criados: `idx_fato_origem_hora`, `idx_fato_data` e `idx_fato_tipo_linha`.

| Coluna | Tipo | Descrição / Regra de Cálculo |
| :--- | :--- | :--- |
| `id_voo` | `BIGINT` (PK) | Identificador técnico sequencial (`ROW_NUMBER()`) do registro na tabela fato. |
| `data` | `DATE` | Data da partida prevista (`partida_prev`). |
| `cia` | `TEXT` (FK) | Código ICAO da empresa aérea (`core.dim_cia`). |
| `tipo_linha` | `TEXT` | Código do tipo de linha aérea (ANAC), padronizado em maiúsculas e sem espaços (`'ND'` quando vazio). |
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
| `realizado` | `INT` | `1` quando `cancelado = 0` e `atraso_min IS NOT NULL`; `0` caso contrário. |
| `pontual_15` | `INT` | `1` quando `cancelado = 0` e `atraso_min <= 15` (critério padrão OTP-15); `0` caso contrário. |
| `pontual_30` | `INT` | `1` quando `cancelado = 0` e `atraso_min <= 30`; `0` caso contrário. |
| `atraso_longo` | `INT` | `1` quando `cancelado = 0` e `atraso_min > 60`; `0` caso contrário. |
| `voos_na_hora` | `INT` | Total de voos **de passageiros (`tipo_linha IN ('N', 'I')`)** programados na mesma janela de `origem`, `data` e `hora` (`COUNT(*) FILTER (WHERE tipo_linha IN ('N', 'I')) OVER (PARTITION BY origem, data, hora)`). |

### Dimensões
* **`core.dim_aeroporto` (`icao` PK):** `17` colunas no Power BI (`icao`, `nome_aeroporto`, `municipio`, `uf`, `latitude`, `longitude`, `tem_cadastro`, `nome_aeroporto_limpo`, `escopo_operacao`, `uf_limpa`, `atraso_p90_periodo`, `atraso_desvio_periodo` e métricas de `mart.benchmark_aeroporto`).
* **`core.dim_cia` (`cia` PK):** `cia`, `nome_cia` (enriquecida via `cias_icao.csv`, importada no Power BI via `dim_cia.csv` com `Delimiter=";"` e `Encoding=65001`).
* **`core.dim_calendario` (`data` PK):** `11` colunas no Power BI (`nome_mes` ordenado por `mes`; `sigla_dia` ordenado por `ordem_dia`).
* **`core.dim_hora` (`hora` PK):** `24` linhas (`0` a `23`): `hora`, `hora_label`, `periodo_dia` e `ordem_periodo`.

---

## 3. Camada `mart` — Modelo Power BI (`05_modelo_pbi.sql` e `relatorio.pbit`)

**Regra de ouro:** todas as 5 tabelas fato guardam **apenas contagens e somas** (nunca porcentagens prontas) e incluem **`tipo_linha`** para filtros no Power BI. As taxas são calculadas em medidas DAX somando numerador e denominador.

| Tabela | Grão (chaves de agrupamento) | Métricas e atributos principais |
| :--- | :--- | :--- |
| `mart.fato_voos_dia` | `data` × `aeroporto` × `cia` × `tipo_linha` | `voos_programados`, `voos_realizados`, `voos_cancelados`, `voos_pontuais_15`, `voos_pontuais_30`, `voos_atraso_longo`, `minutos_atraso_total`, `minutos_atraso_15` (`12` colunas). |
| `mart.fato_rota` | `ano` × `origem` × `destino` × `rota` × `tipo_linha` | `voos_programados`, `voos_realizados`, `voos_atrasados_15`, `voos_atraso_longo`, `voos_cancelados`, `minutos_atraso_15` (`12` colunas; recebe `escopo_rota` no Power Query). |
| `mart.fato_segmento` | `ano` × `aeroporto` × `dia_semana` × `hora` × `tipo_linha` × `faixa_congestionamento` | Contagens + `faixa_risco_ex_ante` + rótulos e ordenação de hora, dia e faixa (`24` colunas). |
| `mart.fato_voos_hora` | `data` × `aeroporto` × `hora` × `tipo_linha` × `voos_na_hora` | `voos_programados`, `voos_realizados`, `voos_cancelados`, `voos_atrasados_15`, `voos_atraso_longo`, `voos_na_hora` (`10` colunas). |
| `mart.fato_cia_rota` | `ano` × `cia` × `origem` × `destino` × `rota` × `tipo_linha` | `voos_programados`, `voos_realizados`, `voos_cancelados`, `voos_atrasados_15`, `voos_atraso_longo`, `minutos_atraso_15` (`cia IS NOT NULL`, `12` colunas). |

### Tabelas DAX auxiliares e parâmetros do `relatorio.pbit` final
* **Parâmetro Power Query `PastaDados`** (`Text`, obrigatório): elimina caminhos locais fixos nas 9 tabelas externas (`8` em `.parquet` e `dim_cia.csv`).
* **`dim_tipo_linha`** (`3` colunas, `DATATABLE`): conectada `1:N` ativa em direção única a todas as 5 fatos.
* **`H2 Faixas`** (`4` colunas, `DATATABLE` desconectada): `Até 5 voos/h` (`1–5`), `6 a 15 voos/h` (`6–15`), `16 a 30 voos/h` (`16–30`) e `Mais de 30 voos/h` (`31–999`).
* **`_Measures`**: **95 medidas DAX ativas**.
* **Relacionamentos:** **16 relacionamentos ativos**, cardinalidade `N:1`, filtro em direção única (`oneDirection`).

### Principais medidas corrigidas na versão final
* **`OV - Atraso Medio (min)`**: corrigida para usar `minutos_atraso_15` (apenas voos atrasados `> 15 min`), alinhando numerador e denominador (**50 min** no consolidado):
  ```dax
  DIVIDE ( SUM ( fato_voos_dia[minutos_atraso_15] ), [OV - Voos Atrasados (>15m)] )
  ```
* **`OV - Voos Mes Media`**: corrigida para dividir pela contagem dinâmica de meses no contexto:
  ```dax
  DIVIDE ( [OV - Voos Realizados], DISTINCTCOUNT ( dim_calendario[ano_mes] ) )
  ```
* **Medidas da H2 por lotação horária (`voos_na_hora`):** `H2 - Voos Realizados (Faixa)`, `H2 - Voos Atrasados (Faixa)`, `H2 - Taxa Atraso Hora Tranquila (%)`, `H2 - Taxa Atraso Hora Congestionada (%)`, `H2 - % Voos em Horas Congestionadas` e `H2 - Taxa Atraso Geral (%)`, além do eixo X do gráfico `Taxa de Atraso pelo número de voos na mesma hora`, todos referenciando `fato_voos_hora[voos_na_hora]` (sem separar `N` e `I`).

---

## 4. Camada `mart` — Benchmark (`04_benchmark.sql`)
* **`mart.benchmark_aeroporto`:** comparação padronizada entre aeroportos brasileiros (`>= 1.000` voos) via `faixa_volume`, `voos`, `otp_padronizada`, `mediana_da_faixa` e `diferenca_pp`. As colunas são incorporadas em `dim_aeroporto` na exportação para o Power BI.

---

## 5. Validações na Exportação (`exportar_dados_bi.py`)
O script verifica automaticamente antes de gravar `data/bi/`: unicidade das PKs das 4 dimensões, integridade referencial das 5 fatos, reconciliação de totais contra `core.fato_voos`, `voos_atrasados_15 <= voos_realizados`, ausência de `origem = destino` e `INT → INT`, corte temporal `2024-01-01` a `2025-12-31` e domínios válidos de `hora` (`0–23`) e `dia_semana` (`0–6`).