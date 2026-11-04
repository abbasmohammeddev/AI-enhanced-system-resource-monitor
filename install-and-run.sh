#!/usr/bin/env bash
# Full auto setup + launch (run in YOUR Ubuntu terminal)
set -euo pipefail
cd "$(dirname "$0")"

echo "==> Installing dependencies (needs sudo once)..."
sudo DEBIAN_FRONTEND=noninteractive apt-get update -qq
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y \
  python3 python3-psutil python3-pyqt6

echo "==> Verifying..."
python3 -c "import psutil; from PyQt6.QtWidgets import QApplication; print('Dependencies OK')"

echo "==> Starting System Resource Monitor..."
exec python3 system_resource_monitor.py
