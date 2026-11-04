"""
Component B — Frontend (MainWindow).

THREADING RULE:
    All classes here inherit QWidget and run on the Qt GUI (main) thread.
    Live metrics arrive ONLY through SystemWorker.snapshot_ready.
    Do not call psutil for refreshing labels — use the snapshot payload.

Tab layout (organized by topic):
    1. Overview    — memory, swap, quick system cards
    2. CPU & Threads — total CPU + grid of logical threads
    3. Disk Space   — every disk/mount with usage bars
    4. Network     — per-interface status and throughput
    5. Thermal     — temperature sensors and status
    6. Processes   — top memory consumers
    7. System Info — static hardware facts
"""

from __future__ import annotations

import json
import platform
from pathlib import Path

from PyQt6.QtCore import Qt, QThread, pyqtSlot
from PyQt6.QtGui import QAction, QBrush, QCloseEvent, QColor
from PyQt6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QStatusBar,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from monitor.backend import SystemWorker
from monitor.config import POLL_INTERVAL_MS, REFRESH_OPTIONS_MS, TOP_PROCESS_COUNT
from monitor.models import (
    DiskUsageInfo,
    NetworkInterfaceInfo,
    ProcessInfo,
    SystemSnapshot,
    ThermalReading,
)
from monitor.styles import APP_STYLESHEET
from monitor.widgets import CoreGridWidget, MetricRow, StatCard


def _format_uptime(seconds: float) -> str:
    """Convert seconds to a short human string (e.g. '2d 5h 12m')."""
    days, rem = divmod(int(seconds), 86400)
    hours, rem = divmod(rem, 3600)
    minutes, _ = divmod(rem, 60)
    parts: list[str] = []
    if days:
        parts.append(f"{days}d")
    if hours or days:
        parts.append(f"{hours}h")
    parts.append(f"{minutes}m")
    return " ".join(parts)


def _thermal_color(status: str) -> str:
    """Row background hint for thermal status column."""
    return {
        "Normal": "#166534",
        "Warm": "#a16207",
        "Hot": "#c2410c",
        "Critical": "#991b1b",
        "N/A": "#475569",
    }.get(status, "#475569")


