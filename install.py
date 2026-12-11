#!/usr/bin/env python3
"""
CorridorKey 2.0 for Foundry Nuke — Automated All-in-One Installer.

What this installer does:
  1. Validates Python 3.12 x64 and NVIDIA CUDA GPU.
  2. Downloads CorridorKey 2.0 repository from GitHub (via git clone or direct zip).
  3. Creates an isolated Python virtual environment (venv).
  4. Installs CUDA-accelerated PyTorch (cu128/cu124) and all dependencies.
  5. Downloads CorridorKey 2.0 neural weights (~5 GB from HuggingFace).
  6. Registers the plugin in Foundry Nuke (~/.nuke/init.py).
  7. Runs a verification smoke test.
"""
from __future__ import annotations

import argparse
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

# Force UTF-8 encoding on Windows console to prevent cp1251/cp866 UnicodeEncodeErrors
if sys.platform == "win32":
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        if hasattr(sys.stderr, "reconfigure"):
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


# -----------------------------------------------------------------------------
# Terminal Styling
# -----------------------------------------------------------------------------
if os.name == "nt":
    os.system("color")  # Enable ANSI color codes on Windows cmd/powershell


class Colors:
    HEADER = "\033[95m"
    BLUE = "\033[94m"
    CYAN = "\033[96m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    RED = "\033[91m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    RESET = "\033[0m"


def print_banner():
    banner = f"""{Colors.CYAN}{Colors.BOLD}
================================================================================
          CORRIDORKEY 2.0 -- FOUNDRY NUKE PLUGIN INSTALLER
      Native-Resolution AI Matting & Keying Studio for VFX Artists
================================================================================{Colors.RESET}
"""
    print(banner)


def step(num: int, total: int, msg: str):
    print(f"\n{Colors.BOLD}{Colors.BLUE}[{num}/{total}]{Colors.RESET} {Colors.BOLD}{msg}{Colors.RESET}")


def ok(msg: str):
    try:
        print(f"  {Colors.GREEN}[+] {msg}{Colors.RESET}")
    except UnicodeEncodeError:
        print(f"  [+] {msg}")


def warn(msg: str):
    try:
        print(f"  {Colors.YELLOW}[!] {msg}{Colors.RESET}")
    except UnicodeEncodeError:
        print(f"  [!] {msg}")


def err(msg: str):
    try:
        print(f"  {Colors.RED}[X] {msg}{Colors.RESET}")
    except UnicodeEncodeError:
        print(f"  [X] {msg}")


def info(msg: str):
    try:
        print(f"  {Colors.DIM}* {msg}{Colors.RESET}")
    except UnicodeEncodeError:
        print(f"  * {msg}")


# -----------------------------------------------------------------------------
# System & Hardware Validation
# -----------------------------------------------------------------------------
def ensure_portable_python(target_dir: Path | None = None) -> Path | None:
    """Download and extract a clean standalone 64-bit Python 3.12 build."""
    if target_dir is None:
        target_dir = Path(__file__).resolve().parent / "python_portable"

    py_exe = target_dir / ("python.exe" if os.name == "nt" else "bin/python")
    if py_exe.exists():
        return py_exe

    target_dir.mkdir(parents=True, exist_ok=True)
    url = "https://github.com/astral-sh/python-build-standalone/releases/download/20250115/cpython-3.12.8+20250115-x86_64-pc-windows-msvc-install_only.tar.gz"
    tar_dest = Path(tempfile.gettempdir()) / "cpython-3.12.8-amd64.tar.gz"

    info("Downloading portable 64-bit Python 3.12 (~40 MB)...")
    try:
        download_file_with_progress(url, tar_dest)
        info("Extracting portable Python...")
        if shutil.which("tar"):
            subprocess.run(["tar", "-xzf", str(tar_dest), "-C", str(target_dir), "--strip-components=1"], check=True)
        else:
            import tarfile
            with tarfile.open(tar_dest, "r:gz") as tar:
                for member in tar.getmembers():
                    parts = Path(member.name).parts
                    if len(parts) > 1:
                        member.name = str(Path(*parts[1:]))
                        tar.extract(member, path=target_dir)

        if tar_dest.exists():
            tar_dest.unlink()

        if py_exe.exists():
            ok("Portable 64-bit Python 3.12 is ready.")
            return py_exe
    except Exception as e:
        err(f"Failed to obtain portable Python: {e}")
    return None


def check_python() -> bool:
    v = sys.version_info
    arch = platform.architecture()[0]
    is_64bit = (sys.maxsize > 2**32) and (arch == "64bit")

    info(f"Python executable: {sys.executable}")
    info(f"Python version:    {v.major}.{v.minor}.{v.micro} ({arch})")

    supported_version = v[:2] == (3, 12)
    if not is_64bit or not supported_version:
        if sys.platform == "linux":
            err("Setup requires 64-bit Python 3.12. Run ./install.sh or use python3.12 install.py.")
            return False

        if not is_64bit:
            warn(f"Current Python is 32-bit ({arch})! PyTorch CUDA requires 64-bit Python.")
        else:
            warn(f"Current Python {v.major}.{v.minor} is not the required Python 3.12.")

        info("Automatically acquiring isolated portable 64-bit Python 3.12...")
        portable_py = ensure_portable_python()
        if portable_py and portable_py.exists():
            ok(f"Relaunching installer under portable 64-bit Python: {portable_py}")
            res = subprocess.run([str(portable_py), __file__] + sys.argv[1:])
            sys.exit(res.returncode)
        else:
            err("Could not obtain 64-bit Python. Please install from https://www.python.org/downloads/")
            return False

    ok(f"64-bit Python {v.major}.{v.minor}.{v.micro} verified.")
    return True


def check_gpu(unattended: bool = False) -> bool:
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
            text=True, stderr=subprocess.DEVNULL
        ).strip()
        lines = out.splitlines()
        if lines:
            ok(f"Detected NVIDIA GPU: {lines[0]}")
            return True
    except Exception:
        pass

    warn("nvidia-smi not found or no NVIDIA GPU detected.")
    warn("CorridorKey 2.0 requires an NVIDIA RTX GPU with CUDA support for inference.")
    if unattended:
        return False
    response = input("    Do you want to continue installation anyway? [y/N]: ").strip().lower()
    return response == "y"


