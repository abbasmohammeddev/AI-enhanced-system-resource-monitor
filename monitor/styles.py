"""
Global Qt stylesheet (dark theme).

Applied once on MainWindow so all tabs share the same look.
"""

APP_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #0a0f1a;
    color: #e2e8f0;
    font-family: "Segoe UI", "Ubuntu", sans-serif;
    font-size: 13px;
}
QWidget#appHeader {
    background-color: #111827;
    border: 1px solid #1e293b;
    border-radius: 12px;
    padding: 4px 12px;
}
QLabel#title {
    font-size: 24px;
    font-weight: 700;
    color: #f8fafc;
    letter-spacing: 0.3px;
}
QLabel#subtitle {
    color: #94a3b8;
    font-size: 13px;
    line-height: 1.4;
}
QLabel#cardTitle {
    font-size: 11px;
    font-weight: 600;
    color: #64748b;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}
QLabel#cardValue {
    font-size: 24px;
    font-weight: 700;
    color: #f8fafc;
}
QLabel#detail { color: #94a3b8; font-size: 12px; }
QGroupBox {
    border: 1px solid #293548;
    border-radius: 12px;
    margin-top: 18px;
    padding: 18px 16px 14px 16px;
    font-weight: 600;
    color: #cbd5e1;
    background-color: #0f172a;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 14px;
    padding: 0 10px;
    color: #e2e8f0;
}
QTabWidget::pane {
    border: 1px solid #293548;
    border-radius: 10px;
    background: #0f172a;
    top: -1px;
}
QTabBar::tab {
    background: #1a2332;
    color: #94a3b8;
    padding: 11px 18px;
    margin-right: 3px;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    font-weight: 500;
}
QTabBar::tab:selected {
    background: #293548;
    color: #f8fafc;
    font-weight: 600;
}
QTabBar::tab:hover:!selected {
    background: #243044;
    color: #cbd5e1;
}
QProgressBar {
    border: none;
    border-radius: 6px;
    background: #1e293b;
    height: 20px;
    text-align: center;
    color: #f8fafc;
    font-size: 11px;
    font-weight: 600;
}
QTableWidget {
    background-color: #1a2332;
    alternate-background-color: #151d2b;
    gridline-color: #293548;
    border: 1px solid #293548;
    border-radius: 10px;
    selection-background-color: #334155;
}
QHeaderView::section {
    background-color: #293548;
    color: #f1f5f9;
    padding: 10px 8px;
    border: none;
    font-weight: 600;
    font-size: 12px;
}
QToolBar {
    background: #111827;
    border-bottom: 1px solid #1e293b;
    spacing: 10px;
    padding: 8px 12px;
}
QPushButton {
    background-color: #293548;
    color: #f1f5f9;
    border: 1px solid #334155;
    border-radius: 8px;
    padding: 8px 16px;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #3d4f66;
    border-color: #475569;
}
QPushButton:checked {
    background-color: #2563eb;
    border-color: #3b82f6;
    color: white;
}
QComboBox {
    background: #1a2332;
    border: 1px solid #475569;
    border-radius: 8px;
    padding: 7px 12px;
    color: #e2e8f0;
    min-width: 64px;
}
QComboBox:hover { border-color: #64748b; }
QStatusBar {
    background-color: #111827;
    color: #94a3b8;
    border-top: 1px solid #1e293b;
    padding: 2px 8px;
}
QFrame#statCard {
    background-color: #1a2332;
    border: 1px solid #293548;
    border-radius: 12px;
}
QFrame#statCard:hover {
    border-color: #475569;
}
QScrollArea { border: none; background: transparent; }
"""
