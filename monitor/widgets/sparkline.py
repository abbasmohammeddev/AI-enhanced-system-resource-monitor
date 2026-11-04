"""
SparklineWidget — lightweight live chart without matplotlib/pyqtgraph.

Stores the last N percentage samples and paints a line + fill on paintEvent.
"""

from __future__ import annotations

from collections import deque

from PyQt6.QtCore import QPointF, Qt
from PyQt6.QtGui import QColor, QPainter, QPen, QPolygonF
from PyQt6.QtWidgets import QWidget

from monitor.config import SPARKLINE_HISTORY


class SparklineWidget(QWidget):
    """Mini history chart for 0–100% metrics or auto-scaled rates (network Mbps)."""

    def __init__(
        self,
        color: str = "#3b82f6",
        *,
        percent_scale: bool = True,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._color = QColor(color)
        self._percent_scale = percent_scale
        self._history: deque[float] = deque(maxlen=SPARKLINE_HISTORY)
        self.setMinimumHeight(56)
        self.setMaximumHeight(72)

    def append(self, value: float) -> None:
        """Add one sample and request a repaint on the GUI thread."""
        v = max(0.0, value)
        if self._percent_scale:
            v = min(100.0, v)
        self._history.append(v)
        self.update()

    def recent_peak(self, padding: float = 1.15) -> float:
        """Largest sample in the window (for scaling rate bars)."""
        if not self._history:
            return 1.0
        return max(max(self._history) * padding, 1.0)

    def _y_max(self, values: list[float]) -> float:
        if self._percent_scale:
            return 100.0
        return max(max(values) * 1.15, 1.0)

    def paintEvent(self, _event) -> None:
        """Draw background, line series, and translucent fill under the line."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        painter.fillRect(0, 0, w, h, QColor("#0f172a"))

        if len(self._history) < 2:
            painter.setPen(QColor("#64748b"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Collecting…")
            return

        pen = QPen(self._color, 2)
        painter.setPen(pen)
        values = list(self._history)
        y_max = self._y_max(values)
        step = w / max(len(values) - 1, 1)
        points: list[tuple[float, float]] = []
        for i, v in enumerate(values):
            x = i * step
            y = h - (v / y_max) * (h - 8) - 4
            points.append((x, y))

        for i in range(1, len(points)):
            painter.drawLine(
                int(points[i - 1][0]),
                int(points[i - 1][1]),
                int(points[i][0]),
                int(points[i][1]),
            )

        fill_color = QColor(self._color)
        fill_color.setAlpha(40)
        poly = QPolygonF([QPointF(x, y) for x, y in points])
        poly.append(QPointF(points[-1][0], h))
        poly.append(QPointF(points[0][0], h))
        painter.setBrush(fill_color)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPolygon(poly)
