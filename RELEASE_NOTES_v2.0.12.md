# CorridorKey 2.0 Nuke Plugin — v2.0.12

## What is included

- Foundry Nuke gizmo and interactive CorridorKey Studio GUI.
- Per-user Windows MSI installer and portable ZIP installer.
- Automated Python 3.12, CUDA PyTorch and dependency setup.
- Automated download of CorridorKey source and required model files.

## Improvements in this release

- Automatic handling of a connected Nuke `Hint` input.
- Read discovery through Dot, NoOp, TimeOffset and other transparent nodes.
- Automatic caching of procedural Hint streams such as Roto and RotoPaint.
- CUDA 12.8 PyTorch selection and runtime verification for RTX 50-series GPUs.
- Installation of `utils3d` without requiring Git on the target machine.
- Stale virtual-environment detection and repair.
- Complete Corridor Key Licence in the MSI installation flow.
- Upstream credits and visible `GUI by Strickly0` attribution.
- Version numbers in release filenames.

## Release assets

- `CorridorKey2.0_Nuke_Plugin_Setup_v2.0.12.msi`
- `CorridorKey2.0_Nuke_Plugin_Setup_v2.0.12.zip`
- `SHA256SUMS.txt`

The installer downloads the CorridorKey repository, dependencies and model weights during setup. Weights are not bundled in these release assets.

Use and redistribution are governed by the included Corridor Key Licence. Review it before installation or redistribution.
