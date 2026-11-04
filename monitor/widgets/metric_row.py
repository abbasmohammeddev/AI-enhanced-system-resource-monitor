"""
Reusable row: title, detail text, progress bar, optional sparkline chart.

Used for CPU, RAM, swap, and individual disk summaries on the dashboard.
"""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QGridLayout, QLabel, QProgressBar, QVBoxLayout, QWidget

from monitor.widgets.sparkline import SparklineWidget


class MetricRow(QWidget):
    """One labeled resource meter (0–100%) with optional history chart."""

    def __init__(
        self,
        title: str,
        color: str,
        *,
        with_chart: bool = True,
        rate_mode: bool = False,
    ) -> None:
        super().__init__()
        self._rate_mode = rate_mode
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        header = QGridLayout()
        self._title = QLabel(title)
        self._title.setStyleSheet("font-weight: 600; color: #cbd5e1;")
        self._detail = QLabel("—")
        self._detail.setObjectName("detail")
        self._detail.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        header.addWidget(self._title, 0, 0)
        header.addWidget(self._detail, 0, 1)
        header.setColumnStretch(1, 1)
        layout.addLayout(header)

        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setTextVisible(True)
        self.bar.setStyleSheet(
            f"QProgressBar::chunk {{ background-color: {color}; border-radius: 5px; }}"
        )
        layout.addWidget(self.bar)

        self.chart: SparklineWidget | None = None
        if with_chart:
            self.chart = SparklineWidget(color=color, percent_scale=not rate_mode)
            layout.addWidget(self.chart)

        if rate_mode:
            self.bar.setFormat("%v Mbps")
        else:
            self.bar.setFormat("%p%")

    def update_values(self, percent: float, detail: str) -> None:
        """Set bar value, detail label, and append point to chart if present."""
        self._detail.setText(detail)
        if self.chart:
            self.chart.append(percent)
        if self._rate_mode and self.chart:
            peak = self.chart.recent_peak()
            bar_val = int(round(min(100, (percent / peak) * 100)))
            self.bar.setValue(bar_val)
            self.bar.setFormat(f"{percent:.2f} Mbps")
        else:
            self.bar.setValue(min(100, int(round(percent))))
            if not self._rate_mode:
                self.bar.setFormat("%p%")
