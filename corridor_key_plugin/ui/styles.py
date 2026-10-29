"""
Dark VFX theme stylesheet and styling constants for CorridorKey UI.
"""

DARK_THEME_QSS = """
QWidget {
    background-color: #202020;
    color: #e0e0e0;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    font-size: 12px;
}

QMainWindow, QDialog {
    background-color: #1a1a1a;
}

QGroupBox {
    border: 1px solid #333333;
    border-radius: 6px;
    margin-top: 14px;
    padding-top: 10px;
    font-weight: bold;
    color: #4da6ff;
}

QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 10px;
    padding: 0 4px;
}

QLabel {
    color: #cccccc;
}

QLabel#titleLabel {
    font-size: 16px;
    font-weight: bold;
    color: #ffffff;
}

QLabel#gpuLabel {
    color: #34c759;
    font-weight: 500;
}

QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {
    background-color: #2a2a2a;
    border: 1px solid #3a3a3a;
    border-radius: 4px;
    padding: 5px 8px;
    color: #ffffff;
    selection-background-color: #0078d4;
}

QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {
    border: 1px solid #0078d4;
    background-color: #2e2e2e;
}

QComboBox::drop-down {
    border: none;
    width: 20px;
}

QComboBox QAbstractItemView {
    background-color: #2a2a2a;
    border: 1px solid #444444;
    selection-background-color: #0078d4;
    color: #ffffff;
}

QPushButton {
    background-color: #333333;
    border: 1px solid #444444;
    border-radius: 4px;
    padding: 6px 14px;
    color: #ffffff;
    font-weight: 500;
}

QPushButton:hover {
    background-color: #3f3f3f;
    border: 1px solid #555555;
}

QPushButton:pressed {
    background-color: #282828;
}

QPushButton:disabled {
    background-color: #242424;
    border: 1px solid #2d2d2d;
    color: #666666;
}

QPushButton#primaryActionBtn {
    background-color: #0078d4;
    border: 1px solid #1084d8;
    color: #ffffff;
    font-size: 13px;
    font-weight: bold;
    padding: 10px 18px;
    border-radius: 5px;
}

QPushButton#primaryActionBtn:hover {
    background-color: #1084d8;
}

QPushButton#primaryActionBtn:pressed {
    background-color: #0060aa;
}

QPushButton#cancelBtn {
    background-color: #b3261e;
    border: 1px solid #c9342b;
    color: #ffffff;
    font-weight: bold;
    padding: 10px 18px;
    border-radius: 5px;
}

QPushButton#cancelBtn:hover {
    background-color: #c9342b;
}

QProgressBar {
    background-color: #282828;
    border: 1px solid #383838;
    border-radius: 4px;
    text-align: center;
    color: #ffffff;
    font-weight: bold;
    height: 18px;
}

QProgressBar::chunk {
    background-color: #0078d4;
    border-radius: 3px;
}

QSlider::groove:horizontal {
    border: 1px solid #333333;
    height: 4px;
    background: #2a2a2a;
    border-radius: 2px;
}

QSlider::sub-page:horizontal {
    background: #0078d4;
    border-radius: 2px;
}

QSlider::handle:horizontal {
    background: #ffffff;
    border: 1px solid #cccccc;
    width: 14px;
    margin-top: -5px;
    margin-bottom: -5px;
    border-radius: 7px;
}

QSlider::handle:horizontal:hover {
    background: #00a2ff;
}

QCheckBox {
    spacing: 7px;
    color: #e0e0e0;
}

QCheckBox::indicator {
    width: 15px;
    height: 15px;
    border-radius: 3px;
    border: 1px solid #444444;
    background-color: #2a2a2a;
}

QCheckBox::indicator:checked {
    background-color: #0078d4;
    border: 1px solid #0078d4;
}

QScrollArea {
    border: none;
    background-color: transparent;
}

QScrollBar:vertical {
    border: none;
    background: #1a1a1a;
    width: 8px;
    margin: 0px;
}

QScrollBar::handle:vertical {
    background: #3a3a3a;
    min-height: 20px;
    border-radius: 4px;
}

QScrollBar::handle:vertical:hover {
    background: #555555;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QTextEdit#logViewer {
    background-color: #141414;
    border: 1px solid #2a2a2a;
    border-radius: 4px;
    font-family: "Consolas", "Courier New", monospace;
    font-size: 11px;
    color: #a0a0a0;
}
"""
