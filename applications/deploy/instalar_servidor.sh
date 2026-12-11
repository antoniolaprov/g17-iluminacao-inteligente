#!/usr/bin/env bash
# Instala e liga a central do G17 num servidor Linux (Ubuntu 22.04 ou 24.04) na nuvem.
#
# Uso, no servidor (por SSH):
#   curl -fsSL https://raw.githubusercontent.com/antoniolaprov/g17-iluminacao-inteligente/main/applications/deploy/instalar_servidor.sh -o instalar.sh
#   sudo bash instalar.sh
#
# Rodar de novo atualiza o código (git pull) e reinicia o que mudou. Os dados ficam guardados.
# Para levar o histórico do MLflow do PC: gere o mlflow_dados.tgz no PC (exportar_mlflow.bat) e
# copie para /root/mlflow_dados.tgz no servidor ANTES da primeira instalação.
#
# Variáveis opcionais: DOMINIO (padrão: <ip>.sslip.io), REPO, BRANCH, PASTA, TREINAR_FALHA=1.
set -euo pipefail

REPO="${REPO:-https://github.com/antoniolaprov/g17-iluminacao-inteligente.git}"
BRANCH="${BRANCH:-main}"
PASTA="${PASTA:-/opt/g17}"
BACKUP_MLFLOW="${BACKUP_MLFLOW:-/root/mlflow_dados.tgz}"
ARQ_SENHA=/root/g17_senha_demo.txt

passo() { echo; echo "==> $*"; }
[ "$(id -u)" -eq 0 ] || { echo "Rode com sudo: sudo bash $0"; exit 1; }

passo "1/8 Pacotes básicos"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq ca-certificates curl git openssl >/dev/null

passo "2/8 Docker (repositório oficial da Docker)"
if ! docker compose version >/dev/null 2>&1; then
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
  . /etc/os-release
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu ${VERSION_CODENAME} stable" \
    > /etc/apt/sources.list.d/docker.list
  apt-get update -qq
  apt-get install -y -qq docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin >/dev/null
fi
systemctl enable --now docker >/dev/null
docker compose version

passo "3/8 Memória: swap de 4 GB (o Airflow e o pipeline juntos passam de 8 GB nos picos)"
MEM_MB=$(awk '/MemTotal/ {print int($2/1024)}' /proc/meminfo)
if ! swapon --show | grep -q /swapfile; then
  fallocate -l 4G /swapfile && chmod 600 /swapfile && mkswap /swapfile >/dev/null && swapon /swapfile
  grep -q /swapfile /etc/fstab || echo "/swapfile none swap sw 0 0" >> /etc/fstab
  echo "swap criado (RAM: ${MEM_MB} MB)"
else
  echo "ok (RAM: ${MEM_MB} MB)"
fi

passo "4/8 Código do projeto em ${PASTA}"
if [ -d "${PASTA}/.git" ]; then
  # o servidor só roda o código: fica igual ao GitHub (modelos retreinados aqui são gerados de novo;
  # o .env e os volumes do Docker ficam fora do Git e não são tocados)
  git -C "${PASTA}" fetch -q origin "${BRANCH}"
  git -C "${PASTA}" checkout -q -f -B "${BRANCH}" "origin/${BRANCH}"
else
  git clone -q --branch "${BRANCH}" "${REPO}" "${PASTA}"
fi
cd "${PASTA}/applications"
git log --oneline -1
# os serviços gravam modelos e bancos como root, e o Airflow roda com outro usuário (50000):
# todos precisam conseguir regravar essas pastas
mkdir -p backend/dados
chmod -R a+rwX ml/models ml/data backend/dados

