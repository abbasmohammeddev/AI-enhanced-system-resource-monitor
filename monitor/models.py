"""
Data models (dataclasses) sent from Backend → Frontend via Qt signals.

Every snapshot is immutable (frozen=True) so the GUI thread never races
with the worker thread while reading metrics.
"""

from __future__ import annotations

from dataclasses import dataclass

from monitor.config import (
    ALERT_CPU_PERCENT,
    ALERT_DISK_PERCENT,
    ALERT_RAM_PERCENT,
    ALERT_THERMAL_CELSIUS,
    THERMAL_STATUS_CRITICAL,
    THERMAL_STATUS_HOT,
    THERMAL_STATUS_OK,
    THERMAL_STATUS_WARM,
)


@dataclass(frozen=True)
class ProcessInfo:
    """One process row in the Processes table."""

    pid: int
    name: str
    username: str
    status: str
    cpu_percent: float
    memory_percent: float


@dataclass(frozen=True)
class DiskUsageInfo:
    """Usage for a single mounted filesystem."""

    device: str
    mountpoint: str
    fstype: str
    total_gb: float
    used_gb: float
    free_gb: float
    percent: float


@dataclass(frozen=True)
class ThermalReading:
    """One temperature sensor (may be CPU, GPU, ACPI zone, etc.)."""

    label: str          # e.g. "Package id 0", "acpitz"
    sensor_group: str   # e.g. "coretemp", "acpitz"
    current_c: float
    high_c: float | None
    critical_c: float | None
    status: str         # Normal / Warm / Hot / Critical / N/A

    @staticmethod
    def status_from_temps(
        current: float,
        high: float | None,
        critical: float | None,
    ) -> str:
        """Map raw Celsius to a human-readable thermal status."""
        if critical is not None and current >= critical:
            return THERMAL_STATUS_CRITICAL
        if high is not None and current >= high:
            return THERMAL_STATUS_HOT
        if current >= ALERT_THERMAL_CELSIUS:
            return THERMAL_STATUS_WARM
        return THERMAL_STATUS_OK


@dataclass(frozen=True)
class NetworkInterfaceInfo:
    """Live status for one network adapter."""

    name: str
    is_up: bool
    speed_mbps: int | None      # Link speed if reported by OS
    ipv4: str
    ipv6: str
    bytes_sent_mbps: float      # Transfer rate since last poll
    bytes_recv_mbps: float
    bytes_sent_total_mb: float
    bytes_recv_total_mb: float
    packets_sent: int
    packets_recv: int
    errin: int
    errout: int


@dataclass(frozen=True)
class CpuThreadInfo:
    """Summary of processor topology and per-logical-core load."""

    physical_cores: int
    logical_threads: int
    total_percent: float
    per_core_percent: tuple[float, ...]  # One value per logical CPU
    current_freq_mhz: float | None
    max_freq_mhz: float | None


@dataclass(frozen=True)
class SystemSnapshot:
    """
    Complete metrics bundle emitted once per polling cycle.

    The frontend must treat this as read-only and never mutate it.
    """

    # Processor
    cpu: CpuThreadInfo

    # Memory
    ram_total_gb: float
    ram_used_gb: float
    ram_available_gb: float
    ram_percent: float
    swap_total_gb: float
    swap_used_gb: float
    swap_percent: float

    # All mounted disks with usage (including ROOT_MOUNT).
    disks: tuple[DiskUsageInfo, ...]

    # Network adapters (loopback excluded unless it has traffic).
    network_interfaces: tuple[NetworkInterfaceInfo, ...]
    net_sent_mbps: float   # System-wide totals (all interfaces)
    net_recv_mbps: float
    net_sent_total_gb: float
    net_recv_total_gb: float

    # Temperature sensors (empty if hardware/OS does not expose them).
    thermal_sensors: tuple[ThermalReading, ...]

    # OS load and uptime
    load_avg: tuple[float, float, float]
    uptime_seconds: float
    boot_time: str

    # Top memory consumers
    top_processes: tuple[ProcessInfo, ...]

    collected_at: str

    @property
    def alerts(self) -> list[str]:
        """Build user-visible warning strings for the red banner."""
        warnings: list[str] = []
        if self.cpu.total_percent >= ALERT_CPU_PERCENT:
            warnings.append(f"High CPU: {self.cpu.total_percent:.1f}%")
        if self.ram_percent >= ALERT_RAM_PERCENT:
            warnings.append(f"High RAM: {self.ram_percent:.1f}%")
        for disk in self.disks:
            if disk.percent >= ALERT_DISK_PERCENT:
                warnings.append(f"High disk {disk.mountpoint}: {disk.percent:.1f}%")
        for sensor in self.thermal_sensors:
            if sensor.status in (THERMAL_STATUS_HOT, THERMAL_STATUS_CRITICAL):
                warnings.append(f"Thermal {sensor.label}: {sensor.current_c:.0f}°C ({sensor.status})")
        return warnings
