# Roteiro da apresentação técnica (para quem não programou)

> Um guia de cola para mostrar a parte técnica ao professor em uns 15 minutos. Em cada passo: **o que
> abrir**, **o que falar** (em linguagem simples) e **o que ele pode perguntar**. Os números são do
> modelo de 09/12.

---

## 0. Antes da aula (faça 30 min antes)

1. Abra o **Docker Desktop** e espere ele ficar verde.
2. Dê dois cliques em **`INICIAR_DEMO.bat`**, na pasta do projeto.
   - Se a placa **não** estiver ligada, responda **N**: o PC simula o poste P01.
3. Espere a mensagem **"PRONTO!"**. Abrem 4 abas no navegador:

| Aba | Endereço | O que é |
|---|---|---|
| Dashboard da maquete | http://localhost:8000/maquete?broker=ws://localhost:9001 | os postes em tempo real |
| Painel do gestor | http://localhost:8501 | o "sistema da prefeitura" |
| MLflow | http://localhost:5000 | o histórico dos treinos e as notas dos modelos |
| API | http://localhost:8000/docs | o "cérebro" que responde aos painéis |

4. Opcional: Airflow em http://localhost:8080 (só sobe com o perfil `airflow`; veja
   `applications/README.md`).
5. **Não feche a janela preta** do `INICIAR_DEMO.bat` durante a apresentação.

---

## 1. A ideia em 30 segundos (sem abrir nada)

> "Recife tem mais de 110 mil postes. Hoje a prefeitura só conserta uma luminária **depois** que ela
> queima e alguém reclama, e a rua fica escura vários dias. Nosso sistema faz três coisas:
> **prevê** quais luminárias vão queimar nos próximos 14 dias, **prioriza** o conserto pelas ruas mais
> perigosas e **dimeriza** a luz para economizar energia sem deixar rua perigosa escura."

---

## 2. Como as peças conversam (arquitetura)

Fale apontando com a mão, ou desenhe no quadro:

```
ESP32 na maquete ──MQTT──> Mosquitto (central) ──> Banco de dados ──> Modelos de ML ──> API ──> Painéis
   (luz, presença,          (o "correio"            (PostgreSQL        (treinados e      (FastAPI)  (Streamlit,
    desgaste)                das mensagens)          e SQLite)          registrados                  HTML)
                                                                        no MLflow)
```

**O que falar:**
- "O **ESP32** lê os sensores e manda os dados por **MQTT**, um protocolo leve de mensagens para IoT."
- "Tudo roda em **Docker**: cada parte é um container e sobe com um comando só."
- "O **Airflow** agenda as tarefas: todo dia prevê o risco, toda semana retreina o modelo."
- "O **MLflow** guarda cada treino, com os parâmetros e a nota, para dar para comparar e voltar atrás."

---

## 3. A maquete e o dashboard em tempo real (aba 1)

**Mostre:** os postes no mapa, depois clique no **P01**.

**O que falar:**
- "A maquete é **um ESP32** com 3 mini postes numa rua em Y. Quando o sensor detecta um pedestre,
  a luz acende em **cascata** à frente dele."
- "Regras de segurança no próprio chip: de dia fica apagada; à noite **nunca abaixo de 70%**; com
  pedestre ou se perder a conexão (fail-safe), vai a **100%**."
- "Os postes P02 a P10 são simulados, para mostrar a escala."

**Pergunta provável:** *"E se cair a internet?"* → "O poste tem fail-safe: sem conexão, acende a 100%.
Segurança primeiro."

---

## 4. O painel do gestor (aba 2) — a parte principal

Vá aba por aba, na ordem abaixo.

### 4.1 Operação
**Mostre:** o mapa e a lista **"Manutenção prioritária"**.
> "Este é o que a equipe da prefeitura veria de manhã: as 10 luminárias que devem ser vistas
> primeiro. A ordem mistura **risco de queimar** com **perigo da rua** (metade cada)."

### 4.2 Luminária
**Mostre:** escolha uma luminária do topo da lista e desça até **"Por que este risco"**.
> "O modelo não é uma caixa-preta: ele mostra **por que** acha que essa luminária vai queimar. Barras
> vermelhas aumentam o risco, verdes diminuem. Aqui, por exemplo, a ondulação da corrente está alta,
> que é sinal de que o driver (a fonte da luminária) está se desgastando."
>
> (Técnico, se ele pedir: "São os valores SHAP do próprio XGBoost.")

### 4.3 Impacto — **o slide mais forte**
**Mostre:** os números grandes no topo e a tabela "E se a troca preventiva nem sempre resolver?".
> "Para provar que funciona, simulamos um ano em 5 parques que o modelo nunca viu, com três jeitos de
> fazer manutenção:
> - **reativa** (como é hoje): só conserta o que queima;
> - **aleatória**: troca 10 luminárias sorteadas por quinzena;
> - **preditiva**: troca as 10 que o modelo aponta.
>
> Com o **mesmo esforço**, a preditiva reduz as noites de rua escura em **51%**, contra **18%** da
> aleatória. Mesmo se metade das trocas não resolver, ainda reduz **34%**."

### 4.4 Dimerização
**Mostre:** o gráfico de potência por hora e o resultado do teste de segurança.
> "A luz diminui de madrugada, quando não tem movimento, mas com **piso de segurança**: rua perigosa
> fica a 100% das 18h às 22h e nunca abaixo de 80%. A regra é: potência = o **maior** valor entre o
> desejado, o piso de segurança e o piso da norma ABNT. O teste automático confere 6.000 comandos e dá
> **0 violações**. A economia é de **27%** por noite."

