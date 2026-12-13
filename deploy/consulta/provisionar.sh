#!/usr/bin/env bash
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
if [ "${1:-}" = --verificar ]; then
    exec python3 -B "$DIR/verificar.py"
fi
# FIM DO MODO SOMENTE LEITURA
[ "$#" = 1 ] && [ "$(id -u)" = 0 ] || { echo 'uso: root provisionar.sh parametros.json' >&2; exit 2; }
grep -qx 'VERSION_ID="24.04"' /etc/os-release
grep -qx 'ID=ubuntu' /etc/os-release
# Tailscale e certificados sao preparados pelo operador; nunca instalar por curl|sh.
command -v tailscale >/dev/null
tailscale status --json | python3 -c 'import json,sys; assert json.load(sys.stdin)["BackendState"] == "Running"'
[ -s /etc/caddy/cert.pem ] && [ -s /etc/caddy/key.pem ]
CONFIG="$(python3 -B "$DIR/configurar.py" validar "$1")"
read -r VERSAO REPO <<< "$CONFIG"
export DEBIAN_FRONTEND=noninteractive PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_INPUT=1
umask 022
apt-get update
apt-get install -y python3-venv ufw caddy unattended-upgrades ca-certificates curl gh openssh-server
gh attestation verify --help >/dev/null
id fvconsulta >/dev/null 2>&1 || useradd --system --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin fvconsulta
[ "$(id -Gn fvconsulta)" = fvconsulta ] && [ "$(id -u fvconsulta)" -ne 0 ]
for d in /opt/fvconsulta /etc/fvconsulta /srv/fvconsulta; do
    [ ! -L "$d" ] || exit 2
    install -d -o root -g root -m 0755 "$d"
done
VENV=/opt/fvconsulta/venv
BASE="https://github.com/$REPO/releases/download/v$VERSAO"
WHEEL="/opt/fvconsulta/freoa_verifica-$VERSAO-py3-none-any.whl"
LOCK=/opt/fvconsulta/requirements-lock.txt
curl -fsSL "$BASE/$(basename "$WHEEL")" -o "$WHEEL"
curl -fsSL "$BASE/requirements-lock.txt" -o "$LOCK"
for file in "$WHEEL" "$LOCK"; do
    gh attestation verify "$file" --repo "$REPO" --signer-workflow "$REPO/.github/workflows/release.yml" --source-ref "refs/tags/v$VERSAO" --deny-self-hosted-runners
done
SHA="$(sha256sum "$WHEEL" | cut -d' ' -f1)"
printf 'freoa-verifica[server] @ file://%s --hash=sha256:%s\n' "$WHEEL" "$SHA" > /opt/fvconsulta/wheel.txt
[ -x "$VENV/bin/python" ] || python3 -m venv "$VENV"
"$VENV/bin/python" -m pip install --require-hashes -r /opt/fvconsulta/wheel.txt -c "$LOCK"
# Recusa release antiga sem a opcao ZDR. Nunca usar checkout mutavel no servico.
"$VENV/bin/python" -B -c 'from freoa_verifica.consulta_zdr import Config; import jwt'
python3 -B "$DIR/configurar.py" aplicar "$1"
sshd -t
caddy validate --config /etc/caddy/Caddyfile
systemctl daemon-reload
systemctl restart systemd-journald ssh caddy
# Firewall dedicado: Tailscale precisa estar operacional ANTES de fechar SSH publico.
ufw --force reset
ufw default deny incoming
ufw default allow outgoing
ufw allow in on tailscale0 to any port 22 proto tcp
ufw allow in on tailscale0 to any port 443 proto tcp
while IFS= read -r faixa; do
    ufw allow from "$faixa" to any port 443 proto tcp
done < <(python3 -B "$DIR/configurar.py" faixas "$DIR/faixas.json")
ufw --force enable
python3 -B "$DIR/verificar.py"
# Nao inicia consulta antes de acervo instalado/reverificado e canario de deploy.
