# Tutorial para iniciantes: rodar e entender o projeto G17

> Para quem **não programou** o projeto e precisa aprender a ligar, usar e explicar. Não precisa saber
> programar. Reserve **1h30** na primeira vez. Cada parte tem **"faça"** (o que clicar) e **"entenda"**
> (o que está acontecendo). No fim, há um teste para você conferir se aprendeu.
>
> Depois deste tutorial, use o [`ROTEIRO_APRESENTACAO_TECNICA.md`](ROTEIRO_APRESENTACAO_TECNICA.md)
> para ensaiar a apresentação.

---

## Módulo 0 · O projeto em 1 minuto

**O problema:** o Recife tem mais de 110 mil postes. Hoje a prefeitura só conserta uma luminária
**depois** que ela queima e alguém reclama; a rua fica escura por dias.

**A solução:** um sistema que
1. **prevê** quais luminárias vão queimar nos próximos 14 dias (inteligência artificial);
2. **prioriza** o conserto pelas ruas mais perigosas (método CPTED);
3. **dimeriza**: diminui a luz de madrugada para economizar, sem deixar rua perigosa escura;
4. na **maquete**, acende a rua em cascata quando um pedestre passa.

**O caminho dos dados:**

```
Postes  ──>  Central  ──>  Modelos de IA  ──>  Painéis
(sensores)   (correio MQTT   (preveem a falha)   (o gestor vê e decide)
              + banco de dados)
                    Bastidores: Airflow (agenda as tarefas) e MLflow (guarda as notas dos modelos)
```

Os postes são de dois tipos:
- **a maquete:** um ESP32 (computadorzinho barato) com 3 mini postes numa rua em Y. É o poste `P01`;
- **o parque simulado:** 500 luminárias "de mentira" (`L001` a `L500`) que envelhecem como as de verdade:
  esquentam, sofrem surtos de energia, começam a piscar e um dia queimam. O simulador foi ajustado com as
  reclamações reais da prefeitura (Emlurb).

---

## Módulo 1 · Preparar o computador (só na primeira vez)

### Faça
1. **Instale o Git:** https://git-scm.com/download/win (pode ir clicando em "Next").
2. **Instale o Docker Desktop:** https://www.docker.com/products/docker-desktop/ e reinicie o PC se ele
   pedir. Abra o Docker Desktop uma vez e aceite os termos.
3. **Baixe o projeto.** Abra o PowerShell e rode:
   ```powershell
   cd $HOME\Desktop
   ```
   ```powershell
   git clone https://github.com/antoniolaprov/g17-iluminacao-inteligente.git
   ```
   Se você já tem a pasta, só atualize:
   ```powershell
   cd $HOME\Desktop\g17-iluminacao-inteligente
   ```
   ```powershell
   git pull
   ```

### Entenda
- **Git/GitHub** é onde o código do grupo fica guardado, com o histórico de quem mudou o quê. `git pull`
  traz as mudanças mais novas dos colegas.
- **Docker** é uma "caixa" que roda cada parte do sistema (banco, modelos, painel) já configurada. Sem ele,
  seria preciso instalar Python, banco de dados e dezenas de bibliotecas à mão.
- O PC precisa de uns **8 GB de memória livres**.

---

## Módulo 2 · Ligar e desligar

### Faça: ligar
1. Abra o **Docker Desktop** e espere ficar verde ("Engine running").
2. Na pasta `g17-iluminacao-inteligente`, dê **dois cliques em `INICIAR_DEMO.bat`**.
3. Ele pergunta se a placa está ligada. Sem a maquete física, digite **N**: o PC simula o poste P01.
4. Espere a mensagem **"PRONTO!"**. Na **primeira vez** leva uns **20 minutos** (o Docker baixa tudo, o
   simulador gera 900 dias de histórico e os modelos são treinados). Depois, 1 a 3 minutos.
5. Abrem 4 abas no navegador. **Não feche a janela preta.**

### Entenda: o que abriu

