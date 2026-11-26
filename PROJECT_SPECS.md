# Especificação de Arquitetura v2.5: Framework MDO Multifidelidade & Digital Twin
## SAE Brasil AeroDesign — Categoria Regular

> **Contexto para o Agente de IA:** Este documento define arquitetura, requisitos, stack, restrições físicas e ordem de construção de um workspace Python de **MDO (Multidisciplinary Design Optimization)** para aeronaves radiocontroladas da competição SAE Brasil AeroDesign (Categoria Regular). A v2.5 evolui a v2.4 corrigindo furos de modelagem e inconsistências internas identificados em revisão: (i) **missão/energia mínima no laço L1**, (ii) **modelo estrutural mínimo** (longarina) que alimenta peso e aeroelasticidade, (iii) **fatoração da avaliação em base aerodinâmica por geometria × laço barato**, o que viabiliza carga paga como saída e Monte Carlo reduzido dentro do laço, (iv) **solver aerodinâmico único** para todas as topologias, (v) **envelope de CG por condições de carga**, (vi) assinatura `evaluate` com **conjunto de cenários**, `F` finito para candidatos cortados e objetivos coerentes, (vii) cache em dois níveis com hash de código por conteúdo, (viii) roadmap com M5 dividido em M5a/M5b e plano B de cronograma.

---

## Changelog v2.4 → v2.5 (resumo das correções)

