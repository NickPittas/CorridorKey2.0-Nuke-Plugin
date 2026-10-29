# CorridorKey 2.0 Nuke Plugin — v2.0.13

## What is included

- Foundry Nuke gizmo and interactive CorridorKey Studio GUI.
- Per-user Windows MSI installer and portable ZIP installer.
- Automated Python 3.12, CUDA PyTorch, portable FFmpeg and dependency setup.
- Automated download of CorridorKey source and required model files.

## Improvements in this release

- **Automated FFmpeg setup:** Auto-installs portable static FFmpeg (`imageio-ffmpeg`) into the isolated virtual environment during installation.
- **Zero-config video export:** Enables seamless generation of MP4 (H.264) and ProRes 4444 (MOV) video outputs without requiring system-level FFmpeg installation.
- **Subprocess FFmpeg resolution:** Backend runner and Nuke bridge automatically detect and inject portable FFmpeg binary paths into the subprocess execution environment.
- **Enhanced environment diagnostics:** `check_env.bat` now verifies FFmpeg availability in PATH and inside the virtual environment.

## Release assets

- `CorridorKey2.0_Nuke_Plugin_Setup_v2.0.13.msi`
- `CorridorKey2.0_Nuke_Plugin_Setup_v2.0.13.zip`
- `SHA256SUMS.txt`

The installer downloads the CorridorKey repository, dependencies and model weights during setup. Weights are not bundled in these release assets.

Use and redistribution are governed by the included Corridor Key Licence. Review it before installation or redistribution.
