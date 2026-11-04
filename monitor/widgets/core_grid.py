"""
Organized grid of per-core CPU usage widgets.

Displays logical CPUs in a fixed column layout so many-core systems stay readable.
"""

from __future__ import annotations

from PyQt6.QtWidgets import QGridLayout, QGroupBox, QLabel, QVBoxLayout, QWidget

from monitor.config import CORE_GRID_COLUMNS
from monitor.widgets.metric_row import MetricRow


class CoreGridWidget(QGroupBox):
    """
    Shows each logical CPU (thread) as a compact progress row in a grid.

    Row label: "Core 0", "Core 1", … (logical index from psutil percpu list).
    """

    def __init__(self, title: str = "Logical CPUs (threads)") -> None:
        super().__init__(title)
        outer = QVBoxLayout(self)

        # Summary line updated from snapshot (physical vs logical counts).
        self._summary = QLabel("—")
        self._summary.setObjectName("detail")
        outer.addWidget(self._summary)

        self._grid_widget = QWidget()
        self._grid = QGridLayout(self._grid_widget)
        self._grid.setSpacing(8)
        outer.addWidget(self._grid_widget)

        self._core_rows: list[MetricRow] = []

    def update_cores(
        self,
        per_core: tuple[float, ...],
        physical_cores: int,
        logical_threads: int,
        current_mhz: float | None,
        max_mhz: float | None,
    ) -> None:
        """Refresh grid cells and summary text from latest snapshot."""
        freq_txt = "—"
        if current_mhz is not None:
            freq_txt = f"{current_mhz:.0f} MHz"
            if max_mhz:
                freq_txt += f" / {max_mhz:.0f} MHz max"

        self._summary.setText(
            f"Physical cores: {physical_cores} · "
            f"Logical threads: {logical_threads} · "
            f"Frequency: {freq_txt}"
        )

        # Create rows on first run or when core count changes (hot-plug rare).
        while len(self._core_rows) < len(per_core):
            idx = len(self._core_rows)
            row = MetricRow(f"Thread {idx}", "#60a5fa", with_chart=False)
            self._core_rows.append(row)
            r, c = divmod(idx, CORE_GRID_COLUMNS)
            self._grid.addWidget(row, r, c)

        for i, pct in enumerate(per_core):
            self._core_rows[i].setVisible(True)
            self._core_rows[i].update_values(pct, f"{pct:.1f}% load")

        for j in range(len(per_core), len(self._core_rows)):
            self._core_rows[j].setVisible(False)