| Aba | Endereço | Para que serve |
|---|---|---|
| Dashboard da maquete | http://localhost:8000/maquete?broker=ws://localhost:9001 | Os postes em tempo real (luz, pedestre, risco) |
| Painel do gestor | http://localhost:8501 | O "sistema da prefeitura": mapa, manutenção, modelo, impacto |
| MLflow | http://localhost:5000 | Histórico dos treinos e notas de cada modelo |
| API | http://localhost:8000/rota?dist_s1=3&hora=21 | O "cérebro" respondendo uma pergunta direta |

`localhost` quer dizer "este computador": tudo está rodando no seu PC, sem internet.

### Faça: conferir que está tudo de pé (opcional)
No PowerShell, dentro da pasta `applications`:
```powershell
docker compose ps
```
Devem aparecer como "Up": `mosquitto`, `postgres`, `mlflow`, `api`, `gestor`, `parque`, `ingestor`,
`pipeline`, `coletor`, `rota` e `anomalia`.

### Faça: desligar
Dois cliques em **`PARAR_DEMO.bat`**. Os dados ficam guardados para a próxima vez.

---

## Módulo 3 · Entender, mexendo (o tour guiado)

Com a demo ligada, siga na ordem. Cada parte leva de 3 a 5 minutos.

### 3.1 A maquete (aba "Dashboard da maquete")
**Faça:** clique no poste **P01**. Veja "Risco do ML" e "Cascata em Y".

**Entenda:**
- O ESP32 lê 3 coisas: luz do ambiente (dia ou noite), presença de pedestre e desgaste da luminária.
- Ele manda essas leituras pelo **MQTT**, um "correio" leve para aparelhos de internet das coisas. Cada
  poste publica num endereço próprio, como `g17/poste/P01/telemetria`.
- **Regras de segurança, gravadas no chip:**
  - de dia, a luz fica apagada;
  - à noite, **nunca abaixo de 70%**;
  - com pedestre, ou se perder a conexão (*fail-safe*), vai a **100%**.
- **Cascata em Y:** quando o sensor vê o pedestre, os postes à frente dele acendem antes de ele chegar.
  Um modelo pequeno (o "modelo de rota") adivinha para qual lado do Y a pessoa vai.

### 3.2 O tempo passando (painel do gestor)
**Faça:** abra http://localhost:8501. Na barra da esquerda, abra **"Conexão e referência"** e veja a
**"Referência simulada"** (uma data). Espere 30 segundos e clique em **"Atualizar dados"**.

**Entenda:** a data avançou. No parque simulado, **cada 30 segundos é um dia**. A cada dia:
1. as 500 luminárias mandam suas leituras (temperatura, tensão, corrente, se estão piscando...);
2. o **pipeline** confere os dados (joga fora leituras impossíveis, como −40 °C);
3. o **modelo** calcula a chance de cada uma queimar nos próximos 14 dias;
4. a lista de manutenção é refeita e os alertas são gerados;
5. cada poste recebe a potência certa da luz (dimerização).

Ninguém aperta botão: é automático.

### 3.3 O modelo prevendo (abas "Operação" e "Luminária")
**Faça:**
1. Na aba **Operação**, veja a tabela **"Manutenção prioritária"** e a coluna **"Principal motivo do
   risco"**.
2. Copie o código da primeira luminária (por exemplo, `L106`).
3. Na aba **Luminária**, escolha essa luminária e desça até **"Por que este risco"**.

**Entenda:**
- O modelo principal responde: *"esta luminária vai queimar nos próximos 14 dias?"*. Ele dá uma
  **chance** (por exemplo, 6%).
- Ele aprendeu olhando o passado: milhares de casos de luminárias que queimaram e que não queimaram.
  Os **sinais de aviso** que ele descobriu:
  - **ondulação da corrente** (*ripple*): a fonte da luminária (o *driver*) estragando deixa a energia
    "tremida". É o sinal mais forte;
  - **calor**: luminária quente envelhece mais rápido (lei de Arrhenius, usada em engenharia);
  - **piscar** (cintilação), que costuma vir antes de queimar;
  - **horas de uso** e **surtos de energia**.
- As barras **vermelhas** aumentam o risco; as **verdes** diminuem. Assim o modelo **explica** cada
  previsão (técnica chamada SHAP).
- A ordem da lista mistura **metade risco de queimar** e **metade perigo da rua**.