| # | Problema na v2.4 | Correção na v2.5 | Seção |
|---|---|---|---|
| 1 | Energia/missão só nos finalistas; otimizador encolhe a bateria (peso vazio é objetivo) | *Mission-lite* no L1 (Estágio 2b) com restrição de energia | 7, 4.2 |
| 2 | Sem modelo estrutural; $EI$/$GJ$ sem origem; regressão extrapola fora do histórico | `spar_sizing.py` + `weight_sizing` por buildup de componentes com poucos fatores calibrados | 7, 4.1 |
| 3 | LOO em histórico minúsculo | Limite de parâmetros calibráveis $\le N_{hist}/3$, prior/*shrinkage* bayesiano | 7 (Estágio 1) |
| 4 | Carga paga como saída conflitava com objetivos 2 e 4; bisseção só em `takeoff.py` | Dois modos de objetivo (A/B); bisseção sobre o **laço barato** completo; base aerodinâmica cacheada | 6, 7, 8.2 |
| 5 | $X_{np}$ analítico (L0) com erro ~ largura da faixa de SM → falsos cortes; fórmula só de monoplano; $l_t$ indefinido | Janela alargada no Estágio 1; *backend* VLM grosseiro para multiplanos; $l_t$ definido | 7 |
| 6 | Mono (AeroBuildup) × biplano (VLM): viés de solver | Solver único; teste de consistência no M2 | 7, 13 |
| 7 | `evaluate` com um só cenário | `evaluate(design, scenarios, fidelity)` | 4.1, 5 |
| 8 | `F` de candidatos cortados indefinido | `F_CUT` finito e documentado; sem NaN/inf | 8.2.1 |
| 9 | Canto pessimista combinava todos os extremos | Monte Carlo reduzido **no laço** (amostras comuns, quantil P$_q$); canto vira diagnóstico | 6, 9.3 |
| 10 | CG só na condição de carga cheia | Envelope de CG por *load cases* | 7, 9.5 |
| 11 | SM de biplano sem referência | Corda de referência $\bar c_{ref}$ definida | 5 |
| 12 | 4 objetivos com 2 redundantes | 3 objetivos (modo A) ou 2 (modo B) + refinamento mono-objetivo | 6, 8.2.4 |
| 13 | Sem flaps, sem estabilidade dinâmica em L1, $Re_{crit}$ mal definido | Flaps (se permitidos), modos dinâmicos linearizados, $Re_{min,valid}$ | 7 |
| 14 | Cache invalidado por commit; sem hash de versões de bibliotecas; sem reparo de quantização | Hash por conteúdo da física + lockfile; cache em 2 níveis; operador de reparo | 8.2.2, 8.4 |
| 15 | Sensibilidade sobre saídas penalizadas | `gating="off"` para análise de sensibilidade | 8.1 |
| 16 | Eixos JSBSim afirmados sem checagem | Marcado `TODO_CONFIRMAR` na versão fixada | 5, 10 |
| 17 | M5 sobrecarregado; sem plano B de cronograma | M5a/M5b; M6 opcional; tabela de plano B | 16 |

---

## 0. Regras de Trabalho para o Agente de IA (leia primeiro)

1. **Nunca invente valores de regulamento, fórmulas de pontuação, dados de catálogo ou coeficientes empíricos.** Quando faltar dado, crie um campo explícito `TODO_CONFIRMAR`, registre em `docs/ASSUMPTIONS.md` e use um valor provisório claramente marcado.
2. **Todo módulo físico entrega testes de aceitação** (seção 13) junto com o código. Um módulo sem teste não é considerado concluído.
3. **Não declare um modelo "validado" sem comparação numérica** contra referência (AVL/XFLR5, dados de fabricante, aeronave anterior da equipe, ensaio). Diga "verificado" (o código faz o que se pretende) ou "validado" (o modelo representa a realidade) somente quando for o caso.
4. **Confira a API instalada antes de usar bibliotecas** (`aerosandbox`, `neuralfoil`, `jsbsim`, `pymoo`): as assinaturas mudam entre versões. Fixe versões em `requirements.txt` (com *lockfile*) e consulte a documentação da versão instalada. Pontos que **obrigatoriamente** devem ser conferidos: suporte do `pymoo` a multiobjetivo com restrições em variáveis mistas; API de flap do AeroSandbox (`Airfoil.set_TE_flap` ou equivalente); convenção de eixos/inércia do JSBSim.
5. **Cada milestone termina com um fluxo executável** (comando que roda e produz artefato), não apenas módulos soltos.
6. **A física precisa de revisão humana.** Ao concluir cada módulo, gere um resumo curto de equações, hipóteses e limitações em `docs/models/<modulo>.md` para o engenheiro responsável revisar.
7. **Reprodutibilidade:** toda otimização usa semente fixa registrada, e todo resultado guarda as versões de código, bibliotecas, catálogo, regulamento, ruleset de pontuação e `k_factors` usadas.
8. **Conjunto `data/reference_dummy/`:** aeronave genérica da Regular + motor/hélice/bateria/servos reais, para executar o pipeline antes de existirem dados da equipe.
   * Cada valor tem `source` (documento/URL do fabricante, versão e data) ou `synthetic: true`. O agente **não digita valores de memória**; dados de hélice APC vêm dos arquivos de performance do fabricante.
   * Serve para *smoke test* e regressão (resultados de referência congelados). **Não conta como validação física.** A validação usa `validation/reference_aircraft/` com dados reais da equipe (seção 13).
9. **Todo critério de aceite de M0 e M1 é satisfeito primeiro com `reference_dummy`.** Os dados reais da equipe substituem o conjunto assim que forem levantados.
10. **Regulamento provisório:** enquanto a edição-alvo não estiver publicada (ou confirmada), `data/regulamento/<ano>.json` é uma **base provisória** (campo `status: "provisional"`), e nenhum resultado dele é apresentado como definitivo.
11. **Inconsistência na especificação ≠ decisão silenciosa.** Se o agente encontrar contradição ou lacuna neste documento, não escolhe por conta própria: registra em `docs/DECISIONS.md` (contexto, opções, escolha provisória, impacto) e sinaliza ao engenheiro responsável.
12. **Kernels internos sem Pydantic.** O laço barato (seção 7, Estágio 2b) opera em escalares/arrays NumPy/Numba. Objetos Pydantic (`ResolvedDesign`, `EvalResult`) são construídos **uma vez**, ao final da avaliação.

---

## 1. Visão Geral e Objetivos

Substituir o dimensionamento conceitual estático por um **CAE Workbench em Python**, local, sem licenças comerciais, capaz de:

1. **Comparar topologias** (monoplano asa alta, biplano, cauda convencional/T, duplo boom) sob o mesmo regulamento **e o mesmo solver aerodinâmico**.
2. **Maximizar a pontuação de voo oficial** (seção 6) e explorar o Pareto entre carga paga, peso vazio e margem de robustez.
3. **Garantir robustez** a clima (manhã fria/densa vs. tarde quente/úmida) **e a incerteza de modelo** (empuxo, $C_{L,max}$, peso real, arrasto, rigidez estrutural), não só à temperatura.
4. **Modelar subsistemas reais:** bateria LiPo, motor brushless, hélice (dados APC/BEMT + ancoragem estática), servos, trem de pouso, esteira da hélice, **estrutura primária (longarina)**.
5. **Estimar massa, CG e inércia em 3D**, incluindo emendas e junções, **para o envelope de condições de carga**.
6. **Garantir controlabilidade, trimagem e estabilidade dinâmica linear** (rotação em $V_{rot}$, deflexão de trim em cruzeiro, modos curto período/Dutch roll/espiral).
7. **Modelar a missão** (decolagem, subida, voltas, cruzeiro, pouso) e o consumo de energia: versão mínima no laço de otimização (L1) e versão completa nos finalistas (L2).
8. **Validar finalistas em simulador 6-DOF** (fase pós-MVP).
9. **Fechar o ciclo com telemetria e ensaios (Digital Twin)** por calibração com priors, não por ajuste cego.
10. **Gerar entregáveis de competição:** tabela de lastro, gráficos e tabelas para o relatório de projeto.

---

## 2. Princípios de Projeto

| Princípio | Significado prático |
|---|---|
| **Fatia fina primeiro** | O M1 já entrega um Pareto (carga vs. peso vazio) com modelos simples. Depois, cada módulo é trocado por uma versão melhor sem quebrar a interface. |
| **Código antes de mais especificação** | Dúvidas de projeto são resolvidas implementando o M0/M1 em `reference_dummy` e registrando em `docs/DECISIONS.md`, não com novas revisões do documento. |
| **MVP de Competição antes de aceleração/UI** | M0–M5b entregam um fluxo operacional completo (L1 + L2 + relatório) usando NSGA-II direto, sem depender de surrogate (M6), JSBSim (M7) ou UI (M8). |
| **Fidelidade progressiva** | Níveis L0–L3 (seção 4.2). Todo resultado carrega o nível de fidelidade com que foi calculado. Níveis nunca são misturados numa mesma população. |
| **Base aerodinâmica × laço barato** | Aerodinâmica depende só da geometria aerodinâmica e é cara: calculada **uma vez** por geometria e cacheada. Massa, CG, trim, decolagem, energia e Monte Carlo reduzido são rápidos e reutilizam a base (seção 7). |
| **Mesmo solver para todas as topologias** | Evita viés sistemático entre monoplano e biplano (seção 7, Estágio 2a). |
| **Interfaces estáveis** | `schemas.py` e a assinatura `evaluate(design, scenarios, fidelity) -> EvalResult` são congelados cedo. |
| **SI no núcleo** | Conversões só nas fronteiras (UI, exportadores, JSBSim). Temperatura em $\text{K}$, umidade relativa em fração ($0$–$1$). |
| **Desacoplamento UI $\leftrightarrow$ core** | `core/` nunca importa bibliotecas de interface. |
| **Penalidades contínuas e normalizadas** | Violação de restrição retorna magnitude adimensional (seção 8.2), nunca booleano. |
| **Soft fora de `G`** | Apenas restrições `hard` compõem o vetor `G`. Alertas e itens *soft* vão para `EvalResult.warnings` e, se necessário, para uma penalidade aditiva documentada. |
| **Valores finitos sempre** | Nenhum objetivo ou restrição devolve NaN/inf ao otimizador; candidatos cortados recebem `F_CUT` documentado (seção 8.2.1). |
| **Sem parsing de código em dados** | Fórmulas vivem em Python versionado; JSON guarda só parâmetros. Proibido `eval()`. |
| **Surrogate só filtra (e é opcional)** | Nenhum candidato entra no Pareto final sem avaliação física real; o surrogate só é construído se o benchmark do M5a mostrar necessidade. |
| **Cache versionado, canônico e em dois níveis** | O design é quantizado antes de avaliar; hash inclui versões de código e bibliotecas (seção 8.4). |
| **Incerteza explícita** | Parâmetros mal conhecidos (rigidez, $C_{L,max}$, empuxo, massa) entram como distribuições, não como números únicos. |
| **O otimizador explora erros do modelo** | Modelos que o otimizador consegue "enganar" (peso vs. envergadura, bateria vs. energia) recebem física mínima ou restrição própria, não só regressão. |
| **Medir antes de otimizar** | Orçamentos de tempo são hipóteses a medir no M0. |
| **Designs imutáveis** | `evaluate(design, ...)` nunca muta o `design` recebido. O estado resolvido (`x_bat`, carga paga, MTOW, CG, tensor de inércia, massas finais) é devolvido em `EvalResult.resolved`. |

---

## 3. Stack Tecnológico (Python, local, CPU)

* **Otimização:** `pymoo` (NSGA-II, API de variáveis mistas, CMA-ES para refinamento), `scipy`.
* **Sensibilidade/DOE:** `SALib` (Sobol, Morris), `scipy.stats.qmc` (Sobol/LHS).
* **Aerodinâmica:** `AeroSandbox` (VLM; `AeroBuildup` apenas como verificação cruzada, ver seção 7) + `NeuralFoil` (polares 2D viscosas com $N_{crit}$).
* **Simulação de voo:** `jsbsim` (PyPI), usado em **validação de finalistas** (M7).
* **Aceleração:** `numba` (`@njit(cache=True)`) para decolagem, missão, bateria, dimensionamento estrutural e Monte Carlo reduzido; `scikit-learn` para surrogates (M6, opcional).
* **Dados e schema:** `pydantic`, `pandas`, `pyarrow`.
* **Calibração:** `scipy.optimize` e `emcee` (inferência bayesiana leve).
* **Visualização:** `Plotly` (obrigatório); `PyVista` (opcional).
* **UI (tardia, M8):** `NiceGUI` ou `PySide6`.
* **Persistência:** `SQLite` (modo WAL) e `Parquet`; `JSON`/`YAML` para projeto e regulamento.
* **Qualidade:** `pytest`, `ruff`, `mypy` (opcional), integração contínua simples.
* **Opcionais pós-otimização:** exportação `.avl`, `.dat`, XML JSBSim, `openvsp`.

---

## 4. Arquitetura

### 4.1. Diretórios

```text
aerodesign_mdo/
├── main.py                       # CLI (batch) e, depois, lançador da UI
├── requirements.txt              # versões fixadas (+ lockfile)
├── PROJECT_SPEC.md               # este documento
├── docs/
│   ├── ASSUMPTIONS.md            # hipóteses e TODO_CONFIRMAR
│   ├── DECISIONS.md              # registro de decisões e inconsistências encontradas (regra 11)
│   └── models/                   # um .md por módulo (equações, hipóteses, limites)
│
├── data/
│   ├── regulamento/              # um JSON por edição (ex.: 2027.json), versionado, com campo status
│   ├── airfoils/                 # .dat de perfis candidatos + metadados (Re_min_valid, fonte de validação)
│   ├── catalog/                  # motores, baterias, hélices (APC + bancada), servos, materiais (E, G, σ_adm) (JSON, com source/data)
│   ├── reference_dummy/          # aeronave genérica p/ smoke test e regressão (NÃO é validação)
│   ├── history/                  # pesos/dados de aeronaves anteriores da equipe
│   ├── calibration/              # k_factors versionados (JSON) + priors
│   └── cache/                    # SQLite/Parquet: cache de avaliações e cache de base aerodinâmica
│
├── core/
│   ├── schemas.py                # Pydantic (frozen): Regulation, AircraftDesign, Scenario, ScenarioSet, LoadCase, ResolvedDesign, EvalResult (com warnings, per_scenario)
│   ├── evaluate.py               # orquestra a cascata L0->L3 para um candidato (Estágios 0,1,2a,2b,3,4,5)
│   ├── scoring/
│   │   ├── __init__.py           # Protocol ScoringRuleset, registro @register_ruleset
│   │   └── rulesets/
│   │       └── sae_regular_<ano>.py   # um arquivo por edição
│   ├── environment/
│   │   └── atmosphere.py         # ar úmido, ISA, vento e camada limite (K, fração, Pa)
│   ├── geometry/
│   │   ├── parametric.py         # topologias paramétricas (incl. stagger/gap/decalage de multiplanos, flaps)
│   │   ├── landing_gear.py       # tip-back, turnover, clearance
│   │   └── mass_balance_3d.py    # componentes 3D, CG, inércia, load cases, auto-ajuste de bateria
│   ├── aerodynamics/
│   │   ├── airfoil_db.py         # NeuralFoil com cache de polares 2D por (perfil, Re, Ncrit, flap)
│   │   ├── np_estimate.py        # X_np rápido (L0): backend analítico (monoplano) e backend VLM grosseiro (qualquer topologia)
│   │   ├── aero_model.py         # solver único (VLM + estol por seção) + buildup de arrasto + CLmax 3D
│   │   ├── aero_database.py      # tabelas aerodinâmicas por geometria (α, δe, δf, escala de Re), X_np, CLmax, derivadas; cache nível A
│   │   ├── stability.py          # ponto neutro real, derivadas estáticas/dinâmicas, modos lineares, charneira, efetividade
│   │   └── multifidelity.py      # deltas de CFD/túnel (stub)
│   ├── propulsion/
│   │   ├── prop_data.py          # tabelas APC / BEMT simplificado, J-Ct-Cp + ancoragem estática
│   │   ├── battery.py            # Thévenin (Voc(SoC), R_int(T, SoC)), sag, temperatura
│   │   ├── motor.py              # Kv, R_m, I0, limite térmico/corrente
│   │   └── powertrain.py         # acoplamento bateria-ESC-motor-hélice
│   ├── structures/
│   │   ├── spar_sizing.py        # longarina: flexão/cisalhamento/torção sob n_max; massa, EI(y), GJ(y) nominais
│   │   ├── weight_sizing.py      # buildup de componentes + poucos fatores calibrados (histórico) + junções
│   │   └── aeroelasticity.py     # indicador diagnóstico (torção de asa, flexão de tailboom)
│   ├── performance/
│   │   ├── takeoff.py            # corrida de decolagem em Numba (vetorizável sobre amostras)
│   │   ├── trim.py               # trimagem, autoridade do profundor, rotação (CG mais dianteiro)
│   │   ├── mission.py            # missão completa (L2): subida, curvas, cruzeiro, energia, pouso
│   │   └── mission_lite.py       # missão mínima (L1): decolagem + N voltas em potência de cruzeiro + reserva
│   ├── robustness/
│   │   ├── uncertainty.py        # priors de incerteza; amostras comuns p/ MC reduzido; canto pessimista (diagnóstico)
│   │   ├── monte_carlo.py        # propagação completa em finalistas
│   │   └── ballast_table.py      # tabela de lastro com política de margem e load cases
│   ├── simulation/               # M7 (pós-MVP)
│   │   ├── jsbsim_runner.py      # gerador de XML + execução passo a passo
│   │   ├── pilot.py              # piloto virtual com ganhos derivados do modelo linearizado
│   │   └── flight_tests.py       # decolagem, vento cruzado, rajada, pulso, pouso
│   ├── optimization/
│   │   ├── sensitivity.py        # Morris/Sobol antes da otimização (modo gating="off")
│   │   ├── design_space.py       # Real/Integer/Choice + quantização + encode(design) -> np.ndarray + F_CUT
│   │   ├── constraints.py        # registro declarativo de restrições normalizadas (kind: hard)
│   │   ├── problem.py            # problema pymoo por topologia, vetor G <= 0 de tamanho fixo por nível; modos de objetivo A/B
│   │   ├── repair.py             # reparo de quantização (grava genoma quantizado na população)
│   │   ├── refine.py             # refinamento mono-objetivo local sobre o score robusto (pós-Pareto)
│   │   ├── diagnostics.py        # telemetria do otimizador
│   │   ├── surrogate.py          # classificador de viabilidade + regressores (por nível, M6 opcional)
│   │   ├── saea_engine.py        # loop NSGA-II assistido por surrogate (M6 opcional)
│   │   ├── parallel.py           # ProcessPoolExecutor compatível com spawn (Windows)
│   │   └── cache.py              # SQLite WAL, dois níveis, hash versionado, valores brutos
│   ├── telemetry/                # M9
│   │   ├── ingestor.py           # leitura/filtragem de logs ESP32
│   │   └── calibrator.py         # calibração bayesiana dos k_factors
│   └── exporters/
│       ├── export_manager.py     # JSBSim XML, AVL, OpenVSP, CSV
│       └── report_builder.py     # gráficos/tabelas para o relatório de projeto
│
├── validation/                   # casos de aceitação e referência (seção 13)
│   ├── reference_aircraft/       # aeronave anterior da equipe (dados reais)
│   └── cases/
├── tests/                        # testes unitários por módulo (inclui golden de scoring)
└── ui/                           # só a partir do M8
    ├── workspace.py
    ├── tab_setup.py
    ├── tab_optimizer.py
    ├── tab_viewer_3d.py
    ├── tab_simulator.py
    └── tab_telemetry.py
```

### 4.2. Níveis de Fidelidade

| Nível | Conteúdo | Uso |
|---|---|---|
| **L0** | Massa empírica, polar parabólica, $X_{np}$ rápido, decolagem simplificada, checagens geométricas | Triagem massiva, DOE, posicionamento inicial da bateria (Estágios 0–1) |
| **L1** | Solver aerodinâmico único (VLM + NeuralFoil + estol por seção) com base aerodinâmica cacheada, buildup de arrasto, propulsão com dados de hélice, dimensionamento de longarina, laço barato (massa, CG por load cases, trim, decolagem com MC reduzido, *mission-lite*), estabilidade estática e modos dinâmicos lineares | Avaliação padrão do otimizador |
| **L2** | L1 + missão completa + Monte Carlo completo de incerteza e clima | Finalistas e tabela de lastro |
| **L3** | JSBSim 6-DOF com piloto virtual | Validação dos finalistas (M7) |

**Mapeamento fidelidade $\times$ estágios (ordem dos estágios para sentinela: 0, 1, 2a, 2b, 3, 4, 5):** L0 = estágios 0–1 (mais checagens simplificadas); L1 = 0, 1, 2a, 2b; L2 = L1 + 3 e 4; L3 = L2 + 5. O vetor `G` de cada nível contém **apenas as restrições dos estágios executados nele**; o $n_{>k}$ da seção 8.2.1 conta somente essas. **Surrogates são treinados e usados por nível**; saídas de níveis distintos nunca são misturadas no mesmo conjunto de treino. **Uma população de NSGA-II nunca mistura níveis:** se uma rodada começar em L0 e migrar para L1, a população inteira é reavaliada em L1 no momento da troca (ou a troca é proibida; decisão registrada no M5a).

`EvalResult` registra `fidelity_level`, versões, a lista de restrições com valores brutos (valor e limite) e violações normalizadas, o estágio em que o candidato foi cortado (se houve), `warnings`, `resolved`, e o detalhe **por cenário** (`per_scenario`).

---

## 5. Convenções

* **SI** em todo o `core/`: $\text{m}$, $\text{kg}$, $\text{s}$, $\text{N}$, $\text{W}$, $\text{rad}$, $\text{Pa}$. **Temperatura em $\text{K}$ e umidade relativa como fração ($0$–$1$)** no núcleo; $^\circ\text{C}$ e $\%$ existem apenas em JSON de entrada, UI e relatórios, convertidos na fronteira (validadores em `schemas.py`).
* **Assinatura de avaliação:** `evaluate(design, scenarios, fidelity) -> EvalResult`, em que `scenarios` é um `ScenarioSet` imutável (ex.: `hot_humid` crítico de decolagem, `cold_dense` crítico de corrente/potência, mais a configuração de incerteza). O hash do `ScenarioSet` entra na chave de cache.
* **Eixos de geometria/massas:** $+X$ do nariz para a cauda, $+Y$ asa direita, $+Z$ para cima. **Eixos do corpo JSBSim:** $+X$ para frente. **`TODO_CONFIRMAR` na versão fixada:** o *structural frame* do JSBSim (posições de CG, trem, ponto de referência aerodinâmico) possivelmente já usa $+X$ para trás, como esta convenção, enquanto o *body frame* usa $+X$ à frente; confira a documentação antes de implementar a conversão, inclusive o sinal de $I_{xz}$. A conversão é feita **exclusivamente** em `export_manager.py`/`jsbsim_runner.py`, com teste que verifica CG e inércias antes/depois.
* **Margem estática:** $SM = (X_{np}-X_{cg})/\bar c_{ref}$, com $+X$ para a cauda; $SM > 0$ significa CG à frente do ponto neutro (estável). **Corda de referência:** $\bar c_{ref}$ é a MAC ponderada por área do conjunto de superfícies sustentadoras principais (asas); para monoplano, é a MAC da asa. Para multiplanos, *stagger*, *gap* e *decalage* são variáveis explícitas de `parametric.py` e a $\bar c_{ref}$ adotada é registrada em `ResolvedDesign`.
* Ângulos internos em radianos; graus apenas na UI e nos relatórios.
* Cada grandeza em `schemas.py` leva a unidade no nome (`mass_kg`, `span_m`, `dens_kgm3`, `temp_K`).
* **Imutabilidade:** `AircraftDesign`, `Scenario`, `ScenarioSet` e `Regulation` são `frozen=True` (`ConfigDict(frozen=True)`). Campos de coleção usam `tuple` ou arrays NumPy com `flags.writeable = False`, pois `frozen` não protege contêineres mutáveis. Como o *pickle* (multiprocessing) devolve arrays graváveis, um validador/`__setstate__` reaplica `writeable=False` ao desserializar.
* **Novas instâncias:** estágios que ajustam o projeto (deslizar a bateria no Estágio 1, refinamento de CG no Estágio 2, carga paga resolvida por bisseção no modo B) criam novas instâncias. `model_copy(update=...)` do Pydantic **não valida**, então o resultado passa por `model_validate` (ou pelo construtor) antes de ser usado. O estado final vai em `EvalResult.resolved` (`ResolvedDesign`: `x_bat_m`, `payload_kg`, `mtow_kg`, `cg_m` por load case, `inertia_kgm2`, `empty_mass_kg`, `cref_m`). A chave de cache (seção 8.4) é calculada sobre o design de entrada já quantizado.
* **Kernels Numba** recebem apenas escalares e arrays NumPy; nunca modelos Pydantic (regra 12).

---

## 6. Função de Pontuação Oficial (`core/scoring/`)

O objetivo real é a pontuação do regulamento, não um proxy.

* **A fórmula não é expressão textual no JSON** (sem `eval`, sem parser próprio). Cada edição é um *ruleset* em Python, em `core/scoring/rulesets/sae_regular_<ano>.py`, registrado com `@register_ruleset("sae_regular_<ano>")` e aderente ao Protocol `ScoringRuleset.score(inputs) -> ScoreBreakdown`.
* O JSON da edição (`data/regulamento/<ano>.json`) guarda apenas `"scoring_ruleset": "sae_regular_<ano>"` e `"scoring_params": {constantes, tetos, degraus}`.
* `ScoreBreakdown` separa os termos da pontuação (para o relatório) e sinaliza condições de pontuação nula. O ruleset também expõe `proxy_objectives()`: grandezas contínuas monotônicas com o score, usadas pelo otimizador.
* **Testes *golden*:** exemplos numéricos do regulamento (ou calculados à mão pela equipe), incluindo bordas dos condicionais, tetos, degraus e pontuação nula. Casos sintéticos são marcados como tal.
* O hash do ruleset e de `scoring_params` entra no cache (seção 8.4).
* **[CONFIRMAR]** Fórmula da edição vigente: relação entre carga paga e peso vazio, bônus, penalidades, número de tentativas, condições de pontuação nula (ex.: não decolar, quebrar o trem, exceder a pista). Registrar edição, data e referência do trecho do regulamento.
* **Como o score pode ser descontínuo, o otimizador e o surrogate trabalham com grandezas contínuas** (carga paga, peso vazio, margem de robustez); o score é calculado depois pelo ruleset, para ranqueamento e relatório.

### Robustez dentro do laço (substitui o "canto pessimista" como objetivo)

A robustez de decolagem no laço L1 é medida por um **Monte Carlo reduzido apenas sobre `takeoff.py`** (Numba, custo de ms), reutilizando a base aerodinâmica cacheada:

* Amostras **comuns** a todos os candidatos (*common random numbers*): $N_{loop}$ amostras LHS/Sobol geradas uma vez, com semente fixa registrada (padrão provisório $N_{loop}=64$ **[CONFIRMAR após benchmark do M3]**). O objetivo fica determinístico e sem ruído entre candidatos.
* Parâmetros amostrados (aplicados como multiplicadores/deslocamentos sobre a base aerodinâmica e a propulsão, sem reexecutar solver): $k_{C_{L,max}}$, $k_{C_{D0}}$, $k_{T}$ (empuxo estático e dinâmico), $\mu$, tolerância de massa. Parâmetros que exigiriam reexecutar aerodinâmica ou estrutura (rigidez, geometria) **não** entram aqui.
* Saída: quantil $S_{TO,q}$ de $S_{TO}$ (padrão provisório $q=P90$ **[CONFIRMAR com a equipe]**) no cenário crítico. **Margem de robustez** $m_{rob} = (S_{max}-S_{TO,q})/S_{max}$.
* O **canto pessimista determinístico** (todos os extremos de priors juntos) é mantido apenas como **teste de estresse/diagnóstico** em finalistas; não é objetivo, pois a combinação simultânea de todos os extremos é fisicamente improvável e pode zerar a viabilidade.
* O Monte Carlo **completo** (clima, vento, rigidez, bateria, todos os priors) é aplicado **só aos finalistas** (L2) para ranqueamento e tabela de lastro.

### Objetivos do otimizador (por topologia)

Dois modos, decididos ao final do M1 (seção 8.2, "Decisão obrigatória"):

* **Modo A — carga paga como variável de projeto.** Objetivos: (1) $-W_{CP}$ (ou proxy do ruleset); (2) peso vazio; (3) $-m_{rob}$. O $S_{TO}$ nominal **não** é objetivo separado: é restrição ($S_{TO,q}\le S_{max}$ via restrição `hard`) e está embutido em $m_{rob}$.
* **Modo B — carga paga como saída.** Para cada candidato, $W_{CP}^*$ é a **maior carga paga** tal que $S_{TO,q}\le S_{max}$ e todas as demais restrições do laço barato são satisfeitas (bisseção sobre o laço barato completo, seção 7, Estágio 2b). Objetivos: (1) $-W_{CP}^*$; (2) peso vazio. A margem de robustez está embutida na restrição do quantil, então não é objetivo.

Em ambos os modos há ≤ 3 objetivos, de modo que NSGA-II basta; NSGA-III só se futuros objetivos passarem de 3. Após o Pareto, o `refine.py` (seção 8.2.4) faz refinamento mono-objetivo do score robusto. O score de relatório e apresentação não é otimizado diretamente pelo NSGA-II; é apoiado por `report_builder.py`.

---

## 7. Pipeline de Avaliação em Cascata

Cada candidato avança por estágios com **corte antecipado entre estágios** (nunca dentro de um estágio: todas as restrições de um estágio são avaliadas, ver seção 8.2.1). Cada falha retorna **violação contínua e normalizada** com o estágio e a magnitude; restrições de estágios não alcançados recebem valor sentinela (seção 8.2.1), que define o teto `G_CLIP` e a garantia de ordenação por estágio. Tudo é registrado no cache.

### Estágio 0 — Pré-filtro barato (L0)
Limites de envergadura/área/razão de aspecto, cordas mínimas, potência instalada plausível e pré-filtro de compatibilidade motor/hélice/bateria (seção 8.2.2). Rejeita regiões obviamente inviáveis sem custo.

### Estágio 1 — Geometria, Massa e Packaging
* Geometria paramétrica por topologia; massa extra de baionetas/emendas se $b > b_{secao\_max}$.
* Trem de pouso: *tip-back* $\in [12^\circ, 16^\circ]$, *turnover* $< 55^\circ$, *clearance* de hélice e cauda **[CONFIRMAR faixas com a equipe]**.
* **Estimativa rápida de $X_{np}$ (`np_estimate.py`, L0), com $+X$ para a cauda.** Dois *backends*:
  * **Analítico (monoplano com cauda convencional):**

$$ X_{np} \approx X_{ac,w} + \bar c_w\,\eta_t V_H \frac{a_t}{a_w}\left(1-\frac{d\epsilon}{d\alpha}\right) - \Delta_{fus} $$

  com $V_H = \dfrac{S_t l_t}{S_w \bar c_w}$, onde **$l_t$ é a distância do centro aerodinâmico da asa ao centro aerodinâmico da cauda** (não ao CG, para não criar circularidade com o CG que está sendo resolvido); $a_w$ e $a_t$ corrigidos para razão de aspecto finita; $\dfrac{d\epsilon}{d\alpha}\approx\dfrac{2a_w}{\pi AR_w}$; $\Delta_{fus}$ o efeito desestabilizante da fuselagem (ex.: Multhopp); e correção paramétrica de efeito de potência.
  * **VLM grosseiro (qualquer topologia, obrigatório para biplanos/multiplanos, T-tail e duplo boom):** poucas centenas de painéis, um único ângulo de ataque, apenas para $X_{np}$ (ordem de ms a dezenas de ms). A fórmula analítica acima **não é válida** para multiplanos.
* **Janela de alcance de CG alargada pelo erro do estimador.** O erro documentado do estimador (`np_err_tol`, em fração de $\bar c_{ref}$, medido contra o VLM completo no M2; valor provisório **TODO_CONFIRMAR**) **alarga** a janela de CG alcançável pela bateria no Estágio 1. O corte por "CG inalcançável" no Estágio 1 só ocorre fora da janela alargada; o corte estrito é feito no Estágio 2b com o $X_{np}$ real. Isso evita falsos negativos irrecuperáveis (a faixa de SM, ~9% da MAC, é da mesma ordem do erro do estimador analítico).
* Desliza a bateria para atingir a margem estática alvo $SM \in [6\%, 15\%]$ no caso de carga cheia com esse $X_{np}$ estimado e verifica colisões internas (*bounding boxes*).
* **Condições de carga (*load cases*):** `LoadCase` define pelo menos carga paga cheia (nominal), parcial e vazia, com a posição do compartimento de carga (`x_payload_m`) e a massa de lastro/carga de cada caso. O CG e a inércia são calculados para **cada** caso. Requisito de envelope: o caso nominal respeita $SM\in[6\%,15\%]$; os demais respeitam um envelope $[SM_{env,lo}, SM_{env,hi}]$ (**TODO_CONFIRMAR**; provisório $[3\%, 20\%]$, marcado como tal). O caso crítico de rotação é o de **CG mais dianteiro** entre os load cases.
* **Peso vazio** via `weight_sizing.py` e `spar_sizing.py` (ver abaixo), acrescido de cargas de pouso duro, fixação de motor e junções; iteração $W_{vazio} \leftrightarrow \text{MTOW}$ com critério de convergência e limite de iterações.

**`weight_sizing.py` — buildup por componentes com poucos fatores calibrados**
* Asa: massa da longarina (de `spar_sizing.py`) + massa de revestimento/nervuras por densidade areal; fuselagem/boom por densidade linear; empenagem por densidade areal; trem por massa/carga; fixação de motor; juntas e baionetas; servos/eletrônica/bateria/motor/hélice do catálogo; fixações da carga paga.
* Calibração por **poucos fatores escalares** $k_i$ (um por grupo de componentes), com prior lognormal em torno de 1 e estimação bayesiana com *shrinkage*. **Regra:** número de parâmetros calibrados $\le N_{hist}/3$. Com $N_{hist}<3$, os $k_i$ ficam no prior e o resultado leva o aviso `uncalibrated`. **Proibida regressão livre sobre variáveis de projeto** quando $N_{hist}$ for pequeno (risco de sobreajuste e extrapolação ruim).
* A incerteza posterior de $W_{vazio}$ alimenta o prior de tolerância de massa em `uncertainty.py`.

**`spar_sizing.py` — longarina como modelo físico mínimo**
* Carga: distribuição de sustentação (ex.: Schrenk) escalada por $n_{max}\,\text{MTOW}$, com alívio inercial da massa distribuída e das cargas concentradas (carga paga, motor); cargas de pouso duro (trem) e torque de boom/cauda. $n_{max}$, fator de segurança alvo e taxa de afundamento de pouso: **[CONFIRMAR]**.
* Dimensionamento automático da seção (tubo/caixa) para atingir o fator de segurança alvo em flexão, cisalhamento e (se aplicável) flambagem/torção; propriedades do material (módulo, tensão admissível) vêm de `data/catalog/` com `source`.
* Saídas: massa de longarina, $EI(y)$ e $GJ(y)$ **nominais** (campo `stiffness_source: "estimate"`), que alimentam `aeroelasticity.py`; fator de calibração estrutural substituído pelos dados do ensaio estático de rigidez quando existir (`"measured"`).
* O modelo vale para a faixa explorada; se o otimizador sair da faixa de validade (ex.: razão de aspecto/espessura além do documentado), gera `warning` de extrapolação.
* *Corte do estágio:* não convergência de massa, colisão, trem inválido, CG inalcançável (janela alargada), estrutura sem solução com a seção máxima admitida.

### Estágio 2a — Base Aerodinâmica (L1), cacheada por geometria
Calculada **uma vez por geometria aerodinâmica** (nível A do cache, seção 8.4), independente de massa, carga paga, bateria, motor/hélice e posição de componentes internos.

* **Solver único para todas as topologias:** VLM (AeroSandbox) com polares 2D de NeuralFoil por seção para parte viscosa e **critério de estol por seção** (estações ao longo das asas comparando $c_l$ local com $c_{l,max}$ 2D) para obter $C_{L,max}$ 3D. VLM captura a interferência entre asas de multiplanos, que o `AeroBuildup` não captura. O `AeroBuildup` pode ser usado como **verificação cruzada** (e para contribuições de fuselagem, se úteis) e só substitui o VLM em monoplanos se o teste de consistência do M2 (seção 13) mostrar diferença dentro de tolerância documentada.
* Polares 2D por seção via NeuralFoil, com $N_{crit} \approx 5$–$7$ (asa entelada) e **cache de polares por (perfil, $Re$, $N_{crit}$, flap)**.
* **Redução conservadora** do $C_{L,max}$ (`k_clmax`, calibrável), por limitações do NeuralFoil perto do estol.
* **Buildup de arrasto** com fuselagem, boom, trem, estais/montantes, interferência, fendas de comando e rugosidade; nunca usar equações de aviação comercial.
* **Flaps/hipersustentadores [CONFIRMAR se o regulamento permite]:** corda e envergadura do flap e deflexão de decolagem $\delta_{f,TO}$ como variáveis; polares do perfil defletido (ex.: `Airfoil.set_TE_flap`; conferir API) entram na base. Incrementos de $C_{L,max}$, $C_D$ e $C_m$, e momento de charneira para o servo.
* **Validade de $Re$:** cada perfil declara `Re_min_valid` (limite inferior de confiança da polar, com fonte). Restrição `hard`: $(Re_{min,valid}-Re_{tip})/Re_{min,valid} \le 0$ na velocidade de estol/aproximação; `warning` se a queda de $c_{l,max}$ entre o $Re$ de referência e o de ponta exceder tolerância.
* Efetividade de superfícies reduzida por fendas (*gap*, $15$–$25\%$, parâmetro).
* **Tabelas da base** (em grade de $\alpha$, $\delta_e$, $\delta_f$ e escala de $Re$, para acomodar variações de velocidade/MTOW sem reexecutar solver): $C_L$, $C_D$, $C_m$ (em ponto de referência fixo; a transferência para o CG é analítica), $X_{np}$, $C_{L,max}$ 3D, derivadas estáticas e dinâmicas, derivadas de controle, coeficientes de charneira.
* Se `|X_np,L1 - X_np,L0|` exceder `np_err_tol`, emite alerta em `warnings` para recalibrar o estimador.
* *Corte do estágio:* falha de convergência do solver, $Re_{tip}$ abaixo de `Re_min_valid`.

### Estágio 2b — Laço barato (L1): massa, CG, trem, trim, decolagem, energia, dinâmica
Opera sobre a base aerodinâmica e sobre kernels NumPy/Numba (regra 12). **No modo B, a bisseção de $W_{CP}$ envolve este estágio inteiro** (e não só `takeoff.py`), porque a carga paga muda MTOW, dimensionamento estrutural, CG, $V_{stall}$, $V_{rot}$, trim e energia.

**Refinamento de CG e revalidação do trem (primeiro passo)**
* Com o $X_{np}$ real da base aerodinâmica (independente da posição da bateria, pois a bateria só move massa), recalcula o deslocamento da bateria **sem reexecutar o solver**, reverifica colisões e **recalcula CG e inércia de todos os load cases** antes de estabilidade, trim e decolagem.
* **Revalidação de `landing_gear`:** imediatamente após atualizar o CG, reexecuta *tip-back*, *turnover* e *clearance* para impedir que o deslocamento da bateria viole os limites do trem de pouso.
* Se a bateria não couber, a violação é o deslocamento faltante normalizado pelo comprimento útil da fuselagem (contínua).

**Estabilidade e controle**
* Estática: $X_{np}$, $SM$ por load case (envelope, seção 7 Estágio 1), $C_{m_\alpha}<0$, $C_{n_\beta}>0$, $C_{l_\beta}<0$.
* **Modos dinâmicos lineares** (`stability.py`): matriz de estado linearizada a partir das derivadas da base e da inércia de `mass_balance_3d` ($I_{xx}, I_{yy}, I_{zz}, I_{xz}$); autovalores de curto período, fugóide, Dutch roll, rolamento e espiral. Restrição `hard`: curto período e Dutch roll estáveis (amortecimento mínimo **TODO_CONFIRMAR**). Tempo para dobrar da espiral abaixo do limite: `warning` (*soft*).
* Momento de charneira vs. torque do servo.
* **Aeroelasticidade (`aeroelasticity.py`) — indicador diagnóstico, não restrição rígida:** margens de torção (asa sob $C_m$ máximo) e de flexão (tailboom sob deflexão máxima do profundor) e uma *flag*, com $EI$ e $GJ$ nominais de `spar_sizing.py`. Prior largo ($\pm 50\%$) em `uncertainty.py`, `stiffness_source: "estimate" | "measured"`. **Reprova de forma definitiva só se falhar mesmo com rigidez otimista ($+50\%$)** (restrição `hard`). Se falhar apenas com a rigidez nominal: alerta em `EvalResult.warnings`. **Itens *soft* não entram em `G`.** Opcionalmente, penalidade aditiva documentada ao objetivo de peso vazio. Um ensaio estático simples substitui o *prior* assim que existir.

**Propulsão (`powertrain.py`)**
* Hélice: tabelas APC $C_t(J)$, $C_p(J)$ por $Re$/rpm, **com preferência por dados dinâmicos**. **Ancoragem estática antecipada (M3):** ensaio simples de bancada estática ($J=0$) das hélices candidatas já no M3 para corrigir o início da corrida de decolagem.
* Motor: $K_v$, $R_m$, $I_0$; limites de corrente e térmicos.
* Bateria: $V = V_{oc}(SoC) - I\,R_{int}(T, SoC)$ (Thévenin simples). Modelar o aumento de $R_{int}$ em temperaturas baixas (cenário frio/denso); $R_{int}(T,SoC)$ raramente vem em catálogo: valor do fabricante ou `TODO_CONFIRMAR` até descarga medida.
* Empuxo $T(V_\infty,\rho,SoC)$ resolvido por equilíbrio torque motor–hélice. **Efeito da esteira da hélice** como correção paramétrica.
* Respeitar o limite de potência/corrente do regulamento **[CONFIRMAR]**.
* **Seleção de motor/hélice/bateria:** itens de catálogo pré-filtrados (seção 8.2.2). Duas estratégias, com decisão registrada no M5a por benchmark: (i) `Choice` no genoma (padrão); (ii) enumeração interna das combinações pré-filtradas dentro do laço barato (viável quando o catálogo pré-filtrado tem dezenas de combinações), escolhendo por `proxy_objectives()` do ruleset; só usar (ii) se o ruleset não for provisório, para que o proxy não esconda o trade-off peso × potência.

**Decolagem (`performance/takeoff.py`, Numba, `@njit(cache=True)`)**

$$ m\,\dot V = T(V) - D - \mu\,(W - L), \quad D = q S (C_{D0} + k C_L^2\,\phi_{GE}) $$

com efeito solo $\phi_{GE} = \dfrac{(16h/b)^2}{1+(16h/b)^2}$, $C_L$ de solo definido pela atitude do trem, rotação em $V_{rot}$ (fração de $V_{stall}$ configurável), fase de rotação, vento de proa e consumo de bateria durante a corrida. Retorna $S_{TO}$, velocidade de decolagem, corrente de pico, queda de tensão e margem de energia. Executada nos cenários crítico (quente/úmido) e frio/denso e, **no cenário crítico, vetorizada sobre as $N_{loop}$ amostras comuns** do Monte Carlo reduzido (seção 6), produzindo $S_{TO,q}$.

**Controlabilidade e trim (`performance/trim.py`)**
* O profundor tem autoridade para rotacionar em $V_{rot}$ com o **CG mais dianteiro entre os load cases** e efeito solo?
* Deflexão de trim em cruzeiro, margem até a saturação do profundor e do servo.
* Autoridade de leme/ailerons para vento de través ($V_{cross}$).

**Missão mínima (`performance/mission_lite.py`) — evita o colapso da bateria**
* Decolagem + $N_{laps}$ voltas em potência de cruzeiro (com fator de carga de curva simplificado) + reserva. Formato da missão e $N_{laps}$: **[CONFIRMAR no regulamento]**; provisório marcado.
* Restrição `hard` de energia: $(E_{req}-E_{usável})/E_{usável} \le 0$, com $E_{usável}$ = capacidade × fração de descarga permitida **[CONFIRMAR]**. Também limite de corrente média/pico e de C-rate.
* Sem isso o otimizador reduziria a bateria (ela entra no peso vazio) até onde as demais restrições permitirem.

*Cortes do estágio:* instabilidade estática ou modo dinâmico instável, SM fora do envelope, trem inválido após refinamento de CG, servos saturados, $C_{L,max}$ insuficiente no cenário crítico, profundor sem autoridade, $S_{TO,q}$ acima do limite, corrente acima do limite, energia insuficiente, falha de aeroelasticidade com rigidez otimista.

**Pouso (parte do laço barato):** velocidade de aproximação $V_{app}=k_{app}V_{stall}$ (margem **[CONFIRMAR]**) e cargas de pouso duro, que alimentam `spar_sizing` e `landing_gear`; a distância de pouso completa é avaliada no Estágio 3 se o regulamento a restringir.

### Estágio 3 — Missão e Energia completas (L2)
`performance/mission.py`: decolagem, subida, voltas (fator de carga e inclinação vs. $C_{L,max}$ e potência), cruzeiro, pouso. Retorna energia consumida, margem de bateria e distância de pouso **[CONFIRMAR formato da missão no regulamento: voltas, tempo, número de pernas]**.

### Estágio 4 — Robustez completa (L2) — somente nos finalistas
Monte Carlo completo (seção 9) sobre incertezas de modelo e de clima; retorna percentis e a margem usada na tabela de lastro. Inclui também o **teste de estresse** do canto pessimista determinístico.

### Estágio 5 — Validação Dinâmica JSBSim (L3) — somente finalistas (M7)
Ver seção 10.

### Orçamento de tempo
Os tempos de referência devem ser **medidos no M0** em CPU comum. Referência de planejamento: L0 em milissegundos; Estágio 2a em frações de segundo a poucos segundos por geometria (VLM em biplano é o mais caro), pago **uma vez** por geometria graças ao cache nível A; Estágio 2b em milissegundos a dezenas de ms (inclui bisseção e MC reduzido); L3 em vários segundos. Ajustar população e gerações aos valores medidos, e monitorar a **taxa de acerto do cache de base aerodinâmica** (seção 8.2.3).

---

## 8. Otimização

### 8.1. Análise de sensibilidade antes de otimizar
`sensitivity.py`: **Morris** primeiro (barato) e **Sobol** no conjunto reduzido, em L0/L1 para identificar variáveis irrelevantes (fixá-las) e reduzir a dimensão. A análise roda sobre **grandezas contínuas brutas** (massa, $S_{TO,q}$, energia, margem estática), com `evaluate(..., gating="off")`, modo que **não corta** por estágio e devolve as saídas brutas com *flags* de violação, para evitar a contaminação por sentinelas/penalidades descontínuas. Variáveis categóricas (perfil, itens de catálogo) são codificadas por propriedades físicas (seção 8.2.2). Resultado salvo e usado no relatório.

### 8.2. Problema por topologia
* **Topologia é variável categórica:** rodar uma otimização **por topologia** e comparar as fronteiras de Pareto, em vez de misturar no mesmo NSGA-II.
* Variáveis típicas: geometria da asa ($b$, cordas, afilamento, torção), perfis, empenagem, flap (se permitido), *stagger/gap/decalage* (multiplanos), posições de componentes, motor/hélice/bateria (discretas via catálogo), carga paga (modo A) e, opcionalmente, o SM alvo nominal como variável.
* **Restrições normalizadas (obrigatório):** toda $G_i \le 0$ é adimensional, com violação típica de ordem $\sim 1$:

$$ g = \frac{\text{valor} - \text{limite}}{\text{escala}} $$

  onde `escala` $= |\text{limite}|$ quando o limite está longe de zero; caso contrário, usar a largura da faixa admissível ou uma escala característica documentada. O `pymoo` soma as violações positivas, então sem normalização uma restrição de ordem de dezenas (metros) cegaria o otimizador para restrições de ordem $0{,}05$ (margem estática, ângulos).
  Exemplos: $(S_{TO,q}-S_{max})/S_{max}$; $(SM_{min}-SM)/(SM_{max}-SM_{min})$ e $(SM-SM_{max})/(SM_{max}-SM_{min})$; $(\theta_{min}-\theta)/(\theta_{max}-\theta_{min})$ para *tip-back*; $(Re_{min,valid}-Re_{tip})/Re_{min,valid}$; $(I-I_{max})/I_{max}$; $(M_{hinge}-M_{servo})/M_{servo}$; $(E_{req}-E_{usável})/E_{usável}$.
* **Registro declarativo** `core/optimization/constraints.py`, com os campos: nome, função, escala, estágio (0, 1, 2a, 2b, 3, 4, 5) e **`kind: hard`**. **Apenas restrições `hard` compõem `G`.** Teste automático confere que violações típicas ficam entre $0{,}01$ e $10$.
* **Decisão obrigatória ao final do M1:** adotar o **modo A** (carga paga como variável) ou o **modo B** (carga paga como saída por bisseção; seção 6). O modo B tende a acelerar fortemente a convergência por eliminar uma dimensão e a restrição ativa mais difícil de satisfazer por busca estocástica, **mas só é correto se a bisseção envolver todo o laço barato (Estágio 2b)** e se a base aerodinâmica estiver cacheada (Estágio 2a); a bisseção apenas dentro de `takeoff.py` não é aceita. O modo B exige implementar o laço barato em kernels NumPy/Numba (regra 12). A decisão e o benchmark que a sustentam ficam em `docs/DECISIONS.md`.

#### 8.2.1. Tamanho fixo de `G`, `F` finito e ordenação por estágio com *early-exit*
* O vetor `G` tem sempre o mesmo comprimento **dentro de cada nível de fidelidade** (seção 4.2).
* **Sem *early-exit* intra-estágio:** dentro de um estágio, todas as restrições são avaliadas; o corte ocorre apenas entre estágios. (Isso é pré-requisito da propriedade abaixo.)
* **Teto das violações reais:** toda violação normalizada é limitada a `G_CLIP = 10.0` ($g = \min(g, \text{G\_CLIP})$). A normalização (seção 8.2) mantém o valor típico em ordem $\sim 1$; o teto só atua em violações grosseiras.
* **Sentinela = teto:** restrições de estágios não alcançados recebem `G_SENTINEL = G_CLIP = 10.0`.
* **Propriedade garantida (hard constraints):** um candidato que passa o estágio $k$ (sem violação *hard* nos estágios $\le k$) tem violação total $\le \text{G\_CLIP} \cdot n_{>k}$, estritamente menor que a de qualquer candidato cortado no estágio $k$ (violação positiva em $k$ mais $\text{G\_CLIP} \cdot n_{>k}$). Avançar de estágio é sempre melhor que falhar antes, para qualquer magnitude de violação.
* **`F` de candidatos cortados (`F_CUT`):** objetivos de candidatos que não completaram o laço recebem um valor **finito**, por objetivo, igual ao limite superior do intervalo nominal declarado em `design_space.py` (já em unidades dos objetivos, ex.: $-W_{CP}$ no seu máximo admissível = pior valor). **Nunca NaN/inf.** Candidatos cortados **não** entram no hipervolume nem no treino do surrogate (seção 8.3); em NSGA-II com tratamento de restrições por violação, a ordenação de infeasíveis usa apenas a violação total.
* Valores sentinela nunca entram na regressão do surrogate. O estágio alcançado é registrado em `EvalResult` e serve de rótulo para o classificador de viabilidade.
* Efeito colateral aceito: violações acima de `G_CLIP` perdem gradiente; candidatos assim estão muito longe da região viável.

#### 8.2.2. Variáveis mistas e quantização
* Definir o espaço de projeto com `Real`, `Integer` e `Choice` do `pymoo` e usar `MixedVariableGA`/`MixedVariableProblem`. **Conferir na versão fixada** se há suporte a multiobjetivo com restrições (regra 4); caso contrário, usar laço externo sobre combinações motor/hélice/bateria pré-filtradas e NSGA-II contínuo por dentro (viável com catálogo pequeno), ou a enumeração interna da seção 7.
* **Pré-filtro de compatibilidade** antes de avaliar: número de células vs. $K_v$ e limite do ESC, diâmetro da hélice vs. *clearance* do trem, corrente vs. C-rate da bateria.
* Uma única função `encode(design) -> np.ndarray` (em `design_space.py`) alimenta o surrogate e a sensibilidade: variáveis contínuas normalizadas em $[0,1]$; itens de catálogo representados por **propriedades físicas** ($K_v$, $R_m$, $D$, $P/D$, capacidade, C-rate, $c_{l,max}$ 2D) e perfis também por *one-hot*. **Nunca usar ID inteiro arbitrário como feature.**
* **Quantização com reparo:** o operador `repair.py` quantiza o genoma e **grava o resultado de volta na população** (e a eliminação de duplicatas usa o genoma quantizado), de modo que o otimizador e a avaliação enxerguem o mesmo ponto e o Pareto não tenha duplicatas aparentes.

#### 8.2.3. Telemetria do otimizador (`diagnostics.py`)
Registrar a cada geração e resumir ao final da rodada:
* **Taxa de corte por estágio** (0, 1, 2a, 2b) e as 3 restrições mais violadas — identifica restrições mal calibradas que matam a população antes do L1.
* **Auditoria de falsos cortes do Estágio 1:** amostra dos candidatos cortados por CG inalcançável é reavaliada com `gating="off"` e `np_err_tol` desligado, para estimar a taxa de falsos negativos do estimador de $X_{np}$.
* **Taxa de colisão de cache por quantização** e **taxa de duplicatas pós-reparo** — alerta se o passo de quantização estiver grosso demais e prejudicando a diversidade/refinamento local.
* **Taxa de acerto do cache de base aerodinâmica** (nível A) e do cache de avaliações (nível B).
* Tempo médio por estágio e evolução do hipervolume.

#### 8.2.4. Refinamento mono-objetivo pós-Pareto (`refine.py`)
Como o problema real da competição é "maximizar a pontuação com robustez garantida", cada ponto promissor do Pareto (modo A ou B) pode ser refinado localmente (CMA-ES do `pymoo` ou `scipy.optimize`) maximizando o **score robusto** (ruleset aplicado a $W_{CP}$ e $W_{vazio}$ sujeito às restrições `hard`) em vizinhança restrita ao redor do ponto. Mesmo orçamento de avaliação reportado e mesma semente fixa. O resultado é comparado com o ponto de origem; só substitui se melhorar o score robusto e mantiver todas as restrições.

### 8.3. Surrogate (SAEA — M6, opcional, pós-MVP)
* **Só é construído se o benchmark do M5a mostrar que o NSGA-II direto não converge no orçamento disponível.** Com a base aerodinâmica cacheada e o laço barato em Numba, o custo por avaliação cai bastante e o surrogate pode ser desnecessário.
* **Treinado e usado por nível de fidelidade** (seção 4.2); nunca misturar saídas de níveis distintos.
* **Classificador de viabilidade** separado (ex.: `RandomForestClassifier`), treinado com viável/inviável por estágio.
* **Regressores de objetivos/restrições treinados apenas com pontos totalmente avaliados** (nunca com valores de penalidade, `F_CUT` ou sentinela do *early-exit*). Regridem-se grandezas contínuas (nunca o score descontínuo).
* Fluxo: avaliações reais iniciais (DOE) $\to$ treina surrogate $\to$ gera muitos candidatos virtuais $\to$ filtra por viabilidade e objetivo previsto $\to$ avalia fisicamente os mais promissores (e alguns exploratórios) em paralelo $\to$ re-treina.
* O surrogate **só filtra**. Nenhum ponto do Pareto final existe sem avaliação real L1; finalistas passam por L2 (e L3 quando disponível).

### 8.4. Cache determinístico e versionado, em dois níveis
* **Canonicalização:** o design é **quantizado** (passo por variável, definido em `design_space.py`, suficientemente fino para não travar o refinamento local) **antes** de avaliar. Hash e avaliação usam o mesmo design quantizado, de modo que o cache nunca devolve o resultado de um projeto ligeiramente diferente. A quantização é idempotente.
* **Nível A — base aerodinâmica.** Chave = `SHA-256` de: **somente as variáveis aerodinamicamente relevantes** quantizadas (geometria de superfícies, perfis, fuselagem/boom/trem, flaps, stagger/gap/decalage) $+$ hash dos arquivos de perfis $+$ hash do código de aerodinâmica $+$ hash dos `k_factors` aerodinâmicos $+$ grade de $Re$. **Massa, carga paga, bateria, motor/hélice e posições internas não entram.** Reaproveita a base em variações de propulsão, carga paga (bisseção do modo B), tabela de lastro e refinamento.
* **Nível B — avaliação completa.** Chave = `SHA-256` de: design quantizado $+$ hash do regulamento $+$ hash do `ScenarioSet` $+$ hash do ruleset e `scoring_params` $+$ configuração do modo de objetivo (A/B) e do MC reduzido ($N_{loop}$, $q$, semente) $+$ **hash de código de física** $+$ **hash do lockfile de bibliotecas** $+$ **hash do catálogo** $+$ **hash dos `k_factors`** $+$ nível de fidelidade.
* **Hash de código de física** = `SHA-256` do conteúdo dos arquivos de `core/` que afetam resultados (excluindo `ui/`, `tests/`, `docs/`, `exporters/` e `telemetry/`), mais constantes de versão por módulo. Como é por conteúdo, mudanças de documentação ou de commit sem alteração de física **não** invalidam o cache, e árvore suja deixa de ser caso especial. O hash do commit é gravado apenas como metadado.
* **Valores brutos:** o cache guarda os valores brutos das restrições (valor e limite), não as violações já normalizadas e cortadas. Normalização, `G_CLIP` e `F_CUT` são aplicados na leitura, de modo que mudar escalas ou `G_CLIP` não invalida entradas.
* SQLite em **modo WAL, com um único processo escritor** (workers retornam resultados ao processo principal). Consultas de cache também são feitas no processo principal antes do despacho.
* **Expectativa realista:** em NSGA-II, colisões de quantização dentro de uma mesma rodada são raras; o ganho do cache nível B vem de retomadas, reexecuções e variações de objetivo. O maior ganho em tempo de execução vem do nível A.
* Após nova calibração (`k_factors` mudam), os resultados antigos deixam de ser reaproveitados automaticamente.

### 8.5. Execução paralela (compatível com Windows, `spawn`)
* `if __name__ == "__main__":` obrigatório em todo ponto de entrada.
* `@njit(cache=True)` em todas as funções numéricas; **compilar/aquecer no processo principal antes de criar o pool**, evitando disputa de escrita no cache de compilação.
* Um único `ProcessPoolExecutor` por otimização, com `initializer` que importa `aerosandbox`/`neuralfoil`, carrega catálogos e pré-aquece o cache de polares; reutilizado entre gerações.
* Tarefas pequenas e serializáveis (dicts/arrays); nunca objetos pesados. Ao desserializar designs nos workers, reaplicar `writeable=False` (seção 5).
* `OMP_NUM_THREADS`, `MKL_NUM_THREADS` e `OPENBLAS_NUM_THREADS` $= 1$ nos workers; `n_workers` $=$ núcleos físicos $- 1$.
* Workers apenas retornam resultados (incluindo a base aerodinâmica recém-calculada); a escrita no SQLite é feita só pelo processo principal. Amostras do MC reduzido vêm de uma semente fixa comum (sem aleatoriedade por worker).

---

## 9. Robustez e Clima

### 9.1. Atmosfera (`atmosphere.py`)
Modelo psicrométrico ($T$ em $\text{K}$, $UR$ em fração, $P$ em $\text{Pa}$): pressão de saturação $e_s(T)$, pressão parcial $e = UR \cdot e_s$, densidade do ar úmido $\rho(h,T,P,UR)$. Corrige sustentação, tração de hélice e dissipação térmica do motor. Perfil de vento com gradiente vertical, vento de proa e de través. (O efeito da umidade é pequeno frente a temperatura e altitude-densidade, mas o custo é desprezível.)

### 9.2. Cenários
Pelo menos dois pontos de operação configuráveis agrupados em um `ScenarioSet` (ex.: A: $18^\circ\text{C}$ / $50\%$ UR; B: $34^\circ\text{C}$ / $75\%$ UR, na altitude do aeródromo; declarados em $^\circ\text{C}$ / $\%$ no JSON e convertidos para $\text{K}$ / fração na fronteira) **[CONFIRMAR altitude e clima típicos do local da competição]**.

### 9.3. Incerteza de modelo (`uncertainty.py`)
Distribuições (priors) para: $C_{L,max}$, $C_{D0}$, empuxo estático e dinâmico, massa real ($\pm$ tolerância de construção, alimentada pela posterior de `weight_sizing`), posição do CG, atrito de pista, $R_{int}$ da bateria (incl. sensibilidade térmica), eficiência de hélice, rigidez ($EI$, $GJ$) e vento. Cada distribuição tem fonte ou justificativa registrada; são atualizadas pela telemetria. O módulo expõe:
* o **conjunto de amostras comuns** do MC reduzido (apenas parâmetros que não exigem reexecutar aerodinâmica/estrutura; seção 6);
* o **canto pessimista determinístico** (extremos conservadores dos priors, **[CONFIRMAR valores com a equipe]**), usado como teste de estresse em finalistas e como diagnóstico, não como objetivo.

### 9.4. Monte Carlo e política de margem
`monte_carlo.py` propaga todas as incertezas nos finalistas (amostragem LHS/Sobol), incluindo as que exigem reexecutar aerodinâmica ou estrutura. A tabela de lastro usa um **percentil conservador** (ex.: P95 de $S_{TO}$, configurável) como critério de decisão, porque **falhar na decolagem custa muito mais que levar alguns gramas a menos**. Os percentis do MC reduzido (L1) e completo (L2) são comparados nos finalistas (seção 13) para verificar que o quantil do laço não é otimista demais.

### 9.5. Tabela de lastro (`ballast_table.py`)
Para cada aeronave do Pareto final: **carga paga máxima admissível $\times$ (altitude-densidade, temperatura, vento de proa)**, em CSV e gráfico, com a margem aplicada explícita na legenda. Cada ponto verifica também o **envelope de CG por load case** (a carga paga máxima admissível respeita SM e autoridade de profundor nos casos de lastro/compartimento aplicáveis). Reutiliza a base aerodinâmica cacheada (nível A), de modo que a varredura custa apenas o laço barato.

---

## 10. JSBSim — Papel e Limitações (M7, pós-MVP)

* Usado como **validação de finalistas**, não como solver do laço de otimização.
* **Decisão no início do M7:** JSBSim ou um 6-DOF próprio sobre as mesmas tabelas aerodinâmicas da base. Critério: esforço de integração (eixos, inércia, trem, acoplamento externo de bateria/hélice) vs. ganho de fidelidade em decolagem, vento cruzado e rajada. Registrar em `docs/DECISIONS.md`.
* Gerar XML dinamicamente com massas, tensor de inércia completo ($I_{xx}, I_{yy}, I_{zz}, I_{xz}$), tabelas aerodinâmicas (da base `aero_database.py`) e modelo do trem. Respeitar a convenção de eixos conferida na versão fixada (seção 5).
* **JSBSim não acopla bateria e hélice por conta própria:** o executor roda passo a passo em Python, calcula empuxo/torque em `powertrain.py` a cada passo e o injeta (propriedade/força externa).
* **Passo de tempo:** padrão $1/240\text{ s}$; $1/400\text{ s}$ se necessário (o padrão de $120\text{ Hz}$ tende a gerar rebote numérico no trem leve). Teste de convergência por refinamento ($dt$ e $dt/2$) com tolerância em $S_{TO}$; registrar o passo adotado.
* **Piloto virtual (`pilot.py`) sem ganhos fixos.** Ganhos derivados do modelo linearizado de cada candidato:
  eficácia de controle $K_\delta = q S \bar c\, C_{m_{\delta e}} / I_{yy}$ (análogos: $C_{l_{\delta a}}/I_{xx}$ e $C_{n_{\delta r}}/I_{zz}$);
  laço de arfagem por posicionamento de polos ($\omega_n$, $\zeta$ alvo) usando $K_\delta$, $C_{m_q}$ e $C_{m_\alpha}$, escalonado por $q$ ao longo da corrida.
* **Rotação na decolagem** por comando de profundor em rampa limitada pela taxa do servo, não por PID puro.
* **Classificação de falhas:** antes de reprovar por oscilação ou saturação, reexecutar com ganhos reduzidos ($\times 0{,}5$). Se passar, registrar `controller_limited` (alerta), não `aircraft_failed`.
* Ensaios (`flight_tests.py`): corrida de decolagem com vento de través, rotação, subida inicial, rajada lateral, pulso de profundor/leme (período curto, *dutch roll*), aproximação/pouso sem *porpoising*, estol.
* Comparar $S_{TO}$ e $V_{LOF}$ do JSBSim com `takeoff.py`; **discrepância acima de um limite configurável é alerta de modelo**, não só resultado. Comparar também os modos dinâmicos simulados com os modos lineares de `stability.py`.
* Cenário frio/denso: checar corrente de pico, limite de potência e *sag* de tensão com $R_{int}(T)$.
* Validar o piloto primeiro na aeronave de `reference_dummy`.

---

## 11. Telemetria e Digital Twin (M9)

### 11.1. Campanha de ensaios (planejar antes de voar)
* Pesagem de componentes e da aeronave completa; medição de CG (em mais de uma condição de carga).
* **Inércia:** pêndulo bifilar (ou trifilar) para $I_{yy}$ e outros eixos.
* **Bancada de empuxo estático** (motor $+$ hélice $+$ bateria): empuxo, corrente, tensão, rpm (iniciada já no M3 para ancorar $J=0$).
* **Ensaio estático de rigidez** de asa e tailboom ($EI$, $GJ$), que também calibra o fator estrutural de `spar_sizing.py`.
* Calibração do tubo de Pitot (túnel/reboque em carro, ou referência com GPS).
* Ensaios de rolagem em pista (atrito $\mu$) e voos de coleta de polar (planeios, velocidades escalonadas).

### 11.2. Instrumentação
ESP32 $+$ Pitot, IMU, barômetro, INA226 ($V/I$), RPM, PWM dos servos, GPS **[opcional]**. Sincronização de tempo e metadados (peso, CG, configuração) em cada log.

### 11.3. Processamento (`ingestor.py`, `calibrator.py`)
* Filtros Butterworth/Kalman, detecção de trechos de interesse (rolagem, subida, cruzeiro, planeio).
* **Calibração bayesiana com priors** (de `uncertainty.py`): a identificabilidade com poucos voos é limitada; usar `emcee`/`scipy.optimize` com regularização e reportar incerteza posterior, não só valor pontual.
* Parâmetros: $C_{D0}$, $k$, $C_{L,max}$ efetivo, $\mu$, $R_{int}$, eficiência da hélice, correção de empuxo dinâmico.
* Saída: `data/calibration/kfactors_<data>.json` versionado e com hash; **os caches (nível A e B) são invalidados por esse hash**.
* Relatório previsto vs. medido (decolagem, corrente, velocidade) para cada voo.

---

## 12. Multifidelidade com CFD (stub — M10)

`multifidelity.py` existe como interface (`delta_table`: correções aditivas/multiplicativas sobre $C_L, C_D, C_m$) sem implementação de CFD no escopo inicial. SU2/OpenFOAM em baixo $Re$ com transição exige muito esforço para pouca confiança; **dados de voo, bancada e túnel têm prioridade**. Se houver CFD no futuro, usar *bridge function*/Kriging sobre os deltas.

