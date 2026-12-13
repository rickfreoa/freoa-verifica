#!/usr/bin/env bash
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
[ "$(id -u)" = 0 ] && [ "$#" = 2 ] || { echo 'uso: root canario.sh https://dominio/mcp /run/token' >&2; exit 2; }
trap 'systemctl stop fvconsulta caddy; exit 1' ERR INT TERM
python3 -B "$DIR/verificar.py"
python3 -B "$DIR/canario.py" "$1" "$2"
