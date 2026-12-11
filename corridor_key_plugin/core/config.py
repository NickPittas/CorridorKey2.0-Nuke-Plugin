"""
CorridorKey Plugin Configuration and Path Management.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path


# Plugin package root
PLUGIN_ROOT = Path(__file__).resolve().parent.parent.parent


def _load_plugin_config() -> dict:
    """Load optional local configuration file if created by installer."""
    cfg_file = PLUGIN_ROOT / "corridorkey_config.json"
    if cfg_file.exists():
        try:
            import json
            with open(cfg_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def get_corridorkey_root() -> Path:
    """Return the resolved root directory of CorridorKey2.0."""
    # 1. Installer config file
    cfg = _load_plugin_config()
    cfg_root = cfg.get("corridorkey_root")
    if cfg_root and Path(cfg_root).exists() and (Path(cfg_root) / "corridorkey").exists():
        return Path(cfg_root).resolve()

    # 2. Environment variable
    env_root = os.environ.get("CORRIDORKEY_ROOT")
    if env_root and Path(env_root).exists() and (Path(env_root) / "corridorkey").exists():
        return Path(env_root).resolve()

    # 3. Bundled inside plugin folder (e.g. Corridor_key_plugin/CorridorKey2.0)
    bundled_root = PLUGIN_ROOT / "CorridorKey2.0"
    if (bundled_root / "corridorkey").exists():
        return bundled_root.resolve()

    # 4. Sibling folder next to plugin (e.g. Sibling CorridorKey2.0)
    sibling_root = PLUGIN_ROOT.parent / "CorridorKey2.0"
    if (sibling_root / "corridorkey").exists():
        return sibling_root.resolve()

    # 5. Inside user's ~/.nuke folder
    nuke_root = Path.home() / ".nuke" / "CorridorKey2.0"
    if (nuke_root / "corridorkey").exists():
        return nuke_root.resolve()

    raise FileNotFoundError(
        "CorridorKey 2.0 repository not found!\n"
        f"Run {'install.bat' if os.name == 'nt' else './install.sh'} "
        "or set the CORRIDORKEY_ROOT environment variable."
    )


def get_python_executable() -> str:
    """Return the Python executable inside CorridorKey's venv."""
    cfg = _load_plugin_config()
    cfg_py = cfg.get("python_executable")
    if cfg_py and Path(cfg_py).is_file():
        return str(Path(cfg_py).absolute())

    env_py = os.environ.get("CORRIDORKEY_PYTHON")
    if env_py and Path(env_py).is_file():
        return str(Path(env_py).absolute())

    root = get_corridorkey_root()
    for venv_name in ("venv", "corridorkey-venv", ".venv"):
        venv_py = root / venv_name / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        if venv_py.is_file():
            return str(venv_py)

    if sys.platform == "linux":
        raise FileNotFoundError(
            "CorridorKey's Python environment is missing. Run ./install.sh "
            "or set CORRIDORKEY_PYTHON to the backend Python executable."
        )
    return sys.executable


def get_default_cache_dir() -> Path:
    """Return default folder for temporary frame caches."""
    cache = PLUGIN_ROOT / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    return cache


def get_gpu_name() -> str:
    """Quickly retrieve GPU name if possible."""
    try:
        import subprocess
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
            text=True, stderr=subprocess.DEVNULL
        )
        return out.strip().splitlines()[0]
    except Exception:
        return "NVIDIA CUDA GPU"
