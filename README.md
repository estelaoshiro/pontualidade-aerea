# Pontualidade Aérea no Brasil (2024–2025)

Projeto *end-to-end* de confiabilidade, concentração de atrasos e desempenho por companhia aérea na malha brasileira, construído sobre dados públicos do **Voo Regular Ativo (VRA) da ANAC**. O pipeline integra ingestão e limpeza em **Python**, data warehouse em **PostgreSQL** e painel executivo em **Power BI** (modelo estrela com 95 medidas DAX ativas e parâmetro `PastaDados`).

> Leia a análise completa, respostas às hipóteses e plano de ação em [relatorio_final.md](docs/relatorio_final.md).

---

## Painel

![Visão geral](docs/imagens/overview.png)

![H1: concentração](docs/imagens/h1.png)

![H2: congestionamento](docs/imagens/h2.png)

![H3: companhias](docs/imagens/h3.png)

---

## Principais resultados (passageiros `N` + `I`)

No recorte principal de **passageiros** (`tipo_linha` = `N` ou `I`, **1.809.220 voos programados**, **1.763.647 realizados**, **45.573 cancelados** entre jan/2024 e dez/2025, com atraso medido na partida):

| Indicador | 2024 | 2025 | Variação |
| --- | ---: | ---: | ---: |
| Voos programados | 910.705 | 898.515 | −1,34% |
| Voos realizados | 880.718 | 882.929 | +0,25% |
| Cancelamentos | 29.987 (3,29%) | 15.586 (1,73%) | −47,4% na taxa |
| Atrasos > 15 min | 155.090 (17,61%) | 141.246 (16,00%) | −1,61 p.p. |
| Atrasos longos (> 60 min) | 32.337 | 27.795 | −14,0% |
| Atraso médio geral (min) | 6,87 | 5,57 | −1,30 min |
| P90 de atraso (min) | 28,0 | 25,0 | −3,0 min |

- **2025 foi mais confiável que 2024:** com volume realizado quase idêntico (~882 mil voos/ano), os cancelamentos caíram quase pela metade (−14.401 voos).
- **Dezembro é o ponto crítico:** mesmo em um ano melhor, dez/2025 atingiu o pico de atraso do biênio (**27,64%**), seguido por dez/2024 (**24,88%**) e nov/2024 (**23,86%**).
- **Doméstico vs. Internacional:** voos internacionais (`I`) atrasam **26,19%** (média **14,21 min**, cancelamento **3,42%**), contra **15,33%** nos domésticos (`N`, média **4,97 min**, cancelamento **2,38%**).
- **Quando atrasa, atrasa bastante:** entre os voos com mais de 15 min de atraso, a média é de **50 min**.

---

## Resumo das hipóteses

| Página / Hipótese | Veredito | Principal evidência |
| --- | --- | --- |
| **Overview** | Malha mais confiável em 2025, com pico em dezembro | Cancelamento **3,29% → 1,73%**; dez/2025 **27,64%** de atraso |
| **H1 — Concentração** | **Confirmada (com foco no excedente)** | **23 de 293 (7,8%)** somam 80% dos atrasos; `SBGR` tem **~14,8 mil** atrasos acima da média de 16,8% |
| **H2 — Congestionamento** | **Não linear + padrão compatível com propagação** | `≤ 5 voos/h`: **15,67%** · `≥ 16 voos/h`: **19,69%** (razão **1,26**; **24,42%** do volume) · `> 30`: **26,84%** |
| **H3 — Companhias** | **Confirmada com trade-offs** | Amplitude bruta **62,6 p.p.** → ajustada **40,1 p.p.**; **33 de 40** cias com `\|Z\| ≥ 1,96` |

---

## Arquitetura e modelo Power BI

```mermaid
flowchart LR
    A["ANAC VRA (CSV)<br/>1.993.137 registros"] --> B["01_ingest_clean.py<br/>Limpeza + imputação ND"]
    B --> C["voos.parquet<br/>1.849.780 registros"]
    C --> D["02_build_warehouse.py<br/>Staging PostgreSQL"]
    D --> E["SQL Data Warehouse<br/>00, 01, 04, 05 (*.sql)"]
    E --> F["exportar_dados_bi.py<br/>Marts Parquet/CSV"]
    F --> G["Power BI (relatorio.pbit)<br/>Star Schema + 95 medidas DAX"]
```

