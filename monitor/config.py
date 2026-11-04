"""
Application configuration — intervals, paths, and alert thresholds.

Edit these values to change default behaviour without touching UI or worker code.
"""

from __future__ import annotations

# How often the background worker polls psutil (milliseconds).
POLL_INTERVAL_MS = 1000

# Root filesystem mount (always included in disk list).
ROOT_MOUNT = "/"

# Number of heavy processes shown in the Processes tab.
TOP_PROCESS_COUNT = 10

# How many past samples each sparkline chart keeps.
SPARKLINE_HISTORY = 60

# Show a red banner when usage exceeds these percentages.
ALERT_CPU_PERCENT = 85.0
ALERT_RAM_PERCENT = 90.0
ALERT_DISK_PERCENT = 90.0
ALERT_THERMAL_CELSIUS = 80.0  # Warning if any sensor at or above this °C

# Toolbar refresh interval choices (milliseconds).
REFRESH_OPTIONS_MS = (1000, 2000, 5000)

# CPU core grid: how many core widgets per row in the UI.
CORE_GRID_COLUMNS = 4

# Thermal status labels (for display, based on current vs high/critical).
THERMAL_STATUS_OK = "Normal"
THERMAL_STATUS_WARM = "Warm"
THERMAL_STATUS_HOT = "Hot"
THERMAL_STATUS_CRITICAL = "Critical"