# -----------------------------------------------------------------------------
# Download Utilities
# -----------------------------------------------------------------------------
def download_file_with_progress(url: str, dest_path: Path):
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "CorridorKey-Nuke-Installer/2.0"})

    with urllib.request.urlopen(req) as resp, open(dest_path, "wb") as f:
        total = resp.headers.get("Content-Length")
        total_bytes = int(total) if total else 0
        downloaded = 0
        chunk_size = 1024 * 1024  # 1 MB chunks

        while True:
            chunk = resp.read(chunk_size)
            if not chunk:
                break
            f.write(chunk)
            downloaded += len(chunk)
            if total_bytes > 0:
                pct = (downloaded / total_bytes) * 100.0
                mb_down = downloaded / (1024 * 1024)
                mb_tot = total_bytes / (1024 * 1024)
                bar_len = 30
                filled = int(bar_len * (downloaded / total_bytes))
                bar = "=" * filled + ">" + " " * (bar_len - filled - 1)
                sys.stdout.write(f"\r    [{bar}] {pct:5.1f}% ({mb_down:6.1f} / {mb_tot:6.1f} MB)")
                sys.stdout.flush()
            else:
                mb_down = downloaded / (1024 * 1024)
                sys.stdout.write(f"\r    Downloaded {mb_down:.1f} MB...")
                sys.stdout.flush()
    print()