### 3.4 Como sabemos que o modelo é bom (aba "Modelo")
**Faça:** leia de cima para baixo: "Modelo em produção", "Comparação dos modelos", "Períodos",
"Importância dos atributos" e "Quão bom o modelo é de verdade?".

**Entenda:**
- **O algoritmo:** testamos o **Random Forest** e o **XGBoost**. Os dois são "florestas" de perguntas
  simples encadeadas ("a ondulação está alta? e o calor?"). O XGBoost teve a melhor nota e foi o escolhido.
- **Divisão por tempo:** o modelo treina com o passado (70% dos dias), escolhemos o melhor com um período
  seguinte (15%, "validação") e medimos a nota final num período futuro que ele nunca viu (15%, "teste").
  É como estudar com provas antigas e fazer uma prova nova. Há 14 dias de intervalo entre os períodos para
  não "vazar" informação.
- **A nota (PR-AUC):** só **1%** das luminárias queima em 14 dias. Um modelo que dissesse "nenhuma vai
  queimar" teria 99% de acerto e seria inútil. A PR-AUC mede se ele encontra **as raras que queimam**.

  | Quem prevê | PR-AUC |
  |---|---|
  | Chute (acaso) | 0,011 |
  | Regra simples ("a mais velha queima primeiro") | 0,020 |
  | **Nosso modelo** | **0,060 a 0,073** |
  | Previsor perfeito (oráculo) | 0,077 |

- **O teto:** queimar tem muita **sorte** envolvida (um surto, um defeito de fábrica). Por isso, nem um
  previsor perfeito, que conhece o risco verdadeiro escondido no simulador, passa de 0,077. Nosso modelo
  pega **62% do máximo possível**, e continua nesse nível quando mudamos as condições (mais calor, mais
  surtos, lotes piores). Isso se chama **robustez**.
- **Calibração:** quando o modelo diz "10% de chance", cerca de 10% realmente queimam.

### 3.5 Funciona na prática? (aba "Impacto")
**Faça:** veja os números grandes no topo e a tabela "E se a troca preventiva nem sempre resolver?".

**Entenda:** simulamos **um ano** em 5 parques que o modelo nunca viu, com 3 jeitos de fazer manutenção:
- **reativa** (como é hoje): só conserta o que queima;
- **aleatória:** troca 10 luminárias sorteadas por quinzena;
- **preditiva:** troca as 10 que o modelo aponta.

Com o **mesmo esforço**, a preditiva reduz as noites de rua escura em **51%**; a aleatória, só **18%**.
Mesmo se metade das trocas não resolver, a preditiva ainda reduz **34%**. É a prova de que o modelo
ajuda de verdade, e não só "fazer mais manutenção".

### 3.6 Segurança e economia (abas "Dimerização" e "CPTED")
**Entenda:**
- **CPTED** (prevenção do crime pelo desenho urbano): cada rua ganha uma nota de perigo a partir de
  3 critérios: vulnerabilidade (peso 54%), movimento de pedestres (30%) e importância da via (16%). Os
  pesos saíram do método **AHP**, que compara os critérios dois a dois.
- **Dimerização:** a potência final é o **maior** valor entre três: a desejada (menos luz quando a rua está
  vazia), o piso de segurança do CPTED e o piso da norma técnica (ABNT). Pisos:
  - rua de perigo alto: 100% das 18h às 22h e nunca menos de 80%;
  - médio: nunca menos de 70%;
  - baixo: nunca menos de 50%.
- Um teste automático confere 6.000 comandos e dá **0 violações**. A economia é de **27%** por noite.

### 3.7 O MLflow: o "boletim" dos modelos
**Faça:**
1. Abra http://localhost:5000.
2. Na esquerda, clique em **`falha_14d`** (o modelo principal).
3. Cada linha é um treino ou uma avaliação. Clique em **`producao_xgboost_calibrado`** e abra **Metrics**.
4. Para comparar treinos: marque várias linhas e clique em **Compare**.
5. No topo, clique em **Models** e depois em **`falha_14d`**: são as versões do modelo; a mais nova está em
   uso.

**Entenda:**
- `teste_pr_auc` é a nota final; `val_pr_auc` é a nota usada para escolher o modelo.
- O **Optuna** testou automaticamente várias combinações de ajustes; cada tentativa aparece como uma linha
  `tuning_...`.