passo "5/8 Configuração (applications/.env, fora do Git)"
if [ ! -f .env ]; then
  if [ -z "${DOMINIO:-}" ]; then
    IP=$(curl -4 -fsS --max-time 10 https://api.ipify.org)
    DOMINIO="${IP//./-}.sslip.io"
  fi
  SENHA=$(openssl rand -base64 12 | tr -dc 'A-Za-z0-9' | head -c 12)
  docker pull -q caddy:2.8-alpine >/dev/null
  HASH=$(docker run --rm caddy:2.8-alpine caddy hash-password --plaintext "${SENHA}" | tr -d '\r')
  [ -n "${HASH}" ] || { echo "Não consegui gerar a senha com o Caddy"; exit 1; }
  cat > .env <<EOF
# Gerado por deploy/instalar_servidor.sh em $(date -Iseconds). Não vai para o Git.
DOMINIO=${DOMINIO}
USUARIO_DEMO=g17
SENHA_HASH='${HASH}'
POSTGRES_PASSWORD=$(openssl rand -hex 16)
PARQUE_DIA_S=60
EOF
  chmod 600 .env
  printf 'usuario: g17\nsenha: %s\n' "${SENHA}" > "${ARQ_SENHA}"
  chmod 600 "${ARQ_SENHA}"
  echo "criado; domínio ${DOMINIO}"
else
  echo "já existe; mantido"
fi
DOMINIO=$(grep -E '^DOMINIO=' .env | cut -d= -f2)

# Login da avaliação (pode ir para o README público): o mesmo usuário e senha no Caddy (API, maquete,
# MLflow) e no Airflow (papel "User": vê e dispara DAGs, sem mexer em configurações). Para escolher a
# senha: SENHA_AVALIACAO=... sudo -E bash instalar.sh
if ! grep -q '^SENHA_AVALIACAO=' .env; then
  SENHA_AV="${SENHA_AVALIACAO:-$(openssl rand -base64 12 | tr -dc 'A-Za-z0-9' | head -c 12)}"
  docker pull -q caddy:2.8-alpine >/dev/null
  HASH_AV=$(docker run --rm caddy:2.8-alpine caddy hash-password --plaintext "${SENHA_AV}" | tr -d '\r')
  printf "USUARIO_AVALIACAO=avaliacao\nSENHA_AVALIACAO=%s\nSENHA_AVALIACAO_HASH='%s'\n" "${SENHA_AV}" "${HASH_AV}" >> .env
  printf 'avaliacao (API, maquete, MLflow e Airflow): %s\n' "${SENHA_AV}" >> "${ARQ_SENHA}"
  echo "login da avaliação criado (usuário avaliacao)"
fi

dc() { docker compose -f docker-compose.yml -f docker-compose.nuvem.yml --profile sim --profile airflow "$@"; }

passo "6/8 Histórico do MLflow"
VOLUME=g17-central_mlflow_dados
if [ -f "${BACKUP_MLFLOW}" ] && ! docker volume inspect "${VOLUME}" >/dev/null 2>&1; then
  docker volume create "${VOLUME}" >/dev/null
  docker run --rm -v "${VOLUME}:/dados" -v "$(dirname "${BACKUP_MLFLOW}"):/backup:ro" alpine \
    tar xzf "/backup/$(basename "${BACKUP_MLFLOW}")" -C /dados
  echo "restaurado de ${BACKUP_MLFLOW}"
else
  echo "nada a restaurar (sem ${BACKUP_MLFLOW}, ou o volume já existe)"
fi

passo "7/8 Ligando a central (na primeira vez leva uns 15 minutos)"
dc up -d --build
echo "esperando a API e o MLflow..."
for _ in $(seq 1 90); do
  if dc exec -T api python -c "import urllib.request as u; u.urlopen('http://localhost:8000/saude', timeout=3); u.urlopen('http://mlflow:5000/health', timeout=3)" >/dev/null 2>&1; then
    break
  fi
  sleep 5
done

tem_experimento() {
  dc exec -T api python -c "import urllib.request as u; u.urlopen('http://mlflow:5000/api/2.0/mlflow/experiments/get-by-name?experiment_name=$1', timeout=5)" >/dev/null 2>&1
}
if ! tem_experimento risco_bairro; then
  echo "treinando o modelo de risco por bairro (alguns minutos)..."
  dc run --rm treinar
fi
if ! tem_experimento rota_pedestre; then
  echo "treinando o modelo de rota..."
  dc run --rm --no-deps rota python ml/src/prever_rota.py treinar
  dc restart rota
fi
if ! tem_experimento falha_14d; then
  if [ "${TREINAR_FALHA:-0}" = "1" ]; then
    echo "treinando o modelo de falha em 14 dias (cerca de 1 hora)..."
    dc run --rm --no-deps pipeline python ml/src/treinar_falha.py
  else
    echo "AVISO: o MLflow não tem o experimento falha_14d. O modelo já vem pronto no Git e o painel"
    echo "funciona, mas o histórico de treinos fica vazio. Para tê-lo: copie o mlflow_dados.tgz do PC"
    echo "(antes da 1a instalação) ou rode de novo com TREINAR_FALHA=1 (cerca de 1 hora)."
  fi
fi

# Airflow: usuário da avaliação e DAGs de operação ligados (o de treino semanal fica pausado: ~1 hora)
SENHA_AV=$(grep -E '^SENHA_AVALIACAO=' .env | cut -d= -f2-)
for _ in $(seq 1 60); do
  dc exec -T airflow airflow dags list -o plain 2>/dev/null | grep -q g17_falha_14d && break
  sleep 5
done
if ! dc exec -T airflow airflow users list 2>/dev/null | grep -qw avaliacao; then
  dc exec -T airflow airflow users create -u avaliacao -p "${SENHA_AV}" -r User \
    -f Avaliacao -l G17 -e avaliacao@example.com >/dev/null 2>&1 && echo "Airflow: usuário avaliacao criado"
fi
dc exec -T airflow airflow dags unpause g17_falha_14d >/dev/null 2>&1 || true
dc exec -T airflow airflow dags unpause g17_risco_bairro >/dev/null 2>&1 || true

passo "8/8 Firewall"
if command -v ufw >/dev/null && ufw status | grep -q "Status: active"; then
  ufw allow OpenSSH >/dev/null; ufw allow 80/tcp >/dev/null; ufw allow 443/tcp >/dev/null
  echo "ufw: liberadas as portas 22, 80 e 443"
else
  echo "ufw desligado; libere as portas 80 e 443 no painel do provedor de nuvem"
fi

dc ps --format '{{.Service}}: {{.Status}}'
cat <<EOF

================ PRONTO ================
Painel do gestor (público):  https://painel.${DOMINIO}
Dashboard da maquete:        https://api.${DOMINIO}/maquete?broker=wss://api.${DOMINIO}/mqtt
API (documentação):          https://api.${DOMINIO}/docs
MLflow:                      https://mlflow.${DOMINIO}
Airflow:                     https://airflow.${DOMINIO}  (usuário admin; senha: veja abaixo)
Usuários e senhas (grupo e avaliação): sudo cat ${ARQ_SENHA}
Senha do Airflow: cd ${PASTA}/applications && sudo docker compose exec airflow cat standalone_admin_password.txt

O HTTPS pode levar 1 ou 2 minutos para ficar pronto. O painel fica vazio nos primeiros ~5 minutos,
enquanto o parque gera o histórico. Para ver os logs: cd ${PASTA}/applications && sudo docker compose logs -f
Para desligar: cd ${PASTA}/applications && sudo docker compose -f docker-compose.yml -f docker-compose.nuvem.yml --profile sim --profile airflow down
=========================================
EOF