---

## 13. Verificação e Validação (V&V)

| Módulo | Teste de aceitação |
|---|---|
| `atmosphere` | $\rho$ ISA ao nível do mar e a altitudes conhecidas; ar úmido vs. tabelas psicrométricas; $\rho$ cai com $UR$ e $T$; entradas em $\text{K}$/fração |
| `scoring` | Casos *golden* do regulamento: bordas de condicionais, tetos, degraus, pontuação nula |
| `parametric` | Áreas, MAC, razão de aspecto, volumes de cauda e $\bar c_{ref}$ (mono e multiplano) conferem com cálculos manuais |
| `mass_balance_3d` | CG e inércias de configurações elementares (barras/caixas) vs. solução analítica; transformação de eixos; **CG correto para cada load case**; envelope calculado |
| `landing_gear` | Ângulos *tip-back/turnover* para geometrias conhecidas; **revalidação acionada após refinamento de CG no Estágio 2b** |
| `np_estimate` | Backend analítico vs. $X_{np}$ do VLM completo/AVL em monoplanos simples; **backend VLM grosseiro vs. VLM completo em multiplanos**; `np_err_tol` medido e documentado |
| `aero_model` | Asa retangular simples e **biplano de referência** vs. teoria/AVL/XFLR5 em $C_{L_\alpha}$, $e$, $X_{np}$; perfis vs. dados publicados em $Re$ baixo |
| `aero_model` (consistência de solver) | O solver único aplicado a um monoplano concorda com o `AeroBuildup` dentro de tolerância documentada; justificativa de uso do `AeroBuildup` em monoplanos se aplicável |
| `aero_database` | Determinístico; chave **independente** de massa, carga paga, bateria, motor/hélice; tabelas interpoladas reproduzem o solver em pontos fora da grade dentro de tolerância |
| flaps (se permitidos) | Incremento de $C_{L,max}$/$C_D$/$C_m$ vs. dados publicados do perfil defletido; momento de charneira coerente |
| `stability` | Aeronave de referência: $SM$ e derivadas coerentes com AVL; convenção $SM=(X_{np}-X_{cg})/\bar c_{ref}$; **autovalores dos modos lineares vs. AVL ou caso analítico** |
| `spar_sizing` | Viga em balanço/biapoiada com solução analítica (flexão, cisalhamento, torção); massa/rigidez monotônicas com a carga; aviso de extrapolação fora da faixa |
| `aeroelasticity` | Viga/placa com solução analítica; lógica "otimista vs. nominal": falha só nominal gera `warning`, nunca entra em `G` |
| `weight_sizing` | Buildup reproduz a massa da aeronave de referência com fatores calibrados; **número de fatores $\le N_{hist}/3$**; posterior reportada; sem regressão livre com $N_{hist}$ pequeno |
| `powertrain` | Reproduzir curvas de fabricante (motor/hélice), ponto de bancada $J=0$ e uma descarga de bateria medida (incl. $R_{int}(T)$) |
| `takeoff` | Caso analítico (empuxo e arrasto constantes); depois a **aeronave anterior da equipe**: previsto vs. medido; versão vetorizada sobre amostras idêntica à escalar |
| `trim` | Caso analítico de equilíbrio de momentos; autoridade do profundor em caso-limite conhecido; caso crítico = CG mais dianteiro |
| `mission_lite` / `mission` | Balanço de energia em casos simples; `mission_lite` consistente com `mission` (diferença documentada) |
| `uncertainty` | Amostras comuns reproduzíveis (mesma semente → mesmas amostras); canto pessimista reproduzível; distribuições com fonte registrada |
| `monte_carlo` | Convergência dos percentis com $N$; entradas de distribuição conhecida reproduzem a saída analítica; **quantil do MC reduzido (L1) vs. MC completo (L2) nos finalistas** dentro de tolerância documentada |
| `ballast_table` | Monotonicidade (carga admissível cai com altitude-densidade); consistência com `takeoff.py` na margem aplicada; envelope de CG respeitado |
| `constraints` | Violações típicas entre $0{,}01$ e $10$; vetor `G` de tamanho fixo por nível; só `kind: hard` entra em `G`; **sem *early-exit* intra-estágio** |
| `constraints` (ordenação) | Teste de propriedade com projetos sintéticos: para qualquer par (A cortado no estágio $k$, B que passou $k$), $CV(A) > CV(B)$, incluindo violações muito acima de `G_CLIP`; estágios 2a e 2b tratados como estágios distintos |
| `evaluate` (`F_CUT`) | Para qualquer candidato cortado, todos os objetivos são finitos (sem NaN/inf); candidatos cortados excluídos do hipervolume |
| `design_space` / `encode` / `repair` | Determinístico; dimensão fixa; nenhuma feature é ID inteiro de catálogo; quantização idempotente; **reparo grava o genoma quantizado e elimina duplicatas** |
| `diagnostics` | Relatório correto de taxa de corte por estágio, colisão de quantização, duplicatas pós-reparo, acerto de cache A/B e auditoria de falsos cortes |
| `refine` | Não piora o score robusto do ponto de origem; respeita restrições e semente |
| `schemas` / `evaluate` | Hash do design de entrada idêntico antes e depois de `evaluate`; tentativa de mutar `AircraftDesign` ou seus arrays levanta erro; `writeable=False` preservado após *pickle*; `model_copy` seguido de validação; assinatura aceita `ScenarioSet` |
| `export_manager` | Ida e volta da conversão de eixos (geometria $\leftrightarrow$ JSBSim) preserva CG e tensor de inércia; convenção de eixos conferida na versão fixada |
| `jsbsim_runner` | Modelo trivial (massa pontual com arrasto) vs. integração própria; teste de conservação; convergência em $dt$ |
| `pilot` | Estabilidade em malha fechada em $\ge 3$ configurações distintas (incl. biplano e $I_{yy}$ alto) sem ajuste manual de ganhos |
| `saea_engine` (se existir) | Funções de teste multiobjetivo (ZDT) e restrições conhecidas; surrogate não altera o Pareto real; comparação por hipervolume |
| `cache` | Mesma entrada $\to$ mesmo hash; mudança em arquivo de física ou lockfile $\to$ miss; mudança só em docs/testes $\to$ hit; **nível A independente de massa/propulsão**; valores brutos preservados (mudar `G_CLIP` não invalida); concorrência sem corrupção |
| `parallel` | Execução correta no Windows (`spawn`); sem recompilação Numba por worker; MC reduzido determinístico entre workers |
| `calibrator` | **Recuperação sintética:** logs gerados com `k_factors` conhecidos $+$ ruído; os valores verdadeiros caem dentro da incerteza posterior |
| **Sistema** | **Aeronave de referência** (a anterior da equipe, com dados de voo reais): o framework deve reproduzir, dentro de tolerâncias documentadas, massa, CG, $S_{TO}$ e velocidade de estol. Divergências viram calibração ou correção de modelo. |

