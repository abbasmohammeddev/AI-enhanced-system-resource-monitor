#!/usr/bin/env python3
"""
System Resource Monitor — application entry point.

This file only starts Qt and opens MainWindow. All logic lives under monitor/:
    monitor/backend.py   → SystemWorker on QThread (psutil)
    monitor/frontend/    → MainWindow on GUI thread (widgets)

Run from the project folder:
    python3 system_resource_monitor.py
"""

from __future__ import annotations

import sys

from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import QApplication

from monitor.frontend import MainWindow


def main() -> int:
    """Create QApplication, show main window, run event loop."""
    app = QApplication(sys.argv)
    app.setApplicationName("System Resource Monitor")
    app.setOrganizationName("University Project")
    app.setFont(QFont("Sans Serif", 10))

    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
