#!/usr/bin/env bash
# One-time setup: install OS packages (Ubuntu/Debian)
set -euo pipefail
echo "Installing system dependencies..."
sudo DEBIAN_FRONTEND=noninteractive apt-get update -qq
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y \
  python3 \
  python3-psutil \
  python3-pyqt6
echo "Verifying imports..."
python3 -c "import psutil; from PyQt6.QtWidgets import QApplication; print('OK: psutil + PyQt6 ready')"
echo "Done. Run: ./run.sh"
