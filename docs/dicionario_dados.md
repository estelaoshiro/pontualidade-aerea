# Dicionário de Dados — Bases ANAC e Auxiliares (`data/raw/`)

## 1. Voo Regular Ativo (`data/raw/VRA_YYYY_MM.csv`)
- **Fonte:** [Portal de Dados Abertos da ANAC — Voo Regular Ativo (VRA)](https://www.gov.br/anac/pt-br/acesso-a-informacao/dados-abertos/areas-de-atuacao/voos-e-operacoes-aereas/voo-regular-ativo-vra/62-voo-regular-ativo-vra)
- **Linha 1 do arquivo:** Metadado (`Atualizado em: YYYY-MM-DD`) — ignorar na leitura (`skiprows=1`)
- **Separador:** `;` (ponto e vírgula), campos entre aspas duplas (`"`)
- **Codificação:** `utf-8` / `utf-8-sig`
- **Formato de data/hora:** `YYYY-MM-DD HH:MM:SS` (ex.: `2024-01-19 15:30:00`)

### Colunas originais e mapeamento
| Coluna original | Nome normalizado | Nome no projeto | Status / Descrição |
| :--- | :--- | :--- | :--- |
| `ICAO Empresa Aérea` | `icao_empresa_aerea` | `cia` | Mantida — código ICAO da companhia aérea (maiúsculas, sem espaços) |
| `Número Voo` | `numero_voo` | `num_voo` | Temporária — usada apenas na deduplicação e na imputação de `tipo_linha = 'ND'`; **excluída** antes de salvar `voos.parquet` |
| `Código Autorização (DI)` | `codigo_autorizacao_di` | *(excluída)* | Descartada na ingestão — não utilizada no projeto |
| `Código Tipo Linha` | `codigo_tipo_linha` | `tipo_linha` | Mantida — natureza do voo segundo a [ANAC](https://www.gov.br/anac/pt-br/assuntos/regulados/empresas-aereas/Instrucoes-para-a-elaboracao-e-apresentacao-das-demonstracoes-contabeis/descricao-de-variaveis) (`N` = Nacional/Doméstico passageiros, `I` = Internacional passageiros, `C` = Carga doméstica, `G` = Carga internacional); maiúsculas, sem espaços; vazio vira `"ND"` |
| `ICAO Aeródromo Origem` | `icao_aerodromo_origem` | `origem` | Mantida — código ICAO do aeroporto de origem (maiúsculas, sem espaços) |
| `ICAO Aeródromo Destino` | `icao_aerodromo_destino` | `destino` | Mantida — código ICAO do aeroporto de destino (maiúsculas, sem espaços) |
| `Partida Prevista` | `partida_prevista` | `partida_prev` | Mantida — data e hora previstas de partida (base para período, calendário e atraso) |
| `Partida Real` | `partida_real` | `partida_real` | Mantida — data e hora reais de partida (base para cálculo de `atraso_min`) |
| `Chegada Prevista` | `chegada_prevista` | `chegada_prev` | Mantida apenas em `voos.parquet` e `stg.stg_voos` (não usada nos cálculos de atraso) |
| `Chegada Real` | `chegada_real` | `chegada_real` | Mantida apenas em `voos.parquet` e `stg.stg_voos` (não usada nos cálculos de atraso) |
| `Situação Voo` | `situacao_voo` | `situacao` | Mantida — status do voo (`REALIZADO`, `CANCELADO`) |
| `Código Justificativa` | `codigo_justificativa` | *(excluída)* | Descartada na ingestão — coluna preenchida integralmente com `N/A` |

### Regras de limpeza e auditoria da ingestão (`01_ingest_clean.py`)
- **Critério de atraso:** sempre calculado em relação à **partida** (`partida_real - partida_prev`, em minutos).
- **Datas:** mantidos apenas voos com `partida_prev` entre `2024-01-01` e `2025-12-31` (inclusive).
- **Nulos e duplicatas:** removidas linhas sem `partida_prev`, `origem` ou `destino`, duplicatas exatas e duplicatas pela chave `(cia, num_voo, origem, destino, partida_prev)` (mantendo `keep="last"` antes de descartar `num_voo`).
- **Origem = Destino:** removidas linhas onde `origem == destino`.
- **Escopo de rotas:** removidas rotas onde **origem E destino são ambos internacionais** (`INT → INT`). São mantidas apenas rotas `BR → BR`, `BR → INT` e `INT → BR` (aeroportos brasileiros identificados pelo prefixo ICAO `^S[BDIJNSW]`).
- **Outliers de atraso:** removidos voos com `atraso_min` fora da faixa `-180` a `1440` minutos (`-3h` a `+24h`).
- **Imputação conservadora de `tipo_linha = 'ND'`:** preenche `ND` apenas quando existe código único para a mesma chave `(cia, num_voo, origem, destino, ano, mes)`, com *fallback* para o mesmo ano caso seja único; conflitos ou ausência de correspondência permanecem como `ND`.

#### Funil real auditado (2024–2025)
| Etapa | Registros | Detalhe |
| :--- | ---: | :--- |
| Leitura bruta (`VRA_2024_MM.csv` + `VRA_2025_MM.csv`) | `1.993.137` | `1.923.723` `REALIZADO` e `69.414` `CANCELADO` |
| Remoção de nulos e duplicatas | `−129.966` | `129.874` sem `partida_prev` e `92` duplicatas por chave de voo |
| Remoção `origem == destino` | `−12` | Inconsistência operacional |
| Remoção `INT → INT` | `−12.102` | Fora do escopo Brasil |
| Outliers fora de `[-180, +1440]` min | `−1.274` | Erros de preenchimento de horário |
| Fora da janela `2024-01-01` a `2025-12-31` | `−3` | Corte temporal estrito |
| **Base final (`voos.parquet`, 17 colunas)** | **`1.849.780`** | `N`: `1.562.044` · `I`: `247.176` · `C`: `28.981` · `G`: `11.577` · `ND`: `2` |

- **Imputação de `ND` pós-filtros:** de `239` registros `ND`, **`237`** foram recuperados por correspondência mensal única, `0` por *fallback* anual, `0` conflitos e **`2`** permaneceram `ND`.
- **Auditoria de cargueiras em `N/I`:** cias predominantemente cargueiras (`> 80% C+G`) somam apenas **`708` voos (`0,0391%` de `N + I`)**, sem distorção relevante nos KPIs de passageiros.

---

## 2. Cadastro de Aeródromos Públicos (`data/raw/AerodromosPublicos.csv`)
- **Fonte:** Portal de Dados Abertos da ANAC (Aeródromos)
- **Linha 1 do arquivo:** Metadado (`Atualizado em: YYYY-MM-DD`) — ignorar na leitura (`skiprows=1`)
- **Separador:** `;` (ponto e vírgula)
- **Codificação:** `latin-1`
- **Separador decimal (altitude):** `,` (vírgula)
- **Coordenadas:** As colunas originais `Latitude` e `Longitude` (graus/minutos) são descartadas; utilizam-se `LATGEOPOINT` e `LONGEOPOINT` (decimais)

### Colunas principais utilizadas
| Coluna original | Nome em `stg.stg_aerodromos` | Descrição |
| :--- | :--- | :--- |
| `Código OACI` | `icao` | Chave de junção com `origem` e `destino` (`icao`) |
| `Nome` | `nome` | Nome oficial do aeródromo |
| `Município` | `municipio` | Município do aeródromo |
| `UF` | `uf` | Unidade federativa do aeródromo |
| `LATGEOPOINT` | `latitude` | Latitude em graus decimais |
| `LONGEOPOINT` | `longitude` | Longitude em graus decimais |

---

## 3. Tabela Auxiliar de Companhias Aéreas (`data/raw/cias_icao.csv`)
- **Fonte:** Tabela de referência auxiliar criada no projeto a partir dos códigos ICAO operantes na base VRA
- **Separador:** `,` (vírgula) na entrada em `data/raw/cias_icao.csv` *(nota: o arquivo exportado para o Power BI `data/bi/dim_cia.csv` é lido com separador `;` e `Encoding=65001` via parâmetro `PastaDados`)*
- **Codificação:** `utf-8`
- **Uso no pipeline:** Enriquecimento de `core.dim_cia` (`02_build_warehouse.py`), com fallback para o próprio código `cia` quando não houver mapeamento

### Colunas utilizadas
| Coluna original | Descrição |
| :--- | :--- |
| `cia` | Chave de junção com `core.dim_cia` (código ICAO da companhia aérea, maiúsculas e sem espaços) |
| `nome_cia` | Nome comercial/operacional da companhia aérea |
