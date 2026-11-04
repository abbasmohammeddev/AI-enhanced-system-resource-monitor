#!/usr/bin/env bash
# Launcher for System Resource Monitor (uses system Python + apt packages)
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONPATH="$(pwd)${PYTHONPATH:+:$PYTHONPATH}"
exec python3 system_resource_monitor.py
