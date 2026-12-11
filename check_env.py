#!/usr/bin/env python3
"""
System Environment Diagnostic Tool for CorridorKey 2.0.
Checks Python architecture, GPU, and PyTorch index connectivity.
"""
from __future__ import annotations

import os
import platform
import subprocess
import sys
import urllib.request
from pathlib import Path


def run_diagnostics():
    print("=" * 70)
    print("      CORRIDORKEY 2.0 — SYSTEM DIAGNOSTIC TOOL")
    print("=" * 70)
    print()

    # 1. OS & Machine
    print(f"[*] Operating System:  {platform.system()} {platform.release()} ({platform.version()})")
    print(f"[*] Machine / Arch:    {platform.machine()} / {platform.architecture()[0]}")

    # 2. Python Details
    is_64bit = (sys.maxsize > 2**32) and (platform.architecture()[0] == "64bit")
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    print(f"[*] Python Executable: {sys.executable}")
    print(f"[*] Python Version:    {py_ver}")
    print(f"[*] Python Bit-width:  {'64-bit (OK)' if is_64bit else '32-BIT (INCOMPATIBLE WITH PYTORCH CUDA!)'}")

    if not is_64bit:
        print()
        print("  [!] CRITICAL ERROR: Your Python is 32-bit!")
        print("      PyTorch CUDA wheels only exist for 64-bit Python (AMD64).")
        print("      Install a 64-bit build of Python 3.12.")
        print()

    if sys.version_info[:2] != (3, 12):
        print()
        print(f"  [!] INCOMPATIBLE PYTHON VERSION: {py_ver}")
        print("      CorridorKey requires Python 3.12 x64.")
        launcher = "install.bat" if os.name == "nt" else "./install.sh"
        print(f"      Run {launcher} to set up a supported interpreter.")
        print()

    # 3. GPU Detection
    print()
    print("[*] Checking NVIDIA GPU...")
    try:
        gpu_info = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name,driver_version,memory.total", "--format=csv,noheader"],
            text=True, stderr=subprocess.DEVNULL
        ).strip()
        print(f"  [+] NVIDIA GPU Detected: {gpu_info}")
    except Exception:
        print("  [!] nvidia-smi not available or no NVIDIA GPU detected.")

    # 4. Network Connectivity to PyTorch CDN
    print()
    print("[*] Checking PyTorch Download Servers...")
    urls = [
        ("PyTorch cu128 Index", "https://download.pytorch.org/whl/cu128/"),
        ("PyTorch cu124 Index", "https://download.pytorch.org/whl/cu124/"),
        ("PyTorch cu121 Index", "https://download.pytorch.org/whl/cu121/"),
        ("Official PyPI Simple", "https://pypi.org/simple/"),
        ("HuggingFace Model CDN", "https://huggingface.co/"),
    ]

    for label, url in urls:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=8) as resp:
                print(f"  [+] {label:<22} Reachable (HTTP {resp.status})")
        except Exception as e:
            print(f"  [!] {label:<22} FAILED: {e}")

    # 5. FFmpeg Detection
    print()
    print("[*] Checking FFmpeg...")
    import shutil
    ffmpeg_sys = shutil.which("ffmpeg")
    if ffmpeg_sys:
        print(f"  [+] FFmpeg found in PATH: {ffmpeg_sys}")
    else:
        try:
            import imageio_ffmpeg
            print(f"  [+] FFmpeg available via imageio-ffmpeg: {imageio_ffmpeg.get_ffmpeg_exe()}")
        except Exception:
            print("  [-] FFmpeg not detected in PATH (auto-installed into venv via imageio-ffmpeg upon setup).")

    if sys.platform == "linux":
        from corridor_key_plugin.core.config import get_python_executable
        from install import verify_cuda_runtime

        print("\n[*] Checking the configured inference environment...")
        try:
            backend_python = Path(get_python_executable())
            print(f"      {backend_python}")
            print(verify_cuda_runtime(backend_python))
        except (OSError, RuntimeError) as e:
            print(f"  [!] {e}")
    elif os.name == "nt":
        print("\n[*] Detected System Python Installations (via py launcher):")
        try:
            out = subprocess.check_output(["py", "-0p"], text=True, stderr=subprocess.DEVNULL)
            for line in out.strip().splitlines():
                print(f"      {line}")
        except (OSError, subprocess.SubprocessError):
            print("      'py' launcher not available in PATH.")

    print()
    print("=" * 70)


if __name__ == "__main__":
    run_diagnostics()
