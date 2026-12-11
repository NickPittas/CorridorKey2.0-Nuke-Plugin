"""
Asynchronous Process Runner with real-time Qt progress signals and cancellation.
"""
from __future__ import annotations

import json
import os
import subprocess
import threading
from pathlib import Path
from typing import Dict, Any, Optional

try:
    from PySide6 import QtCore
except ImportError:
    from PySide2 import QtCore

from .config import get_python_executable, get_corridorkey_root


class InferenceWorker(QtCore.QObject):
    """Worker object that runs the backend inference in a background thread."""

    progress_signal = QtCore.Signal(dict)
    log_signal = QtCore.Signal(str)
    finished_signal = QtCore.Signal(bool, str, str)  # success, manifest_path, error_msg

    def __init__(self, cli_args: Dict[str, Any], parent=None):
        super().__init__(parent)
        self.cli_args = cli_args
        self._process: Optional[subprocess.Popen] = None
        self._is_cancelled = False

    def run(self):
        """Execute the backend script via CorridorKey's venv python."""
        python_exe = get_python_executable()
        backend_script = (
            Path(__file__).resolve().parent.parent / "backend" / "run_inference_nuke.py"
        )
        corridorkey_root = get_corridorkey_root()

        cmd = [
            python_exe,
            str(backend_script),
            "--corridorkey_root", str(corridorkey_root),
            "--input", str(self.cli_args["input"]),
            "--output_dir", str(self.cli_args["output_dir"]),
            "--outputs", str(self.cli_args.get("outputs", "alpha,fg,cutout")),
            "--output_format", str(self.cli_args.get("output_format", "exr")),
            "--exr_dtype", str(self.cli_args.get("exr_dtype", "half")),
            "--despill_strength", str(self.cli_args.get("despill_strength", 0.5)),
            "--hint_mode", str(self.cli_args.get("hint_mode", "none")),
            "--hint_quality", str(self.cli_args.get("hint_quality", 0.95)),
            "--start_frame_offset", str(self.cli_args.get("start_frame_offset", 1001)),
            "--model_scale", str(self.cli_args.get("model_scale", 1.0)),
        ]

        if self.cli_args.get("start_frame") is not None:
            cmd.extend(["--start_frame", str(self.cli_args["start_frame"])])

        if self.cli_args.get("end_frame") is not None:
            cmd.extend(["--end_frame", str(self.cli_args["end_frame"])])

        if self.cli_args.get("hint_path"):
            cmd.extend(["--hint_path", str(self.cli_args["hint_path"])])

        if self.cli_args.get("low_vram", False):
            cmd.append("--low_vram")
        elif self.cli_args.get("auto_vram", True):
            cmd.append("--auto_vram")

        if self.cli_args.get("hann_chunk") is not None:
            cmd.extend(["--hann_chunk", str(self.cli_args["hann_chunk"])])

        if self.cli_args.get("hann_stride") is not None:
            cmd.extend(["--hann_stride", str(self.cli_args["hann_stride"])])

        if not self.cli_args.get("carry_hint", True):
            cmd.append("--no_carry_hint")

        if self.cli_args.get("generate_preview", True):
            cmd.append("--generate_preview")

        self.log_signal.emit(f"Starting inference with command:\n{' '.join(cmd)}\n")

        manifest_path = ""
        error_lines = []

        try:
            # Build clean environment isolating subprocess from Nuke's conflicting DLLs & Python
            env = os.environ.copy()
            env["PYTHONUNBUFFERED"] = "1"
            env["KMP_DUPLICATE_LIB_OK"] = "TRUE"

            # 1. Clean PYTHONPATH and PYTHONHOME so Nuke's python packages don't leak
            for var in ("PYTHONPATH", "PYTHONHOME", "NUKE_PATH"):
                env.pop(var, None)

            # 2. Filter out Nuke directories from PATH to avoid c10.dll / libiomp5md.dll WinError 1114 clashes
            clean_paths = []
            for p in env.get("PATH", "").split(os.pathsep):
                if not p.strip():
                    continue
                p_norm = os.path.normpath(p).lower()
                if "nuke" not in p_norm:
                    clean_paths.append(p)

            # 3. Prepend CorridorKey venv Scripts and torch\lib
            venv_root = Path(python_exe).parent.parent
            torch_lib = venv_root / "Lib" / "site-packages" / "torch" / "lib"
            venv_scripts = Path(python_exe).parent

            priority_paths = [str(venv_scripts)]
            if torch_lib.exists():
                priority_paths.append(str(torch_lib))

            # Prepend imageio-ffmpeg binary location if present
            try:
                import imageio_ffmpeg
                ffmpeg_bin_dir = Path(imageio_ffmpeg.get_ffmpeg_exe()).parent
                if ffmpeg_bin_dir.exists() and str(ffmpeg_bin_dir) not in priority_paths:
                    priority_paths.append(str(ffmpeg_bin_dir))
            except Exception:
                pass

            env["PATH"] = os.pathsep.join(priority_paths + clean_paths)

            self._process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                encoding="utf-8",
                errors="replace",
                env=env,
            )

            for line in self._process.stdout:
                line_str = line.strip()
                if not line_str:
                    continue

                if line_str.startswith("PROGRESS:"):
                    try:
                        progress_data = json.loads(line_str[len("PROGRESS:"):])
                        self.progress_signal.emit(progress_data)
                    except Exception:
                        self.log_signal.emit(line_str)
                elif line_str.startswith("MANIFEST:"):
                    manifest_path = line_str[len("MANIFEST:"):].strip()
                    self.log_signal.emit(line_str)
                else:
                    self.log_signal.emit(line_str)
                    error_lines.append(line_str)
                    if len(error_lines) > 20:
                        error_lines.pop(0)

            rc = self._process.wait()

            if self._is_cancelled:
                self.finished_signal.emit(False, "", "Job was cancelled by user.")
            elif rc == 0:
                self.finished_signal.emit(True, manifest_path, "")
            else:
                err_msg = "\n".join(error_lines[-10:]) if error_lines else f"Exited with code {rc}"
                self.finished_signal.emit(False, "", err_msg)

        except Exception as e:
            self.finished_signal.emit(False, "", str(e))
        finally:
            self._process = None

    def cancel(self):
        """Terminate the running process."""
        self._is_cancelled = True
        if self._process:
            try:
                self._process.terminate()
            except Exception:
                pass
