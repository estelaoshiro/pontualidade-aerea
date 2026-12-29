# Relatório Final — Pontualidade Aérea no Brasil (2024–2025)

Análise executiva *end-to-end* baseada em **1.809.220 voos programados de passageiros** (`N` + `I`, **1.763.647 realizados** e **45.573 cancelados**) registrados no **Voo Regular Ativo (VRA) da ANAC** entre janeiro de 2024 e dezembro de 2025. Em todo o estudo, atraso é medido estritamente na **partida** (`partida_real − partida_prev`), considerando atraso relevante quando **> 15 minutos**.

---

## Resumo Executivo

A malha aérea brasileira ficou **substancialmente mais confiável em 2025** do que em 2024: operando praticamente o mesmo volume realizado (~882 mil voos/ano), o setor **cortou os cancelamentos quase pela metade (−47,4%, de 3,29% para 1,73%)**, reduziu os atrasos > 15 min em **1,61 ponto percentual (17,61% → 16,00%)** e diminuiu a cauda extrema (`P90` de **28,0 → 25,0 min**).

Três padrões estruturais seguem dominando a experiência do passageiro:
1. **Concentração geográfica e excedente em grandes hubs:** **23 de 293 aeroportos (7,8%)** somam **80%** dos atrasos — em grande parte acompanhando o volume, mas **`SBGR` acumula ~14,8 mil atrasos acima do esperado** pela média da malha (16,8%) e **`SBSP` ~3,9 mil**.
2. **Saturação aguda + padrão compatível com propagação ao longo do dia:** em horas congestionadas (`≥ 16 voos/h`), a taxa de atraso sobe para **19,69%** contra **15,67%** em horas tranquilas (`≤ 5 voos/h`, razão **1,26**), saltando para **26,84%** acima de `30 voos/h`. Além disso, com volume semelhante, **17h (22,0%)** quase dobra o atraso das **08h (12,8%)**.
3. **Diferenças relevantes entre companhias aéreas:** mesmo ajustando pelo mix de aeroportos, a amplitude cai de **62,6 p.p.** para **40,1 p.p.** — mostrando que o efeito da companhia permanece expressivo e envolve trade-offs claros entre atraso, severidade e cancelamento.

---

## Overview — Panorama da malha de passageiros (2024–2025)

| Indicador | 2024 | 2025 | Consolidado / Variação |
| --- | ---: | ---: | ---: |
| Voos programados | 910.705 | 898.515 | **1.809.220** (−1,34%) |
| Voos realizados | 880.718 | 882.929 | **1.763.647** (+0,25%) |
| Voos cancelados | 29.987 (3,29%) | 15.586 (1,73%) | **45.573** (2,5% · −47,4% na taxa) |
| Voos atrasados (> 15 min) | 155.090 (17,61%) | 141.246 (16,00%) | **296.336** (16,8% · −1,61 p.p.) |
| Atraso médio geral (min) | 6,87 | 5,57 | −1,30 min |
| P90 de atraso (min) | 28,0 | 25,0 | −3,0 min |
| Média mensal de voos realizados | — | — | **73,5 mil** (cálculo dinâmico por `ano_mes`) |

*(Nota metodológica: a medida `OV - Atraso Medio (min)` no Power BI passou a somar `minutos_atraso_15` — exclusivamente voos atrasados `> 15 min` — em vez de `minutos_atraso_total`, corrigindo a subestimação anterior de `37 min`.)*

### Achados principais
- **2024 concentrou os piores meses de cancelamento:** todos os cinco piores meses do biênio ocorreram em 2024, liderados por **out/2024 (4,04%)** e **mai/2024 (3,65%)**.
- **Dezembro é o maior risco recorrente de atraso:** mesmo em um ano mais saudável, **dez/2025** atingiu o pico da série (**27,64%**), seguido por **dez/2024 (24,88%)** e **nov/2024 (23,86%)**. Na matriz *Desvio Companhia vs. Média própria*, **AZU (+10,24 p.p.)**, **GLO (+12,17 p.p.)** e **TAM (+14,19 p.p.)** dispararam simultaneamente em dez/2025.
- **Doméstico (`N`) e Internacional (`I`) têm perfis distintos:** voos internacionais representam **13,7%** dos programados, mas atrasam **26,19%** (média **14,21 min**, cancelamento **3,42%**), contra **15,33%** nos domésticos (média **4,97 min**, cancelamento **2,38%**).

> **So what:** olhar apenas o volume realizado anual esconde tanto a forte melhora de cancelamentos em 2025 quanto o risco sazonal recorrente de novembro–dezembro e o peso desproporcional das operações internacionais.

---

## H1 — Poucos aeroportos e rotas concentram a maior parte dos atrasos?