Os testes rodam na integração contínua. Resultados de V&V são resumidos em `docs/models/`. Resultados com `reference_dummy` valem como regressão, não como validação.

---

## 14. Entregáveis para a Competição (`report_builder.py`)

* Gráficos de Pareto por topologia e justificativa de escolha (trade-offs), com o solver único explícito.
* Resultados de sensibilidade (variáveis que mais importam).
* Polares, estabilidade estática e dinâmica, cargas estruturais (longarina) e margens.
* Tabela de lastro e hipóteses por trás dela, com envelope de CG.
* Comparação previsto vs. medido (quando houver voos).
* Exportação em CSV/PDF/PNG prontos para o relatório de projeto e a apresentação.

---

## 15. Manufaturabilidade e Logística

Restrições embutidas no Estágio 1 ou como restrição `G`: raio mínimo de curvatura e espessura mínima construível, tamanho de seção para transporte (`b_secao_max`), massa e complexidade de junções, acesso para reparo em campo, tempo de montagem na pista **[CONFIRMAR limites com a equipe]**.

---

## 16. Roadmap Incremental (com corte de MVP de Competição)

O roadmap é dividido em **duas fases** para evitar que módulos de alto esforço (surrogate, simulador 6-DOF, UI) atrasem o projeto da aeronave para a competição. **Retroceda o cronograma a partir da data de entrega do relatório de projeto e do voo** (tabela de plano B ao final desta seção).

