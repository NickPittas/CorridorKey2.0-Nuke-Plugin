"""
Master GUI Dialog for CorridorKey 2.0 VFX Matting Studio.
"""
from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path
from typing import Optional, Dict, Any

try:
    from PySide6 import QtCore, QtGui, QtWidgets
except ImportError:
    from PySide2 import QtCore, QtGui, QtWidgets

from ..core.config import (
    get_corridorkey_root,
    get_default_cache_dir,
    get_gpu_name,
)
from ..core.nuke_bridge import (
    is_nuke_available,
    inspect_node,
    export_comp_to_cache,
    create_read_nodes_from_manifest,
    get_source_preview_frame,
)
from ..core.runner import InferenceWorker
from .styles import DARK_THEME_QSS
from .wipe_viewer import WipeViewer
from .timeline_widget import TimelineWidget


class CorridorKeyDialog(QtWidgets.QDialog):
    """
    Complete Standalone-style GUI Dialog for CorridorKey 2.0.
    """

    def __init__(self, nuke_node=None, parent=None):
        super().__init__(parent)
        self.nuke_node = nuke_node
        self.node_info = inspect_node(nuke_node)
        self.active_manifest_path: Optional[str] = None
        self.preview_manifest: Optional[Dict[str, Any]] = None
        self.worker_thread: Optional[QtCore.QThread] = None
        self.worker: Optional[InferenceWorker] = None
        self.start_time: float = 0.0
        self.active_result_layer: str = "cutout"
        self.layer_buttons: Dict[str, QtWidgets.QPushButton] = {}
        self.mode_buttons: Dict[str, QtWidgets.QPushButton] = {}
        self._results_already_loaded: bool = False

        node_title_suffix = f" [{nuke_node.name()}]" if (nuke_node and hasattr(nuke_node, "name")) else ""
        self.setWindowTitle(f"CorridorKey 2.0 — AI Matting & Keying Studio{node_title_suffix}")
        self.resize(1360, 880)
        self.setStyleSheet(DARK_THEME_QSS)

        self._setup_ui()
        self._populate_initial_data()

    def _setup_ui(self):
        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.setContentsMargins(12, 10, 12, 10)
        main_layout.setSpacing(8)

        # Top Header Bar
        main_layout.addWidget(self._build_header_bar())

        # Central Splitter (Left: Viewer + Timeline, Right: Control Panels)
        splitter = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
        splitter.setHandleWidth(6)

        left_widget = self._build_left_viewer_panel()
        right_widget = self._build_right_controls_panel()

        splitter.addWidget(left_widget)
        splitter.addWidget(right_widget)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        main_layout.addWidget(splitter, 1)

        # Bottom Action Bar
        main_layout.addWidget(self._build_bottom_bar())

    def _build_header_bar(self) -> QtWidgets.QWidget:
        header = QtWidgets.QWidget()
        h_layout = QtWidgets.QHBoxLayout(header)
        h_layout.setContentsMargins(4, 2, 4, 2)

        title = QtWidgets.QLabel("CORRIDORKEY 2.0")
        title.setObjectName("titleLabel")
        h_layout.addWidget(title)

        subtitle = QtWidgets.QLabel("v2.0 Native-Resolution Raw Video & Frame Inference")
        subtitle.setStyleSheet("color: #777777; margin-left: 8px;")
        h_layout.addWidget(subtitle)

        gui_credit = QtWidgets.QLabel("GUI by Strickly0")
        gui_credit.setStyleSheet("color: #5f9ea0; margin-left: 12px;")
        gui_credit.setToolTip(
            "CorridorKey 2.0 model by Zachary Harris in collaboration with "
            "Niko and Corridor Digital. GUI by Strickly0."
        )
        h_layout.addWidget(gui_credit)

        h_layout.addStretch(1)

        gpu_name = get_gpu_name()
        gpu_badge = QtWidgets.QLabel(f"● GPU: {gpu_name}")
        gpu_badge.setObjectName("gpuLabel")
        h_layout.addWidget(gpu_badge)

        return header

    def _build_left_viewer_panel(self) -> QtWidgets.QWidget:
        panel = QtWidgets.QWidget()
        v_layout = QtWidgets.QVBoxLayout(panel)
        v_layout.setContentsMargins(0, 0, 0, 0)
        v_layout.setSpacing(6)

        # Toolbar Row 1: View Modes & Fit Button
        tb_mode = QtWidgets.QHBoxLayout()
        tb_mode.setSpacing(6)

        lbl_mode = QtWidgets.QLabel("View:")
        lbl_mode.setStyleSheet("font-weight: bold; color: #888888;")
        tb_mode.addWidget(lbl_mode)

        self.mode_buttons = {}
        modes = [
            ("◄ Source (A)", "A Only"),
            ("Split Wipe", "Wipe"),
            ("Result (B) ►", "B Only"),
            ("Side-by-Side", "Side-by-Side"),
        ]
        for label, m_key in modes:
            btn = QtWidgets.QPushButton(label)
            btn.setFixedHeight(26)
            btn.clicked.connect(lambda checked=False, m=m_key: self._set_wipe_mode(m))
            self.mode_buttons[m_key] = btn
            tb_mode.addWidget(btn)

        tb_mode.addStretch(1)

        self.btn_fit = QtWidgets.QPushButton("Fit View")
        self.btn_fit.setFixedHeight(26)
        self.btn_fit.clicked.connect(lambda: self.viewer.fit_to_view())
        tb_mode.addWidget(self.btn_fit)

        v_layout.addLayout(tb_mode)

        # Toolbar Row 2: Result Layer (B) Switcher
        tb_layer = QtWidgets.QHBoxLayout()
        tb_layer.setSpacing(6)

        lbl_layer = QtWidgets.QLabel("Result Layer (B):")
        lbl_layer.setStyleSheet("font-weight: bold; color: #888888;")
        tb_layer.addWidget(lbl_layer)

        self.layer_buttons = {}
        layers = [
            ("Cutout (over Checker)", "cutout"),
            ("Checkerboard Comp", "checker"),
            ("Alpha Matte", "alpha"),
            ("Despilled FG", "fg"),
        ]
        for label, l_key in layers:
            btn = QtWidgets.QPushButton(label)
            btn.setFixedHeight(26)
            btn.clicked.connect(lambda checked=False, lk=l_key: self._set_result_layer(lk))
            self.layer_buttons[l_key] = btn
            tb_layer.addWidget(btn)

        tb_layer.addStretch(1)
        v_layout.addLayout(tb_layer)

        # Wipe Viewer
        self.viewer = WipeViewer()
        v_layout.addWidget(self.viewer, 1)

        # Timeline Bar
        self.timeline = TimelineWidget(
            start_frame=self.node_info["source_first"],
            end_frame=self.node_info["source_last"],
            fps=self.node_info["fps"],
        )
        self.timeline.frame_changed.connect(self._on_frame_scrubbed)
        v_layout.addWidget(self.timeline)

        return panel

    def _build_right_controls_panel(self) -> QtWidgets.QWidget:
        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)

        content = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(content)
        layout.setContentsMargins(6, 0, 6, 0)
        layout.setSpacing(12)

        # 1. Source & Frame Range Group
        grp_source = QtWidgets.QGroupBox("Source Footage & Frame Range")
        f_layout = QtWidgets.QFormLayout(grp_source)
        f_layout.setContentsMargins(10, 14, 10, 10)
        f_layout.setSpacing(8)

        self.txt_source = QtWidgets.QLineEdit()
        self.btn_browse_source = QtWidgets.QPushButton("Browse...")
        self.btn_browse_source.clicked.connect(self._browse_source)
        h_src = QtWidgets.QHBoxLayout()
        h_src.addWidget(self.txt_source, 1)
        h_src.addWidget(self.btn_browse_source)
        f_layout.addRow("Input:", h_src)

        h_range = QtWidgets.QHBoxLayout()
        self.spin_first = QtWidgets.QSpinBox()
        self.spin_first.setRange(-999999, 999999)
        self.spin_first.setValue(self.node_info["source_first"])
        self.spin_first.valueChanged.connect(self._on_range_changed)

        self.spin_last = QtWidgets.QSpinBox()
        self.spin_last.setRange(-999999, 999999)
        self.spin_last.setValue(self.node_info["source_last"])
        self.spin_last.valueChanged.connect(self._on_range_changed)

        h_range.addWidget(QtWidgets.QLabel("Start:"))
        h_range.addWidget(self.spin_first)
        h_range.addWidget(QtWidgets.QLabel("End:"))
        h_range.addWidget(self.spin_last)
        f_layout.addRow("Frames:", h_range)

        # Single frame preview test button
        self.btn_test_frame = QtWidgets.QPushButton("⚡ Test Current Frame (Fast Preview)")
        self.btn_test_frame.setStyleSheet("background-color: #2b4c6f; color: #ffffff; font-weight: bold;")
        self.btn_test_frame.clicked.connect(self._run_single_frame_test)
        f_layout.addRow("", self.btn_test_frame)

        layout.addWidget(grp_source)

        # 2. Hints Configuration Group
        grp_hints = QtWidgets.QGroupBox("Matte / Roto Hints")
        h_flayout = QtWidgets.QFormLayout(grp_hints)
        h_flayout.setContentsMargins(10, 14, 10, 10)
        h_flayout.setSpacing(8)

        self.combo_hint_mode = QtWidgets.QComboBox()
        self.combo_hint_mode.addItems(["No Hint (Automatic Subject Isolation)",
                                       "First-Frame Hint (Frame 1 Matte)",
                                       "Sequence / Video Hint (Full Sequence Roto)"])
        self.combo_hint_mode.currentIndexChanged.connect(self._on_hint_mode_changed)
        h_flayout.addRow("Hint Mode:", self.combo_hint_mode)

        self.txt_hint = QtWidgets.QLineEdit()
        self.btn_browse_hint = QtWidgets.QPushButton("Browse...")
        self.btn_browse_hint.clicked.connect(self._browse_hint)
        h_hint = QtWidgets.QHBoxLayout()
        h_hint.addWidget(self.txt_hint, 1)
        h_hint.addWidget(self.btn_browse_hint)
        h_flayout.addRow("Hint Path:", h_hint)

        h_qual = QtWidgets.QHBoxLayout()
        self.slider_hint_quality = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self.slider_hint_quality.setRange(50, 100)
        self.slider_hint_quality.setValue(95)
        self.lbl_hint_quality = QtWidgets.QLabel("0.95")
        self.slider_hint_quality.valueChanged.connect(
            lambda v: self.lbl_hint_quality.setText(f"{v/100:.2f}")
        )
        h_qual.addWidget(self.slider_hint_quality, 1)
        h_qual.addWidget(self.lbl_hint_quality)
        h_flayout.addRow("Hint Trust:", h_qual)

        self.chk_carry_hint = QtWidgets.QCheckBox("Carry Hint Across Entire Sequence")
        self.chk_carry_hint.setChecked(True)
        h_flayout.addRow("", self.chk_carry_hint)

        layout.addWidget(grp_hints)

        # 3. Despill & Keying
        grp_despill = QtWidgets.QGroupBox("Despill & Color Processing")
        d_flayout = QtWidgets.QFormLayout(grp_despill)
        d_flayout.setContentsMargins(10, 14, 10, 10)
        d_flayout.setSpacing(8)

        h_despill = QtWidgets.QHBoxLayout()
        self.slider_despill = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self.slider_despill.setRange(0, 100)
        self.slider_despill.setValue(50)
        self.lbl_despill = QtWidgets.QLabel("0.50")
        self.slider_despill.valueChanged.connect(
            lambda v: self.lbl_despill.setText(f"{v/100:.2f}")
        )
        h_despill.addWidget(self.slider_despill, 1)
        h_despill.addWidget(self.lbl_despill)
        d_flayout.addRow("Despill Strength:", h_despill)

        layout.addWidget(grp_despill)

        # 4. Outputs & Format
        grp_outputs = QtWidgets.QGroupBox("Outputs & Formats")
        o_flayout = QtWidgets.QFormLayout(grp_outputs)
        o_flayout.setContentsMargins(10, 14, 10, 10)
        o_flayout.setSpacing(8)

        h_chk = QtWidgets.QHBoxLayout()
        self.chk_cutout = QtWidgets.QCheckBox("Cutout (RGBA)")
        self.chk_cutout.setChecked(True)
        self.chk_fg = QtWidgets.QCheckBox("Despilled FG")
        self.chk_fg.setChecked(True)
        self.chk_checker = QtWidgets.QCheckBox("Checkerboard Comp")
        self.chk_checker.setChecked(True)
        self.chk_alpha = QtWidgets.QCheckBox("Alpha Matte")
        self.chk_alpha.setChecked(True)
        h_chk.addWidget(self.chk_cutout)
        h_chk.addWidget(self.chk_fg)
        h_chk.addWidget(self.chk_checker)
        h_chk.addWidget(self.chk_alpha)
        o_flayout.addRow("Output Passes:", h_chk)

        self.combo_format = QtWidgets.QComboBox()
        self.combo_format.addItems([
            "OpenEXR (Half 16-bit, Scene-Linear HDR) [Recommended]",
            "OpenEXR (Float 32-bit, Scene-Linear HDR)",
            "Video Preview (x264 MP4/MOV)",
        ])
        o_flayout.addRow("Format:", self.combo_format)

        self.txt_output_dir = QtWidgets.QLineEdit()
        self.btn_browse_out = QtWidgets.QPushButton("Browse...")
        self.btn_browse_out.clicked.connect(self._browse_output_dir)
        h_out = QtWidgets.QHBoxLayout()
        h_out.addWidget(self.txt_output_dir, 1)
        h_out.addWidget(self.btn_browse_out)
        o_flayout.addRow("Save To:", h_out)

        self.chk_renumber = QtWidgets.QCheckBox("Renumber EXR sequence to match Nuke timeline frames (e.g. 1001-1050)")
        self.chk_renumber.setChecked(True)
        o_flayout.addRow("", self.chk_renumber)

        layout.addWidget(grp_outputs)

        # 5. Temporal Context & Performance
        grp_perf = QtWidgets.QGroupBox("Time Awareness & Performance")
        p_flayout = QtWidgets.QFormLayout(grp_perf)
        p_flayout.setContentsMargins(10, 14, 10, 10)
        p_flayout.setSpacing(8)

        self.combo_time_awareness = QtWidgets.QComboBox()
        self.combo_time_awareness.addItems([
            "Auto (Optimal temporal window for GPU VRAM)",
            "Max Stability / 80 frames (Best Edge Coherence)",
            "High / 48 frames (Balanced Production)",
            "Medium / 24 frames (Moderate VRAM)",
            "Low / 8 frames (Minimal Memory)",
            "Off / Single Frame (Per-Frame Keying, 0 Time Awareness)",
        ])
        p_flayout.addRow("Time Awareness:", self.combo_time_awareness)

        self.combo_vram = QtWidgets.QComboBox()
        self.combo_vram.addItems(["Auto (Dynamic memory allocation)", "Low VRAM Mode (Staged inference for 4K/8K)", "Standard"])
        p_flayout.addRow("VRAM Profile:", self.combo_vram)

        self.combo_scale = QtWidgets.QComboBox()
        self.combo_scale.addItems(["1.0x (100% Native Resolution)", "0.75x", "0.50x (Fast Half-Res)"])
        p_flayout.addRow("Model Scale:", self.combo_scale)

        layout.addWidget(grp_perf)

        # 6. Execution & Progress
        grp_exec = QtWidgets.QGroupBox("Render & Progress")
        e_layout = QtWidgets.QVBoxLayout(grp_exec)
        e_layout.setContentsMargins(10, 14, 10, 10)
        e_layout.setSpacing(8)

        self.progress_bar = QtWidgets.QProgressBar()
        self.progress_bar.setValue(0)
        e_layout.addWidget(self.progress_bar)

        self.lbl_status = QtWidgets.QLabel("Ready.")
        self.lbl_status.setStyleSheet("color: #a0a0a0; font-style: italic;")
        e_layout.addWidget(self.lbl_status)

        h_exec_btns = QtWidgets.QHBoxLayout()
        self.btn_run = QtWidgets.QPushButton("RENDER FULL SEQUENCE")
        self.btn_run.setObjectName("primaryActionBtn")
        self.btn_run.clicked.connect(self._start_full_inference)
        h_exec_btns.addWidget(self.btn_run, 2)

        self.btn_cancel = QtWidgets.QPushButton("Cancel")
        self.btn_cancel.setObjectName("cancelBtn")
        self.btn_cancel.setEnabled(False)
        self.btn_cancel.clicked.connect(self._cancel_inference)
        h_exec_btns.addWidget(self.btn_cancel, 1)

        e_layout.addLayout(h_exec_btns)

        # Collapsible log viewer
        self.txt_log = QtWidgets.QTextEdit()
        self.txt_log.setObjectName("logViewer")
        self.txt_log.setReadOnly(True)
        self.txt_log.setFixedHeight(110)
        e_layout.addWidget(self.txt_log)

        layout.addWidget(grp_exec)

        layout.addStretch(1)
        scroll.setWidget(content)
        return scroll

    def _build_bottom_bar(self) -> QtWidgets.QWidget:
        bar = QtWidgets.QWidget()
        h_layout = QtWidgets.QHBoxLayout(bar)
        h_layout.setContentsMargins(4, 6, 4, 2)

        self.chk_auto_read = QtWidgets.QCheckBox("Automatically load Read nodes in Nuke upon completion / window close")
        self.chk_auto_read.setChecked(True)
        h_layout.addWidget(self.chk_auto_read)

        h_layout.addStretch(1)

        self.btn_load_nuke = QtWidgets.QPushButton("Load Results into Nuke")
        self.btn_load_nuke.setStyleSheet("font-weight: bold; background-color: #2e7d32; color: #ffffff;")
        self.btn_load_nuke.setEnabled(False)
        self.btn_load_nuke.clicked.connect(self._apply_results_to_nuke)
        h_layout.addWidget(self.btn_load_nuke)

        self.btn_close = QtWidgets.QPushButton("Close")
        self.btn_close.clicked.connect(self.close)
        h_layout.addWidget(self.btn_close)

        return bar

    def _populate_initial_data(self):
        # Set source path
        src_path = self.node_info["source_path"]
        if src_path:
            self.txt_source.setText(src_path)
        elif self.node_info["is_comp_stream"]:
            self.txt_source.setText(f"[Nuke Comp Stream: {self.node_info['node_name']}]")

        # Set hint path
        hint_path = self.node_info["hint_path"]
        if self.node_info["has_hint"]:
            self.txt_hint.setText(hint_path)
            # A connected Nuke input represents a timeline stream. It is baked
            # automatically before inference, including Read -> Dot chains and
            # procedural nodes such as Roto/RotoPaint/Grade.
            self.combo_hint_mode.setCurrentIndex(2)
        else:
            self.combo_hint_mode.setCurrentIndex(0)
            self.txt_hint.setEnabled(False)
            self.btn_browse_hint.setEnabled(False)

        # Default output directory
        default_out = get_default_cache_dir() / "renders"
        default_out.mkdir(parents=True, exist_ok=True)
        self.txt_output_dir.setText(str(default_out))

        # Default active mode & layer
        self._set_wipe_mode("Wipe")
        self._set_result_layer("cutout")

        # Automatically load and display initial source frame right away!
        current_f = self.timeline.current_frame
        src_preview = self._get_initial_source_frame(current_f, force_refresh=True)
        if src_preview:
            self.viewer.set_images(src_preview, None)
            QtCore.QTimer.singleShot(80, self.viewer.fit_to_view)

    def _get_initial_source_frame(self, frame_num: int, force_refresh: bool = False) -> Optional[str]:
        """Fetch or generate a quick sRGB JPEG preview for the source image at frame_num."""
        src_text = self.txt_source.text().strip()
        if "[" in src_text and is_nuke_available():
            try:
                import nuke
                src_text = nuke.tcl("subst", src_text)
            except Exception:
                pass
        cache_dir = get_default_cache_dir() / "preview_cache"
        return get_source_preview_frame(self.nuke_node, src_text, frame_num, cache_dir, force_refresh=force_refresh)

    def _set_wipe_mode(self, mode: str):
        self.viewer.set_wipe_mode(mode)
        for m_key, btn in self.mode_buttons.items():
            if m_key == mode:
                btn.setStyleSheet("background-color: #0078d4; color: #ffffff; font-weight: bold; border-radius: 4px;")
            else:
                btn.setStyleSheet("background-color: #2e2e2e; color: #cccccc; border-radius: 4px;")

    def _set_result_layer(self, layer_key: str):
        self.active_result_layer = layer_key
        layer_names = {
            "cutout": "CUTOUT (RGBA)",
            "checker": "CHECKERBOARD COMP",
            "alpha": "ALPHA MATTE",
            "fg": "DESPILLED FG",
        }
        self.viewer.set_layer_b_name(layer_names.get(layer_key, layer_key.upper()))
        for l_key, btn in self.layer_buttons.items():
            if l_key == layer_key:
                btn.setStyleSheet("background-color: #0078d4; color: #ffffff; font-weight: bold; border-radius: 4px;")
            else:
                btn.setStyleSheet("background-color: #2e2e2e; color: #cccccc; border-radius: 4px;")
        self._update_viewer_frame()

    def _on_wipe_mode_changed(self, mode: str):
        self._set_wipe_mode(mode)

    def _on_hint_mode_changed(self, idx: int):
        has_hint = idx > 0
        self.txt_hint.setEnabled(has_hint)
        self.btn_browse_hint.setEnabled(has_hint)

    def _on_range_changed(self):
        f1 = self.spin_first.value()
        f2 = self.spin_last.value()
        self.timeline.set_range(f1, f2)

    def _browse_source(self):
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "Select Input Video or Frame", "",
            "Video & Images (*.mp4 *.mov *.exr *.png *.jpg *.jpeg);;All Files (*)"
        )
        if path:
            self.txt_source.setText(path)
            src_preview = self._get_initial_source_frame(self.timeline.current_frame, force_refresh=True)
            if src_preview:
                self.viewer.set_images(src_preview, None)
                QtCore.QTimer.singleShot(50, self.viewer.fit_to_view)

    def _browse_hint(self):
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "Select Hint Matte or Video", "",
            "Images & Videos (*.png *.exr *.jpg *.mp4 *.mov);;All Files (*)"
        )
        if path:
            self.txt_hint.setText(path)

    def _browse_output_dir(self):
        folder = QtWidgets.QFileDialog.getExistingDirectory(self, "Select Output Directory")
        if folder:
            self.txt_output_dir.setText(folder)

    def _prepare_cli_args(self, start_frame: int, end_frame: int) -> Dict[str, Any]:
        """Prepare CLI arguments dict for the backend inference worker."""
        input_src = self.txt_source.text().strip()
        if "[" in input_src and is_nuke_available():
            try:
                import nuke
                input_src = nuke.tcl("subst", input_src)
            except Exception:
                pass

        # Handle Nuke comp stream baking
        if self.node_info["is_comp_stream"] and is_nuke_available():
            self._log("Comp stream detected. Caching input frames from Nuke...")
            cache_dir = get_default_cache_dir() / "temp_input_cache"
            cached_folder = export_comp_to_cache(
                self.nuke_node.input(0), start_frame, end_frame, cache_dir
            )
            input_src = str(cached_folder)

        out_dir = Path(self.txt_output_dir.text().strip())
        raw_stem = Path(input_src).stem
        clean_stem = re.sub(r'[\._]?(?:%\d*d|#+)', '', raw_stem)
        if not clean_stem:
            clean_stem = Path(input_src).parent.name or "render"
        target_dir = out_dir / clean_stem

        # Parse outputs
        out_list = []
        if self.chk_cutout.isChecked():
            out_list.append("cutout")
        if self.chk_fg.isChecked():
            out_list.append("fg")
        if self.chk_checker.isChecked():
            out_list.append("checker")
        if self.chk_alpha.isChecked():
            out_list.append("alpha")

        # Parse format
        fmt_idx = self.combo_format.currentIndex()
        out_fmt = "video" if fmt_idx == 2 else "exr"
        exr_dtype = "float" if fmt_idx == 1 else "half"

        # Parse hints
        hint_mode_idx = self.combo_hint_mode.currentIndex()
        hint_mode = "none" if hint_mode_idx == 0 else ("first_frame" if hint_mode_idx == 1 else "video")
        hint_path = self.txt_hint.text().strip() if hint_mode != "none" else None

        # Always render a connected Nuke Hint input through Nuke. This preserves
        # the actual evaluated timeline (frame offsets, Dots, Roto/RotoPaint,
        # transforms and expressions) and gives the backend a normal sequence
        # directory instead of a Nuke-only path expression.
        if is_nuke_available():
            # Query the live node instead of relying only on dialog-open state,
            # so a Hint connected while the window is already open is picked up.
            hint_node = self.nuke_node.input(1) if self.nuke_node else None
            if hint_node is not None:
                self._log("Connected Hint stream detected. Caching hint frames from Nuke...")
                hint_cache_dir = get_default_cache_dir() / "temp_hint_cache"
                cached_hint_folder = export_comp_to_cache(
                    hint_node, start_frame, end_frame, hint_cache_dir, is_hint=True
                )
                hint_mode = "video"
                hint_path = str(cached_hint_folder)

        # VRAM & Time Awareness
        low_vram = self.combo_vram.currentIndex() == 1
        auto_vram = self.combo_vram.currentIndex() == 0

        # Time Awareness (Hann Window Temporal Context & Edge Stability)
        ta_idx = self.combo_time_awareness.currentIndex()
        if ta_idx == 0:      # Auto
            hann_chunk = None
            hann_stride = None
        elif ta_idx == 1:    # Max Continuity / 80 frames
            hann_chunk = 80
            hann_stride = 40
        elif ta_idx == 2:    # High / 48 frames
            hann_chunk = 48
            hann_stride = 24
        elif ta_idx == 3:    # Medium / 24 frames
            hann_chunk = 24
            hann_stride = 12
        elif ta_idx == 4:    # Low / 8 frames
            hann_chunk = 8
            hann_stride = 4
        elif ta_idx == 5:    # Off / Single Frame (Per-Frame Keying)
            hann_chunk = 1
            hann_stride = 1
        else:
            hann_chunk = None
            hann_stride = None

        scale_text = self.combo_scale.currentText()
        scale = float(scale_text.split("x")[0])

        return {
            "input": input_src,
            "output_dir": str(target_dir),
            "start_frame": start_frame,
            "end_frame": end_frame,
            "outputs": ",".join(out_list),
            "output_format": out_fmt,
            "exr_dtype": exr_dtype,
            "despill_strength": self.slider_despill.value() / 100.0,
            "hint_mode": hint_mode,
            "hint_path": hint_path,
            "hint_quality": self.slider_hint_quality.value() / 100.0,
            "carry_hint": self.chk_carry_hint.isChecked(),
            "start_frame_offset": start_frame if self.chk_renumber.isChecked() else 0,
            "low_vram": low_vram,
            "auto_vram": auto_vram if hann_chunk is None else False,
            "hann_chunk": hann_chunk,
            "hann_stride": hann_stride,
            "model_scale": scale,
            "generate_preview": True,
        }

    def _run_single_frame_test(self):
        """Run fast inference on a single current frame for instant review."""
        current_frame = self.timeline.current_frame
        self._log(f"Starting test preview for frame {current_frame}...")
        cli_args = self._prepare_cli_args(current_frame, current_frame)
        # Fast 1-frame test mode (instant stage-1 without multi-frame temporal buffering)
        cli_args["hann_chunk"] = 1
        cli_args["hann_stride"] = 1
        cli_args["auto_vram"] = False
        self._execute_worker(cli_args)

    def _start_full_inference(self):
        """Run full sequence inference."""
        f1 = self.spin_first.value()
        f2 = self.spin_last.value()
        self._log(f"Starting full sequence render ({f1} to {f2})...")
        cli_args = self._prepare_cli_args(f1, f2)
        self._execute_worker(cli_args)

    def _execute_worker(self, cli_args: Dict[str, Any]):
        if self.worker_thread and self.worker_thread.isRunning():
            return

        self._results_already_loaded = False
        self.start_time = time.time()
        self.btn_run.setEnabled(False)
        self.btn_test_frame.setEnabled(False)
        self.btn_cancel.setEnabled(True)
        self.progress_bar.setValue(0)
        self.lbl_status.setText("Initializing CorridorKey pipeline...")

        self.worker_thread = QtCore.QThread()
        self.worker = InferenceWorker(cli_args)
        self.worker.moveToThread(self.worker_thread)

        self.worker_thread.started.connect(self.worker.run)
        self.worker.progress_signal.connect(self._on_progress)
        self.worker.log_signal.connect(self._log)
        self.worker.finished_signal.connect(self._on_finished)

        self.worker_thread.start()

    def _cancel_inference(self):
        if self.worker:
            self.lbl_status.setText("Cancelling inference...")
            self.worker.cancel()

    def _on_progress(self, data: dict):
        pct = int(data.get("percent", 0))
        msg = data.get("message", "")
        self.progress_bar.setValue(pct)
        self.lbl_status.setText(msg)

    def _log(self, text: str):
        self.txt_log.append(text)
        self.txt_log.verticalScrollBar().setValue(self.txt_log.verticalScrollBar().maximum())

    def _on_finished(self, success: bool, manifest_path: str, err_msg: str):
        elapsed = time.time() - self.start_time
        self.btn_run.setEnabled(True)
        self.btn_test_frame.setEnabled(True)
        self.btn_cancel.setEnabled(False)

        if self.worker_thread:
            self.worker_thread.quit()
            self.worker_thread.wait()
            self.worker_thread = None

        if success and manifest_path and Path(manifest_path).exists():
            self.active_manifest_path = manifest_path
            self.lbl_status.setText(f"Finished in {elapsed:.1f}s!")
            self.progress_bar.setValue(100)
            self.btn_load_nuke.setEnabled(True)
            self._load_manifest_preview(manifest_path)
            self._log(f"\nRender completed successfully in {elapsed:.1f}s.")
        else:
            self.lbl_status.setText("Inference failed or cancelled.")
            self._log(f"\n[ERROR]: {err_msg}")

    def _load_manifest_preview(self, manifest_path: str):
        """Load rendered preview frames into the WipeViewer."""
        try:
            with open(manifest_path, "r") as f:
                self.preview_manifest = json.load(f)

            # Update timeline range to rendered output
            start_f = self.preview_manifest.get("start_frame", 1001)
            end_f = self.preview_manifest.get("end_frame", 1001)
            self.timeline.set_range(start_f, end_f)
            self._update_viewer_frame(start_f)
        except Exception as e:
            self._log(f"Error loading preview frames: {e}")

    def _on_frame_scrubbed(self, frame_num: int):
        self._update_viewer_frame(frame_num)

    def _update_viewer_frame(self, frame_num: Optional[int] = None):
        """Update Wipe viewer display for the given frame number."""
        if frame_num is None:
            frame_num = self.timeline.current_frame

        if not self.preview_manifest:
            # If no AI render yet, load and display the initial source frame!
            src_path = self._get_initial_source_frame(frame_num)
            self.viewer.set_images(src_path, None)
            return

        previews = self.preview_manifest.get("previews", {})
        pad = int(self.preview_manifest.get("pad", 4))
        fname_src = f"source.{frame_num:0{pad}d}.jpg"

        src_path = None
        if "source" in previews:
            src_folder = previews["source"]["folder"]
            p = Path(src_folder) / fname_src
            if p.exists():
                src_path = str(p)
        if not src_path:
            src_path = self._get_initial_source_frame(frame_num)

        # Result layer (B)
        b_layer = self.active_result_layer
        res_path = None
        if b_layer in previews:
            res_folder = previews[b_layer]["folder"]
            fname_res = f"{b_layer}.{frame_num:0{pad}d}.jpg"
            p = Path(res_folder) / fname_res
            if p.exists():
                res_path = str(p)

        self.viewer.set_images(src_path, res_path)

    def _apply_results_to_nuke(self):
        """Load generated output EXR sequences as Read nodes into Nuke DAG."""
        if not self.active_manifest_path or not is_nuke_available():
            return

        created = create_read_nodes_from_manifest(self.active_manifest_path, self.nuke_node)
        self._results_already_loaded = True
        self._log(f"Loaded {len(created)} Read node(s) into Nuke.")
        QtWidgets.QMessageBox.information(
            self, "CorridorKey 2.0",
            f"Successfully loaded {len(created)} Read node(s) into Nuke DAG!"
        )

    def closeEvent(self, event: QtGui.QCloseEvent):
        """When user closes the window, auto-load results if configured."""
        if self.worker_thread and self.worker_thread.isRunning():
            reply = QtWidgets.QMessageBox.question(
                self, "Inference in Progress",
                "An inference process is currently running. Do you want to cancel and exit?",
                QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
            )
            if reply == QtWidgets.QMessageBox.Yes:
                self._cancel_inference()
                event.accept()
            else:
                event.ignore()
                return

        # Auto-load into Nuke if checked, manifest is ready, and NOT already loaded
        if (
            self.chk_auto_read.isChecked()
            and self.active_manifest_path
            and is_nuke_available()
            and not self._results_already_loaded
        ):
            create_read_nodes_from_manifest(self.active_manifest_path, self.nuke_node)
            self._results_already_loaded = True

        super().closeEvent(event)


if __name__ == "__main__":
    import sys
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
    dlg = CorridorKeyDialog()
    dlg.show()
    sys.exit(app.exec())