**Resposta: Sim — mas parte da concentração reflete o volume de voos; por isso, o indicador decisivo é o excesso de atrasos acima da média da malha.**

- **Aeroportos:** **6 aeroportos** somam **50%** dos atrasos > 15 min e **23 de 293 (7,8%)** somam **80%**.
- **Rotas:** **119 rotas** somam **50%** dos atrasos e **368 rotas** somam **80%**.

| Aeroporto | Voos realizados | Atrasos > 15 min | % atrasos | % volume | IC (vs. média) | Excesso vs. 16,8% |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **SBGR** (Guarulhos) | 250.239 | 56.845 | 19,2% | 14,2% | **1,35** | **+14.805 voos** |
| **SBSP** (Congonhas) | 185.560 | 35.032 | 11,8% | 10,5% | **1,12** | **+3.858 voos** |
| **SBCF** (Confins) | 109.781 | 19.083 | 6,4% | 6,2% | 1,03 | +640 voos |
| **SBKP** (Viracopos) | 108.092 | 17.242 | 5,8% | 6,1% | 0,95 | −917 voos |
| **SBGL** (Galeão) | 97.562 | 16.125 | 5,4% | 5,5% | 0,98 | −265 voos |
| **SBBR** (Brasília) | 108.319 | 12.077 | 4,1% | 6,1% | **0,66** | −6.121 voos |
| **SBRF** (Recife) | 74.942 | 10.641 | 3,6% | 4,2% | 0,85 | −1.949 voos |
| **SBCT** (Curitiba) | 49.776 | 6.976 | 2,4% | 2,8% | 0,83 | −1.386 voos |
| **SBSV** (Salvador) | 52.320 | 6.878 | 2,3% | 3,0% | 0,78 | −1.912 voos |
| **SBRJ** (Santos Dumont) | 56.529 | 6.040 | 2,0% | 3,2% | **0,64** | −3.457 voos |

*(O Índice de Concentração `IC = % atrasos / % volume` mede apenas a **taxa relativa à média da malha**, sem controlar mix `N`/`I`, companhia ou horário — portanto não deve ser lido isoladamente como "eficiência real".)*

- **Rotas com maior IC:** dominadas por ligações internacionais de longa distância — **`MPTO-SBGR` (4,0)**, **`LEMD-SBGR` (3,6)**, **`LPPT-SBGR` (2,8)**, **`LPPT-SBKP` (2,8)**, **`LPPT-SBRF` (2,7)** e **`SBGL-MPTO` (2,6)**.

> **So what:** **SBGR (+14,8 mil atrasos excedentes)** e **SBSP (+3,9 mil)** concentram juntos mais de **18,6 mil atrasos acima do esperado** pela média nacional. Eles são o ponto de maior alavancagem para investigação de causa raiz.

---

## H2 — Nos horários em que o aeroporto tem muitos voos programados, os atrasos aumentam?

**Resposta: Sim, sobretudo acima de 30 voos/h — e há um padrão horário compatível com propagação ao longo do dia.**

Números reconciliados diretamente com `mart.fato_voos_hora` usando a coluna **`voos_na_hora`** (total de voos de passageiros `N` + `I` na mesma hora e aeroporto):

| Grupo / Faixa (`voos_na_hora`) | Voos realizados | % do volume | Taxa de atraso > 15 min |
| --- | ---: | ---: | ---: |
| **Hora tranquila (`≤ 5 voos/h`)** | 849.737 | 48,18% | **15,67%** |
| **Hora média (`6 a 15 voos/h`)** | 483.299 | 27,40% | **16,22%** |
| **Hora congestionada (`≥ 16 voos/h`)** | 430.611 | **24,42%** | **19,69%** |
| ↳ *Subfaixa `16 a 30 voos/h`* | 385.616 | 21,86% | 18,86% |
| ↳ *Subfaixa `> 30 voos/h`* | 44.995 | 2,55% | **26,84%** |

- **Razão hora congestionada / tranquila:** **`1,26`** (`19,69% / 15,67%`) — **24,42%** de todos os voos realizados partem em janelas com `≥ 16 voos/h`.
- **Padrão compatível com propagação (*efeito cascata*):** às **08h**, com **124.905 voos**, o atraso é **12,78%**. Às **17h**, com volume próximo (**120.185 voos**), o atraso chega a **22,00%**, e às **22h** atinge **22,31%**. No heatmap, o pico concentra-se em **quinta e sexta-feira entre 17h e 22h** (chegando a **27,0%** na sexta às 19h).
- *Ressalva metodológica:* como o VRA não traz a matrícula da aeronave (*tail number*), não é possível **comprovar** causalmente que um voo específico atrasou por causa da etapa anterior — o correto é descrever o resultado como um **padrão compatível com propagação / efeito cascata**.

