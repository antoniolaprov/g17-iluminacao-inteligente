# Deploy na nuvem: a central do G17 num servidor, com link público

Este guia coloca o projeto inteiro num servidor na internet, ligado 24 horas: parque simulado,
modelo de falha, pipeline, API, painel do gestor e MLflow. Depois disso qualquer pessoa abre o painel
pelo celular, sem o seu PC ligado.

Leva **cerca de 1 hora**: uns 30 minutos são criando a conta e a máquina, e o resto é esperando a
instalação, que roda sozinha.

## O que vai ficar no ar

| Endereço | O que é | Senha? |
|---|---|---|
| `https://painel.<seu-endereço>` | Painel do gestor (Streamlit) | Não: é só leitura |
| `https://api.<seu-endereço>/docs` | API (FastAPI) | Sim |
| `https://api.<seu-endereço>/maquete?broker=wss://api.<seu-endereço>/mqtt` | Dashboard da maquete, ao vivo | Sim |
| `https://mlflow.<seu-endereço>` | MLflow (treinos e métricas) | Sim, porque a tela permite apagar treinos |
| `https://airflow.<seu-endereço>` | Airflow (DAGs do pipeline) | Sim: login próprio do Airflow (usuário `admin`) |

O instalador cria `<seu-endereço>` sozinho a partir do IP do servidor, com o **sslip.io**. Por exemplo,
para o IP `203.0.113.5` fica `203-0-113-5.sslip.io`. Não precisa comprar domínio. O HTTPS (cadeado) é
automático.

Na nuvem, **o P01 é simulado** (`SIM_INCLUIR_P01=1`): a maquete física fala com o Mosquitto do seu PC,
não com o servidor. O Airflow sobe junto, com o DAG `g17_falha_14d` ligado (o DAG de treino semanal
fica pausado, porque retreinar leva cerca de 1 hora).

## Passo 1: criar a máquina (é você quem faz)

O servidor precisa de:

- **Ubuntu 24.04** (ou 22.04);
- **8 GB de memória**: o pipeline usa ~3,3 GB e o MLflow ~1,7 GB. Com 4 GB o instalador cria uma
  memória extra (swap), mas tudo fica lento;
- **30 GB de disco**;
- as portas **22** (SSH), **80** e **443** liberadas.

Opções para estudante:

- **DigitalOcean pelo GitHub Student Developer Pack** (crédito para estudante): crie um *Droplet*
  Ubuntu 24.04, plano *Basic*, **8 GB / 2 CPUs**. Em "Authentication" escolha **Password** e anote a
  senha.
- **Azure for Students** (crédito sem cartão, com o e-mail da faculdade): crie uma *Máquina Virtual*
  Ubuntu 24.04, tamanho **B2ms (8 GB)**. Em "Portas de entrada" marque **SSH, HTTP e HTTPS**.

Anote o **IP público** que aparece na tela da máquina.

> O crédito de estudante acaba. **Desligue ou apague a máquina depois da Mostra (12/12)**, senão ela
> continua consumindo crédito.

## Passo 2 (opcional): levar o histórico do MLflow do seu PC

Sem este passo, o servidor treina sozinho o modelo de risco por bairro e o de rota (uns minutos). O
**modelo de falha já vem pronto no Git**, então o painel funciona. Mas o MLflow fica sem o histórico
de treinos do modelo de falha, e é ali que o professor vê a comparação XGBoost × Random Forest ×
baselines.

Para levar o histórico (faça **antes** do passo 3):

1. Desligue a demo: dê dois cliques em `PARAR_DEMO.bat`.
2. Dê dois cliques em `applications\deploy\exportar_mlflow.bat`. Ele cria o
   `applications\deploy\mlflow_dados.tgz` (~1 GB; não vai para o Git).
3. Copie o arquivo para o servidor. No PowerShell, troque `IP` pelo IP do servidor:

   ```powershell
   scp "applications\deploy\mlflow_dados.tgz" root@IP:/root/mlflow_dados.tgz
   ```

   Ele pede a senha do servidor. No Azure, o usuário não é `root`: use o usuário que você criou
   (ex.: `azureuser@IP:/home/azureuser/mlflow_dados.tgz`) e, no passo 3, rode o instalador com
   `sudo BACKUP_MLFLOW=/home/azureuser/mlflow_dados.tgz bash instalar.sh`.

