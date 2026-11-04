# AI-Enhanced System Resource Monitor (HIDS)

Production-style cross-platform desktop application for university coursework: `psutil` backend running on a `QThread`, `PyQt6` frontend on the main thread, connected exclusively by Qt signals.

## Academic Context
This repository serves as a major extension of a core system monitoring tool originally developed for an Operating Systems course. It has now been significantly upgraded and scaled into a Graduation Project for the Information Technology Department at the University of Aden. 

While the original project successfully laid the foundation for multithreaded resource tracking (CPU, RAM, Disk, Processes), this extended version introduces a sophisticated Artificial Intelligence layer and Host-based Intrusion Detection System (HIDS) capabilities.

## Key AI & Security Extensions (Graduation Project)
- **AI Anomaly Detection:** Integrates Scikit-Learn (Isolation Forest) to learn baseline system behavior and automatically flag anomalous resource spikes or suspicious processes in real-time.
- **Malware Behavioral Analysis:** Detects rogue scripts, cryptominers, and memory leak simulations based on thread activity, suspicious execution paths, and undocumented network connections.
- **GPU Monitoring:** Introduces real-time tracking for NVIDIA graphics cards (VRAM, Load, Temperature) to detect hidden background rendering or unauthorized mining.
- **Threat Mitigation:** Provides active control mechanisms to instantly Freeze (SIGSTOP) or Kill (SIGKILL) malicious processes directly from the user interface.
- **Cross-Platform Scaling:** Dynamically scales across high-DPI displays on both Linux (Ubuntu) and Windows environments.

## What's Included (Dashboard Features)

| Tab | What you see |
|-----|----------------|
| **Overview** | RAM, swap, total CPU, uptime, load, system-wide network Mbps |
| **CPU & Threads** | Physical cores vs logical threads, frequency, **grid of per-thread load** |
| **GPU & Security** | NVIDIA VRAM/Load, Isolation Forest anomaly scores, active threat alerts |
| **Storage** | **Every mounted disk** — device, mount, total/used/free GB, **usage % bar** |
| **Network** | Per-interface **UP/DOWN**, IPv4/IPv6, link speed, Mbps up/down, errors |
| **Thermal** | All `psutil` temperature sensors with **Normal/Warm/Hot/Critical** status |
| **Processes** | Top processes by memory/CPU + **AI behavioral classification** |
| **System Info** | Static CPU/OS facts |

**Code:** Every module under `monitor/` is commented for reading line-by-line.
**Alerts:** Banner for high CPU, RAM, any disk, hot thermal sensors, or malware detection.
**Controls:** Pause, 1s/2s/5s refresh, Export JSON, Kill/Freeze Threat.

## Project Structure

```text
system-resource-monitor/
├── system_resource_monitor.py   # Main entry point
├── monitor/
│   ├── config.py                # Intervals, AI thresholds
│   ├── models.py                # SystemSnapshot, ProcessInfo
│   ├── backend.py               # SystemWorker (QThread) & Data Polling
│   ├── ai_engine.py             # Scikit-Learn Isolation Forest & Behavioral Analysis
│   ├── styles.py                # Dark theme and UI scaling definitions
│   ├── widgets/                 # Sparklines, metric rows, stat cards
│   └── frontend/main_window.py  # Tabs, toolbar, UI layout
├── malware_simulators/          # Safe Python scripts for academic testing (miners, leaks)
├── tests/test_models.py
├── requirements.txt
├── setup.sh / run.sh
└── docs/ARCHITECTURE.md
```

## Threading (Defense)

1. `SystemWorker` is a `QObject` **moved to** `QThread` — all `psutil` calls and AI inferences run there.
2. `MainWindow` lives on the **GUI thread** — only updates in `_on_snapshot_ready`.
3. `closeEvent` calls `stop()`, `quit()`, `wait()` for clean shutdown without zombie threads.

See `docs/ARCHITECTURE.md` for diagrams.

## Run

```bash
cd /home/aymasy/Documents/system-resource-monitor

# Ubuntu system packages
./setup.sh && ./run.sh

# Or venv
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python3 system_resource_monitor.py
```

## Tests

```bash
pip install pytest
pytest tests/ -v
```

## Requirements

- Python 3.10+
- psutil >= 5.9
- PyQt6 >= 6.6
- scikit-learn >= 1.3
- nvidia-ml-py (for GPU monitoring)
- Display server (X11/Wayland) for the GUI