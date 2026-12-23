#!/usr/bin/env bash
# Instala o app como serviço systemd. O modelo é scripts/cabeca-de-droid.service.
set -euo pipefail

CURRENT_USER="$(id -un)"
CURRENT_GROUP="$(id -gn)"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
SERVICE_NAME="cabeca-de-droid"
SERVICE_FILE="/etc/systemd/system/${SERVICE_NAME}.service"
TEMPLATE_DIR="/home/ubuntu/Cabeca_de_Droid"
cd "${PROJECT_DIR}"

# --print-unit mostra o arquivo que seria instalado e não altera nada
render_unit() {
    sed -e "s|${TEMPLATE_DIR}|${PROJECT_DIR}|g" \
        -e "s|^User=.*|User=${CURRENT_USER}|" \
        -e "s|^Group=.*|Group=${CURRENT_GROUP}|" \
        -e "s|\"HOST=tailscale\"|\"HOST=${CABECA_HOST:-tailscale}\"|" \
        "${SCRIPT_DIR}/${SERVICE_NAME}.service"
}
if [ "${1:-}" = "--print-unit" ]; then
    render_unit
    exit 0
fi

echo "[1/4] Instalando Python venv..."
if command -v apt-get &> /dev/null; then
    sudo apt-get update -y
    sudo apt-get install -y python3-venv python3-pip curl
elif command -v dnf &> /dev/null; then
    sudo dnf install -y python3 python3-pip python3-virtualenv curl
fi

echo "[2/4] Preparando ${PROJECT_DIR}/venv..."
if [ -d ".venv" ] && [ ! -d "venv" ]; then
    echo "[AVISO] A pasta .venv era a do serviço antigo. O serviço agora usa venv; apague .venv depois de conferir."
fi
[ -d "venv" ] || python3 -m venv venv
venv/bin/pip install --upgrade pip
venv/bin/pip install -r requirements.txt

echo "[3/4] Gravando ${SERVICE_FILE}..."
render_unit | sudo tee "${SERVICE_FILE}" > /dev/null

echo "[4/4] Ativando o serviço..."
sudo systemctl daemon-reload
sudo systemctl enable "${SERVICE_NAME}"
sudo systemctl restart "${SERVICE_NAME}"

echo
echo "Serviço instalado. Defina o PIN antes de acessar de outro aparelho:"
echo "  ${PROJECT_DIR}/venv/bin/python scripts/set_pin.py && sudo systemctl restart ${SERVICE_NAME}"
echo "Estado: sudo systemctl status ${SERVICE_NAME}  |  curl -s http://127.0.0.1:8000/healthz"
echo "Logs:   sudo journalctl -u ${SERVICE_NAME} -f"
