# O que falta para terminar o projeto (Grupo 17)

> **Lista única e atual** do que ainda precisa ser feito, com critério de pronto. Atualizada em
> **09/12/2026**. Prazos: **03/12, 23h59** (relatório CSBC em PDF + link do GitHub no Classroom) e
> **12/12** (apresentação ao vivo na Mostra TechDesign).
>
> O resto do projeto (firmware, maquete, central, modelos, pipeline, painéis, Docker, testes) **está
> pronto e testado**: veja a seção "Já está pronto" no fim. Não refaça o que já funciona.

---

## Como usar este arquivo com o Claude (ou outra IA)

1. `git pull` na branch **`fase2-central-ml`**.
2. Escolha uma tarefa pelo número e peça: *"Faça a tarefa T4 do docs/O_QUE_FALTA.md"*.
3. Legenda de quem faz:
   - 🤖 **o Claude consegue fazer sozinho** (código, documentação, notebooks);
   - 🤝 **o Claude ajuda, mas uma pessoa decide ou executa uma parte** (decisão do grupo, print, conta);
   - 👤 **só uma pessoa** (placa física, texto do relatório, conversa com os professores).
   - Status: ⬜ não começada · 🟡 parcial (o que falta está escrito na tarefa) · ✅ feita.
4. Regras para a IA (estão também no `CLAUDE.md`):
   - responder em português, em passos pequenos;
   - rodar os testes antes de commitar mudança em Python:
     `cd applications` e depois `docker compose run --rm --no-deps api python -m pytest tests -q`;
   - **quem fez a tarefa commita com a própria conta**, com a linha de coautoria da IA no fim da mensagem;
   - **no mesmo commit, marcar a tarefa como feita aqui** (troque ⬜ por ✅ e escreva a data e quem fez);
   - **não escrever o texto do relatório** (o edital só permite IA para revisão).

---

## Prioridade 1: antes de 03/12 (entrega)

### ⬜ T1 · Relatório CSBC 👤 (com revisão 🤝)
- **O que é:** relatório no template da SBC (CSBC) com introdução, metodologia, resultados e os códigos
  em apêndice, mais a **declaração de uso de IA**. Vale 20 pontos.
- **Quem escreve:** o grupo. A IA só pode **revisar o texto, conferir números e explicar conceitos**.
- **Onde estão os fatos para citar:**
  - [`CONTEXTO_PARA_IA.md`](CONTEXTO_PARA_IA.md), seções 4, 8 e 10.0;
  - [`ALINHAMENTO_PROPOSTA.md`](ALINHAMENTO_PROPOSTA.md), com a tabela de verificação;
  - [`PREMISSAS_SIMULADOR.md`](PREMISSAS_SIMULADOR.md);
  - o notebook `applications/ml/notebooks/03_falha_14d.ipynb`.
- **Material novo para os resultados (28/11):** a aba **Impacto** do painel e a T21 mostram que a
  manutenção guiada pelo modelo reduz **50% das noites de rua escura**, contra 18% com o mesmo esforço
  ao acaso (41% contra 14% se 3 em cada 10 trocas não resolverem). É a resposta direta à hipótese de sucesso da proposta. A T22 explica o motivo de cada
  previsão. As figuras estão em `docs/figuras/manutencao/`.
- **Cuidados:**
  - Os resultados do modelo de falha são sobre **dados simulados** (proposta, g.5).
  - Mostre a PR-AUC de **validação e de teste**. Em 6 treinos ela variou de 0,045 a 0,098 (o teste anda no
    tempo conforme o banco cresce); o modelo atual, de 09/12, tem 0,060 no teste (0,073 sem calibrar).
  - Mostre o **teto** (T24): nem um oráculo passa de 0,077; o modelo alcança 62% do ganho possível em 5
    parques novos e mantém 62% a 67% nos cenários de robustez.
- **Pronto quando:** `docs/Projeto_Embarcados_Grupo17.pdf` estiver commitado e enviado no Classroom com
  o link do GitHub.