> **So what:** há dois vetores distintos para atuação — saturação aguda acima de **30 voos/h** (2,55% do volume, mas **26,84%** de atraso) e degradação progressiva à tarde (independente de o volume ser parecido ao das 08h).

---

## H3 — O desempenho de pontualidade varia entre companhias aéreas, mesmo nos mesmos aeroportos e rotas?

**Resposta: Sim — com grande magnitude prática (em pontos percentuais) e trade-offs claros entre frequência, severidade e cancelamento.**

No modelo ajustado da página **H3** (40 companhias avaliadas): a amplitude bruta de atraso é **62,6 p.p.** e permanece alta (**40,1 p.p.**) mesmo após o ajuste pelo mix de aeroportos. Embora **33 de 40 companhias** apresentem `|Z| ≥ 1,96`, em amostras muito grandes até desvios pequenos tornam-se estatisticamente significativos — por isso a leitura principal deve focar na **magnitude do desvio em pontos percentuais (p.p.)**.

| Cia | Voos realizados | Taxa de atraso > 15 min | Taxa de cancelamento | Atraso longo (%) | Duração média do atraso (min) |
| --- | ---: | ---: | ---: | ---: | ---: |
| **AZU** | 575.815 | 15,03% | 2,37% | 3,65% | 51,74 |
| **TAM** | 541.634 | 16,85% | 1,59% | 2,31% | **39,37** |
| **GLO** | 440.951 | **13,87%** | **1,25%** | 2,50% | 49,20 |
| **ACN** | 31.672 | 19,03% | **17,14%** | 7,01% | 71,46 |
| **TAP** | 19.328 | **39,33%** | 1,24% | 6,34% | 43,84 |
| **LAN** | 19.167 | 18,71% | **0,69%** | 3,53% | 48,74 |
| **PTB** | 16.706 | 28,12% | 8,34% | **12,77%** | **85,89** |
| **ARG** | 14.014 | 23,36% | **18,44%** | 5,99% | 60,27 |

- **Trade-off entre as Top 3 domésticas:** **GLO** lidera em pontualidade (**13,87%**) e menor cancelamento (**1,25%**), mas **TAM** apresenta menor tempo médio entre atrasados (**39,37 min** vs. **49,20 min** da GLO e **51,74 min** da AZU).
- **Ajuste por aeroporto e rota:** **LAN** e **GLO** mantêm desempenho melhor que o esperado em ambos os ajustes; **PTB** e **ARG** ficam pior que o esperado em ambos; **TAP (39,33%)** sofre efeito estrutural da malha 100% internacional de longo curso, mas mantém cancelamento baixo (**1,24%**).

---

## Plano de Ação Priorizado

| Prioridade | Ação / Hipótese a testar | Onde atuar | Como medir sucesso | Dono sugerido |
| :---: | :--- | :--- | :--- | :--- |
| **P1** | **Plano de contingência sazonal (nov–dez)** (aeronave reserva e reforço de solo) | `SBGR`, `SBSP`, `SBCF` e Top 3 | Reduzir picos de **24%–27%** em dezembro | Cias + Operadores aeroportuários |
| **P1** | **Piloto controlado de folga em solo (*buffer*) à tarde** *(hipótese a testar)* | Quintas/sextas (16h–22h) nas rotas de maior frequência | Reduzir queda entre `08h` e `17h` (meta: −3 p.p. na taxa de atraso `17h–22h` vs. grupo controle) | Planejamento de malha |
| **P2** | **Gestão de capacidade acima de `30 voos/h`** | `SBGR` (+14,8 mil exc.) e `SBSP` (+3,9 mil exc.) | Reduzir taxa da faixa `>30 voos/h` abaixo de **22%** | ANAC + Operadores aeroportuários |
| **P2** | **Diagnóstico específico de cancelamento e severidade** | `ACN` (17,1%), `ARG` (18,4%) e `PTB` (85,9 min) | Separar causas de interrupção crítica de atrasos curtos | Qualidade operacional das cias |
| **P3** | **Monitoramento contínuo ajustado por `p.p.` e `N`/`I`** | Malha completa | Comparações sempre segregadas por escopo e com foco no tamanho do efeito | BI / Analytics |

---

## Limitações e Próximos Passos

- **Atraso medido apenas na partida:** não captura recuperação de tempo em voo nem atraso na chegada.
- **Ausência de matrícula da aeronave e clima (METAR):** impede provar causalidade direta de propagação entre etapas e separar impactos meteorológicos/ATC (o campo `codigo_justificativa` veio preenchido com `N/A` no VRA).
- **Registros sem `partida_prev` (`129.874` / 6,5% da base bruta):** vale uma auditoria futura para detalhar seu perfil (ex.: cancelamentos ou voos não confirmados) e confirmar ausência de viés na exclusão.