- **Parâmetro `PastaDados`:** obrigatório (`Text`), sem caminhos locais fixos nas 9 tabelas externas (`8` em `.parquet` e `dim_cia.csv` com `Delimiter=";"`).
- **Modelo estrela:** **12 tabelas**, **16 relacionamentos ativos** `N:1` em direção única (`oneDirection`), **95 medidas DAX ativas** e filtro global travado em modo leitura (`isLockedInViewMode: true`) para `dim_tipo_linha[tipo_linha]` em `N` e `I`.
- **Congestionamento (H2):** a coluna `voos_na_hora` é calculada no SQL e conta as partidas de passageiros (`N` + `I`) por aeroporto, data e hora.

---

## Qualidade dos dados (`01_ingest_clean.py`)

| Etapa | Registros | Detalhe |
| --- | ---: | :--- |
| Leitura bruta (ANAC/VRA) | 1.993.137 | 1.923.723 `REALIZADO` e 69.414 `CANCELADO` |
| Remoção de nulos e duplicatas | −129.966 | 129.874 sem `partida_prev` e 92 duplicatas |
| `origem == destino` | −12 | Inconsistência operacional |
| `INT → INT` | −12.102 | Escopo restrito a `BR → BR`, `BR → INT`, `INT → BR` (`^S[BDIJNSW]`) |
| Atraso fora de `[-180, +1440]` min | −1.274 | Outliers de preenchimento |
| Fora de `2024-01-01` a `2025-12-31` | −3 | Corte temporal estrito |
| **Base final (`voos.parquet`)** | **1.849.780** | `N`: 1.562.044 · `I`: 247.176 · `C`: 28.981 · `G`: 11.577 · `ND`: 2 |

- **Imputação de `tipo_linha = 'ND'`:** `239` → `237` recuperados por correspondência mensal única e `2` mantidos como `ND`.
- **Auditoria de cargueiras em `N/I`:** cias predominantemente cargueiras (`>80% C+G`) somam apenas **`708` voos (`0,0391%` de `N + I`)**.

---

## Estrutura do repositório

```text
pontualidade-aerea/
├── src/                  # Ingestão, carga, conexão e exportação (Python)
├── sql/                  # Schemas, modelo, benchmark e tabelas do Power BI
├── powerbi/
│   ├── relatorio_hipoteses_pontualidade_aerea.pbix    # Painel com os dados carregados
│   ├── relatorio.pbit    # Template sem dados
│   └── relatorio_hipoteses_pontualidade_aerea.pdf
├── notebooks/            # Exploração e inspeção dos dados
├── tests/                # Testes de qualidade da base
├── docs/                 # Relatório executivo, dicionários e imagens
├── data/raw/             # cias_icao.csv (os demais dados não são versionados)
├── environment.yml       # Ambiente conda
└── README.md
```

---

## Como reproduzir localmente

**Pré-requisitos:** Python 3, PostgreSQL em execução e Power BI Desktop.

1. Baixe os arquivos mensais de 2024 e 2025 do [Voo Regular Ativo (VRA) da ANAC](https://www.gov.br/anac/pt-br/acesso-a-informacao/dados-abertos/areas-de-atuacao/voos-e-operacoes-aereas/voo-regular-ativo-vra/62-voo-regular-ativo-vra) para `data/raw/`, junto com `AerodromosPublicos.csv` (o `cias_icao.csv` já está no repositório).
2. Na raiz do projeto, instale as bibliotecas e crie o banco:
   ```bash
   pip install pandas sqlalchemy psycopg2-binary pyarrow
   createdb pontualidade
   mkdir -p data/processed
   ```
3. Execute o pipeline (o segundo script já roda `00_schemas.sql`, `01_schema.sql`, `04_benchmark.sql` e `05_modelo_pbi.sql`):
   ```bash
   python src/01_ingest_clean.py
   python src/02_build_warehouse.py
   python src/exportar_dados_bi.py
   ```
4. Abra `powerbi/relatorio.pbit` no Power BI Desktop e informe no parâmetro `PastaDados` o caminho da pasta `data/bi/`, com a barra no final.
5. Para rodar os testes de qualidade, após montar o banco (requer `pytest`): `python -m pytest tests`

Quem usa Power BI Desktop também pode abrir direto o `powerbi/relatorio_hipoteses_pontualidade_aerea.pbix`, sem rodar o pipeline.