### 4.5 CPTED
> "CPTED é uma metodologia de **prevenção do crime pelo desenho urbano**. Damos uma nota de perigo para
> cada rua com 3 critérios: vulnerabilidade (54%), fluxo de pedestres (30%) e importância da via
> (16%). Os pesos saíram do método **AHP**, com consistência de 0,008 (o limite aceitável é 0,10)."

### 4.6 Modelo
**Mostre:** a tabela de comparação e a seção **"Quão bom o modelo é de verdade?"**.
> "Comparamos o modelo com **regras simples** e com o **acaso**, como pede a metodologia. A métrica
> principal é a **PR-AUC**, que é a certa quando o evento é raro: só 1,1% das luminárias queimam em 14
> dias."

| Quem prevê | PR-AUC |
|---|---|
| Acaso | 0,011 |
| Regra simples (horas de uso) | 0,020 |
| **Nosso modelo (XGBoost)** | **0,060 a 0,073** |
| Previsor perfeito (teto) | 0,077 |

> "Parece baixo, mas nem um previsor **perfeito** passa de 0,077, porque a queima depende muito de
> sorte (um surto de energia, por exemplo). Nosso modelo alcança **62% do máximo possível**, e se
> mantém assim mesmo quando mudamos as condições (mais calor, mais surtos)."

### 4.7 Mostrar funcionando ao vivo
O sistema roda sozinho: **a cada 30 segundos passa um "dia"** no parque simulado. As 500 luminárias mandam
as leituras, o modelo recalcula o risco, a lista é refeita e os postes recebem a potência da luz.

1. Na barra lateral, em **"Conexão e referência"**, mostre a **"Referência simulada"** (uma data).
   Espere 30 s e clique em **"Atualizar dados"**: a data avança.
2. Na aba **Operação**, anote as 3 primeiras da lista; depois de 1 ou 2 minutos, atualize de novo e
   mostre que a lista mudou.
3. Mostre os indicadores **"Apagadas"**, **"Cintilando"** e **"Acima do limiar"** no topo: são os alertas.
4. Abra http://localhost:8000/luminarias/L106/explicacao (troque o número por uma luminária da lista):
   é o modelo respondendo a chance de queimar e o motivo.
5. Opcional: no Airflow (http://localhost:8080), ligue o DAG **`g17_falha_14d`** e clique no ▶; as
   caixinhas ficam verdes uma a uma.

> "Ninguém está apertando botão: os dados chegam, o modelo prevê, o sistema prioriza e manda a luz certa
> para cada poste, sozinho, a cada dia."

---

## 5. O MLflow (aba 3)

**Mostre:** clique no experimento **`falha_14d`** → a lista de treinos.

**O que falar:**
- "Cada linha é um treino. Testamos **Random Forest** e **XGBoost**, e o **Optuna** procurou os melhores
  ajustes de cada um automaticamente."
- "O vencedor é escolhido pela nota na **validação**; o **teste** fica guardado só para o relatório,
  para não roubar."
- Clique em **Models** (no topo) → `falha_14d`: "Aqui ficam as versões do modelo que vai para produção."

**Pergunta provável:** *"Como vocês dividiram os dados?"* → "Por **tempo**: 70% mais antigos para
treinar, 15% para validar e 15% mais recentes para testar, com 14 dias de intervalo entre eles. Assim o
modelo nunca vê o futuro."

---

## 6. Qualidade (se sobrar tempo)

- "Temos **95 testes automáticos** que rodam no **GitHub Actions** a cada envio de código."
- "O teste mais importante é o da dimerização: se alguma regra de segurança for violada, ele falha."

---

## 7. Perguntas difíceis e respostas curtas

| Pergunta | Resposta |
|---|---|
| **Os dados são reais?** | "As luminárias são **simuladas**, porque não existe histórico público de telemetria de cada luminária do Recife. Mas o simulador foi **calibrado com os chamados reais da Emlurb**: a taxa de falhas dá 2,46% ao mês, contra 2,39% dos dados reais. A proposta já previa isso." |
| **Por que XGBoost?** | "Testamos Random Forest e XGBoost; o XGBoost teve a melhor nota na validação. Também é rápido e explica as próprias previsões." |
| **Por que não acurácia?** | "Como 99% não queimam, um modelo que diz 'nada vai queimar' teria 99% de acurácia e seria inútil. Por isso usamos PR-AUC." |
| **O que é "calibrado"?** | "Quando o modelo diz 10% de chance, cerca de 10% realmente queimam. Medimos isso pelo **Brier** (0,011)." |
| **O modelo depende das premissas do simulador?** | "Testamos com premissas alteradas e em 5 parques novos: ele mantém 62% a 67% do máximo possível. E treinamos com parques variados justamente para não decorar um único cenário." |
| **Como isso iria para a prefeitura?** | "Trocando o simulador pelos dados reais dos postes: o resto (banco, modelo, painéis) já está pronto para isso." |
| **Quem fez o quê?** | Responda pelo grupo, com os nomes. |

---

## 8. Se algo der errado na hora

| Problema | O que fazer |
|---|---|
| Painel do gestor vazio | Espere 2 min e clique em **"Atualizar dados"**, na barra lateral. |
| Uma aba não abre | Feche tudo com `PARAR_DEMO.bat` e rode `INICIAR_DEMO.bat` de novo. |
| Docker não liga | Abra o Docker Desktop manualmente e espere ficar verde. **Não** use "Reset to factory defaults". |
| Nada funciona | Mostre as figuras em `docs/figuras/` e explique pelo roteiro. |
