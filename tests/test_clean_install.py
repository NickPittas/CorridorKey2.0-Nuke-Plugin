"""End-to-end installer verification without Nuke registration or model weights."""

from __future__ import annotations

import argparse
import importlib.util
import subprocess
from pathlib import Path


PLUGIN_ROOT = Path(__file__).resolve().parents[1]


def load_installer():
    spec = importlib.util.spec_from_file_location("corridorkey_installer", PLUGIN_ROOT / "install.py")
    if spec is None or spec.loader is None:
        raise RuntimeError("Could not load install.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--work-dir", required=True, type=Path)
    parser.add_argument("--stale-venv-only", action="store_true")
    args = parser.parse_args()

    installer = load_installer()
    target = args.work_dir.resolve() / "CorridorKey2.0"

    if args.stale_venv_only:
        fake_python = target / "venv" / ("Scripts/python.exe" if installer.os.name == "nt" else "bin/python")
        fake_python.parent.mkdir(parents=True, exist_ok=True)
        fake_python.write_bytes(b"invalid stale interpreter")
        venv_python = installer.setup_venv(target)
        output = subprocess.check_output(
            [str(venv_python), "-c", "import sys; print(sys.version_info[:2]); print(sys.maxsize > 2**32)"],
            text=True,
        )
        assert "(3, 12)" in output
        assert "True" in output
        print("stale_venv_recovery=PASS")
        return

    assert installer.clone_or_download_repo(target), "Repository download failed"
    venv_python = installer.setup_venv(target)
    installer.install_dependencies(venv_python, target)

    smoke_test = """
import sys
import numpy
import torch
import torchvision
import cv2
import scipy
import transformers
import timm
import safetensors
import huggingface_hub
import einops
import PIL
import tqdm
import corridorkey

assert sys.version_info[:2] == (3, 12)
assert sys.maxsize > 2**32
assert tuple(int(part) for part in numpy.__version__.split('.')[:2]) < (2, 0)
print(f"python={sys.version.split()[0]}")
print(f"numpy={numpy.__version__}")
print(f"torch={torch.__version__}")
print(f"torch_cuda={torch.version.cuda}")
print(f"torch_cuda_available={torch.cuda.is_available()}")
print(f"torchvision={torchvision.__version__}")
print(f"opencv={cv2.__version__}")
print("corridorkey_import=OK")
"""
    subprocess.run([str(venv_python), "-c", smoke_test], cwd=target, check=True)
    print(f"clean_install_root={target}")
    print("clean_install_test=PASS")


if __name__ == "__main__":
    main()