def clone_or_download_repo(target_dir: Path) -> bool:
    target_dir = target_dir.resolve()
    repo_url = "https://github.com/nikopueringer/CorridorKey2.0.git"
    zip_url = "https://github.com/nikopueringer/CorridorKey2.0/archive/refs/heads/master.zip"

    if (target_dir / "corridorkey").is_dir() and (target_dir / "infer.py").is_file():
        ok(f"CorridorKey 2.0 already present at {target_dir}")
        return True
    if target_dir.exists() and (not target_dir.is_dir() or any(target_dir.iterdir())):
        err(f"{target_dir} is not an empty directory or a CorridorKey 2.0 checkout. Use --dest.")
        return False

    target_dir.parent.mkdir(parents=True, exist_ok=True)

    # 1. Try git clone first if git is available
    if shutil.which("git"):
        info("Cloning CorridorKey 2.0 repository via git...")
        try:
            cmd = ["git", "clone", "--depth", "1", repo_url, str(target_dir)]
            subprocess.run(cmd, check=True)
            ok("Successfully cloned CorridorKey 2.0 repository.")
            return True
        except Exception as e:
            warn(f"git clone failed ({e}), falling back to direct zip download...")

    # 2. Fallback to direct zip download from GitHub
    info("Downloading CorridorKey 2.0 master zip archive from GitHub...")
    try:
        with tempfile.TemporaryDirectory(dir=target_dir.parent) as temp_dir:
            staging = Path(temp_dir)
            temp_zip = staging / "CorridorKey2.0-master.zip"
            download_file_with_progress(zip_url, temp_zip)
            info("Extracting archive...")
            with zipfile.ZipFile(temp_zip) as archive:
                archive.extractall(staging)
            extracted_root = staging / "CorridorKey2.0-master"
            if not (extracted_root / "infer.py").is_file():
                raise RuntimeError("The downloaded archive is missing infer.py.")
            if target_dir.exists():
                target_dir.rmdir()
            extracted_root.rename(target_dir)

        ok(f"Successfully extracted CorridorKey 2.0 to {target_dir}")
        return True
    except Exception as e:
        err(f"Failed to download/extract repository: {e}")
        return False


# -----------------------------------------------------------------------------
# Python Environment & Dependencies
# -----------------------------------------------------------------------------
def setup_venv(corridorkey_dir: Path) -> Path:
    venv_dir = corridorkey_dir / "venv"
    venv_py = venv_dir / ("Scripts/python.exe" if os.name == "nt" else "bin/python")

    # An earlier installer could create this venv with an unsupported system
    # Python (notably 3.14).  Merely relaunching the installer under portable
    # Python 3.12 does not change an already-created venv, so inspect the venv's
    # own interpreter and rebuild it when it is stale or incompatible.
    if venv_py.exists():
        try:
            venv_version = subprocess.check_output(
                [
                    str(venv_py),
                    "-c",
                    "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}'); "
                    "print('64' if sys.maxsize > 2**32 else '32')",
                ],
                text=True,
                stderr=subprocess.STDOUT,
            ).strip().splitlines()
            version_parts = tuple(int(part) for part in venv_version[0].split("."))
            venv_is_compatible = (
                len(version_parts) == 2
                and version_parts == (3, 12)
                and len(venv_version) > 1
                and venv_version[1].strip() == "64"
            )
        except Exception as e:
            warn(f"Could not validate existing virtual environment ({e}).")
            venv_is_compatible = False

        if not venv_is_compatible:
            warn(f"Existing virtual environment is incompatible: {venv_dir}")
            info("Removing it and rebuilding with the supported Python interpreter...")
            shutil.rmtree(venv_dir)

    if not venv_py.exists():
        info(f"Creating isolated Python virtual environment at {venv_dir}...")
        subprocess.run([sys.executable, "-m", "venv", str(venv_dir)], check=True)
        ok("Virtual environment created.")
    else:
        ok(f"Found existing virtual environment at {venv_dir}")

    # Upgrade pip and packaging tools
    tools = ["pip", "wheel"]
    if os.name == "nt":
        tools.append("setuptools")
    info("Upgrading pip and wheel in venv...")
    try:
        subprocess.run([str(venv_py), "-m", "pip", "install", "--upgrade", *tools],
                       check=True, stdout=subprocess.DEVNULL)
        ok("pip up-to-date.")
    except Exception as e:
        warn(f"pip upgrade warning (non-fatal): {e}")

    return venv_py