### Fase 1 — MVP de Competição (M0–M5b): Operacional para Projetar e Relatar

**M0 — Fundação e medição.**
Repositório, `requirements.txt` fixo + lockfile, CI com `pytest`, `schemas.py` (frozen, unidades $\text{K}$/fração, validadores, `ScenarioSet`, `LoadCase`), regulamento versionado (`status: provisional`), registro de *rulesets* de pontuação com testes *golden*, `atmosphere.py`, `data/reference_dummy/` com dados de fabricante e fontes, `docs/DECISIONS.md`, benchmark de tempo das bibliotecas (NeuralFoil, VLM em mono e biplano, AeroBuildup, JSBSim).
*Aceite:* testes de atmosfera e *golden* do ruleset (casos sintéticos marcados) passando; `reference_dummy` carrega e valida no schema; testes de imutabilidade e *pickle* passando; relatório com tempos medidos.

**M1 — Fatia fina ponta a ponta (L0).**
Geometria simples de monoplano, massa empírica, polar parabólica, `np_estimate` (backend analítico), decolagem simplificada, `constraints.py` normalizado (`kind: hard`, `F_CUT`), quantização e cache básico com valores brutos, NSGA-II com restrições, Pareto em Plotly/Jupyter e tabela de lastro simples.
*Aceite:* `python main.py optimize --topology mono_high` roda em `reference_dummy`, produz Pareto e CSV de lastro; resultado reprodutível com a mesma semente. **Decisão obrigatória ao final do M1: modo A ou B de objetivos** (seção 8.2), registrada em `docs/DECISIONS.md` com o benchmark que a sustenta.

