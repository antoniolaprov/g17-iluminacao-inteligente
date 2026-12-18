# Iluminação pública inteligente do Recife · Grupo 17 · Guia de avaliação

**Avaliação de Machine Learning (Entregáveis CC) · Prof. Diego** · CESAR School

Este README é o guia para avaliar a solução. Ele segue a ordem dos **10 entregáveis de ML** e, para
cada um, diz o que foi feito, **onde ver funcionando** e **onde está no código**.

> **O problema:** uma luminária pública queimada deixa a rua escura até alguém reclamar. A solução
> prevê, para cada luminária, a **chance de ela falhar nos próximos 14 dias**, prioriza a manutenção
> pelo risco e pela segurança da via (CPTED) e ajusta a potência da luz sem passar dos pisos de
> segurança.
>
> **Os resultados do modelo principal são sobre dados simulados.** Como a proposta define (seção
> 7.g.7), o modelo é treinado e avaliado com um simulador de degradação de luminárias, e os dados reais
> da Emlurb (Prefeitura do Recife) servem para calibrar esse simulador.

**Nome da solução:** Iluminação Pública Inteligente do Recife (G17).

[Google Sites do projeto](https://sites.google.com/cesar.school/previluz-iluminacao-publica/home)

---

## Como rodar o sistema

> **O servidor na nuvem foi desligado em 17/12/2026, depois da avaliação.** De 11/12 a 17/12, a
> arquitetura completa ficou no ar numa máquina da DigitalOcean, com HTTPS. Agora ela roda no
> computador, com o **mesmo Docker Compose**. O código do deploy continua no repositório
> ([`docs/DEPLOY_NUVEM.md`](docs/DEPLOY_NUVEM.md)) para subir de novo quando for preciso.

**Sem instalar nada:** o README, os 4 [notebooks](#notebooks-o-raciocínio-por-trás-dos-números) (já
executados, com os gráficos) e o código abrem direto no GitHub.

**Para ver funcionando** (precisa do [Docker Desktop](https://www.docker.com/products/docker-desktop/)):

1. Abra o Docker Desktop e espere ele ficar pronto.
2. No Windows, dê dois cliques em **`INICIAR_DEMO.bat`**, na raiz do projeto. Ele pergunta se a placa
   ESP32 está ligada: sem a placa, responda **N**, e o computador simula o poste P01.
   Em outro sistema: `cd applications` e `docker compose --profile sim up -d --build`.
3. Para o Airflow, que é mais pesado (cerca de 3 GB na primeira vez):
   `cd applications` e `docker compose --profile airflow up -d --build`.

Na primeira vez, o Docker instala as bibliotecas e o simulador gera 900 dias de histórico, o que leva
cerca de 20 minutos. Depois, os serviços ficam nestes endereços:

| Serviço | Endereço | Login |
|---|---|---|
| **Dashboard do gestor** (Streamlit + mapa) | http://localhost:8501 | Sem login |
| **Dashboard da maquete** (MQTT em tempo real) | http://localhost:8000/maquete?broker=ws://localhost:9001 | Sem login |
| **API** (FastAPI, documentação interativa) | http://localhost:8000/docs | Sem login |
| **MLflow** (experimentos e métricas) | http://localhost:5000 | Sem login |
| **Airflow** (orquestração do pipeline) | http://localhost:8080 | Usuário `admin`; a senha aparece com `docker compose exec airflow cat standalone_admin_password.txt` |

**Com o sistema ligado:**

- o parque simulado avança **1 dia a cada 30 segundos**;
- a cada dia novo, o pipeline consome a telemetria, prevê a falha, prioriza e planeja a dimerização;
- o DAG `g17_falha_14d` roda a cada hora no Airflow;
- o poste P01 é a placa ESP32 da maquete (resposta **S** no `INICIAR_DEMO.bat`) ou, sem ela, um
  poste simulado.

### Como verificar cada requisito (checklist)

| # | Requisito | Abra | O que conferir |
|---|---|---|---|
| 1 | Dataset bootstrap + MQTT + persistência | **Dashboard da maquete** e aba **Operação** do painel | As mensagens MQTT chegando ao vivo e as 500 luminárias com dados (gravados no PostgreSQL) |
| 2 | Pipeline Airflow + EDA + preparação | **Airflow** → DAG `g17_falha_14d` → aba *Graph*; notebook [`03_falha_14d.ipynb`](applications/ml/notebooks/03_falha_14d.ipynb), seções 1 a 3 | As tarefas validar → prever → priorizar → dimerizar com execuções verdes, e a EDA e a limpeza no notebook |
| 3 | Baseline + MLflow | **MLflow** → experimento `falha_14d` → run `baseline_regressao_logistica` | Parâmetros, métricas (PR-AUC de validação e teste) e artefatos: curva ROC, matriz de confusão e modelo |
| 4 | ≥ 3 modelos + visualizações + análise crítica | **MLflow** → `falha_14d` → marque as runs e clique em **Compare**; notebook 03, seções 4, 5, 5.1 e 7 | Regressão logística, Random Forest, XGBoost e regras lado a lado; curvas PR e ROC, matriz de confusão e calibração |
| 5 | Otimização de hiperparâmetros | **MLflow** → `falha_14d` → runs `tuning_xgboost` e `tuning_random_forest` | Cada tentativa do Optuna, com os parâmetros testados e a PR-AUC média ± desvio |
| 6 | Validação cruzada + overfitting + generalização | Aba **Modelo** do painel ("Quão bom o modelo é de verdade?"); notebook 03, seções 6 e 10 | A validação walk-forward, a robustez e o resultado em 5 parques nunca vistos, comparado com o teto (oráculo) |
| 7 | Integração com dados novos | Painel: a **data de referência** muda a cada minuto; **API** → `GET /previsoes` → *Try it out* | Previsões novas a cada dia simulado que chega pelo MQTT |
| 8 | Docker Compose (um comando) | [`applications/docker-compose.yml`](applications/docker-compose.yml) | 14 serviços, que sobem com um único comando (o mesmo Compose rodou no servidor da nuvem de 11/12 a 17/12) |
| 9 | Dashboard integrado | **Painel** (7 abas) e **dashboard da maquete** | Indicadores, as inferências do modelo no mapa e na lista, e o monitoramento em execução |
| 10 | Apresentação completa | Esta página e a **Mostra TechDesign (12/12)** | A arquitetura de ponta a ponta, as decisões técnicas e as limitações (seções abaixo) |

### Arquitetura

```mermaid
flowchart LR
    subgraph Aquisição
        ESP[ESP32 da maquete<br/>poste P01] -->|MQTT g17/poste/+/telemetria| MQ
        SIMP[Simulador de postes<br/>P02..P10] -->|MQTT| MQ
        PARQ[Simulador do parque<br/>500 luminárias com degradação] -->|MQTT g17/luminaria/+/telemetria| MQ
    end
    MQ((Mosquitto<br/>broker MQTT)) --> ING[ingestor] --> PG[(PostgreSQL)]
    MQ --> COL[coletor] --> SQ[(SQLite da maquete)]
    PG --> AF[Airflow<br/>DAGs g17_falha_14d e treino]
    PG --> PIPE[pipeline em laço<br/>validar → prever → priorizar → dimerizar]
    AF --> ML[MLflow<br/>experimentos e modelos]
    PIPE --> PG
    PIPE -->|comando de potência| MQ
    PG --> API[FastAPI]
    API --> DASH[Dashboard do gestor<br/>Streamlit + mapa]
    MQ -->|WebSocket| DM[Dashboard da maquete]
```

Tudo sobe com **um comando** do Docker Compose (entregável 8).

---

## Roteiro rápido (cerca de 15 minutos)

1. **Painel** (5 min): passe pelas abas **Operação**, **Impacto**, **Luminária**, **Modelo** e
   **Dimerização**.
2. **MLflow** (4 min): no experimento `falha_14d`, marque as runs `xgboost`, `random_forest`,
   `baseline_regressao_logistica` e as regras, e clique em **Compare**.
3. **Airflow** (3 min): no DAG `g17_falha_14d`, veja o grafo e o histórico. O botão ▶ (*Trigger DAG*)
   roda o pipeline uma vez.
4. **Notebook** (3 min): o [`03_falha_14d.ipynb`](applications/ml/notebooks/03_falha_14d.ipynb) abre no
   GitHub com todos os gráficos, sem rodar nada.

---

## Notebooks (o raciocínio por trás dos números)

Os notebooks são o caderno de laboratório do projeto: código, gráficos e a explicação de cada decisão
no mesmo arquivo. **Todos estão salvos já executados**, então abrem no GitHub com os gráficos, sem
instalar nem rodar nada.

| Notebook | O que mostra | Entregáveis |
|---|---|---|
| ⭐ [`03_falha_14d.ipynb`](applications/ml/notebooks/03_falha_14d.ipynb) | **O modelo principal (falha em 14 dias), de ponta a ponta:** o parque simulado e a coerência com a Emlurb (1), a limpeza feita pelo Airflow (2), o que muda antes de uma falha (3), a divisão temporal e a comparação dos modelos (4), as curvas precisão × recall e de calibração (5), o baseline de regressão logística com a curva ROC e a matriz de confusão (5.1), a robustez a premissas diferentes (6), a leitura crítica (7), a prova de impacto da manutenção preditiva contra a reativa (8), a explicação de cada previsão (9) e o teto do problema, com o teste em 5 parques novos (10) | 2, 3, 4, 5 e 6 |
| [`01_exploracao.ipynb`](applications/ml/notebooks/01_exploracao.ipynb) | **EDA dos dados reais da Emlurb** (chamados de iluminação no Recife): limpeza e qualidade dos dados, chamados por mês e por bairro, tipo de lâmpada e percentual de LED, balanço das classes e a decisão do alvo | 2 |
| [`02_modelo.ipynb`](applications/ml/notebooks/02_modelo.ipynb) | **Resultados do modelo complementar** (chamados por bairro no mês seguinte): os 7 candidatos comparados, o erro na validação e no teste, a estabilidade temporal e o previsto × real por bairro | 4 e 6 |
| [`04_zonas_prioritarias.ipynb`](applications/ml/notebooks/04_zonas_prioritarias.ipynb) | **Perfis de demanda por bairro:** agrupamento (k-means, com a escolha de k) por quantidade de postes e de chamados, e a taxa por 1.000 postes, para priorizar regiões | Complementar |

---

## Os 10 entregáveis

### 1. Infraestrutura inicial: dataset bootstrap, MQTT e persistência

| | |
|---|---|
| **O que fizemos** | **Dataset bootstrap:** um simulador gera um parque de **500 luminárias com 900 dias de histórico**. Ele inclui tensão, corrente, ondulação (ripple), temperatura, horas de uso, ciclos, surtos e cintilação, com degradação física (L70, Arrhenius, falha do driver). A taxa de falha simulada é de **2,46% ao mês**, contra **2,39%** nos chamados reais da Emlurb. **Aquisição:** o simulador publica cada leitura por **MQTT** (`g17/luminaria/<id>/telemetria`), o `ingestor` recebe e **persiste no PostgreSQL**. **Sistema embarcado físico:** o ESP32 da maquete publica em `g17/poste/<id>/telemetria`, e o `coletor` grava em SQLite |
| **Ver funcionando** | Dashboard da maquete (mensagens MQTT chegando ao vivo) e aba **Operação** do painel |
| **Código** | [`simulador/parque.py`](applications/simulador/parque.py), [`premissas_parque.json`](applications/simulador/premissas_parque.json), [`backend/ingestor_parque.py`](applications/backend/ingestor_parque.py), [`backend/coletor.py`](applications/backend/coletor.py), firmware [`sketch.ino`](esp32-esp8266/poste_g17/sketch.ino) |
| **Decisões** | **Simulador:** a proposta pede telemetria elétrica e térmica, que não existe em dados abertos; as premissas e fontes estão em [`docs/PREMISSAS_SIMULADOR.md`](docs/PREMISSAS_SIMULADOR.md). **PostgreSQL:** guarda o volume do parque (mais de 1 milhão de leituras) e é consultado pelo pipeline e pela API |

### 2. Pipeline de dados com Airflow + EDA + preparação

| | |
|---|---|
| **O que fizemos** | **3 DAGs:** `g17_falha_14d` (horário: validar → prever → priorizar → dimerizar), `g17_falha_14d_treino` (semanal: garantir histórico → treinar → rodar pipeline) e `g17_risco_bairro` (modelo complementar com dados reais). **Preparação:** remove duplicatas; troca leituras impossíveis (ex.: temperatura de −40 °C, tensão 0) por ausente; preenche lacunas curtas (até 2 leituras) com a última leitura válida da mesma luminária e descarta o resto; gera um relatório de qualidade. Depois constrói **28 atributos** usando só o passado (janelas de 7, 30 e 90 dias), com o mês codificado em seno/cosseno (encoding cíclico) e padronização (`StandardScaler`) no modelo linear |
| **Ver funcionando** | **Airflow:** grafo e histórico de execuções dos DAGs |
| **EDA** | [`03_falha_14d.ipynb`](applications/ml/notebooks/03_falha_14d.ipynb), seções 1 a 3 (coerência com a Emlurb, limpeza, atributos e rótulo); [`01_exploracao.ipynb`](applications/ml/notebooks/01_exploracao.ipynb) (EDA dos chamados reais: limpeza, nulos, encoding, sazonalidade) |
| **Código** | [`ml/dags/falha_dag.py`](applications/ml/dags/falha_dag.py), [`ml/src/parque_features.py`](applications/ml/src/parque_features.py) (`limpar_telemetria`, `construir_features`) |
| **Decisões** | **Atributos só com o passado:** evita vazamento do futuro. **Encoding cíclico do mês:** dezembro fica perto de janeiro. **Árvores sem padronização:** não precisam; ela só entra no modelo linear |

### 3. Modelo baseline + MLflow

| | |
|---|---|
| **O que fizemos** | **4 baselines:** **regressão logística** (padronizada, com peso para a classe rara), duas regras simples da proposta (maior horas de uso = maior risco; maior temperatura em 7 dias = maior risco) e um classificador aleatório estratificado. A logística tem PR-AUC de **0,053 na validação** e **0,069 no teste** |
| **Ver funcionando** | MLflow → `falha_14d` → run `baseline_regressao_logistica`: parâmetros, métricas e artefatos (curva ROC, matriz de confusão e o modelo salvo) |
| **Código** | [`ml/src/baseline_logistico.py`](applications/ml/src/baseline_logistico.py), regras em [`ml/src/treinar_falha.py`](applications/ml/src/treinar_falha.py) |
| **Decisões** | **Regressão logística:** é o classificador mais simples que devolve probabilidade e é interpretável (um coeficiente por atributo). **Regras:** mostram se o ML ganha de um critério que um gestor usaria sem modelo. **Aleatório:** é o piso, e a PR-AUC dele é igual à taxa de falhas (1,1%) |

### 4. Comparação de ≥ 3 modelos + visualizações + análise crítica

Todos foram comparados na **mesma divisão temporal**:

| Modelo | PR-AUC validação | PR-AUC teste | ROC-AUC teste | precision@10 teste | Brier teste |
|---|---|---|---|---|---|
| **XGBoost calibrado (escolhido)** | **0,0725** | 0,060 | 0,77 | **0,097** | **0,011** |
| XGBoost (sem calibrar) | 0,069 | **0,073** | 0,77 | 0,080 | 0,186 |
| Random Forest | 0,067 | 0,059 | 0,77 | 0,072 | 0,188 |
| Regressão logística | 0,053 | 0,069 | 0,77 | 0,078 | 0,195 |
| Regra: horas acumuladas | 0,033 | 0,020 | 0,64 | 0,038 | 0,046 |
| Regra: temperatura 7 dias | 0,013 | 0,016 | 0,59 | 0,018 | 0,214 |
| Aleatório estratificado | 0,011 | 0,011 | 0,50 | 0,015 | 0,023 |

| | |
|---|---|
| **Visualizações** | **Notebook 03:** curvas precisão × recall, **curva ROC**, **matriz de confusão**, curva de calibração, importância dos atributos, robustez e explicação SHAP de cada previsão. **Dashboard:** aba **Modelo** |
| **Análise crítica** | **Escolha:** o XGBoost calibrado foi escolhido pela **validação**, e o teste ficou fora da escolha. **A logística chega perto no teste** (0,069): boa parte do sinal está nos atributos construídos (horas de uso, ripple, cintilação, Arrhenius). Mesmo assim, o XGBoost é mais estável entre os períodos e acerta mais nas 10 inspeções diárias. **A calibração custa um pouco de PR-AUC** (0,073 → 0,060), mas deixa a probabilidade confiável (Brier 0,011). **Por que a PR-AUC parece baixa:** a falha é rara (1,1%), e o modelo é **5 a 6,6 vezes melhor que o acaso** (calibrado e sem calibrar). O notebook mede também o **teto do problema** (entregável 6) |
| **Código** | [`03_falha_14d.ipynb`](applications/ml/notebooks/03_falha_14d.ipynb) (seções 4, 5, 5.1 e 7) |
| **Complementar** | Modelo de risco por bairro com dados **reais** da Emlurb: 7 candidatos de regressão (Poisson GLM escolhido: MAE 8,07 contra 9,21 da regra; R² 0,89), com resíduos e real × previsto em [`02_modelo.ipynb`](applications/ml/notebooks/02_modelo.ipynb) |

### 5. Otimização de hiperparâmetros

| | |
|---|---|
| **O que fizemos** | **Optuna** (otimização bayesiana, amostrador TPE) para Random Forest e XGBoost, maximizando a **PR-AUC média em validação walk-forward de 5 dobras** |
| **Parâmetros avaliados** | **XGBoost:** `n_estimators` (100–500), `max_depth` (2–7), `learning_rate` (0,01–0,2, log), `subsample`, `colsample_bytree`, `min_child_weight` e `reg_lambda`. **Random Forest:** `n_estimators` (100–300), `max_depth` (4–12), `min_samples_leaf` (5–60) e `max_features` |
| **Ver funcionando** | MLflow → `falha_14d`: cada tentativa é uma run filha (`tuning_xgboost`, `tuning_random_forest`), com os parâmetros e a PR-AUC média ± desvio das dobras |
| **Código** | [`ml/src/treinar_falha.py`](applications/ml/src/treinar_falha.py) (`espaco`, `otimizar`) |
| **Decisões** | **Optuna em vez de Grid Search:** o espaço tem 7 dimensões contínuas, e a busca bayesiana encontra boas regiões com poucas tentativas (cada uma treina 5 modelos em ~1 milhão de linhas). **Complementar:** o modelo de bairro usa **Grid Search** (33 combinações, também no MLflow) |

### 6. Validação cruzada, estabilidade, overfitting e generalização

| | |
|---|---|
| **Validação cruzada** | **Walk-forward com 5 dobras** (k-fold temporal): cada dobra treina no passado e valida no futuro, com **intervalo de 14 dias** entre treino e validação. A divisão final é 70/15/15 por data, também com intervalos de 14 dias |
| **Por que não k-fold embaralhado** | Os dados são séries temporais e o rótulo olha 14 dias à frente. Embaralhar colocaria o futuro no treino (vazamento) e inflaria as métricas |
| **Estabilidade** | Desvio da PR-AUC entre as dobras registrado no MLflow. Em 6 treinos feitos ao longo do projeto, a PR-AUC de teste variou de 0,045 a 0,098, sempre acima dos baselines |
| **Overfitting** | Validação × teste próximos no XGBoost (0,069 × 0,073), enquanto a logística oscila mais (0,053 × 0,069). Treino com amostragem de negativos e calibração feita em dados que o modelo não viu |
| **Generalização** | **5 parques simulados que o modelo nunca viu:** PR-AUC de 0,052 ± 0,011, contra 0,077 de um **oráculo** que conhece o risco verdadeiro. O modelo alcança **62% do ganho possível** sobre o acaso. **Robustez** com premissas alteradas (noites mais quentes, surtos em dobro, lote mais irregular): PR-AUC de 0,036 a 0,071, mantendo 62% a 67% do teto |
| **Ver funcionando** | Aba **Modelo** do painel: "Quão bom o modelo é de verdade?" |
| **Código** | [`ml/src/treinar_falha.py`](applications/ml/src/treinar_falha.py) (`folds_walk_forward`, `dividir`, `robustez`), [`ml/src/avaliar_generalizacao.py`](applications/ml/src/avaliar_generalizacao.py) |

### 7. Integração do modelo ao pipeline (dados novos → inferência)

| | |
|---|---|
| **O que fizemos** | **A cada dia novo** que chega pelo MQTT, o serviço `pipeline`, e também o DAG horário do Airflow: valida a telemetria, calcula os atributos, **prevê a chance de falha das 500 luminárias com o modelo validado**, prioriza com o CPTED, planeja a dimerização e **publica o comando de potência** de volta aos postes pelo MQTT (`g17/poste/<id>/comando`). **Na maquete:** o detector de anomalias (LOF) pontua a telemetria nova dos postes, e o modelo de rota prevê para qual lado da rua em Y o pedestre vai |
| **Ver funcionando** | **Dashboard:** a data de referência e as previsões mudam a cada minuto. **API:** `/previsoes`, `/prioridades`, `/dimerizacao`, `/luminarias/L106/explicacao` |
| **Código** | [`ml/src/pipeline_parque.py`](applications/ml/src/pipeline_parque.py), [`ml/src/anomalia_telemetria.py`](applications/ml/src/anomalia_telemetria.py), [`ml/src/prever_rota.py`](applications/ml/src/prever_rota.py) |
| **Evidência** | Log do servidor na nuvem (11/12): `[prever] 498 luminárias pontuadas, 6 acima do limiar 0.056` e `[dimerizar] 6000 comandos, 0 violações (APROVADO); economia 27.24%` |

### 8. Conteinerização com Docker Compose (um comando)

| | |
|---|---|
| **O que fizemos** | **14 serviços num único `docker-compose.yml`:** Mosquitto (broker MQTT), PostgreSQL, Airflow, MLflow, API (FastAPI), dashboard (Streamlit), simulador do parque, ingestor, coletor, pipeline, anomalias, rota, simulador de postes e um Caddy (HTTPS, só no deploy) |
| **Um comando** | `cd applications`, depois `docker compose --profile sim --profile airflow up -d --build`. No Windows, dois cliques em `INICIAR_DEMO.bat` |
| **Deploy** | O mesmo Compose rodou num servidor da nuvem de 11/12 a 17/12/2026 (desligado depois da avaliação), com o ajuste [`docker-compose.nuvem.yml`](applications/docker-compose.nuvem.yml) e o instalador [`deploy/instalar_servidor.sh`](applications/deploy/instalar_servidor.sh). Guia em [`docs/DEPLOY_NUVEM.md`](docs/DEPLOY_NUVEM.md) |
| **Código** | [`applications/docker-compose.yml`](applications/docker-compose.yml), [`applications/Dockerfile`](applications/Dockerfile), [`applications/airflow/Dockerfile`](applications/airflow/Dockerfile) |

### 9. Dashboard integrado

| | |
|---|---|
| **Dashboard do gestor** (consome a **API**) | **Indicadores:** apagadas, cintilando, acima do limiar e economia de energia. **Inferências:** chance de falha em 14 dias de cada luminária no mapa e na lista de manutenção, com a explicação de cada previsão. **Monitoramento em execução:** data de referência do pipeline, alertas, checagem dos pisos de dimerização (0 violações) e métricas do modelo |
| **As 7 abas** | **Operação** (mapa + manutenção prioritária), **Impacto** (manutenção preditiva × reativa), **Luminária** (histórico + SHAP), **Dimerização**, **Modelo**, **CPTED** e **Zonas** |
| **Dashboard da maquete** (consome o **MQTT** por WebSocket) | Telemetria dos postes em tempo real, estado (online/offline), envio de comando de potência e eventos de pedestre |
| **Código** | [`dashboard_gestor/app.py`](applications/dashboard_gestor/app.py), [`dashboard/index.html`](applications/dashboard/index.html), [`ml/src/api.py`](applications/ml/src/api.py) |

### 10. Apresentação da solução completa

O funcionamento integrado é mostrado ao vivo na **Mostra TechDesign (12/12)**: a placa ESP32 publica
por MQTT, o pipeline consome e prevê, e o dashboard mostra o resultado. Fora da Mostra, toda a
arquitetura sobe no computador (seção "Como rodar o sistema").

**Principais decisões técnicas:**

| Decisão | Justificativa |
|---|---|
| Classificação binária "falha em 14 dias" | É o horizonte de uma quinzena de manutenção, e a equipe consegue agir antes de a luz apagar |
| Treinar com simulador calibrado | Não há telemetria elétrica pública. O simulador reproduz a taxa (2,46% × 2,39%) e a sazonalidade reais da Emlurb |
| PR-AUC como métrica principal | A falha é rara (1,1%), e a acurácia seria 99% prevendo "nunca falha" |
| Probabilidade calibrada | O gestor precisa de uma chance confiável para priorizar |
| Prioridade = 50% risco + 50% CPTED | Uma rua perigosa e escura tem prioridade (pesos AHP, CR = 0,008) |
| Dimerização com piso de segurança | Potência final = máximo(desejada; piso CPTED; piso ABNT). O teste automático exige **0% de violações** |

**Resultado da proposta (na simulação):** com 10 trocas preventivas por quinzena guiadas pelo modelo,
**−51% de noites de luminária apagada** em relação à manutenção reativa. As mesmas 10 trocas ao acaso
dão −18%. Se 3 em cada 10 trocas não resolverem, o resultado é −41% contra −14%. A dimerização economiza
**27% de energia por noite** com 0 violações.

---

## Limitações (discutidas pelo grupo)

- **Dados simulados:** o modelo aprende os mecanismos que o grupo escreveu no simulador. Para reduzir o
  risco de ele só "decorar as regras", a falha tem fatores latentes e ruído, e o modelo é testado em
  parques e premissas que nunca viu. O desempenho real depende de telemetria real.
- **Ganho pequeno sobre o modelo linear:** a regressão logística fica perto do XGBoost no teste.
- **CPTED estimado:** não há dados abertos de fluxo de pedestres por rua, e os pesos AHP são uma
  proposta inicial do grupo.
- **Coordenadas aproximadas** das luminárias, em volta dos bairros reais.
- **Economia de energia calculada** pelo plano de dimerização, não medida num medidor.
- **No servidor, o P01 é simulado:** a placa física aparece na apresentação.

---

## Qualidade e reprodutibilidade

- **97 testes automáticos** ([`applications/tests/`](applications/tests/)), incluindo o teste de
  segurança da dimerização. Eles rodam no **GitHub Actions** a cada push (aba *Actions*).
- **Rodar os testes:** `cd applications`, depois
  `docker compose run --rm --no-deps api python -m pytest tests -q`.
- **Rodar tudo no próprio computador** (Docker Desktop): `INICIAR_DEMO.bat`, ou o comando do
  entregável 8. Endereços: painel em http://localhost:8501, API em http://localhost:8000/docs, MLflow
  em http://localhost:5000 e Airflow em http://localhost:8080.

### Como compilar e executar localmente

**Central em Docker, sem a maquete.** Instale o Git e o Docker Desktop com o Docker Compose v2.
Abra o Docker Desktop e aguarde o motor iniciar. No Windows, abra o PowerShell na pasta onde quer
baixar o projeto e execute os dois comandos abaixo. Se já tiver o repositório, abra o PowerShell na
raiz dele e pule para `docker compose version`.

```powershell
git clone https://github.com/antoniolaprov/g17-iluminacao-inteligente.git
Set-Location g17-iluminacao-inteligente
docker compose version
Set-Location applications
$env:SIM_INCLUIR_P01 = '1'
docker compose --profile sim up -d --build
docker compose --profile sim ps
```

O `--build` monta as imagens locais. Na primeira execução, aguarde também a geração do histórico
simulado. Confira se a [API responde em `/saude`](http://localhost:8000/saude), se há dados no
[painel do gestor](http://localhost:8501) e se chegam leituras do P01 no
[dashboard da maquete simulada](http://localhost:8000/maquete?broker=ws://localhost:9001).
Se os painéis ainda estiverem vazios, acompanhe `docker compose logs --tail 50 parque pipeline`.
Para incluir o Airflow, execute `docker compose --profile airflow up -d --build` em `applications/`
e abra [o painel do Airflow](http://localhost:8080). Para desligar os serviços, execute
`docker compose --profile sim --profile airflow down` dentro de `applications/`.
No Windows também é possível executar `INICIAR_DEMO.bat`, responder **N** para simular o P01
e depois executar `PARAR_DEMO.bat` para encerrar.

**Firmware do ESP32.** Para compilar e rodar sem a placa, crie um projeto ESP32 no Wokwi,
copie `sketch.ino`, `diagram.json` e `libraries.txt` de `esp32-esp8266/poste_g17/` e clique em
**Start Simulation**. Mantenha `SIMULACAO` em `1` e acompanhe o Serial Monitor.

Para a placa física, crie um projeto **Arduino** no PlatformIO com a placa
**DOIT ESP32 DEVKIT V1** (`esp32doit-devkit-v1`). Copie o sketch para `src/sketch.ino`,
retire o `src/main.cpp` de exemplo e acrescente `lib_deps = knolleary/PubSubClient` e
`monitor_speed = 115200` à seção `[env:esp32doit-devkit-v1]` do `platformio.ini`.
Na cópia local do sketch, ajuste `SIMULACAO` para `0` e configure o Wi-Fi. Conecte a placa
por USB e use **Build** para compilar, **Upload** para gravar e **Serial Monitor** para conferir
a inicialização. Mantenha as credenciais fora do Git. Para os detalhes de montagem e testes,
consulte a [visão geral do projeto](docs/VISAO_GERAL.md#6-como-rodar-no-simulador-wokwi).
Para conectar a placa física à central local, siga o [guia da ponte MQTT](applications/README.md#ligar-o-poste-físico-esp32-no-mosquitto-local).

## Mais documentos

| Documento | Para quê |
|---|---|
| [`docs/VISAO_GERAL.md`](docs/VISAO_GERAL.md) | Visão geral do projeto: maquete, firmware, hardware, Wokwi e status (Sistemas Embarcados) |
| [`docs/ALINHAMENTO_PROPOSTA.md`](docs/ALINHAMENTO_PROPOSTA.md) | Proposta × entrega, item por item, com as divergências justificadas |
| [`docs/AUDITORIA_ML.md`](docs/AUDITORIA_ML.md) | Rubrica de ML × entrega |
| [`docs/PREMISSAS_SIMULADOR.md`](docs/PREMISSAS_SIMULADOR.md) | Premissas, fontes e calibração do simulador |
| [`applications/ml/README.md`](applications/ml/README.md) | Detalhes técnicos de todos os modelos |
| [`applications/README.md`](applications/README.md) | Como rodar cada serviço |

## Uso de inteligência artificial

Declaração exigida pelo edital: parte do código, dos testes e da documentação foi feita com o apoio do
assistente **Claude Code** (Anthropic). Os commits feitos com esse apoio terminam com a linha
`Co-Authored-By: Claude ...`. As decisões de projeto e os resultados foram conferidos pelo grupo. No
relatório CSBC, a IA foi usada apenas para revisão de texto. A declaração completa está em
[`docs/VISAO_GERAL.md`](docs/VISAO_GERAL.md#uso-de-inteligência-artificial).

O Codex (OpenAI) auxiliou na revisão deste README e na documentação das instruções de compilação e execução.

## Equipe

Antônio Augusto, Bruno Mayer, Felipe Andrade, Henrique Figueredo, Luiz Claudio Pinheiro e Miguel Becker.

| Integrante | GitHub |
|---|---|
| Antônio Augusto | [@antoniolaprov](https://github.com/antoniolaprov) |
| Bruno Mayer | [@BrunoBMayer](https://github.com/BrunoBMayer) |
| Felipe Andrade | [@felipeandrader](https://github.com/felipeandrader) |
| Henrique Figueredo | [@fthenri](https://github.com/fthenri) |
| Luiz Claudio Pinheiro | [@Claudi01](https://github.com/Claudi01) |
| Miguel Becker | [@BeckerMein](https://github.com/BeckerMein) |
