#!/usr/bin/env bash
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
if [ "${1:-}" = --verificar ]; then
    exec python3 -B "$DIR/verificar.py" "${2:-/etc/fvcoletor/parametros.env}"
fi
# FIM DO MODO SOMENTE LEITURA
[ "$#" = 1 ] || { echo 'uso: provisionar.sh [--verificar] /etc/fvcoletor/parametros.env' >&2; exit 2; }
[ "$(id -u)" = 0 ] || { echo 'requer root' >&2; exit 2; }
# Ubuntu 24.04 apenas; parametros sao dados validados, nunca source/eval.
grep -qx 'VERSION_ID="24.04"' /etc/os-release
grep -qx 'ID=ubuntu' /etc/os-release
PARAM="$1"
CONFIG="$(python3 -B "$DIR/configurar.py" parametros "$PARAM")"
while IFS='=' read -r key value; do
    case "$key" in
        VERSAO) VERSAO="$value" ;; PACOTE_REPO) PACOTE_REPO="$value" ;;
        PLAYWRIGHT_LOCK) PLAYWRIGHT_LOCK="$value" ;; PLAYWRIGHT_VERSAO) PLAYWRIGHT_VERSAO="$value" ;;
    esac
done <<< "$CONFIG"
export DEBIAN_FRONTEND=noninteractive PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_NO_INPUT=1
umask 022
PACOTES=(python3-venv python3-pip openssh-server sudo ufw unattended-upgrades ca-certificates curl gh)
faltantes=()
for p in "${PACOTES[@]}"; do
    [ "$(dpkg-query -W -f='${Status}' "$p" 2>/dev/null || :)" = 'install ok installed' ] || faltantes+=("$p")
done
if [ "${#faltantes[@]}" -gt 0 ]; then
    apt-get update
    apt-get install -y "${faltantes[@]}"
fi
gh attestation verify --help >/dev/null || {
    echo 'gh sem suporte a attestation verify: instale GitHub CLI compativel antes de continuar' >&2
    exit 2
}
if ! id fvcoletor >/dev/null 2>&1; then
    useradd --system --home-dir /var/lib/fvcoletor --create-home --shell /usr/sbin/nologin fvcoletor
fi
# Uma conta preexistente privilegiada nao e convertida silenciosamente.
[ "$(id -u fvcoletor)" -ne 0 ]
[ "$(id -Gn fvcoletor)" = fvcoletor ]
[ "$(getent passwd fvcoletor | cut -d: -f6)" = /var/lib/fvcoletor ]
if [ "$(getent passwd fvcoletor | cut -d: -f7)" != /usr/sbin/nologin ]; then
    usermod --shell /usr/sbin/nologin fvcoletor
fi
for d in /opt/fvcoletor /etc/fvcoletor; do
    [ -d "$d" ] || install -d -m 0755 "$d"
    [ "$(stat -c '%u:%g:%a' "$d")" = 0:0:755 ] || { echo 'diretorio inseguro' >&2; exit 2; }
    [ ! -L "$d" ] || exit 2
done
# Credencial e preparacao deliberadas do operador; nenhuma credencial e criada pelo script.
[ -s /etc/fvcoletor/caixa-token ] || { echo 'configure o token exclusivo da caixa em /etc/fvcoletor/caixa-token' >&2; exit 2; }
[ ! -L /etc/fvcoletor/caixa-token ]
if [ "$(stat -c '%u:%g:%a' /etc/fvcoletor/caixa-token)" != 0:0:600 ]; then
    chown root:root /etc/fvcoletor/caixa-token
    chmod 0600 /etc/fvcoletor/caixa-token
fi
VENV=/opt/fvcoletor/venv
BASE="https://github.com/$PACOTE_REPO/releases/download/v$VERSAO"
WHEEL="/opt/fvcoletor/freoa_verifica-$VERSAO-py3-none-any.whl"
LOCK=/opt/fvcoletor/requirements-lock.txt
ATTEST=(--repo "$PACOTE_REPO" --signer-workflow "$PACOTE_REPO/.github/workflows/release.yml"
        --source-ref "refs/tags/v$VERSAO" --deny-self-hosted-runners)
INSTALAR=1
if [ -x "$VENV/bin/python" ] && [ -f /opt/fvcoletor/instalacao.json ]; then
    if "$VENV/bin/python" -B - "$VERSAO" "$PLAYWRIGHT_LOCK" "$PLAYWRIGHT_VERSAO" <<'PY'
import hashlib,json,sys
from importlib.metadata import version
from pathlib import Path
r=json.loads(Path('/opt/fvcoletor/instalacao.json').read_text())
valid=(r['versao']==sys.argv[1]==version('freoa-verifica') and r['attestation_verificada'] is True
       and version('playwright')==sys.argv[3])
for p,h in ((r['wheel'],r['wheel_sha256']),(r['lock'],r['lock_sha256']),
            (sys.argv[2],r['playwright_lock_sha256'])):
    valid=valid and hashlib.sha256(Path(p).read_bytes()).hexdigest()==h
sys.exit(0 if valid else 1)
PY
    then INSTALAR=0; fi
fi
if [ "$INSTALAR" = 1 ]; then
    curl -fsSL "$BASE/$(basename "$WHEEL")" -o "$WHEEL"
    curl -fsSL "$BASE/requirements-lock.txt" -o "$LOCK"
    gh attestation verify "$WHEEL" "${ATTEST[@]}"
    gh attestation verify "$LOCK" "${ATTEST[@]}"
    SHA="$(sha256sum "$WHEEL" | cut -d' ' -f1)"
    printf 'freoa-verifica[server] @ file://%s --hash=sha256:%s\n' "$WHEEL" "$SHA" > /opt/fvcoletor/wheel.txt
    [ -x "$VENV/bin/python" ] || python3 -m venv "$VENV"
    "$VENV/bin/python" -m pip install --require-hashes -r /opt/fvcoletor/wheel.txt -c "$LOCK"
    "$VENV/bin/python" -m pip install --require-hashes -r "$PLAYWRIGHT_LOCK"
fi
"$VENV/bin/python" -c 'import importlib.metadata as m,sys; sys.exit(m.version("playwright") != sys.argv[1])' "$PLAYWRIGHT_VERSAO"
export PLAYWRIGHT_BROWSERS_PATH=/opt/fvcoletor/chromium
CHROMIUM="$("$VENV/bin/python" -c 'from playwright.sync_api import sync_playwright
with sync_playwright() as p: print(p.chromium.executable_path)')"
if [ ! -x "$CHROMIUM" ]; then
    "$VENV/bin/python" -m playwright install --with-deps chromium
elif ldd "$CHROMIUM" | grep -q 'not found'; then
    "$VENV/bin/python" -m playwright install-deps chromium
fi
"$VENV/bin/python" -B "$DIR/configurar.py" registro "$PARAM" "$WHEEL" "$LOCK"
# Nao usar o Chromium para superar recusas; nenhuma rota nova e habilitada aqui.
python3 -B "$DIR/configurar.py" aplicar "$PARAM"
STATUS="$(ufw status verbose)"
if ! python3 -B "$DIR/verificar.py" --ufw "$STATUS"; then
    # OpenSSH (porta 22) e admitido ANTES de habilitar. sshd -t/porta efetiva conferidos acima.
    ufw --force reset
    ufw default deny incoming
    ufw default allow outgoing
    ufw allow OpenSSH
    ufw --force enable
fi
python3 -B "$DIR/verificar.py" /etc/fvcoletor/parametros.env