**M2 — Aerodinâmica real (L1) e base aerodinâmica.**
`airfoil_db` (com `Re_min_valid`), `aero_model` (**solver único**, estol por seção, buildup de arrasto), `aero_database` (cache nível A), `np_estimate` (backend VLM grosseiro), `stability` (estática e modos dinâmicos lineares), flaps (se permitidos), $Re_{tip}$.
*Aceite:* V&V vs. AVL/XFLR5 em casos simples **e em um biplano de referência**; **teste de consistência de solver** (monoplano: solver único vs. AeroBuildup); `np_err_tol` medido; autovalores dos modos vs. AVL/caso analítico; polar e $X_{np}$ coerentes na aeronave de referência.

**M3 — Propulsão, ancoragem estática, decolagem e MC reduzido (L1).**
`prop_data` (tabelas APC $+$ suporte a ancoragem de bancada estática em $J=0$), `battery` (com dependência térmica de $R_{int}$), `motor`, `powertrain`, `takeoff.py` (Numba, `cache=True`, vetorizável sobre amostras), esteira da hélice, `uncertainty` (amostras comuns do MC reduzido), `mission_lite`.
*Aceite:* curvas de fabricante reproduzidas; ponto estático ancorado (ou marcado com `TODO_CONFIRMAR` até ensaio de bancada); $S_{TO}$ da aeronave de referência dentro de tolerância documentada; $N_{loop}$ e $q$ do MC reduzido definidos por benchmark; energia de `mission_lite` coerente com balanço simples.