- Os outros experimentos são os modelos complementares: `risco_bairro`, `rota_pedestre` e
  `anomalia_telemetria`.

### 3.8 O Airflow: a agenda automática (opcional, é pesado)
**Faça:** no PowerShell, dentro da pasta `applications`:
```powershell
docker compose --profile airflow up -d --build
```
Na primeira vez ele baixa uns 3 GB. Abra http://localhost:8080. O usuário é `admin`; a senha aparece com:
```powershell
docker compose exec airflow cat standalone_admin_password.txt
```
Ligue o DAG **`g17_falha_14d`** (botão à esquerda do nome) e clique no ▶ para rodar. As caixinhas ficam
verdes uma a uma.

**Entenda:** um **DAG** é uma lista de tarefas em ordem. Os do projeto:
- `g17_falha_14d`: todo dia confere os dados, prevê, prioriza e dimeriza;
- `g17_falha_14d_treino`: toda semana treina o modelo de novo com os dados novos;
- `g17_risco_bairro`: atualiza o modelo de risco por bairro.

### 3.9 A API: perguntando direto ao sistema
**Faça:** abra no navegador (troque `L106` por uma luminária da lista):
- http://localhost:8000/luminarias/L106/explicacao
- http://localhost:8000/falha/metricas
- http://localhost:8000/docs (a lista de todas as perguntas possíveis)

**Entenda:** a **API** é a "porta" do sistema. Os painéis não fazem contas: eles perguntam à API, e ela
responde com dados (no formato JSON). Uma prefeitura poderia ligar outro sistema nessa mesma porta.

### 3.10 Os outros modelos
| Modelo | O que faz | Como está |
|---|---|---|
| Risco por bairro | Com **dados reais** da Emlurb, prevê quantas reclamações cada bairro terá no mês seguinte | Vence a regra simples ("repetir o mês passado") por pouco: erra 8,1 chamados em média, contra 9,2 |
| Rota do pedestre | Na maquete, adivinha para qual lado do Y a pessoa vai | Acerta 86%, igual à regra simples, mas dá probabilidades confiáveis |
| Anomalias | Percebe quando um sensor dá leitura estranha | Acerta 93% dos alarmes |
| Zonas (K-Means) | Agrupa os bairros em 3 zonas de prioridade | Grupos bem separados |

---

## Módulo 4 · Onde fica cada coisa no código

Não precisa abrir os arquivos, mas é bom saber apontar.

| O quê | Onde |
|---|---|
| Firmware do ESP32 (o programa da placa) | `esp32-esp8266/poste_g17/sketch.ino` |
| Simulador das 500 luminárias | `applications/simulador/parque.py` |
| Treino do modelo principal | `applications/ml/src/treinar_falha.py` |
| Variáveis que o modelo usa | `applications/ml/src/parque_features.py` |
| Explicação de cada previsão | `applications/ml/src/explicar_falha.py` |
| Simulação de impacto (−51%) | `applications/ml/src/avaliar_manutencao.py` |
| Comparação com o teto | `applications/ml/src/avaliar_generalizacao.py` |
| CPTED e dimerização | `applications/ml/src/cpted.py`, `dimerizacao.py` |
| API | `applications/ml/src/api.py` |
| Painel do gestor | `applications/dashboard_gestor/app.py` |
| Agenda do Airflow | `applications/ml/dags/` |
| Notebooks com gráficos e análise | `applications/ml/notebooks/` (o 03 é o modelo principal) |
| Testes automáticos (95) | `applications/tests/` |

---

## Módulo 5 · Teste-se

Tente responder antes de abrir a resposta.

<details><summary>1. O que o modelo principal prevê?</summary>

A chance de cada luminária queimar nos próximos 14 dias.
</details>

<details><summary>2. Por que não usamos "acurácia"?</summary>

Só 1% queima. Um modelo que dissesse "nenhuma vai queimar" teria 99% de acurácia e seria inútil. A PR-AUC
mede se o modelo encontra as raras que queimam.
</details>

<details><summary>3. A nota 0,06 não é baixa?</summary>

