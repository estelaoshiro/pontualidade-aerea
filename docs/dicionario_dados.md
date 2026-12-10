# Dicionário de Dados — Bases ANAC

## 1. Voo Regular Ativo (`data/raw/VRA_YYYY_MM.csv`)
- **Fonte:** Portal de Dados Abertos da ANAC (Voos e Operações Aéreas)
- **Linha 1 do arquivo:** Metadado (`Atualizado em: YYYY-MM-DD`) — ignorar na leitura (`skiprows=1`)
- **Separador:** `;` (ponto e vírgula), campos entre aspas duplas (`"`)
- **Codificação:** `utf-8` / `utf-8-sig`
- **Formato de data/hora:** `YYYY-MM-DD HH:MM:SS` (ex.: `2024-01-19 15:30:00`)

### Colunas originais e mapeamento
| Coluna original | Nome normalizado | Nome no projeto | Descrição |
| :--- | :--- | :--- | :--- |
| `ICAO Empresa Aérea` | `icao_empresa_aerea` | `cia` | Código ICAO da companhia aérea |
| `Número Voo` | `numero_voo` | `num_voo` | Numeração do voo |
| `Código Autorização (DI)` | `codigo_autorizacao_di` | *(não utilizada na v1)* | Código de autorização do voo |
| `Código Tipo Linha` | `codigo_tipo_linha` | `tipo_linha` | Tipo de linha (ex.: `N` = Nacional) |
| `ICAO Aeródromo Origem` | `icao_aerodromo_origem` | `origem` | Código ICAO do aeroporto de origem |
| `ICAO Aeródromo Destino` | `icao_aerodromo_destino` | `destino` | Código ICAO do aeroporto de destino |
| `Partida Prevista` | `partida_prevista` | `partida_prev` | Data e hora previstas de partida |
| `Partida Real` | `partida_real` | `partida_real` | Data e hora reais de partida |
| `Chegada Prevista` | `chegada_prevista` | `chegada_prev` | Data e hora previstas de chegada |
| `Chegada Real` | `chegada_real` | `chegada_real` | Data e hora reais de chegada |
| `Situação Voo` | `situacao_voo` | `situacao` | Status do voo (ex.: `REALIZADO`, `CANCELADO`) |
| `Código Justificativa` | `codigo_justificativa` | `justificativa` | Código de atraso/cancelamento (`N/A` quando ausente) |

---

## 2. Cadastro de Aeródromos Públicos (`data/raw/AerodromosPublicos.csv`)
- **Fonte:** Portal de Dados Abertos da ANAC (Aeródromos)
- **Linha 1 do arquivo:** Metadado (`Atualizado em: YYYY-MM-DD`) — ignorar na leitura (`skiprows=1`)
- **Separador:** `;` (ponto e vírgula)
- **Codificação:** `latin-1`
- **Separador decimal (altitude):** `,` (vírgula)
- **Coordenadas:** Disponíveis em decimal nas colunas `LATGEOPOINT` e `LONGEOPOINT`

### Colunas principais utilizadas
| Coluna original | Descrição |
| :--- | :--- |
| `Código OACI` | Chave de junção com `origem` e `destino` (`icao`) |
| `Nome` | Nome oficial do aeródromo |
| `Município` / `UF` | Localização do aeródromo |
| `LATGEOPOINT` / `LONGEOPOINT` | Latitude e longitude em graus decimais |
| `Situação` | Status cadastral (ex.: `Cadastrado`) |

---

## 3. Tabela Auxiliar de Companhias Aéreas (`data/raw/cias_icao.csv`)
- **Fonte:** Tabela de referência auxiliar criada no projeto a partir dos códigos ICAO operantes na base VRA
- **Separador:** `,` (vírgula)
- **Codificação:** `utf-8`
- **Uso no pipeline:** Enriquecimento de `core.dim_cia` (`src/02_build_warehouse.py`), com fallback para o próprio código `cia` quando não houver mapeamento

### Colunas utilizadas
| Coluna original | Descrição |
| :--- | :--- |
| `cia` | Chave de junção com `core.dim_cia` (código ICAO de 3 letras da companhia aérea) |
| `nome_cia` | Nome comercial/operacional da companhia aérea |