**M4 — Massa 3D, trem, estrutura e controlabilidade.**
`mass_balance_3d` (load cases e envelope de CG), `landing_gear` (incluindo revalidação após refinamento de CG), **`spar_sizing`**, **`weight_sizing` (buildup + fatores calibrados)**, `aeroelasticity` como diagnóstico (alertas fora de `G`), `trim` (CG mais dianteiro).
*Aceite:* CG/inércia verificados por load case; teste de revalidação do trem após deslocamento de CG; teste de trim e rotação; `spar_sizing` vs. solução analítica; peso vazio previsto vs. real da aeronave anterior com ao máximo $N_{hist}/3$ fatores calibrados e posterior reportada; `aeroelasticity` operando com `stiffness_source` registrado.

**M5a — Otimização direta (L1), cache e paralelismo.**
`design_space` (variáveis mistas, `encode`, quantização, `F_CUT`), `repair`, `problem` por topologia rodando **NSGA-II direto em L1** (sem surrogate), modo A ou B conforme o M1, `parallel` (spawn-safe no Windows), cache em dois níveis (SQLite WAL), `diagnostics.py`, `sensitivity` (Morris, depois Sobol; `gating="off"`). Benchmark de convergência registrado (decide se o M6 é necessário e se a enumeração interna de propulsão compensa).
*Aceite:* Pareto comparando $\ge 2$ topologias (ex.: monoplano vs. biplano) com avaliação física L1 real e execução correta no Windows; relatório de telemetria do otimizador (cortes por estágio, acerto de cache A/B, auditoria de falsos cortes); mesma semente → mesmo resultado.

**M5b — [MARCO MVP DE COMPETIÇÃO] Missão completa, robustez (L2), refinamento e relatórios.**
`mission` completa, `monte_carlo` completo, comparação MC reduzido vs. completo nos finalistas, `refine` (refinamento mono-objetivo do score robusto), `ballast_table` com política de margem e envelope de CG, `report_builder`.
*Aceite:* tabela de lastro com percentil documentado (L2); gráficos e tabelas do relatório gerados automaticamente via CLI; quantil do MC reduzido consistente com o completo dentro de tolerância documentada. **A partir deste ponto, o framework já está pronto para projetar a aeronave da competição.**

