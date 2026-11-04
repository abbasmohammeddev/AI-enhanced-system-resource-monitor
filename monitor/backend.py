"""
Component A — Backend Engine (SystemWorker).

THREADING RULE:
    This module runs on a dedicated QThread (see MainWindow).
    It may call psutil and sleep; it must NEVER create or update QWidget objects.

Communication with the UI is only through pyqtSignal emissions.
"""

from __future__ import annotations

import socket
import time
from datetime import datetime
from typing import Any

import psutil
from PyQt6.QtCore import QObject, QThread, pyqtSignal, pyqtSlot

from monitor.config import POLL_INTERVAL_MS, ROOT_MOUNT, TOP_PROCESS_COUNT
from monitor.models import (
    CpuThreadInfo,
    DiskUsageInfo,
    NetworkInterfaceInfo,
    ProcessInfo,
    SystemSnapshot,
    ThermalReading,
)


class SystemWorker(QObject):
    """
    Background worker that collects system metrics in a loop.

    Signals:
        snapshot_ready: carries a SystemSnapshot to the GUI thread
        collection_failed: non-fatal error string for the status bar
    """

    snapshot_ready = pyqtSignal(object)
    collection_failed = pyqtSignal(str)

    def __init__(self, poll_interval_ms: int = POLL_INTERVAL_MS) -> None:
        super().__init__()
        self._poll_interval_ms = poll_interval_ms
        self._running = True
        self._paused = False

        # State for computing network transfer *rates* between polls.
        self._last_net_total: Any = None
        self._last_net_time: float | None = None
        self._last_net_per_nic: dict[str, Any] = {}

        # Prime CPU counters (non-blocking); first real reading comes next poll.
        psutil.cpu_percent(interval=None)

    def set_interval(self, poll_interval_ms: int) -> None:
        """Change sleep duration between polls (minimum 500 ms)."""
        self._poll_interval_ms = max(500, poll_interval_ms)

    @property
    def poll_interval_ms(self) -> int:
        return self._poll_interval_ms

    def set_paused(self, paused: bool) -> None:
        """When paused, the loop still runs but skips data collection."""
        self._paused = paused

    @pyqtSlot()
    def start_polling(self) -> None:
        """
        Worker-thread entry point — connected to QThread.started.

        This while-loop blocks *this* thread only; the GUI thread stays free.
        """
        while self._running:
            if not self._paused:
                try:
                    snapshot = self._collect_snapshot()
                    # Queued connection delivers snapshot to MainWindow on GUI thread.
                    self.snapshot_ready.emit(snapshot)
                except (psutil.Error, OSError) as exc:
                    self.collection_failed.emit(f"OS metrics error: {exc}")
                except Exception as exc:
                    self.collection_failed.emit(f"Unexpected error: {exc}")

            QThread.msleep(self._poll_interval_ms)

    def stop(self) -> None:
        """Tell the polling loop to exit on the next iteration."""
        self._running = False

    def _collect_snapshot(self) -> SystemSnapshot:
        """Gather every metric into one immutable SystemSnapshot."""
        cpu = self._collect_cpu()
        mem = psutil.virtual_memory()
        swap = psutil.swap_memory()
        disks = tuple(self._collect_disks())
        net_ifaces, sent_mbps, recv_mbps, sent_gb, recv_gb = self._collect_network()
        thermal = tuple(self._collect_thermal())

        load_avg = (0.0, 0.0, 0.0)
        try:
            load_avg = tuple(float(x) for x in psutil.getloadavg())
        except (AttributeError, OSError):
            pass

        uptime_seconds = time.time() - psutil.boot_time()
        boot_time = datetime.fromtimestamp(psutil.boot_time()).strftime(
            "%Y-%m-%d %H:%M"
        )

        return SystemSnapshot(
            cpu=cpu,
            ram_total_gb=mem.total / (1024**3),
            ram_used_gb=mem.used / (1024**3),
            ram_available_gb=mem.available / (1024**3),
            ram_percent=float(mem.percent),
            swap_total_gb=swap.total / (1024**3),
            swap_used_gb=swap.used / (1024**3),
            swap_percent=float(swap.percent),
            disks=disks,
            network_interfaces=net_ifaces,
            net_sent_mbps=sent_mbps,
            net_recv_mbps=recv_mbps,
            net_sent_total_gb=sent_gb,
            net_recv_total_gb=recv_gb,
            thermal_sensors=thermal,
            load_avg=load_avg,  # type: ignore[arg-type]
            uptime_seconds=uptime_seconds,
            boot_time=boot_time,
            top_processes=tuple(self._top_processes(limit=TOP_PROCESS_COUNT)),
            collected_at=datetime.now().strftime("%H:%M:%S"),
        )

    def _collect_cpu(self) -> CpuThreadInfo:
        """CPU usage: total %, per-logical-core %, and frequency."""
        total = float(psutil.cpu_percent(interval=None))
        per_core = tuple(
            float(x) for x in psutil.cpu_percent(interval=None, percpu=True)
        )
        physical = psutil.cpu_count(logical=False) or 0
        logical = psutil.cpu_count(logical=True) or len(per_core) or 1

        current_mhz: float | None = None
        max_mhz: float | None = None
        try:
            freq = psutil.cpu_freq()
            if freq:
                current_mhz = float(freq.current) if freq.current else None
                max_mhz = float(freq.max) if freq.max else None
        except (psutil.Error, OSError):
            pass

        return CpuThreadInfo(
            physical_cores=physical,
            logical_threads=logical,
            total_percent=total,
            per_core_percent=per_core,
            current_freq_mhz=current_mhz,
            max_freq_mhz=max_mhz,
        )

    @staticmethod
    def _collect_disks() -> list[DiskUsageInfo]:
        """
        Enumerate mounted filesystems and read usage for each.

        Skips duplicates and mountpoints that raise PermissionError.
        """
        seen_mounts: set[str] = set()
        results: list[DiskUsageInfo] = []

        for part in psutil.disk_partitions(all=False):
            mount = part.mountpoint
            if mount in seen_mounts:
                continue
            seen_mounts.add(mount)
            try:
                usage = psutil.disk_usage(mount)
            except (PermissionError, OSError, FileNotFoundError):
                continue

            results.append(
                DiskUsageInfo(
                    device=part.device,
                    mountpoint=mount,
                    fstype=part.fstype,
                    total_gb=usage.total / (1024**3),
                    used_gb=usage.used / (1024**3),
                    free_gb=usage.free / (1024**3),
                    percent=float(usage.percent),
                )
            )

        # Ensure root mount is present even if partition list order differs.
        if ROOT_MOUNT not in seen_mounts:
            try:
                usage = psutil.disk_usage(ROOT_MOUNT)
                results.insert(
                    0,
                    DiskUsageInfo(
                        device="/",
                        mountpoint=ROOT_MOUNT,
                        fstype="root",
                        total_gb=usage.total / (1024**3),
                        used_gb=usage.used / (1024**3),
                        free_gb=usage.free / (1024**3),
                        percent=float(usage.percent),
                    ),
                )
            except (OSError, PermissionError):
                pass

        results.sort(key=lambda d: d.percent, reverse=True)
        return results

    @staticmethod
    def _collect_thermal() -> list[ThermalReading]:
        """
        Read hardware temperature sensors via psutil.

        On many VMs sensors are missing — returns an empty list (not an error).
        """
        readings: list[ThermalReading] = []
        try:
            temps = psutil.sensors_temperatures()
        except (AttributeError, OSError):
            return readings

        if not temps:
            return readings

        for group, entries in temps.items():
            for entry in entries:
                current = float(entry.current) if entry.current is not None else 0.0
                high = float(entry.high) if entry.high is not None else None
                critical = float(entry.critical) if entry.critical is not None else None
                label = entry.label or group
                status = ThermalReading.status_from_temps(current, high, critical)
                readings.append(
                    ThermalReading(
                        label=label,
                        sensor_group=group,
                        current_c=current,
                        high_c=high,
                        critical_c=critical,
                        status=status,
                    )
                )

        readings.sort(key=lambda r: r.current_c, reverse=True)
        return readings

    def _collect_network(
        self,
    ) -> tuple[tuple[NetworkInterfaceInfo, ...], float, float, float, float]:
        """
        Per-interface stats + system-wide throughput rates.

        Rates are computed from byte counter deltas since the previous poll.
        """
        now = time.time()
        prev_time = (
            self._last_net_time
        )  # Save before overwrite (needed for per-NIC rates).
        counters_total = psutil.net_io_counters()
        counters_per_nic = psutil.net_io_counters(pernic=True) or {}
        if_stats = psutil.net_if_stats()
        if_addrs = psutil.net_if_addrs()

        sent_mbps = recv_mbps = 0.0
        dt_total = 0.001
        if self._last_net_total is not None and prev_time is not None:
            dt_total = max(now - prev_time, 0.001)
            sent_mbps = (
                (counters_total.bytes_sent - self._last_net_total.bytes_sent)
                * 8
                / dt_total
                / 1_000_000
            )
            recv_mbps = (
                (counters_total.bytes_recv - self._last_net_total.bytes_recv)
                * 8
                / dt_total
                / 1_000_000
            )

        self._last_net_total = counters_total
        self._last_net_time = now

        interfaces: list[NetworkInterfaceInfo] = []

        for name, stats in counters_per_nic.items():
            if name == "lo":
                continue  # Skip loopback in the detailed table

            st = if_stats.get(name)
            is_up = bool(st.isup) if st else False
            speed = int(st.speed) if st and st.speed > 0 else None

            ipv4 = ""
            ipv6 = ""
            addrs = if_addrs.get(name, [])
            for addr in addrs:
                if addr.family == socket.AF_INET:
                    ipv4 = addr.address
                elif addr.family == socket.AF_INET6 and not addr.address.startswith(
                    "fe80"
                ):
                    ipv6 = (
                        addr.address[:24] + "…"
                        if len(addr.address) > 24
                        else addr.address
                    )

            nic_sent_mbps = nic_recv_mbps = 0.0
            prev = self._last_net_per_nic.get(name)
            if prev is not None and prev_time is not None:
                dt_nic = max(now - prev_time, 0.001)
                nic_sent_mbps = (
                    (stats.bytes_sent - prev.bytes_sent) * 8 / dt_nic / 1_000_000
                )
                nic_recv_mbps = (
                    (stats.bytes_recv - prev.bytes_recv) * 8 / dt_nic / 1_000_000
                )

            self._last_net_per_nic[name] = stats

            interfaces.append(
                NetworkInterfaceInfo(
                    name=name,
                    is_up=is_up,
                    speed_mbps=speed,
                    ipv4=ipv4 or "—",
                    ipv6=ipv6 or "—",
                    bytes_sent_mbps=max(0.0, nic_sent_mbps),
                    bytes_recv_mbps=max(0.0, nic_recv_mbps),
                    bytes_sent_total_mb=stats.bytes_sent / (1024**2),
                    bytes_recv_total_mb=stats.bytes_recv / (1024**2),
                    packets_sent=stats.packets_sent,
                    packets_recv=stats.packets_recv,
                    errin=stats.errin,
                    errout=stats.errout,
                )
            )

        interfaces.sort(
            key=lambda n: n.bytes_recv_mbps + n.bytes_sent_mbps, reverse=True
        )

        return (
            tuple(interfaces),
            max(0.0, sent_mbps),
            max(0.0, recv_mbps),
            counters_total.bytes_sent / (1024**3),
            counters_total.bytes_recv / (1024**3),
        )

    @staticmethod
    def _top_processes(limit: int) -> list[ProcessInfo]:
        """Return top N processes sorted by memory percent."""
        candidates: list[ProcessInfo] = []
        for proc in psutil.process_iter(
            ["pid", "name", "username", "status", "cpu_percent", "memory_percent"]
        ):
            try:
                info: dict[str, Any] = proc.info
                pid = info.get("pid")
                if pid is None:
                    continue
                mem = info.get("memory_percent")
                if mem is None:
                    continue
                candidates.append(
                    ProcessInfo(
                        pid=int(pid),
                        name=str(info.get("name") or "unknown"),
                        username=str(info.get("username") or "—"),
                        status=str(info.get("status") or "—"),
                        cpu_percent=float(info.get("cpu_percent") or 0.0),
                        memory_percent=float(mem),
                    )
                )
            except (psutil.AccessDenied, psutil.NoSuchProcess, psutil.ZombieProcess):
                continue
            except (psutil.Error, OSError):
                continue

        candidates.sort(key=lambda p: p.memory_percent, reverse=True)
        return candidates[:limit]

    @staticmethod
    def static_system_info() -> dict[str, str]:
        """Static hardware/OS facts (safe to call from GUI thread once at startup)."""
        import platform

        freq = psutil.cpu_freq()
        return {
            "hostname": platform.node(),
            "os": f"{platform.system()} {platform.release()}",
            "architecture": platform.machine(),
            "processor": platform.processor() or "—",
            "physical_cores": str(psutil.cpu_count(logical=False) or "—"),
            "logical_threads": str(psutil.cpu_count(logical=True) or "—"),
            "max_frequency_mhz": f"{freq.max:.0f}" if freq and freq.max else "—",
            "python": platform.python_version(),
        }