def normalize_requirements_for_no_git(requirements_text: str) -> str:
    """Replace pinned GitHub VCS requirements with commit-pinned ZIP URLs."""
    normalized_lines = []
    for original_line in requirements_text.splitlines():
        line = original_line
        marker = " @ git+https://github.com/"
        if marker in line and ".git@" in line:
            package_name, vcs_url = line.split(" @ git+", 1)
            repository_url, revision = vcs_url.rsplit(".git@", 1)
            line = f"{package_name} @ {repository_url}/archive/{revision}.zip"
        normalized_lines.append(line)
    return "\n".join(normalized_lines) + "\n"


def verify_cuda_runtime(venv_py: Path) -> str:
    """Run a real CUDA kernel so unsupported GPU architectures fail early."""
    test_code = (
        "import torch; "
        "assert torch.cuda.is_available(), 'CUDA is not available'; "
        "device = torch.device('cuda:0'); "
        "x = torch.arange(1024, dtype=torch.float32, device=device); "
        "result = x.square().sum().item(); "
        "torch.cuda.synchronize(); "
        "print('PyTorch:', torch.__version__); "
        "print('CUDA runtime:', torch.version.cuda); "
        "print('CUDA device:', torch.cuda.get_device_name(0)); "
        "print('Compute capability:', '.'.join(map(str, torch.cuda.get_device_capability(0)))); "
        "print('CUDA kernel test:', result)"
    )
    result = subprocess.run(
        [str(venv_py), "-c", test_code],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        details = result.stderr.strip() or result.stdout.strip() or "unknown CUDA runtime error"
        raise RuntimeError(details)
    return result.stdout.strip()


def install_dependencies(venv_py: Path, corridorkey_dir: Path):
    info("Installing PyTorch with CUDA acceleration (this may take a few minutes)...")

    # Quick pre-flight check of download servers
    try:
        req = urllib.request.Request("https://download.pytorch.org/whl/cu128/", headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=5) as r:
            pass
    except Exception as e:
        warn(f"download.pytorch.org might be slow or blocked on this network ({e}).")

    torch_options = [
        # CUDA 12.8 stable includes Blackwell kernels required by RTX 50-series.
        ["torch", "torchvision", "--upgrade", "--index-url", "https://download.pytorch.org/whl/cu128", "--no-cache-dir"],
        ["torch", "torchvision", "--upgrade", "--extra-index-url", "https://download.pytorch.org/whl/cu128", "--no-cache-dir"],
        # Nightly CUDA 12.8 is a last-resort fallback for newly released GPUs.
        ["torch", "torchvision", "--upgrade", "--pre", "--index-url", "https://download.pytorch.org/whl/nightly/cu128", "--no-cache-dir"],
        # Older CUDA builds remain fallbacks for networks mirroring old indexes.
        ["torch", "torchvision", "--upgrade", "--index-url", "https://download.pytorch.org/whl/cu124", "--no-cache-dir"],
        ["torch", "torchvision", "--upgrade", "--index-url", "https://download.pytorch.org/whl/cu121", "--no-cache-dir"],
    ]
    if sys.platform == "linux":
        torch_options = [torch_options[0]]

    installed_torch = False
    for opt in torch_options:
        opt_desc = " ".join(opt)
        try:
            info(f"Trying: pip install {opt_desc} ...")
            subprocess.run([str(venv_py), "-m", "pip", "install"] + opt, check=True)
            cuda_details = verify_cuda_runtime(venv_py)
            for line in cuda_details.splitlines():
                info(line)
            installed_torch = True
            ok("PyTorch installed and CUDA kernel execution verified.")
            break
        except (subprocess.CalledProcessError, RuntimeError) as e:
            warn(f"PyTorch configuration failed validation: {e}")

    if not installed_torch:
        err("Failed to install CUDA-enabled PyTorch!")
        print()
        print("  Possible causes & how to fix:")
        print("  1. 32-bit Python: Verify that you installed 64-bit Python (AMD64).")
        print("  2. Python version: CorridorKey requires Python 3.12 x64.")
        print("  3. Network/Proxy: Verify internet connection to https://download.pytorch.org/whl/cu128/")
        diagnostic = "check_env.bat" if os.name == "nt" else "./install.sh --check"
        print(f"  4. Run '{diagnostic}' in the plugin folder for detailed system diagnostics.")
        print()
        raise RuntimeError("Failed to install CUDA-enabled PyTorch. See diagnostics above.")

    # NumPy, OpenCV and SciPy publish wheels for the supported Python
    # versions.  Some machines have a global pip configuration that prefers
    # source distributions; that makes pip invoke a C/C++ compiler and fails
    # on a clean artist workstation.  Explicitly require wheels and install
    # the NumPy branch used by the working CorridorKey environment first.
    info("Installing prebuilt NumPy wheel...")
    binary_pypi_args = [
        "--index-url", "https://pypi.org/simple",
        "--only-binary", ":all:",
        "--no-cache-dir",
    ]
    try:
        subprocess.run(
            [str(venv_py), "-m", "pip", "install"] + binary_pypi_args + ["numpy>=1.26,<2"],
            check=True,
        )
        ok("Prebuilt NumPy wheel installed.")
    except subprocess.CalledProcessError as e:
        raise RuntimeError(
            "Could not download a prebuilt NumPy wheel for Python 3.12. "
            "Check access to https://pypi.org/simple/."
        ) from e

    # Install remaining CorridorKey requirements
    req_file = corridorkey_dir / "requirements.txt"
    if req_file.exists():
        info(f"Installing requirements from {req_file.name}...")
        # Archive URLs preserve the pinned commit when Git is unavailable.
        temp_fd, temp_name = tempfile.mkstemp(prefix="corridorkey-requirements-", suffix=".txt")
        os.close(temp_fd)
        normalized_req = Path(temp_name)
        try:
            requirements = req_file.read_text(encoding="utf-8")
            if sys.platform == "linux":
                requirements = requirements.replace("opencv-python>=", "opencv-python-headless>=")
            if os.name == "nt" or not shutil.which("git"):
                requirements = normalize_requirements_for_no_git(requirements)
            normalized_req.write_text(requirements, encoding="utf-8")
            subprocess.run(
                [str(venv_py), "-m", "pip", "install"]
                + binary_pypi_args
                + ["-r", str(normalized_req)],
                check=True,
            )
        finally:
            normalized_req.unlink(missing_ok=True)
        ok("CorridorKey requirements installed.")

    # Install PySide6
    if os.name == "nt":
        info("Installing PySide6 GUI framework...")
        subprocess.run([str(venv_py), "-m", "pip", "install", "PySide6"], check=True, stdout=subprocess.DEVNULL)
        ok("PySide6 installed.")

    if sys.platform == "linux":
        if not shutil.which("ffmpeg"):
            info("Installing portable FFmpeg (imageio-ffmpeg)...")
            subprocess.run([str(venv_py), "-m", "pip", "install", "imageio-ffmpeg"], check=True)
        return

    # Install portable FFmpeg (imageio-ffmpeg) for video export support
    info("Installing portable FFmpeg (imageio-ffmpeg)...")
    try:
        subprocess.run([str(venv_py), "-m", "pip", "install", "imageio-ffmpeg"], check=True, stdout=subprocess.DEVNULL)
        link_ffmpeg_cmd = [
            str(venv_py),
            "-c",
            "import imageio_ffmpeg, shutil, sys; from pathlib import Path; p = Path(imageio_ffmpeg.get_ffmpeg_exe()); dest = Path(sys.executable).parent / ('ffmpeg.exe' if sys.platform == 'win32' else 'ffmpeg'); shutil.copy2(p, dest) if not dest.exists() else None",
        ]
        subprocess.run(link_ffmpeg_cmd, check=True, stdout=subprocess.DEVNULL)
        ok("Portable FFmpeg installed and configured in venv.")
    except Exception as e:
        warn(f"Could not auto-configure portable FFmpeg: {e}")


# -----------------------------------------------------------------------------
# Neural Weights Download
# -----------------------------------------------------------------------------
def download_weights(venv_py: Path, corridorkey_dir: Path):
    weights_script = corridorkey_dir / "scripts" / "download_weights.py"
    if not weights_script.is_file():
        raise FileNotFoundError(f"Model downloader not found at {weights_script}")

    info("Downloading model weights from HuggingFace (about 5 GB)...")
    info("Included models: CorridorKey v2, NVIDIA C-RADIOv4, Microsoft MoGe-2, DeepMind RVM.")
    subprocess.run([str(venv_py), str(weights_script)], check=True, cwd=str(corridorkey_dir))
    ok("All neural weights downloaded and validated.")


# -----------------------------------------------------------------------------
# Nuke Registration
# -----------------------------------------------------------------------------
def register_in_nuke(plugin_dir: Path, corridorkey_dir: Path, venv_py: Path):
    plugin_dir = plugin_dir.resolve()
    corridorkey_dir = corridorkey_dir.resolve()
    venv_py = venv_py.absolute()

    # 1. Write local config file so plugin always knows where CorridorKey lives
    config_file = plugin_dir / "corridorkey_config.json"
    import json
    cfg_data = {
        "corridorkey_root": str(corridorkey_dir).replace("\\", "/"),
        "python_executable": str(venv_py).replace("\\", "/"),
        "installed_by": "CorridorKey Nuke Installer",
    }
    with open(config_file, "w", encoding="utf-8") as f:
        json.dump(cfg_data, f, indent=2)
    ok(f"Saved local plugin configuration to {config_file.name}")

    from install_to_nuke import install

    install(plugin_dir)


# -----------------------------------------------------------------------------
# Smoke Test
# -----------------------------------------------------------------------------
def verify_installation(venv_py: Path, corridorkey_dir: Path, *, check_weights: bool = True) -> bool:
    info("Running verification smoke test...")
    test_code = (
        "import torch; "
        "assert torch.cuda.is_available(), 'CUDA not available'; "
        "x = torch.arange(1024, dtype=torch.float32, device='cuda'); "
        "value = x.square().sum().item(); "
        "torch.cuda.synchronize(); "
        "import sys; "
        "from corridorkey.runtime import RuntimePaths, load_model; "
        "print('CUDA Device:', torch.cuda.get_device_name(0)); "
        "print('Compute Capability:', torch.cuda.get_device_capability(0)); "
        "print('CUDA Kernel Test:', value); "
    )
    if check_weights:
        test_code += "RuntimePaths.from_package(sys.argv[1]).validate(); print('Model assets found.')"
    res = subprocess.run(
        [str(venv_py), "-c", test_code, str(corridorkey_dir)],
        cwd=corridorkey_dir, capture_output=True, text=True,
    )
    if res.returncode == 0:
        for line in res.stdout.strip().splitlines():
            ok(line)
        return True
    else:
        warn(f"Smoke test output:\n{res.stderr.strip() or res.stdout.strip()}")
        return False


# -----------------------------------------------------------------------------
# Main Routine
# -----------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="CorridorKey 2.0 Nuke Plugin Installer")
    parser.add_argument("--dest", default=None,
                        help="Target directory for CorridorKey2.0 repository (default: inside plugin directory)")
    parser.add_argument("--skip-weights", action="store_true",
                        help="Skip downloading large model weights")
    parser.add_argument("--unattended", action="store_true",
                        help="Run without interactive confirmation prompts")
    args = parser.parse_args()

    print_banner()

    # Determine plugin root
    plugin_dir = Path(__file__).resolve().parent

    # Determine default CorridorKey destination:
    # 1. Bundled inside plugin directory: <plugin_dir>/CorridorKey2.0
    if args.dest:
        corridorkey_dir = Path(args.dest).resolve()
    else:
        # Check if sibling exists
        sibling = plugin_dir.parent / "CorridorKey2.0"
        if sibling.exists() and (sibling / "corridorkey").exists():
            corridorkey_dir = sibling.resolve()
        else:
            corridorkey_dir = (plugin_dir / "CorridorKey2.0").resolve()

    total_steps = 6

    # 1. System checks
    step(1, total_steps, "Checking System & Hardware Prerequisites")
    if not check_python():
        sys.exit(1)
    if not check_gpu(args.unattended):
        sys.exit(1)

    # Confirm installation path if interactive
    if not args.unattended:
        print(f"\n  Installation Targets:")
        print(f"    Plugin Folder:      {Colors.CYAN}{plugin_dir}{Colors.RESET}")
        print(f"    CorridorKey Model:  {Colors.CYAN}{corridorkey_dir}{Colors.RESET}")
        confirm = input("\n  Proceed with installation? [Y/n]: ").strip().lower()
        if confirm and confirm != "y":
            print("\nInstallation cancelled by user.")
            sys.exit(0)

    # 2. Clone / Download CorridorKey 2.0
    step(2, total_steps, "Fetching CorridorKey 2.0 Repository from GitHub")
    if not clone_or_download_repo(corridorkey_dir):
        err("Failed to obtain CorridorKey 2.0 repository.")
        sys.exit(1)

    # 3. Setup Virtual Environment
    step(3, total_steps, "Configuring Isolated Python Environment (venv)")
    venv_py = setup_venv(corridorkey_dir)

    # 4. Install PyTorch & Dependencies
    step(4, total_steps, "Installing CUDA PyTorch & Required Packages")
    install_dependencies(venv_py, corridorkey_dir)

    # 5. Download Neural Weights
    step(5, total_steps, "Downloading Neural Model Weights (~5 GB)")
    if not args.skip_weights:
        download_weights(venv_py, corridorkey_dir)
    else:
        info("Skipped model weights download (--skip-weights passed).")

    # 6. Verify before registering with Nuke
    step(6, total_steps, "Verifying and Registering Plugin in Foundry Nuke (~/.nuke/init.py)")
    if not verify_installation(venv_py, corridorkey_dir, check_weights=not args.skip_weights):
        sys.exit(1)
    register_in_nuke(plugin_dir, corridorkey_dir, venv_py)

    # Finished!
    print(f"""
{Colors.GREEN}{Colors.BOLD}================================================================================
           INSTALLATION COMPLETED SUCCESSFULLY! [OK]
================================================================================{Colors.RESET}

  How to use in Foundry Nuke:
    1. Start or restart {Colors.BOLD}Foundry Nuke{Colors.RESET}.
    2. In the Left Nodes Toolbar, click the new {Colors.CYAN}CorridorKey{Colors.RESET} icon:
       -> Select {Colors.BOLD}CorridorKey 2.0{Colors.RESET}
       (Or press {Colors.BOLD}Tab{Colors.RESET} in DAG and type {Colors.BOLD}CorridorKey{Colors.RESET})
    3. Connect your footage to the {Colors.BOLD}Source{Colors.RESET} input.
    4. Click the {Colors.BOLD}Launch GUI{Colors.RESET} button on the node to open the interactive Studio!

  Enjoy green screen and blue screen keying powered by CorridorKey 2.0!
""")


if __name__ == "__main__":
    main()