---

### Fase 2 — Aceleração, Validação Avançada e Digital Twin (M6–M10)

**M6 — Otimização assistida por surrogate (SAEA) — opcional.**
Só se o benchmark do M5a indicar necessidade. `surrogate` (classificador de viabilidade $+$ regressores treinados por nível, apenas em pontos avaliados), `saea_engine`.
*Aceite:* com o mesmo orçamento de avaliações físicas L1 do M5a, o hipervolume do SAEA é $\ge$ ao do NSGA-II direto; o Pareto final é $100\%$ reavaliado em L1.

**M7 — Validação dinâmica (finalistas, L3).**
Decisão JSBSim vs. 6-DOF próprio (seção 10). `jsbsim_runner`, `pilot` (ganhos derivados do modelo linearizado), `flight_tests` (decolagem com vento de través, rajada, pulso, pouso), classificação `controller_limited`.
*Aceite:* concordância JSBSim vs. `takeoff.py` dentro de limite configurável, com alertas quando exceder; teste de convergência em $dt$; piloto estável em $\ge 3$ configurações sem ajuste manual; modos simulados coerentes com os modos lineares.

**M8 — Workspace UI.**
Interface por abas (setup, otimização ao vivo, visualização 3D, simulador, telemetria), com *background workers*.
*Aceite:* operar o fluxo do M5 sem terminal; UI não congela durante otimização.

**M9 — Telemetria e Digital Twin.**
`ingestor`, `calibrator` (bayesiano), campanha completa de ensaios em voo, `k_factors` versionados (incluindo fator estrutural pelo ensaio de rigidez).
*Aceite:* teste de recuperação sintética do calibrador passando; após calibração com dados reais, o erro de previsão da decolagem e da corrente cai em relação ao pré-calibração em voos não usados no ajuste.

**M10 — Multifidelidade com CFD/túnel (opcional).**
Tabelas delta de CFD/túnel em `multifidelity.py`, só se houver dados.

---

### Cronograma e Plano B

| Marco | Risco de atraso | Plano B (sem bloquear o projeto da aeronave) |
|---|---|---|
| M2 | Sem acesso a AVL/XFLR5 para V&V | Comparar com teoria clássica e com VLM de resolução refinada; marcar resultado como "verificado" e não "validado" |
| M3 | Sem bancada estática ou descarga medida | Usar dados do fabricante com `TODO_CONFIRMAR` e margem maior no quantil; planejar ensaio de bancada antes da decisão final |
| M4 | $N_{hist}$ pequeno ou sem dados históricos | Fatores no prior (`uncalibrated`), margem de massa maior em `uncertainty`; calibrar no primeiro protótipo pesado |
| M5a | Windows/Numba/spawn com problemas | Executar em modo serial com cache A; reduzir população e gerações pelo benchmark do M0 |
| M5b | Regulamento da edição-alvo não publicado | Ruleset provisório marcado; relatório mostra sensibilidade do ranking às hipóteses do ruleset |
| Geral | Equipe/tempo insuficientes | O M1 já gera um Pareto utilizável; congelar decisões de projeto pelas datas do relatório, mesmo com modelos L0/L1 parciais |

---

## 17. Riscos e Mitigações

| Risco | Mitigação |
|---|---|
| Escopo excessivo atrasar o projeto da aeronave | **MVP de Competição no M5b** (NSGA-II direto $+$ L2 $+$ relatórios); SAEA, JSBSim, UI e CFD ficam na Fase 2; M5 dividido em M5a/M5b; plano B por marco |
| Spec cresce sem código ("paralisia de análise") | Princípio "código antes de mais especificação"; `docs/DECISIONS.md`; M0/M1 em `reference_dummy` já |
| Otimizador reduzir bateria por falta de restrição de energia | `mission_lite` com restrição `hard` de energia no L1 |
| Otimizador explorar erro do modelo de peso (envergadura, alongamento) | `spar_sizing` físico + buildup por componentes com poucos fatores; aviso de extrapolação |
| Sobreajuste do `weight_sizing` com histórico pequeno | Limite de fatores $\le N_{hist}/3$, prior/*shrinkage*, sem regressão livre |
| $EI$/$GJ$ sem origem para aeroelasticidade | $EI$, $GJ$ nominais de `spar_sizing`; prior largo; ensaio estático substitui |
| Erro de modelo maior que erro de clima | MC reduzido no laço, MC completo nos finalistas, política de margem, calibração por telemetria |
| $C_{L,max}$ e arrasto pouco confiáveis | `k_clmax` conservador, buildup de arrasto, calibração em voo |
| Comparação injusta entre monoplano e biplano | Solver único em L1 para todas as topologias; teste de consistência de solver e V&V de biplano contra AVL no M2 |
| Falsos cortes por erro do estimador de $X_{np}$ | Janela alargada por `np_err_tol` no Estágio 1; corte estrito só no 2b; auditoria de falsos cortes |
| Fórmula de $X_{np}$ inválida para multiplanos | Backend VLM grosseiro obrigatório para multiplanos; $l_t$ definido do AC da asa ao AC da cauda |
| CG válido só na carga cheia | Load cases e envelope de CG; trim no CG mais dianteiro; lastro verifica envelope |
| Empuxo estático da APC distorcer $S_{TO}$ | Ancoragem antecipada em bancada estática ($J=0$) no M3 |
| Deslocamento de CG no Estágio 2b violar trem de pouso | Revalidação automática de `landing_gear` logo após o refinamento de CG |
| Queda de tensão da LiPo no cenário frio/denso | Modelagem de $R_{int}(T, SoC)$ em `battery.py` (com dado do fabricante ou `TODO_CONFIRMAR`) |
| Passo de quantização grosso reduzir diversidade do NSGA-II | Reparo de quantização; monitoramento de colisões e duplicatas em `diagnostics.py` |
| Rigidez estrutural estimada com erro $> 50\%$ | Aeroelasticidade como diagnóstico, reprova só com rigidez otimista, ensaio estático |
| Dependência circular $X_{np} \times$ bateria | Estimativa rápida no Estágio 1, refinamento com $X_{np}$ real no Estágio 2b |
| Restrições com escalas diferentes cegam o otimizador | Normalização obrigatória e teste automático de escala |
| `F` indefinido para candidatos cortados (NaN/inf) | `F_CUT` finito e documentado; fora de hipervolume e surrogate |
| Variáveis categóricas mal tratadas | API de variáveis mistas, laço externo ou enumeração interna; `encode` por propriedades físicas |
| Fórmula de pontuação com bug ou `eval` inseguro | Rulesets em Python versionados, testes *golden* |
| Falso negativo por piloto virtual mal ajustado | Ganhos derivados do modelo, reexecução com ganhos reduzidos, `controller_limited` |
| Rebote numérico do trem no JSBSim | Passo $1/240$–$1/400\text{ s}$ e teste de convergência |
| Convenção de eixos/inércia do JSBSim assumida errada | `TODO_CONFIRMAR` na versão fixada; teste de ida e volta |
| Overhead de Numba/multiprocessing no Windows | `cache=True`, aquecimento antes do pool, pool único, threads BLAS $= 1$ |
| Código gerado por IA com física errada | Testes de aceitação, V&V contra referência, revisão humana por módulo |
| `reference_dummy` confundido com validação | Marcação `synthetic`/`source`, regra explícita na seção 0 |
| Tempo de CPU maior que o previsto | Benchmark no M0, base aerodinâmica cacheada, laço barato em Numba, Morris/Sobol para reduzir variáveis, paralelismo |
| Surrogate enviesado ou desnecessário | Opcional (M6) condicionado ao benchmark; classificador separado, regressão só com pontos avaliados, treino por nível, comparação por hipervolume |
| Cache obsoleto após calibração | Hash por conteúdo de física, lockfile, catálogo e `k_factors`; dois níveis |
| Cache invalidado sem necessidade (commit, docs) | Hash por conteúdo apenas de arquivos de física |
| Regulamento muda de ano / edição-alvo não publicada | JSON e ruleset versionados por edição; base provisória marcada; confirmar a edição-alvo |
| Inversão de preferência entre estágios no $CV$ | Violações com teto `G_CLIP`, sentinela igual ao teto, sem *early-exit* intra-estágio; teste de propriedade com 2a/2b |
| Mutação de `design` quebrando hash de cache e *multiprocessing* | Modelos `frozen`, coleções imutáveis, estado resolvido em `EvalResult.resolved` |
| Restrição *soft* tratada como *hard* pelo NSGA-II | *Soft* fora de `G`; alerta em `warnings` $+$ penalidade aditiva opcional |
| Canto pessimista excessivamente conservador | MC reduzido com amostras comuns e quantil P$_q$ no laço; canto só como estresse |
| Cache devolvendo resultado de projeto ligeiramente diferente | Quantização antes da avaliação; hash e avaliação sobre o mesmo design |
| Cache invalidado por mudança de escala ou `G_CLIP` | Valores brutos no cache; normalização na leitura |
| `model_copy` sem validação e perda de `writeable=False` no *pickle* | `model_validate` após cada ajuste; reaplicação ao desserializar; testes dedicados |
| Mistura de saídas de fidelidades diferentes (surrogate/população) | Treino e uso por nível; `G` por nível; população reavaliada na troca de nível |
| Digital Twin que só ajusta ruído | Teste de recuperação sintética do calibrador; incerteza posterior reportada |

---

## 18. Itens em Aberto (a confirmar pela equipe)

1. Fórmula de pontuação de voo e condições de pontuação nula da edição vigente (para o ruleset e os testes *golden*).
2. Limites de pista, potência/corrente, dimensões e peso do regulamento.
3. Formato da missão (voltas, tempo, número de pernas, $N_{laps}$) e requisitos de pouso (distância, velocidade de aproximação).
4. Altitude, temperatura e UR típicas do local da competição.
5. Dados históricos de pesos e de voos de aeronaves anteriores (número $N_{hist}$ disponível, para calibrar `weight_sizing` e servir de referência).
6. Equipamentos disponíveis para ensaios (bancada de empuxo, pêndulo, Pitot, GPS, equipamento de ensaio estático de rigidez).
7. Faixas de trem de pouso e de CG/margem estática adotadas pela equipe, incluindo o envelope de SM nos load cases não nominais.
8. Hardware de CPU e sistema operacional (para dimensionar o paralelismo).
9. Dados reais de motor/hélice/bateria/servos/materiais a incluir no catálogo (arquivos de fabricante e versões).
10. Resultados do ensaio estático de rigidez ($EI$, $GJ$) de asa e tailboom, quando existirem.
11. **Edição-alvo da competição** (2026 ou 2027) e se o regulamento correspondente já foi publicado; enquanto não houver, o JSON da edição permanece provisório e o nome do ruleset deve refletir a edição-alvo.
12. Valores do "canto pessimista" ($C_{L,max}$, empuxo, $\mu$, tolerância de massa) para o teste de estresse.
13. **Decisão pós-M1:** modo A (carga paga como variável) ou modo B (carga paga como saída por bisseção sobre o laço barato).
14. Parâmetros do Monte Carlo reduzido: $N_{loop}$ e quantil $q$ (padrões provisórios 64 e P90).
15. $n_{max}$, fator de segurança alvo, taxa de afundamento de pouso e materiais admissíveis para `spar_sizing`.
16. Se o regulamento permite flaps/hipersustentadores e, se sim, limites de deflexão e dimensões.
17. `np_err_tol` (erro admissível do estimador de $X_{np}$) e amortecimentos mínimos dos modos dinâmicos (curto período, Dutch roll) e tempo mínimo para dobrar da espiral.
18. $Re_{min,valid}$ por perfil candidato (com fonte de validação) e fração de descarga utilizável da bateria.
19. Convenção de eixos, *structural frame* e sinal de $I_{xz}$ na versão do JSBSim fixada.