### 🟡 T2 · Prints e figuras para o relatório 🤝
> **28/11:** já existem os prints dos painéis: `docs/figuras/t8/` (revisão de UX do Luiz) e
> `docs/figuras/manutencao/` (abas Impacto e "Por que este risco"). **Faltam:** os prints do Airflow
> (DAGs verdes), do MLflow (`falha_14d`) e do Swagger da API (`/docs`).
- **O que fazer:**
  1. Suba tudo com `INICIAR_DEMO.bat` (responda N se a maquete não estiver por perto).
  2. No Airflow (http://localhost:8080; a senha sai de
     `docker compose exec airflow cat standalone_admin_password.txt`), **despause** os DAGs
     `g17_falha_14d` e `g17_falha_14d_treino` e dispare os três DAGs `g17_*`. Eles foram pausados de
     propósito em 26/11, para os modelos não mudarem sozinhos durante a noite.
  3. Tire os prints e salve em `docs/figuras/`:
     - **Airflow:** os 3 DAGs verdes, na visão Grid;
     - **MLflow** (http://localhost:5000): o experimento `falha_14d`, com a comparação e as tentativas do
       Optuna, e o modelo registrado;
     - **Swagger da API:** http://localhost:8000/docs;
     - **Painel do gestor** (http://localhost:8501): as abas mapa, modelo, CPTED e dimerização;
     - **Dashboard da maquete:** `applications/dashboard/index.html?broker=ws://localhost:9001`, com o
       P01 selecionado (cascata em Y, risco, anomalia) e o P06 em alerta de anomalia.
  4. Se precisar, exporte as figuras do notebook 03.
- **Quem faz:** o Claude pode abrir as páginas e tirar os prints, se tiver o navegador integrado; se
  não tiver, uma pessoa tira.
- **Pronto quando:** as figuras estiverem em `docs/figuras/` com nomes claros (`airflow_dags.png`,
  `mlflow_falha_14d.png`...).

### 🟡 T3 · Esquemático e fotos atualizados (`/schematics`) 🤝
> **27/11 (Antônio + Claude):** feitos os itens 2 e 4 abaixo: o `schematics/README.md` foi reescrito
> para a v3.0 e foi criado o diagrama de ligações `schematics/ligacoes-v3.png`. O print antigo do Wokwi
> ficou marcado como histórico. **Falta:** as fotos (item 3, só uma pessoa) e, se quiserem, o print novo do Wokwi (item 1).
- **Problema:** `schematics/esquematico-wokwi.png` e `schematics/README.md` são de **19/11**, de antes do
  firmware v3.0. Eles não mostram os 3 postes em pinos separados (D18, D22, D23) nem o segundo
  ultrassônico (S2 em D2/D4). O `diagram.json` já está atualizado. Uma pasta fraca tira nota.
- **O que fazer:**
  1. 🤝 Abrir o `esp32-esp8266/poste_g17/diagram.json` no Wokwi e salvar o print novo do circuito.
  2. 🤖 Reescrever o `schematics/README.md` com a tabela de pinos da v3.0 (seção 6 do contexto).
  3. 👤 Tirar fotos da maquete montada, na faculdade, e commitar em `schematics/fotos/`.
  4. 🤖 Gerar um diagrama de ligações da v3.0 a partir do mapa de pinos (✅ `schematics/ligacoes-v3.png`).
- **Pronto quando:** o esquemático, o README e as fotos batem com a montagem atual.

### ✅ T4 · Declaração de uso de IA no README 🤖 (o grupo confere)
> **27/11 (Antônio + Claude):** a seção "Uso de inteligência artificial" foi criada no `README.md`.
> Quem usou outra IA (ChatGPT etc.) deve acrescentar lá.
- **O que fazer:** criar uma seção "Uso de IA" no `README.md`, dizendo:
  - onde a IA foi usada: código, documentação e revisão, com o Claude Code;
  - que os commits com IA têm a linha de coautoria;
  - que o relatório só teve revisão de texto.
- **Pronto quando:** a seção existe e o grupo confirmou que está correta.

### 🟡 T5 · Decisões que são do grupo 🤝
O Claude explica as opções, **o grupo decide** e depois o Claude ajusta o código, a documentação e os testes.
- **T5a, matriz AHP do score CPTED:** em `applications/ml/src/cpted.py` (`MATRIZ_AHP` e
  `JUSTIFICATIVAS`). A proposta (g.4) pede que o grupo justifique cada comparação. Responsável pela
  frente: **Henrique**.
  - **27/11 (Miguel Becker + Codex):** a validação rejeita matrizes fora da escala de Saaty, com
    dimensões incorretas ou comparações sem reciprocidade. A matriz atual tem CR de 0,0079.
  - **Pronto quando:** a matriz foi revisada, CR < 0,10 e o teste `tests/test_cpted.py` passa.
- **T5b, premissas do simulador:** revisar `docs/PREMISSAS_SIMULADOR.md` e `simulador/premissas_parque.json`
  (as linhas marcadas como "premissa"). Se algum valor mudar, gerar o parque de novo e retreinar.
  - **27/11 (Miguel Becker + Codex):** nomes de premissas inválidos e parques abaixo da capacidade
    mínima por bairro são rejeitados. Os valores atuais seguem para revisão do grupo.
- **T5c, risco por bairro, contagem ou taxa** (ML-06 da auditoria): o padrão é `contagem` em
  `applications/ml/config.json`.
  - **27/11 (Miguel Becker + Codex):** se a API falhar durante a consulta dos postes, todo o lote
    usa o CSV local. O critério atual continua em contagem, à espera da decisão do grupo.

### ⬜ T6 · Commits de todos os integrantes 👤
- **Situação em 03/12:** têm commits **Antônio, Miguel, Felipe, Luiz Claudio e Henrique (`fthenri2`)**. **Arthur e
  Bruno ainda não têm nenhum.** A nota avalia "commits colaborativos".
- **O que fazer:** cada um pega pelo menos uma tarefa desta lista e commita com a **própria conta**.
  Sugestão, pelas frentes da proposta:

  | Pessoa | Frente na proposta | Tarefas sugeridas |
  |---|---|---|
  | Arthur Sales | UX/UI e Dashboard | T8 |
  | Bruno Mayer | Backend e Integração | T9, T17 |
  | Luiz Claudio Pinheiro | DevOps, Testes e Validação | T2, T18 |
  | Miguel Becker | IA / MLOps | T5b, T15 |
  | Henrique Figueredo | CPTED e Eficiência Energética | T5a |
  | Felipe Andrade | Gestão e documentação | T1 (coordenação), T4 |
  | Antônio Augusto | IoT e Engenharia de Dados | T3, T10, T11, T12 |
- **Pronto quando:** todos os 7 aparecem em `git shortlog -sn --all`.

### ✅ T7 · Juntar a `fase2-central-ml` na `main` 🤝
> A primeira integração foi feita no [PR #1](https://github.com/antoniolaprov/g17-iluminacao-inteligente/pull/1).
> As integrações seguintes passam por revisão e CI, preservando os commits individuais do grupo.
- A `main` é a branch padrão que os professores abrem. Para novas entregas, confira a
  [comparação entre as branches](https://github.com/antoniolaprov/g17-iluminacao-inteligente/compare/main...fase2-central-ml).

### ✅ T8 · Revisão de UX dos painéis 🤝 (Arthur)
> **27/11/2026 (Luiz Claudio):** concluída. Gestor com operação primeiro, filtros e indicadores
> coerentes, legenda completa e navegação reorganizada. Maquete com comandos antes dos gráficos,
> destino/retorno de envio, estados de desconexão e foco de teclado preservado. Revisão em desktop
> e celulares de 390/320 px; **37 testes aprovados**, incluindo cinco regressões de UX.
> Lista de ajustes, origem dos cenários e capturas posteriores: [REVISAO_UX.md](REVISAO_UX.md).
> Capturas dos painéis da T2 obtidas em ambiente local isolado; a T2 completa e os testes físicos
> permanecem pendentes conforme o backlog.
- **O que fazer:** revisar o painel do gestor (`applications/dashboard_gestor/app.py`) e o dashboard da
  maquete com o olhar de usuário:
  - legenda do mapa, textos, ordem das abas;
  - o que o gestor vê primeiro;
  - funcionamento em tela menor.
- **Quem faz:** o Claude implementa os ajustes que a pessoa pedir.
- **Pronto quando:** a lista de ajustes foi feita e os prints da T2 foram tirados depois dela.

### ✅ T9 · README final 🤖
> **27/11 (Antônio + Claude):** o README ganhou no topo um resumo, o "como rodar em dois cliques", o
> print do painel do gestor, a tabela de documentação e a declaração de uso de IA, além do link para o
> esquemático. Quando a T2 tiver os prints novos, vale trocar ou acrescentar imagens.
- **O que fazer:** revisar o `README.md` da raiz como porta de entrada:
  - o que é o projeto;
  - as duas frentes (maquete e plataforma);
  - como rodar em dois cliques;
  - prints (os da T2);
  - status e equipe.
- **Pronto quando:** alguém de fora consegue entender e rodar o projeto só com o README.

---

## Prioridade 2: até 12/12 (demonstração), quase tudo com a placa

### ⬜ T10 · Placa na central local, pela ponte (A5) 👤 + 🤖
1. Ligue a maquete no Wi-Fi.
2. Rode o `INICIAR_DEMO.bat` respondendo **S**. Ele liga o Mosquitto com a ponte para o HiveMQ e não sobe
   o P01 simulado.
3. Confira:
   - o P01 aparece no dashboard (broker local);
   - o coletor grava (`docker compose logs -f coletor`);
   - um comando enviado pelo dashboard chega na placa.
- **Pronto quando:** a demo inteira funciona com a placa usando só a central local.

### ⬜ T11 · Travessias reais e modelo de rota com a placa (F4 e F10) 👤 + 🤖
1. Com a placa ligada (T10), passe o boneco ~10 min pela rua em Y, de um jeito consistente por lado da rua.
2. Rode `docker compose run --rm --no-deps rota python ml/src/prever_rota.py treinar` e confira as
   métricas `teste_reais_*`.
3. Confira a telemetria mostrando `rota_fonte=modelo`.
- **Pronto quando:** as linhas com `origem` vazia aparecem na tabela `travessia` e o dashboard mostra
  "O modelo de ML previu o caminho".

### ⬜ T12 · Dimerização e risco na placa (ML-09) 👤
- **O que fazer:** à noite, ou com o sensor de luz tampado, conferir:
  - o P01 recebe o comando da dimerização (log `[dimerizar] ... comandos aos postes` do serviço `pipeline`);
  - o LED nunca fica abaixo de 70%;
  - o pedestre leva o LED a 100%.
- **Prints:** o dashboard com o P01 e o log.
- **Pronto quando:** houver evidência (print ou vídeo) do comportamento na placa.

### 🟡 T13 · Ensaio da apresentação (E5) 🤝
> **27/11/2026 (Miguel Becker + Codex):** o lançador da demo agora sinaliza falha de inicialização
> quando API, MLflow ou publicação de risco falham. O fluxo foi verificado no Windows com serviços
> simulados, incluindo falha no reinício da rota. Falta o ensaio completo com o grupo.
- **O que fazer:** roteiro de ~10 min, dizendo quem fala o quê e em que ordem:
  1. problema e pesquisa;
  2. maquete ao vivo;
  3. painel do gestor;
  4. modelo e resultados;
  5. limitações.
- **Plano B sem a placa:** `INICIAR_DEMO.bat` respondendo **N** (tudo simulado, inclusive o P01).
  Se faltar internet, use as capturas da T2 e as figuras do notebook que estiverem disponíveis
  localmente. Os painéis ao vivo carregam bibliotecas e mapas pela web.
- **Checklist do dia:**
  - Docker Desktop aberto antes;
  - imagens já construídas na véspera (a primeira construção leva ~20 min);
  - o parque já gerado (o banco fica no volume do Docker);
  - o notebook 03 aberto;
  - os prints da T2 como reserva.
- **Quem faz:** o Claude pode rascunhar o roteiro e o checklist; o grupo ajusta e ensaia.
- **Pronto quando:** houve pelo menos um ensaio completo antes de 12/12.

### ⬜ T14 · Decorar a maquete 👤

---

## Prioridade 3: bônus e opcionais

### 🟡 T15 · Alertas no Telegram (D1, bônus de até +10) 🤝
> **27/11/2026 (Miguel Becker + Codex):** o coletor registra se a API aceitou o envio ou se houve
> erro, com o token mantido fora do log. O fluxo do P02 e as falhas da API têm testes com resposta
> simulada. Falta configurar o bot do grupo e capturar a mensagem no celular.
1. 👤 Crie um bot no **@BotFather** e pegue o `chat_id` (passo a passo em `applications/README.md`).
2. 👤 Crie `applications/.env` com `TELEGRAM_TOKEN` e `TELEGRAM_CHAT_ID`. Esse arquivo **nunca** vai para o Git.
3. 🤖 Confira se a mensagem chega quando o P02 entra em FALHA, que acontece em poucos minutos no simulador.
- **Pronto quando:** houver o print da mensagem no celular.

### ⬜ T16 · IPv6: confirmar com os professores como será avaliado 👤
- Já está testado localmente (`::1`, ver `applications/README.md`).
- **Pronto quando:** souberem se o teste local basta.

### ✅ T17 · Notebooks 01 e 02 do modelo de bairro (ML-04 da auditoria) 🤖
> **27/11/2026 (Luiz Claudio):** concluída. Os dois notebooks foram reexecutados com saídas salvas.
> O 01 documenta limpeza, nulos, normalização e encoding, com exemplos e conferência dos CSVs
> processados (4.136 linhas, 94 bairros, 7.098 postes sem ID); números históricos dos brutos estão
> identificados como registros anteriores. O 02 reproduz as métricas de sete candidatos e inclui
> MAE/RMSE/R²/top 10%, ajuste × validação × teste, cinco folds históricos, real × previsto e resíduos.
> Ambos explicitam limitações do cadastro de 2025 e do ranking por taxa. Gráficos revisados visualmente;
> notebooks validados sem células com erro e suíte de 32 testes aprovada.
- **O que fazer:**
  - no notebook 02: gráficos de resíduos, real × previsto e R², e a tabela com MAE, RMSE, R² e precisão no top 10%;
  - no notebook 01: uma seção inicial resumindo a limpeza feita em `preparar_dados.py`;
  - executar os dois de novo.
- **Pronto quando:** os dois notebooks estiverem reexecutados, com as saídas salvas.

### ✅ T18 · Testes automáticos no GitHub Actions 🤖 (Luiz)
> **27/11/2026 (Luiz Claudio + Codex):** concluída. Workflow `.github/workflows/testes.yml` executa
> os testes em cada push e pull request, com Python 3.12 e as dependências fixadas da central.
> Revisão após o commit: YAML, gatilhos, permissões de leitura e diff conferidos; **32 testes passaram**
> localmente e no GitHub Actions (Ubuntu), sem precisar de Docker, placa ou credenciais externas.
> Evidência: [execução verde na branch de trabalho](https://github.com/antoniolaprov/g17-iluminacao-inteligente/actions/runs/46078183023).
- **O que fazer:** criar um workflow que instala `applications/requirements-central.txt` e roda
  `python -m pytest applications/tests -q` a cada push ou pull request.
- **Pronto quando:** o selo verde aparecer no GitHub.

### ✅ T19 · K-Means de zonas prioritárias (ML-12) 🤖, opcional
> **27/11/2026 (Luiz Claudio):** concluída. K-Means dos 94 bairros por chamados médios mensais e postes,
> com log1p/padronização, seleção de k=2..6 por silhouette, artefatos CSV/JSON e notebook 04 executado.
> Snapshot 2024-12–2025-11: **3 grupos (35/53/6 bairros)**, silhouette **0,5332**, ARI mínimo **0,9335**.
> API `/zonas`, aba Zonas com filtro/exportação e **52 testes aprovados**. Não altera CPTED ou comandos.
> Método, resultados, limitações e evidências: [ZONAS_PRIORITARIAS.md](ZONAS_PRIORITARIAS.md).
> **28/11 (Antônio + Claude):** o teste de reprodutibilidade falhava fora do GitHub, porque a última casa
> decimal da inércia mudava com a máquina. Silhouette e inércia passaram a ser gravadas com 6 casas e o
> `metadados_zonas.json` foi gerado de novo (os grupos não mudaram).
### ✅ T20 · `id_ponto` real no `config.json` (ML-07) 🤝, opcional
> **27/11/2026 (Luiz Claudio):** concluída. P01 vinculado ao ID real **264213064** de Boa Viagem,
> como referência demonstrativa. Fonte oficial, hash e seleção reproduzível registrados; API, MQTT
> (inclusive sem API) e dashboard propagam o vínculo. P02–P10 permanecem virtuais.
> **62 testes aprovados**; evidências e reprodução: [REFERENCIA_CADASTRAL.md](REFERENCIA_CADASTRAL.md).

---

## Melhorias de ML feitas em 28/11, 07/12 e 09/12

### ✅ T21 · Provar que a manutenção preditiva funciona 🤖
> **28/11 (Antônio + Claude):** concluída.
- **O que é:** responde à hipótese de sucesso da proposta, de que a manutenção preditiva *"reduz o
  período em que vias permanecem sem iluminação adequada"*.
- **Como:** `applications/ml/src/avaliar_manutencao.py` simula o mesmo parque por um ano com três
  políticas:
  - **reativa:** só conserta o que queima;
  - **aleatória:** troca o driver de k luminárias sorteadas por quinzena;
  - **preditiva:** troca as k de maior risco segundo o modelo.

  A aleatória tem exatamente o mesmo esforço da preditiva, o que separa o efeito do modelo do efeito de
  "fazer mais manutenção". São 5 parques que o modelo nunca viu (sementes 101 a 105) e k = 5, 10 e 20.
- **Resultado com k = 10:**

  | Política | Noites de luminária apagada no ano | Redução |
  |---|---|---|
  | Reativa | 846 | — |
  | Aleatória | 695 | −17,5% |
  | **Preditiva** | **415** | **−50,6% (±5,1)** |

  Cada troca guiada pelo modelo evita **1,60 noite** de rua escura, contra **0,56** de uma troca ao
  acaso. As queimas caem 51%. Refeito em 07/12 e em 09/12 com o modelo retreinado: resultado igual.
- **Onde ver:** a aba **Impacto** do painel do gestor, `GET /manutencao/avaliacao`, o MLflow
  (`falha_14d`, run `avaliacao_politicas_manutencao`) e `ml/models/avaliacao_manutencao.json`.
- **Limitações:**
  - a troca preventiva é tratada como perfeita (a luminária volta nova); em 09/12 entrou a
    sensibilidade com troca imperfeita (T24);
  - a preditiva faz mais intervenções no total do que a reativa (336 contra 138 por ano com k = 10);
  - os dados são simulados.

### ✅ T23 · Modelo de falha retreinado com os atributos novos do Felipe 🤖
> **07/12 (Antônio + Claude):** concluída. Em 03/12 entraram 2 atributos novos (`cintilando_7d` e
> `dias_desde_ultima_falha`), mas o modelo salvo ainda era o antigo, de 24 atributos. Por isso o GitHub
> Actions ficou vermelho e a previsão e a explicação quebrariam no pipeline e na API.
- **O que foi feito:**
  - o pipeline, a API e a simulação passaram a usar a lista de atributos gravada no próprio modelo
    (`parque_features.features_do_modelo`);
  - o modelo foi retreinado com os 26 atributos;
  - a simulação de impacto foi refeita (deu o mesmo −50%);
  - o notebook 03 foi executado de novo;
  - entraram 2 testes: um prova que a previsão aguenta o descompasso, e o outro avisa quando alguém muda
    `FEATURES` sem retreinar.
- **Resultado:** 91 testes passando.

### ✅ T24 · Fortalecer o modelo de falha: teto, parques novos, física e troca imperfeita 🤖
> **09/12 (Antônio + Claude):** concluída. Ataca os pontos fracos do ML: PR-AUC baixa em número absoluto,
> nota que varia entre treinos, queda fora das premissas e o −50% otimista.
- **Teto do problema (oráculo):** o simulador guarda o risco verdadeiro de cada luminária
  (`Parque.risco_oculto`, sem mudar a telemetria). `ml/src/avaliar_generalizacao.py` mede o modelo em
  5 parques novos contra esse oráculo:
  - modelo **0,052 ± 0,011**, oráculo 0,077, regra 0,022, acaso 0,011;
  - o modelo alcança **62% ± 16% do teto**;
  - nos 3 cenários com premissas alteradas, **62% a 67%** do teto: não é frágil; o que cai é a
    previsibilidade do próprio mundo.
- **Atributos físicos:** `fator_arrhenius_30d` e `horas_efetivas_est` (Arrhenius, Ea 0,7 eV). Já são o
  4º e o 5º mais importantes.
- **Treino com parques variados (randomização de domínio):** 3 parques extras com calor, surtos e lote
  sorteados, só no período de treino (`FALHA_PARQUES_EXTRAS`).
- **Resultado no teste:** PR-AUC 0,045 → **0,060** (calibrado) e 0,050 → **0,073** (sem calibrar);
  fração do teto 52% → 62%.
- **Troca imperfeita:** com k = 10, a preditiva reduz **51%** das noites escuras (troca perfeita), **41%**
  (eficácia de 70%) e **34%** (eficácia de 50%); a aleatória, 18%, 14% e 10%.
- **Onde ver:** aba **Modelo** ("Quão bom o modelo é de verdade?") e aba **Impacto** ("E se a troca nem
  sempre resolver?"), `GET /falha/generalizacao`, MLflow (`avaliacao_generalizacao_teto`) e o notebook 03,
  reexecutado com o modelo novo (seções 8 e 10).
- **Roteiro para apresentar:** [`ROTEIRO_APRESENTACAO_TECNICA.md`](ROTEIRO_APRESENTACAO_TECNICA.md).
- **Custo:** o treino completo passou de ~25 min para ~1 hora (10 tentativas do Optuna por modelo).
- **Para o relatório:** continua valendo que os resultados são sobre dados simulados; o teto e os
  parques novos são o argumento de que o modelo é bom *dentro* do que é possível prever.

### ✅ T22 · Mostrar por que cada luminária está em risco 🤖
> **28/11 (Antônio + Claude):** concluída.
- **Como:** `applications/ml/src/explicar_falha.py` usa a contribuição de cada atributo calculada pelo
  próprio XGBoost (valores SHAP de árvore, `pred_contribs`, sem biblioteca nova). No Random Forest, usa
  a decomposição dos caminhos das árvores. A soma das contribuições bate exatamente com a saída do
  modelo, e um teste confere isso.
- **O que aparece:**
  - na aba **Luminária** do painel, a seção "Por que este risco", com barras vermelhas (aumenta o risco)
    e verdes (reduz) e frases como "pico de ondulação da corrente de 44,2% na semana";
  - na aba **Operação**, a coluna "Principal motivo do risco" na lista de manutenção;
  - na API, `GET /luminarias/{id}/explicacao` e `GET /explicacoes?limite=k`.

---

## Já está pronto (não refazer)

| Parte | Onde |
|---|---|
| Firmware v3.0 (cascata em Y), testado na placa | `esp32-esp8266/poste_g17/` |
| Dashboard da maquete (tempo real, risco, rota, anomalia) | `applications/dashboard/` |
| Central em Docker: Mosquitto (IPv4/IPv6/WebSocket, ponte com o HiveMQ), coletor + SQLite, simulador P02..P10 | `applications/` |
| Parque de 500 luminárias com degradação, calibrado com a Emlurb, em PostgreSQL | `applications/simulador/parque.py`, `banco_parque.py` |
| Modelo de falha em 14 dias (RF/XGBoost, Optuna, calibração, PR-AUC, robustez, MLflow) | `applications/ml/src/treinar_falha.py` |
| Score CPTED (AHP) e dimerização com teste de segurança (0 violações) | `applications/ml/src/cpted.py`, `dimerizacao.py` |
| Pipeline e DAGs do Airflow (3 DAGs testados e verdes em 26/11) | `applications/ml/src/pipeline_parque.py`, `ml/dags/` |
| Painel do gestor (Streamlit + mapa) e API | `applications/dashboard_gestor/`, `ml/src/api.py` |
| Modelo de risco por bairro (Emlurb), modelo de rota e detector de anomalias | `applications/ml/src/` |
| Demo em dois cliques | `INICIAR_DEMO.bat`, `PARAR_DEMO.bat` |
| Prova de impacto: preditiva × aleatória × reativa (−50% de noites de rua escura) | `applications/ml/src/avaliar_manutencao.py`, aba Impacto |
| Explicação de cada previsão ("por que este risco") | `applications/ml/src/explicar_falha.py`, aba Luminária |
| Teto do problema, 5 parques novos e troca imperfeita | `applications/ml/src/avaliar_generalizacao.py`, abas Modelo e Impacto (T24) |
| K-Means de zonas, referência cadastral do P01, revisão de UX, CI no GitHub | T19, T20, T8, T18 |
| Testes automáticos (95, rodando também no GitHub Actions) | `applications/tests/`, `.github/workflows/testes.yml` |

## Como conferir que está tudo funcionando

1. `INICIAR_DEMO.bat` → responda N → espere as páginas abrirem.
2. Os testes: `cd applications` e `docker compose run --rm --no-deps api python -m pytest tests -q`
   (tem que dar "91 passed").
3. A aba **Impacto** do painel mostra a redução de noites de rua escura, e a aba **Luminária** mostra
   "Por que este risco".
4. Http://localhost:8501 mostra o mapa com as 500 luminárias, e a aba "Dimerização" mostra "0 violações".
