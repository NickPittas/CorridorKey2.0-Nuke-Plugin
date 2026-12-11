# CorridorKey 2.0 for Foundry Nuke

Community-built Foundry Nuke integration for [CorridorKey 2.0](https://github.com/nikopueringer/CorridorKey2.0), with an interactive Studio GUI and Linux and Windows installers. The Linux port is based on [StricklyOne's v2.0.13 release](https://github.com/StricklyOne/CorridorKey2.0-Nuke-Plugin/tree/v2.0.13).

> CorridorKey 2.0 and its model were designed and trained by **Zachary Harris**, in direct collaboration with **Niko Pueringer** and **Corridor Digital**.  
> **GUI by Strickly0.** This integration is separate from Corridor Digital's official commercial plugins.

## Highlights

- Native Nuke gizmo with `Source` and optional `Hint` inputs.
- Interactive wipe, side-by-side comparison, pan, zoom and playback.
- Automatic handling of Read sequences and live Nuke streams.
- Automatic Hint caching for Roto, RotoPaint, Dot chains and other comp nodes.
- Current-frame test before rendering a complete sequence.
- Alpha, despilled foreground, RGBA cutout and checkerboard outputs.
- Half/float OpenEXR output with Nuke frame-range preservation.
- Automatic creation of result Read nodes in the Nuke graph.
- CUDA/PyTorch environment setup, dependency installation and model download.
- Python 3.12 portable fallback when a compatible system Python is unavailable.
- Portable FFmpeg integration for zero-config MP4 and ProRes MOV preview export.
- NVIDIA RTX 50-series support through CUDA 12.8 PyTorch builds.

## Requirements

- x86-64 Linux with glibc 2.28 or newer, or 64-bit Windows 10 or Windows 11.
- Foundry Nuke 13 or newer.
- NVIDIA RTX GPU; 8 GB or more VRAM is recommended.
- Approximately 12–15 GB of free disk space.
- Internet access during initial setup.

The installer downloads CorridorKey and its required model files from their original repositories. Model weights are not bundled with this project or its release archives.

## Installation

### Linux

Install from the fork's `main` branch. Choose a permanent, writable folder such as `~/Projects`. The installer registers that folder in `~/.nuke/init.py`, so keep the plugin checkout where you installed it.

#### Clone with Git

```bash
mkdir -p "$HOME/Projects"
git clone https://github.com/NickPittas/CorridorKey2.0-Nuke-Plugin.git "$HOME/Projects/CorridorKey2.0-Nuke-Plugin"
cd "$HOME/Projects/CorridorKey2.0-Nuke-Plugin"
bash install.sh
```

#### Download the source ZIP

The fork has no packaged Linux release. Use **Code → Download ZIP** on GitHub, or download the [source ZIP from `main`](https://github.com/NickPittas/CorridorKey2.0-Nuke-Plugin/archive/refs/heads/main.zip). Extract it to a permanent folder such as `~/Projects`, open a terminal in the extracted folder, and run `bash install.sh`.

Setup uses system Python 3.12 with `venv` support or obtains Python 3.12 through `uv`. It creates an isolated CUDA 12.8 environment, downloads the upstream model weights, verifies the runtime, and registers the checkout in `~/.nuke/init.py`. Use a current NVIDIA driver with CUDA 12.8 support. Nuke uses its bundled Qt bindings. Preview video export uses system FFmpeg when available and installs a portable fallback otherwise.

After setup, restart Nuke and open **CorridorKey 2.0** from the Tab menu. Use `bash install.sh --check` to diagnose the system and inference environment. Run `python3 uninstall.py` from the checkout to unregister the plugin.

### Windows

Download the latest Windows release from the [upstream Releases page](https://github.com/StricklyOne/CorridorKey2.0-Nuke-Plugin/releases).

#### MSI

1. Download `CorridorKey2.0_Nuke_Plugin_Setup_v2.0.13.msi`.
2. Read and accept the Corridor Key Licence shown by the installer.
3. Choose an installation directory.
4. Leave **Launch CorridorKey 2.0 Setup & Download AI Models now** enabled.
5. Wait while Python, CUDA dependencies and model files are configured.
6. Restart Nuke.

Administrator privileges are not normally required.

#### Portable ZIP

1. Download and extract `CorridorKey2.0_Nuke_Plugin_Setup_v2.0.13.zip`.
2. Run `install.bat`.
3. Restart Nuke after setup completes.

## Usage

1. Create a `CorridorKey` node from Nuke's Tab menu or toolbar.
2. Connect the plate to `Source`.
3. Optionally connect a matte, Roto/RotoPaint stream or Read sequence to `Hint`.
4. Click **Launch GUI**.
5. Use **Test Current Frame** to check the result.
6. Select outputs and click **Render Full Sequence**.
7. Load the generated Read nodes into the Nuke graph.

A connected Hint stream is detected automatically and evaluated over the selected Nuke frame range.

## Troubleshooting

- Run `./install.sh --check` on Linux or `check_env.bat` on Windows to inspect Python, PyTorch, CUDA and GPU availability.
- RTX 50-series GPUs require the CUDA 12.8 PyTorch build selected by the current installer.
- If setup was interrupted, rerun the installer for your platform. It validates and repairs stale environments.
- See the Windows installation guide for MSI and ZIP details. [README_INSTALL.md](README_INSTALL.md)

## Building release packages

```powershell
python package_dist.py
python build_msi.py
```

WiX Toolset 3.11 is required to build the MSI. Release filenames include the package version.

## Credits

See [CREDITS.md](CREDITS.md) for upstream authors, contributors and integration credits.

## Licence

This project is distributed subject to the original [Corridor Key Licence](LICENSE.txt), based on CC BY-NC-SA 4.0 with additional terms. Those additional terms include restrictions on repackaging, resale, paid inference services, commercial integration and use by large organisations.

Review the complete licence before using or redistributing this software. Third-party dependencies and model weights remain under their respective licences.
