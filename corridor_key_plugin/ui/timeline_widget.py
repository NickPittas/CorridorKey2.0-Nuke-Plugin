"""
Timeline scrubber and playback control widget for CorridorKey Studio.
"""
from __future__ import annotations

try:
    from PySide6 import QtCore, QtGui, QtWidgets
except ImportError:
    from PySide2 import QtCore, QtGui, QtWidgets


class TimelineWidget(QtWidgets.QWidget):
    """
    Timeline scrubber slider with Play/Pause, Step +/- 1 and +/- 10 frame controls.
    """

    frame_changed = QtCore.Signal(int)

    def __init__(self, start_frame: int = 1001, end_frame: int = 1050, fps: float = 24.0, parent=None):
        super().__init__(parent)
        self.start_frame = start_frame
        self.end_frame = max(start_frame, end_frame)
        self.current_frame = start_frame
        self.fps = fps
        self.is_playing = False
        self.loop = True

        self._setup_ui()
        self._setup_timer()

    def _setup_ui(self):
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(6, 4, 6, 4)
        layout.setSpacing(8)

        # Step -10
        self.btn_step_back_10 = QtWidgets.QPushButton("◄◄")
        self.btn_step_back_10.setFixedWidth(36)
        self.btn_step_back_10.setToolTip("Step -10 frames")
        self.btn_step_back_10.clicked.connect(lambda: self.step_frames(-10))
        layout.addWidget(self.btn_step_back_10)

        # Step -1
        self.btn_step_back = QtWidgets.QPushButton("◄")
        self.btn_step_back.setFixedWidth(32)
        self.btn_step_back.setToolTip("Step -1 frame (Left Arrow)")
        self.btn_step_back.clicked.connect(lambda: self.step_frames(-1))
        layout.addWidget(self.btn_step_back)

        # Play / Pause
        self.btn_play = QtWidgets.QPushButton("▶")
        self.btn_play.setFixedWidth(40)
        self.btn_play.setToolTip("Play / Pause (Space)")
        self.btn_play.setStyleSheet("font-size: 13px; font-weight: bold;")
        self.btn_play.clicked.connect(self.toggle_play)
        layout.addWidget(self.btn_play)

        # Step +1
        self.btn_step_fwd = QtWidgets.QPushButton("►")
        self.btn_step_fwd.setFixedWidth(32)
        self.btn_step_fwd.setToolTip("Step +1 frame (Right Arrow)")
        self.btn_step_fwd.clicked.connect(lambda: self.step_frames(1))
        layout.addWidget(self.btn_step_fwd)

        # Step +10
        self.btn_step_fwd_10 = QtWidgets.QPushButton("►►")
        self.btn_step_fwd_10.setFixedWidth(36)
        self.btn_step_fwd_10.setToolTip("Step +10 frames")
        self.btn_step_fwd_10.clicked.connect(lambda: self.step_frames(10))
        layout.addWidget(self.btn_step_fwd_10)

        # Start frame label
        self.lbl_start = QtWidgets.QLabel(str(self.start_frame))
        self.lbl_start.setStyleSheet("color: #888888; font-family: monospace;")
        layout.addWidget(self.lbl_start)

        # Scrubber slider
        self.slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self.slider.setRange(self.start_frame, self.end_frame)
        self.slider.setValue(self.current_frame)
        self.slider.valueChanged.connect(self._on_slider_changed)
        layout.addWidget(self.slider, 1)

        # End frame label
        self.lbl_end = QtWidgets.QLabel(str(self.end_frame))
        self.lbl_end.setStyleSheet("color: #888888; font-family: monospace;")
        layout.addWidget(self.lbl_end)

        # Current frame spinbox
        self.spin_frame = QtWidgets.QSpinBox()
        self.spin_frame.setRange(self.start_frame, self.end_frame)
        self.spin_frame.setValue(self.current_frame)
        self.spin_frame.setFixedWidth(75)
        self.spin_frame.setStyleSheet("font-weight: bold; color: #4da6ff;")
        self.spin_frame.valueChanged.connect(self.set_current_frame)
        layout.addWidget(self.spin_frame)

    def _setup_timer(self):
        self.timer = QtCore.QTimer(self)
        interval_ms = int(1000.0 / max(1.0, self.fps))
        self.timer.setInterval(interval_ms)
        self.timer.timeout.connect(self._on_timer_tick)

    def set_range(self, start: int, end: int):
        self.start_frame = start
        self.end_frame = max(start, end)
        self.lbl_start.setText(str(self.start_frame))
        self.lbl_end.setText(str(self.end_frame))

        self.slider.blockSignals(True)
        self.spin_frame.blockSignals(True)
        self.slider.setRange(self.start_frame, self.end_frame)
        self.spin_frame.setRange(self.start_frame, self.end_frame)
        self.slider.blockSignals(False)
        self.spin_frame.blockSignals(False)

        if self.current_frame < self.start_frame or self.current_frame > self.end_frame:
            self.set_current_frame(self.start_frame)

    def set_current_frame(self, frame: int):
        frame = max(self.start_frame, min(self.end_frame, frame))
        if frame == self.current_frame:
            return
        self.current_frame = frame

        self.slider.blockSignals(True)
        self.spin_frame.blockSignals(True)
        self.slider.setValue(self.current_frame)
        self.spin_frame.setValue(self.current_frame)
        self.slider.blockSignals(False)
        self.spin_frame.blockSignals(False)

        self.frame_changed.emit(self.current_frame)

    def _on_slider_changed(self, val: int):
        self.set_current_frame(val)

    def step_frames(self, delta: int):
        self.set_current_frame(self.current_frame + delta)

    def toggle_play(self):
        self.is_playing = not self.is_playing
        if self.is_playing:
            self.btn_play.setText("❚❚")
            self.timer.start()
        else:
            self.btn_play.setText("▶")
            self.timer.stop()

    def _on_timer_tick(self):
        if self.current_frame >= self.end_frame:
            if self.loop:
                self.set_current_frame(self.start_frame)
            else:
                self.toggle_play()
        else:
            self.set_current_frame(self.current_frame + 1)