Parece, mas nem um previsor perfeito passa de 0,077, porque queimar depende muito de sorte. O modelo
alcança 62% do máximo possível, e é 3 vezes melhor que a regra simples.
</details>

<details><summary>4. Como sabemos que o modelo não "colou"?</summary>

Os dados foram divididos por tempo: ele treina no passado e é testado num período futuro que nunca viu, com
14 dias de intervalo.
</details>

<details><summary>5. O modelo ajuda de verdade?</summary>

Na simulação de um ano, com o mesmo esforço, a manutenção guiada pelo modelo reduz 51% das noites de rua
escura, contra 18% trocando ao acaso.
</details>

<details><summary>6. Os dados são reais?</summary>

As luminárias são simuladas, porque não existe histórico público de cada luminária do Recife. O simulador
foi ajustado com as reclamações reais da Emlurb: 2,46% de queimas por mês, contra 2,39% na vida real.
</details>

<details><summary>7. O que acontece se a internet do poste cair?</summary>

Fail-safe: o poste acende a 100%.
</details>

<details><summary>8. A dimerização pode deixar uma rua perigosa escura?</summary>

Não. A potência é sempre o maior valor entre o desejado e os pisos de segurança (CPTED e ABNT). O teste
automático confere 6.000 comandos e dá 0 violações.
</details>

<details><summary>9. Para que servem o Airflow e o MLflow?</summary>

O Airflow agenda as tarefas (prever todo dia, retreinar toda semana). O MLflow guarda cada treino com seus
ajustes e notas, para comparar e escolher o modelo.
</details>

<details><summary>10. Como isso iria para a prefeitura?</summary>

Trocando o simulador pelos dados reais dos postes. O banco, os modelos, a API e os painéis já estão
prontos para isso.
</details>

---

## Glossário

| Termo | Em português simples |
|---|---|
| ESP32 | Computadorzinho barato que vai dentro do poste da maquete |
| MQTT | "Correio" de mensagens leve, usado por aparelhos de internet das coisas |
| Telemetria | As leituras que o poste manda (temperatura, corrente, luz...) |
| Docker / container | "Caixa" pronta que roda uma parte do sistema |
| API | A "porta" pela qual os painéis pedem dados e previsões |
| Pipeline | A sequência automática: conferir dados → prever → priorizar → dimerizar |
| Feature / atributo | Uma variável que o modelo olha (por exemplo, temperatura de 7 dias) |
| XGBoost / Random Forest | Algoritmos de IA feitos de muitas "árvores de perguntas" |
| Optuna | Ferramenta que testa sozinha várias combinações de ajustes do modelo |
| PR-AUC | Nota para eventos raros: mede se o modelo encontra os poucos casos que importam |
| Baseline | Referência simples (regra ou chute) que o modelo precisa vencer |
| Oráculo / teto | Previsor perfeito que conhece o risco escondido; mostra o máximo possível |
| Calibração | Fazer a "chance" do modelo bater com a frequência real |
| SHAP | Técnica que mostra quanto cada variável pesou numa previsão |
| CPTED | Prevenção do crime pelo desenho urbano: nota de perigo de cada rua |
| AHP | Método para definir pesos comparando critérios dois a dois |
| Dimerização | Diminuir a potência da luz quando não precisa dela toda |
| Fail-safe | Comportamento seguro quando algo falha (aqui: acender a 100%) |
| DAG (Airflow) | Lista de tarefas que rodam em ordem, num horário agendado |

---

## Problemas comuns

| Problema | O que fazer |
|---|---|
| "docker não é reconhecido" | Abra o Docker Desktop e espere ficar verde. Se continuar, reinicie o PC. |
| Painel do gestor vazio | Na primeira vez, espere uns 5 minutos (o simulador está gerando o histórico) e clique em "Atualizar dados". |
| Uma aba não abre | Rode `PARAR_DEMO.bat` e depois `INICIAR_DEMO.bat` de novo. |
| PC muito lento | Feche outros programas; o projeto usa bastante memória. Não ligue o Airflow se não for mostrar. |
| Docker com erro estranho | **Nunca** use "Reset to factory defaults" (apaga os dados). Peça ajuda ao Claude, que tem a skill `g17-diagnosticar-demo`. |
