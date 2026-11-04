# Architecture v2

## Module map

| Module | Thread | Responsibility |
|--------|--------|----------------|
| `monitor/backend.py` → `SystemWorker` | **QThread** | Poll psutil every N ms, emit `SystemSnapshot` |
| `monitor/frontend/main_window.py` | **GUI** | Tabs, charts, tables; slot `_on_snapshot_ready` |
| `monitor/models.py` | — | Immutable dataclasses cross thread boundary |
| `monitor/widgets/` | **GUI** | Sparkline, progress rows, stat cards |

## Signal flow

```
SystemWorker (worker thread)
    │ snapshot_ready(SystemSnapshot)
    ▼  [Qt queued connection]
MainWindow._on_snapshot_ready (GUI thread)
    ├── MetricRow + SparklineWidget
    ├── StatCards (network, uptime, load)
    ├── QTableWidget (processes)
    └── Alert banner
```

## New metrics (v2)

- **Swap** — `psutil.swap_memory()`
- **Network rates** — delta of `net_io_counters()` between polls
- **Per-core CPU** — `cpu_percent(percpu=True)`
- **Load average** — `getloadavg()` on Linux
- **Processes** — extended fields + top 10

## Controls

- `set_paused(True)` — worker sleeps but thread stays alive
- `set_interval(ms)` — changes sleep duration (500 ms minimum)
- Export — last snapshot serialized to JSON from GUI thread

## Shutdown

`closeEvent` → `worker.stop()` → `thread.quit()` → `wait(3000)` → optional `terminate()`.