class MainWindow(QMainWindow):
    """
    Main application window — frontend only.

    Wires toolbar controls, tab pages, and signal handlers to SystemWorker.
    """

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("System Resource Monitor")
        self.setMinimumSize(1000, 720)
        self._last_snapshot: SystemSnapshot | None = None

        # ── Toolbar (pause, export, refresh interval) ───────────────────────
        self._build_toolbar()

        # ── Tab pages ───────────────────────────────────────────────────────
        self._tabs = QTabWidget()
        self._tabs.addTab(self._build_overview_tab(), "Overview")
        self._tabs.addTab(self._build_cpu_tab(), "CPU  Threads")
        self._tabs.addTab(self._build_storage_tab(), "Disk Space")
        self._tabs.addTab(self._build_network_tab(), "Network")
        self._tabs.addTab(self._build_thermal_tab(), "Thermal")
        self._tabs.addTab(self._build_processes_tab(), "Processes")
        self._tabs.addTab(self._build_system_tab(), "System Info")

        central = QWidget()
        layout = QVBoxLayout(central)
        layout.setContentsMargins(16, 8, 16, 16)
        layout.addWidget(self._build_header())
        layout.addWidget(self._tabs, stretch=1)
        self.setCentralWidget(central)

        self._status = QStatusBar()
        self.setStatusBar(self._status)
        self._status.showMessage("Starting background worker…")
        self.setStyleSheet(APP_STYLESHEET)

        # ── Process / Thread separation (critical for academic defense) ─────
        # BACKEND: QThread runs SystemWorker.start_polling() with psutil.
        # FRONTEND: This window stays on the GUI thread; slots update widgets.
        self._worker_thread = QThread()
        self._worker = SystemWorker(poll_interval_ms=POLL_INTERVAL_MS)
        self._worker.moveToThread(self._worker_thread)

        self._worker_thread.started.connect(self._worker.start_polling)
        self._worker.snapshot_ready.connect(self._on_snapshot_ready)
        self._worker.collection_failed.connect(self._on_collection_failed)
        self._worker_thread.start()

    # -------------------------------------------------------------------------
    # UI construction (runs once at startup on GUI thread)
    # -------------------------------------------------------------------------

    def _build_toolbar(self) -> None:
        toolbar = QToolBar("Controls")
        toolbar.setMovable(False)
        self.addToolBar(toolbar)

        self._pause_btn = QPushButton("Pause")
        self._pause_btn.setCheckable(True)
        self._pause_btn.clicked.connect(self._toggle_pause)
        toolbar.addWidget(self._pause_btn)

        export_act = QAction("Export JSON", self)
        export_act.triggered.connect(self._export_snapshot)
        toolbar.addAction(export_act)

        toolbar.addWidget(QLabel("  Refresh: "))
        self._interval_combo = QComboBox()
        for ms in REFRESH_OPTIONS_MS:
            self._interval_combo.addItem(f"{ms // 1000}s", ms)
        self._interval_combo.currentIndexChanged.connect(self._on_interval_changed)
        toolbar.addWidget(self._interval_combo)

    def _build_header(self) -> QWidget:
        box = QWidget()
        box.setObjectName("appHeader")
        layout = QVBoxLayout(box)
        layout.setContentsMargins(0, 4, 0, 8)
        layout.setSpacing(4)
        title = QLabel("System Resource Monitor")
        title.setObjectName("title")
        self._subtitle = QLabel(self._static_subtitle())
        self._subtitle.setObjectName("subtitle")
        self._subtitle.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(self._subtitle)
        return box

    def _static_subtitle(self) -> str:
        return (
            f"{platform.system()} {platform.release()} on {platform.node()} · "
            "Live charts update every second — use tabs below for details"
        )

    def _build_overview_tab(self) -> QWidget:
        """Summary cards plus separate live charts for CPU, RAM, and network."""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(12)

        cards = QHBoxLayout()
        self._card_uptime = StatCard("Uptime", "—")
        self._card_load = StatCard("Load Average", "—", "1 / 5 / 15 min")
        self._card_net_up = StatCard("Upload now", "—", "All interfaces")
        self._card_net_down = StatCard("Download now", "—", "All interfaces")
        for card in (
            self._card_uptime,
            self._card_load,
            self._card_net_up,
            self._card_net_down,
        ):
            cards.addWidget(card)
        layout.addLayout(cards)

        cpu_group = QGroupBox("CPU — live usage")
        cpu_layout = QVBoxLayout(cpu_group)
        self._cpu_overview = MetricRow("Processor", "#3b82f6")
        cpu_layout.addWidget(self._cpu_overview)
        layout.addWidget(cpu_group)

        mem_group = QGroupBox("Memory — live usage")
        mem_layout = QVBoxLayout(mem_group)
        self._ram_row = MetricRow("RAM", "#22c55e")
        self._swap_row = MetricRow("Swap", "#a855f7", with_chart=False)
        mem_layout.addWidget(self._ram_row)
        mem_layout.addWidget(self._swap_row)
        layout.addWidget(mem_group)

        net_group = QGroupBox("Network — live speed")
        net_layout = QVBoxLayout(net_group)
        self._net_up_row = MetricRow("Upload", "#06b6d4", rate_mode=True)
        self._net_down_row = MetricRow("Download", "#8b5cf6", rate_mode=True)
        net_layout.addWidget(self._net_up_row)
        net_layout.addWidget(self._net_down_row)
        layout.addWidget(net_group)
        layout.addStretch()
        return tab

    def _build_cpu_tab(self) -> QWidget:
        """Total CPU meter + organized grid of per-thread (logical core) usage."""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        self._cpu_total_row = MetricRow("CPU Total", "#3b82f6")
        layout.addWidget(self._cpu_total_row)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self._core_grid = CoreGridWidget("Logical CPUs / Threads")
        scroll.setWidget(self._core_grid)
        layout.addWidget(scroll, stretch=1)
        return tab

    def _build_storage_tab(self) -> QWidget:
        """All mounted disks with size, used, free, percent, and bar per row."""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        hint = QLabel(
            "How full your drives are. Each row is one partition (e.g. main SSD at /, "
            "Windows dual-boot, USB stick). Check here before installing large apps or "
            "when you see “disk full” warnings."
        )
        hint.setObjectName("detail")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        self._disk_table = QTableWidget(0, 7)
        self._disk_table.setHorizontalHeaderLabels(
            ["Mount", "Device", "Type", "Total GB", "Used GB", "Free GB", "Used %"]
        )
        header = self._disk_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for col in range(1, 7):
            header.setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
        self._disk_table.verticalHeader().setVisible(False)
        self._disk_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._disk_table.setAlternatingRowColors(True)
        layout.addWidget(self._disk_table)
        return tab

    def _build_network_tab(self) -> QWidget:
        """Per-network-interface status, addresses, speed, and live throughput."""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        totals = QHBoxLayout()
        self._net_card_sent = StatCard("System Upload", "—", "Mbps")
        self._net_card_recv = StatCard("System Download", "—", "Mbps")
        totals.addWidget(self._net_card_sent)
        totals.addWidget(self._net_card_recv)
        layout.addLayout(totals)

        self._net_table = QTableWidget(0, 11)
        self._net_table.setHorizontalHeaderLabels(
            [
                "Interface",
                "Status",
                "Link Mbps",
                "IPv4",
                "IPv6",
                "Up Mbps",
                "Down Mbps",
                "Sent MB",
                "Recv MB",
                "Err In",
                "Err Out",
            ]
        )
        nh = self._net_table.horizontalHeader()
        nh.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        nh.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        nh.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self._net_table.verticalHeader().setVisible(False)
        self._net_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._net_table.setAlternatingRowColors(True)
        layout.addWidget(self._net_table)
        return tab

    def _build_thermal_tab(self) -> QWidget:
        """Temperature sensors from psutil.sensors_temperatures() (if available)."""
        tab = QWidget()
        layout = QVBoxLayout(tab)

        self._thermal_note = QLabel(
            "Reading hardware sensors via psutil. If the table is empty, your machine "
            "or VM may not expose thermal data (common in virtual machines)."
        )
        self._thermal_note.setObjectName("detail")
        self._thermal_note.setWordWrap(True)
        layout.addWidget(self._thermal_note)

        self._thermal_table = QTableWidget(0, 6)
        self._thermal_table.setHorizontalHeaderLabels(
            ["Sensor", "Group", "Current °C", "High °C", "Critical °C", "Status"]
        )
        th = self._thermal_table.horizontalHeader()
        th.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for col in range(1, 6):
            th.setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
        self._thermal_table.verticalHeader().setVisible(False)
        self._thermal_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._thermal_table.setAlternatingRowColors(True)
        layout.addWidget(self._thermal_table)
        return tab

    def _build_processes_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        group = QGroupBox(f"Top {TOP_PROCESS_COUNT} Processes by Memory")
        g_layout = QVBoxLayout(group)
        self._process_table = QTableWidget(0, 6)
        self._process_table.setHorizontalHeaderLabels(
            ["PID", "Name", "User", "Status", "CPU %", "Memory %"]
        )
        ph = self._process_table.horizontalHeader()
        ph.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        ph.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        for col in (2, 3, 4, 5):
            ph.setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
        self._process_table.verticalHeader().setVisible(False)
        self._process_table.setSortingEnabled(True)
        self._process_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._process_table.setAlternatingRowColors(True)
        g_layout.addWidget(self._process_table)
        layout.addWidget(group)
        return tab

    def _build_system_tab(self) -> QWidget:
        """Static facts collected once (no worker signal needed for these labels)."""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        group = QGroupBox("Hardware & Operating System")
        grid = QGridLayout(group)
        row = 0
        for key, value in SystemWorker.static_system_info().items():
            key_label = QLabel(key.replace("_", " ").title())
            key_label.setStyleSheet("color: #94a3b8;")
            val_label = QLabel(value)
            val_label.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
            )
            grid.addWidget(key_label, row, 0)
            grid.addWidget(val_label, row, 1)
            row += 1
        layout.addWidget(group)
        layout.addStretch()
        return tab

    # -------------------------------------------------------------------------
    # Signal handlers — GUI thread only
    # -------------------------------------------------------------------------

    @pyqtSlot(object)
    def _on_snapshot_ready(self, snapshot: SystemSnapshot) -> None:
        """
        Central update handler: called every poll when worker emits snapshot_ready.

        Never block here; only assign text/values to widgets.
        """
        self._last_snapshot = snapshot

        self._update_header(snapshot)
        self._update_overview(snapshot)
        self._update_cpu_tab(snapshot)
        self._update_storage_tab(snapshot.disks)
        self._update_network_tab(snapshot)
        self._update_thermal_tab(snapshot.thermal_sensors)
        self._fill_process_table(snapshot.top_processes)

        paused = "paused" if self._pause_btn.isChecked() else "running"
        self._status.showMessage(
            f"Updated {snapshot.collected_at} · worker {paused} · "
            f"every {self._worker.poll_interval_ms // 1000}s"
        )

    def _update_header(self, snapshot: SystemSnapshot) -> None:
        cpu = snapshot.cpu
        disk_note = ""
        if snapshot.disks:
            fullest = max(snapshot.disks, key=lambda d: d.percent)
            disk_note = f" · fullest disk {fullest.mountpoint} {fullest.percent:.0f}%"
        self._subtitle.setText(
            f"CPU {cpu.total_percent:.0f}% · RAM {snapshot.ram_percent:.0f}% · "
            f"↑ {snapshot.net_sent_mbps:.1f} ↓ {snapshot.net_recv_mbps:.1f} Mbps"
            f"{disk_note} · updated {snapshot.collected_at}"
        )

    def _update_overview(self, snapshot: SystemSnapshot) -> None:
        cpu = snapshot.cpu
        self._cpu_overview.update_values(
            cpu.total_percent,
            f"{cpu.total_percent:.1f}% · {cpu.physical_cores} cores · "
            f"{cpu.logical_threads} threads",
        )
        self._ram_row.update_values(
            snapshot.ram_percent,
            f"{snapshot.ram_used_gb:.2f} / {snapshot.ram_total_gb:.2f} GB used · "
            f"{snapshot.ram_available_gb:.2f} GB free",
        )
        self._swap_row.update_values(
            snapshot.swap_percent,
            f"{snapshot.swap_used_gb:.2f} / {snapshot.swap_total_gb:.2f} GB",
        )
        self._net_up_row.update_values(
            snapshot.net_sent_mbps,
            f"{snapshot.net_sent_mbps:.2f} Mbps now · "
            f"{snapshot.net_sent_total_gb:.2f} GB sent since boot",
        )
        self._net_down_row.update_values(
            snapshot.net_recv_mbps,
            f"{snapshot.net_recv_mbps:.2f} Mbps now · "
            f"{snapshot.net_recv_total_gb:.2f} GB received since boot",
        )
        la = snapshot.load_avg
        self._card_uptime.set_values(
            _format_uptime(snapshot.uptime_seconds),
            f"Started {snapshot.boot_time}",
        )
        self._card_load.set_values(
            f"{la[0]:.2f}", f"{la[1]:.2f} / {la[2]:.2f} (5 / 15 min)"
        )
        self._card_net_up.set_values(
            f"{snapshot.net_sent_mbps:.2f} Mbps",
            f"{snapshot.net_sent_total_gb:.2f} GB total",
        )
        self._card_net_down.set_values(
            f"{snapshot.net_recv_mbps:.2f} Mbps",
            f"{snapshot.net_recv_total_gb:.2f} GB total",
        )

    def _update_cpu_tab(self, snapshot: SystemSnapshot) -> None:
        cpu = snapshot.cpu
        self._cpu_total_row.update_values(
            cpu.total_percent,
            f"Physical cores: {cpu.physical_cores} · Logical threads: {cpu.logical_threads}",
        )
        self._core_grid.update_cores(
            cpu.per_core_percent,
            cpu.physical_cores,
            cpu.logical_threads,
            cpu.current_freq_mhz,
            cpu.max_freq_mhz,
        )

    def _update_storage_tab(self, disks: tuple[DiskUsageInfo, ...]) -> None:
        """Fill disk table; add a mini progress bar in the last column."""
        self._disk_table.setRowCount(len(disks))
        for row, disk in enumerate(disks):
            self._disk_table.setItem(row, 0, QTableWidgetItem(disk.mountpoint))
            self._disk_table.setItem(row, 1, QTableWidgetItem(disk.device))
            self._disk_table.setItem(row, 2, QTableWidgetItem(disk.fstype))
            for col, val in ((3, disk.total_gb), (4, disk.used_gb), (5, disk.free_gb)):
                item = QTableWidgetItem(f"{val:.2f}")
                item.setTextAlignment(
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
                )
                self._disk_table.setItem(row, col, item)

            # Column 6: embedded progress bar showing used % for this mount.
            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setValue(min(100, int(round(disk.percent))))
            bar.setFormat(f"{disk.percent:.1f}%")
            bar.setStyleSheet(
                "QProgressBar::chunk { background-color: #f59e0b; border-radius: 4px; }"
            )
            self._disk_table.setCellWidget(row, 6, bar)

    def _update_network_tab(self, snapshot: SystemSnapshot) -> None:
        self._net_card_sent.set_values(
            f"{snapshot.net_sent_mbps:.2f} Mbps", "All interfaces"
        )
        self._net_card_recv.set_values(
            f"{snapshot.net_recv_mbps:.2f} Mbps", "All interfaces"
        )
        self._fill_network_table(snapshot.network_interfaces)

    def _fill_network_table(self, interfaces: tuple[NetworkInterfaceInfo, ...]) -> None:
        self._net_table.setRowCount(len(interfaces))
        for row, nic in enumerate(interfaces):
            self._net_table.setItem(row, 0, QTableWidgetItem(nic.name))
            status = "UP" if nic.is_up else "DOWN"
            status_item = QTableWidgetItem(status)
            if nic.is_up:
                status_item.setForeground(Qt.GlobalColor.green)
            else:
                status_item.setForeground(Qt.GlobalColor.red)
            self._net_table.setItem(row, 1, status_item)
            speed = str(nic.speed_mbps) if nic.speed_mbps else "—"
            self._net_table.setItem(row, 2, QTableWidgetItem(speed))
            self._net_table.setItem(row, 3, QTableWidgetItem(nic.ipv4))
            self._net_table.setItem(row, 4, QTableWidgetItem(nic.ipv6))
            for col, val in (
                (5, nic.bytes_sent_mbps),
                (6, nic.bytes_recv_mbps),
                (7, nic.bytes_sent_total_mb),
                (8, nic.bytes_recv_total_mb),
                (9, nic.errin),
                (10, nic.errout),
            ):
                text = f"{val:.2f}" if isinstance(val, float) else str(val)
                item = QTableWidgetItem(text)
                item.setTextAlignment(
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
                )
                self._net_table.setItem(row, col, item)

    def _update_thermal_tab(self, sensors: tuple[ThermalReading, ...]) -> None:
        if not sensors:
            self._thermal_note.setText(
                "No thermal sensors detected. On Ubuntu bare metal, install lm-sensors; "
                "VMs often report nothing."
            )
        else:
            self._thermal_note.setText(
                f"{len(sensors)} sensor(s) reported by the OS. Status compares current "
                "temperature to high/critical thresholds when available."
            )

        self._thermal_table.setRowCount(len(sensors))
        for row, sensor in enumerate(sensors):
            self._thermal_table.setItem(row, 0, QTableWidgetItem(sensor.label))
            self._thermal_table.setItem(row, 1, QTableWidgetItem(sensor.sensor_group))
            self._thermal_table.setItem(
                row, 2, QTableWidgetItem(f"{sensor.current_c:.1f}")
            )
            self._thermal_table.setItem(
                row,
                3,
                QTableWidgetItem(f"{sensor.high_c:.1f}" if sensor.high_c else "—"),
            )
            self._thermal_table.setItem(
                row,
                4,
                QTableWidgetItem(
                    f"{sensor.critical_c:.1f}" if sensor.critical_c else "—"
                ),
            )
            status_item = QTableWidgetItem(sensor.status)
            status_item.setBackground(QBrush(QColor(_thermal_color(sensor.status))))
            status_item.setForeground(QBrush(QColor("#ffffff")))
            self._thermal_table.setItem(row, 5, status_item)

    def _fill_process_table(self, processes: tuple[ProcessInfo, ...]) -> None:
        self._process_table.setSortingEnabled(False)
        self._process_table.setRowCount(len(processes))
        for row, proc in enumerate(processes):
            self._process_table.setItem(row, 0, QTableWidgetItem(str(proc.pid)))
            self._process_table.setItem(row, 1, QTableWidgetItem(proc.name))
            self._process_table.setItem(row, 2, QTableWidgetItem(proc.username))
            self._process_table.setItem(row, 3, QTableWidgetItem(proc.status))
            for col, val in ((4, proc.cpu_percent), (5, proc.memory_percent)):
                item = QTableWidgetItem(f"{val:.2f}")
                item.setData(Qt.ItemDataRole.UserRole, val)
                item.setTextAlignment(
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
                )
                self._process_table.setItem(row, col, item)
        self._process_table.setSortingEnabled(True)

    @pyqtSlot(str)
    def _on_collection_failed(self, message: str) -> None:
        self._status.showMessage(message)

    def _toggle_pause(self, checked: bool) -> None:
        self._worker.set_paused(checked)
        self._pause_btn.setText("Resume" if checked else "Pause")

    def _on_interval_changed(self, _index: int) -> None:
        ms = self._interval_combo.currentData()
        if ms:
            self._worker.set_interval(int(ms))

    def _export_snapshot(self) -> None:
        if not self._last_snapshot:
            self._status.showMessage("No data to export yet.")
            return
        s = self._last_snapshot
        data = {
            "collected_at": s.collected_at,
            "cpu": {
                "total_percent": s.cpu.total_percent,
                "physical_cores": s.cpu.physical_cores,
                "logical_threads": s.cpu.logical_threads,
                "per_core": list(s.cpu.per_core_percent),
            },
            "ram_percent": s.ram_percent,
            "disks": [
                {
                    "mount": d.mountpoint,
                    "used_gb": d.used_gb,
                    "total_gb": d.total_gb,
                    "percent": d.percent,
                }
                for d in s.disks
            ],
            "thermal": [
                {"label": t.label, "c": t.current_c, "status": t.status}
                for t in s.thermal_sensors
            ],
            "network": [
                {"name": n.name, "up": n.is_up, "down_mbps": n.bytes_recv_mbps}
                for n in s.network_interfaces
            ],
        }
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Export snapshot",
            str(Path.home() / "system_snapshot.json"),
            "JSON (*.json)",
        )
        if path:
            Path(path).write_text(json.dumps(data, indent=2), encoding="utf-8")
            self._status.showMessage(f"Exported to {path}")

    def closeEvent(self, event: QCloseEvent) -> None:
        """Stop worker and join QThread before the window is destroyed."""
        self._worker.stop()
        self._worker_thread.quit()
        if not self._worker_thread.wait(3000):
            self._worker_thread.terminate()
            self._worker_thread.wait()
        event.accept()
