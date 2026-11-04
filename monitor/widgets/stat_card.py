"""
StatCard — compact summary tile (title, big value, subtitle).

Used for uptime, load average, and network totals on the Overview tab.
"""

from __future__ import annotations

from PyQt6.QtWidgets import QFrame, QLabel, QVBoxLayout


class StatCard(QFrame):
    """Small framed card with three lines of text."""

    def __init__(self, title: str, value: str = "—", subtitle: str = "") -> None:
        super().__init__()
        self.setObjectName("statCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)

        self._title = QLabel(title)
        self._title.setObjectName("cardTitle")
        self._value = QLabel(value)
        self._value.setObjectName("cardValue")
        self._subtitle = QLabel(subtitle)
        self._subtitle.setObjectName("detail")

        layout.addWidget(self._title)
        layout.addWidget(self._value)
        layout.addWidget(self._subtitle)

    def set_values(self, value: str, subtitle: str = "") -> None:
        """Update the large value and smaller subtitle line."""
        self._value.setText(value)
        self._subtitle.setText(subtitle)