## Passo 3: instalar (o script faz tudo)

1. Entre no servidor. No PowerShell, troque `IP` pelo IP do servidor (no Azure, troque `root` pelo seu
   usuário):

   ```powershell
   ssh root@IP
   ```

   Na primeira vez ele pergunta `Are you sure you want to continue connecting?`: digite `yes`. Depois
   digite a senha (ela não aparece enquanto você digita, é normal).

2. Já dentro do servidor, cole estas duas linhas:

   ```bash
   curl -fsSL https://raw.githubusercontent.com/antoniolaprov/g17-iluminacao-inteligente/main/applications/deploy/instalar_servidor.sh -o instalar.sh
   sudo bash instalar.sh
   ```

3. Espere. O script mostra 8 etapas: instala o Docker, baixa o projeto, cria as senhas, liga os
   containers e treina o que faltar. Na primeira vez leva uns **15 a 20 minutos**.

4. No fim aparece um quadro **PRONTO** com os endereços. Para ver o usuário e a senha da API, da
   maquete e do MLflow:

   ```bash
   sudo cat /root/g17_senha_demo.txt
   ```

   Guarde essa senha. Ela é sorteada pelo instalador e **não fica no Git**.

   O arquivo também tem o **login da avaliação** (usuário `avaliacao`), que vale para a API, a
   maquete, o MLflow e o Airflow e pode ser publicado no README. Para escolher essa senha na
   instalação: `sudo SENHA_AVALIACAO=suasenha bash instalar.sh`.

   A senha do Airflow (usuário `admin`) é gerada por ele mesmo:

   ```bash
   cd /opt/g17/applications && sudo docker compose exec airflow cat standalone_admin_password.txt
   ```

O painel fica vazio nos primeiros ~5 minutos, enquanto o parque gera 900 dias de histórico. Depois
disso, um dia simulado passa a cada 60 segundos.

## Passo 4: conferir

Abra no navegador do celular `https://painel.<seu-endereço>`. Deve aparecer o painel do gestor, com o
mapa e as luminárias de maior risco. Se a página não abrir, veja a seção de problemas abaixo.

## Atualizar depois de um commit novo

Entre no servidor (`ssh root@IP`) e rode de novo o mesmo instalador:

```bash
sudo bash instalar.sh
```

Ele faz `git pull`, mantém as senhas e os dados e reinicia só o que mudou.

## Comandos úteis no servidor

Todos rodam dentro de `/opt/g17/applications`:

```bash
cd /opt/g17/applications
alias dc='sudo docker compose -f docker-compose.yml -f docker-compose.nuvem.yml --profile sim --profile airflow'
dc ps                    # o que está rodando
dc logs -f pipeline      # acompanhar o pipeline (ctrl+c para sair)
dc restart gestor        # reiniciar o painel
dc down                  # desligar tudo (os dados ficam guardados)
```

## Se der problema

| Sintoma | O que fazer |
|---|---|
| O navegador diz que o site não existe ou não conecta | Libere as portas **80 e 443** no painel do provedor (firewall da DigitalOcean ou "Rede" da VM no Azure) |
| Aviso de certificado inválido | Espere 2 minutos: o Caddy ainda está pedindo o certificado. Veja com `dc logs caddy` |
| Painel abre, mas sem dados | Normal nos primeiros 5 minutos. Depois disso: `dc logs parque` e `dc logs pipeline` |
| A máquina trava ou fica muito lenta | Pouca memória. Mude para um plano de 8 GB |
| Esqueci a senha | `sudo cat /root/g17_senha_demo.txt` |

## Como funciona por dentro (para a apresentação)

- O `docker-compose.nuvem.yml` usa o mesmo `docker-compose.yml` do PC, com estas mudanças:
  - **fecha todas as portas** dos serviços;
  - acrescenta o **Caddy**, a única porta de entrada (80/443), que faz o HTTPS e pede a senha;
  - deixa o parque mais lento (1 dia a cada 60 s);
  - desliga o retreino automático, para não ocupar a máquina 24 h.
- O MQTT do dashboard da maquete passa pelo Caddy em `wss://api.<seu-endereço>/mqtt`, com senha. A
  porta 1883 (MQTT puro) não fica aberta na internet.
- O PostgreSQL ganha uma senha sorteada, guardada no `applications/.env` do servidor, que fica fora do
  Git.
