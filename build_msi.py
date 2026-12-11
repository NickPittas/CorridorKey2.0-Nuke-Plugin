#!/usr/bin/env python3
"""
Automated MSI Package Builder for CorridorKey 2.0 Nuke Plugin.

Builds a native Windows Installer (.msi) using WiX Toolset:
  - Embeds all plugin files, gizmos, icons, and setup scripts.
  - Generates a per-user MSI (no admin / UAC required).
  - Includes standard Windows Installer GUI with folder browser.
  - Automatically registers Add/Remove Programs entry.
  - Launches interactive install.bat on finish (checkbox option).
  - Automatically runs uninstall.bat on uninstall to clean ~/.nuke/init.py.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import uuid
import xml.sax.saxutils as saxutils
from pathlib import Path

from legal_files import prepare_legal_files


VERSION = "2.0.13"


# Force UTF-8 on Windows console
if sys.platform == "win32":
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        if hasattr(sys.stderr, "reconfigure"):
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


EXCLUDE_DIRS = {
    "cache",
    "__pycache__",
    ".git",
    "venv",
    ".venv",
    "CorridorKey2.0",
    "build_msi",
    "dist",
    "python_portable",
    "release_assets",
    "tests",
}

EXCLUDE_EXTS = {
    ".pyc",
    ".pyo",
    ".pyd",
    ".zip",
    ".msi",
    ".wixobj",
    ".wixpdb",
    ".log",
    ".tmp",
}

EXCLUDE_FILES = {
    ".gitattributes",
    ".gitignore",
    "corridorkey_config.json",
    "install_to_nuke.py",
    "build_msi.py",
    "PROJECT_HANDOFF.md",
    "PUBLISHING_WITH_ANTIGRAVITY.md",
    "RELEASE_NOTES_v2.0.12.md",
    "RELEASE_NOTES_v2.0.13.md",
}


def find_wix_binaries() -> tuple[Path, Path] | None:
    """Find candle.exe and light.exe."""
    possible_paths = [
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/WiX311",
        Path("C:/Program Files (x86)/WiX Toolset v3.11/bin"),
        Path("C:/Program Files/WiX Toolset v3.11/bin"),
        Path("C:/Program Files (x86)/WiX Toolset v3.14/bin"),
    ]

    for p in possible_paths:
        candle = p / "candle.exe"
        light = p / "light.exe"
        if candle.exists() and light.exists():
            return candle, light

    # Check PATH
    candle_in_path = shutil.which("candle")
    light_in_path = shutil.which("light")
    if candle_in_path and light_in_path:
        return Path(candle_in_path), Path(light_in_path)

    return None


def sanitize_id(name: str) -> str:
    """Sanitize name to make it a valid WiX identifier ([A-Za-z_][A-Za-z0-9_.]*)."""
    clean = re.sub(r"[^A-Za-z0-9_]", "_", name)
    if clean and clean[0].isdigit():
        clean = "_" + clean
    return clean[:64]


class WiXGenerator:
    def __init__(self, root_dir: Path):
        self.root_dir = root_dir.resolve()
        self.components: list[str] = []
        self.dir_counter = 0
        self.file_counter = 0

    def collect_files(self) -> dict[Path, list[Path]]:
        """Returns dict of dir_path -> list of file paths to include."""
        dir_files: dict[Path, list[Path]] = {}

        for dirpath, dirnames, filenames in os.walk(self.root_dir):
            curr_dir = Path(dirpath)
            rel_dir = curr_dir.relative_to(self.root_dir)

            # Filter out ignored directories
            dirnames[:] = [
                d for d in dirnames
                if d not in EXCLUDE_DIRS and not d.startswith(".")
            ]

            valid_files = []
            for f in filenames:
                file_path = curr_dir / f
                if f in EXCLUDE_FILES:
                    continue
                if file_path.suffix.lower() in EXCLUDE_EXTS:
                    continue
                if any(part in EXCLUDE_DIRS for part in (rel_dir / f).parts):
                    continue
                valid_files.append(file_path)

            if valid_files or curr_dir == self.root_dir:
                dir_files[curr_dir] = valid_files

        return dir_files

    def generate_wxs(self, output_wxs: Path):
        dir_files = self.collect_files()

        # Build directory tree
        # Map directory Path -> WiX Directory ID
        dir_ids: dict[Path, str] = {self.root_dir: "INSTALLFOLDER"}

        dir_xml_fragments = []

        def build_dir_xml(parent_path: Path, indent_level: int = 5) -> str:
            lines = []
            indent = "  " * indent_level
            # Find direct children directories
            children = [
                p for p in dir_files.keys()
                if p.parent == parent_path and p != parent_path
            ]
            for child in sorted(children):
                self.dir_counter += 1
                dir_id = f"Dir_{sanitize_id(child.name)}_{self.dir_counter}"
                dir_ids[child] = dir_id
                lines.append(f'{indent}<Directory Id="{dir_id}" Name="{saxutils.escape(child.name)}">')
                # Recursively add children
                sub = build_dir_xml(child, indent_level + 1)
                if sub:
                    lines.append(sub)
                lines.append(f'{indent}</Directory>')
            return "\n".join(lines)

        subdirs_xml = build_dir_xml(self.root_dir)

        # Generate components grouped by DirectoryRef
        components_xml = []
        comp_refs = []

        for folder, files in dir_files.items():
            if not files:
                continue
            dir_id = dir_ids.get(folder, "INSTALLFOLDER")
            components_xml.append(f'    <DirectoryRef Id="{dir_id}">')

            for f in sorted(files):
                self.file_counter += 1
                safe_name = sanitize_id(f.name)
                comp_id = f"cmp_{safe_name}_{self.file_counter}"
                file_id = f"fil_{safe_name}_{self.file_counter}"
                comp_refs.append(comp_id)

                rel_f = f.relative_to(self.root_dir).as_posix()
                comp_guid = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"corridorkey_2.0_{rel_f}")).upper()
                file_source = saxutils.escape(str(f.resolve()))

                comp_xml = f"""      <Component Id="{comp_id}" Guid="{{{comp_guid}}}">
        <File Id="{file_id}" Source="{file_source}" KeyPath="yes" />
      </Component>"""
                components_xml.append(comp_xml)

            components_xml.append('    </DirectoryRef>')

        components_block = "\n".join(components_xml)
        feature_refs_block = "\n".join(f'      <ComponentRef Id="{cid}" />' for cid in comp_refs)

        shortcuts_guid = str(uuid.uuid5(uuid.NAMESPACE_DNS, "corridorkey_shortcuts_menu")).upper()

        wxs_content = f"""<?xml version="1.0" encoding="UTF-8"?>
<Wix xmlns="http://schemas.microsoft.com/wix/2006/wi">
  <Product Id="*"
           Name="CorridorKey 2.0 Plugin for Foundry Nuke"
           Language="1033"
           Version="{VERSION}"
           Manufacturer="Corridor Digital"
           UpgradeCode="D65E77D8-9F0B-48F1-A89E-758BDE162C4E">

    <Package InstallerVersion="300"
             Compressed="yes"
             InstallScope="perUser"
             Platform="x64"
             Description="CorridorKey 2.0 AI Matting &amp; Keying Studio for Foundry Nuke"
             Comments="CorridorKey 2.0 for Foundry Nuke" />

    <MajorUpgrade DowngradeErrorMessage="A newer version of [ProductName] is already installed." />
    <MediaTemplate EmbedCab="yes" />

    <!-- Directory Layout -->
    <Directory Id="TARGETDIR" Name="SourceDir">
      <Directory Id="LocalAppDataFolder">
        <Directory Id="ProgramsFolder" Name="Programs">
          <Directory Id="INSTALLFOLDER" Name="CorridorKey 2.0">
{subdirs_xml}
          </Directory>
        </Directory>
      </Directory>

      <!-- Start Menu Shortcuts -->
      <Directory Id="ProgramMenuFolder">
        <Directory Id="ApplicationProgramsFolder" Name="CorridorKey 2.0" />
      </Directory>
    </Directory>

    <!-- Start Menu Component -->
    <DirectoryRef Id="ApplicationProgramsFolder">
      <Component Id="StartMenuShortcuts" Guid="{{{shortcuts_guid}}}">
        <Shortcut Id="SetupShortcut"
                  Name="CorridorKey 2.0 Setup"
                  Description="Configure Python Environment and Model Weights"
                  Target="[SystemFolder]cmd.exe"
                  Arguments="/c start &quot;&quot; &quot;[INSTALLFOLDER]install.bat&quot;"
                  WorkingDirectory="INSTALLFOLDER" />
        <Shortcut Id="DiagShortcut"
                  Name="CorridorKey 2.0 Diagnostics"
                  Description="Check Python, GPU and PyTorch Connectivity"
                  Target="[SystemFolder]cmd.exe"
                  Arguments="/c start &quot;&quot; &quot;[INSTALLFOLDER]check_env.bat&quot;"
                  WorkingDirectory="INSTALLFOLDER" />
        <Shortcut Id="UninstallShortcut"
                  Name="Uninstall CorridorKey 2.0"
                  Description="Unregisters CorridorKey from Nuke and removes files"
                  Target="[SystemFolder]msiexec.exe"
                  Arguments="/x [ProductCode]" />
        <RemoveFolder Id="CleanUpShortCut" Directory="ApplicationProgramsFolder" On="uninstall" />
        <RegistryValue Root="HKCU" Key="Software\\CorridorKey2.0\\Shortcuts" Name="installed" Type="integer" Value="1" KeyPath="yes" />
      </Component>
    </DirectoryRef>

    <!-- File Components -->
{components_block}

    <!-- Features -->
    <Feature Id="MainApplication" Title="CorridorKey 2.0 Plugin" Level="1">
      <ComponentRef Id="StartMenuShortcuts" />
{feature_refs_block}
    </Feature>

    <!-- Launch install.bat upon exit -->
    <Property Id="WIXUI_INSTALLDIR" Value="INSTALLFOLDER" />
    <Property Id="WIXUI_EXITDIALOGOPTIONALCHECKBOXTEXT" Value="Launch CorridorKey 2.0 Setup &amp; Download AI Models now" />
    <Property Id="WIXUI_EXITDIALOGOPTIONALCHECKBOX" Value="1" />

    <!-- Custom Action to launch install.bat -->
    <CustomAction Id="LaunchSetupBat"
                  Directory="INSTALLFOLDER"
                  ExeCommand="[SystemFolder]cmd.exe /c start &quot;&quot; &quot;[INSTALLFOLDER]install.bat&quot;"
                  Return="asyncNoWait" />

    <!-- Custom Action on uninstall to clean up ~/.nuke/init.py -->
    <CustomAction Id="RunUninstallClean"
                  Directory="INSTALLFOLDER"
                  ExeCommand="[SystemFolder]cmd.exe /c &quot;&quot;[INSTALLFOLDER]uninstall.bat&quot; &lt; nul&quot;"
                  Execute="deferred"
                  Return="ignore"
                  Impersonate="yes" />

    <InstallExecuteSequence>
      <Custom Action="RunUninstallClean" Before="RemoveFiles">Installed AND (REMOVE="ALL")</Custom>
    </InstallExecuteSequence>

    <!-- Standard WiX UI with folder selection -->
    <WixVariable Id="WixUILicenseRtf" Value="{saxutils.escape(str((self.root_dir / 'LICENSE.rtf').resolve()))}" />
    <UI>
      <UIRef Id="WixUI_InstallDir" />
      <Publish Dialog="ExitDialog"
               Control="Finish"
               Event="DoAction"
               Value="LaunchSetupBat">WIXUI_EXITDIALOGOPTIONALCHECKBOX = 1 and NOT Installed</Publish>
    </UI>

  </Product>
</Wix>
"""
        with open(output_wxs, "w", encoding="utf-8") as f:
            f.write(wxs_content)
        print(f"[OK] Generated WiX manifest: {output_wxs.name} ({self.file_counter} files packaged)")


def build_msi():
    plugin_dir = Path(__file__).resolve().parent
    parent_dir = plugin_dir.parent
    prepare_legal_files(plugin_dir)
    output_msi = parent_dir / f"CorridorKey2.0_Nuke_Plugin_Setup_v{VERSION}.msi"

    print("=" * 60)
    print("      CorridorKey 2.0 - Native Windows MSI Builder")
    print("=" * 60)

    wix_bins = find_wix_binaries()
    if not wix_bins:
        print("[ERROR] WiX Toolset (candle.exe / light.exe) not found!")
        sys.exit(1)

    candle, light = wix_bins
    print(f"[OK] Found WiX Compiler: {candle}")
    print(f"[OK] Found WiX Linker:   {light}")

    build_dir = plugin_dir / "build_msi"
    build_dir.mkdir(parents=True, exist_ok=True)

    wxs_file = build_dir / "CorridorKeyPlugin.wxs"
    wixobj_file = build_dir / "CorridorKeyPlugin.wixobj"

    # 1. Generate WiX Source
    gen = WiXGenerator(plugin_dir)
    gen.generate_wxs(wxs_file)

    # 2. Compile with candle
    print("[*] Compiling WiX source with candle.exe...")
    candle_cmd = [
        str(candle),
        "-arch", "x64",
        "-ext", "WixUIExtension",
        "-ext", "WixUtilExtension",
        str(wxs_file),
        "-out", str(wixobj_file),
    ]
    subprocess.run(candle_cmd, check=True)
    print("[OK] WiX source compiled successfully.")

    # 3. Link with light
    print("[*] Linking MSI package with light.exe...")
    light_cmd = [
        str(light),
        "-ext", "WixUIExtension",
        "-ext", "WixUtilExtension",
        "-sval",  # Suppress ICE validation for faster, warning-free generation
        str(wixobj_file),
        "-out", str(output_msi),
    ]
    subprocess.run(light_cmd, check=True)

    # Clean up intermediate build files
    shutil.rmtree(build_dir, ignore_errors=True)

    # Also place a copy inside plugin's dist/ directory
    dist_dir = plugin_dir / "dist"
    dist_dir.mkdir(parents=True, exist_ok=True)
    dist_msi = dist_dir / output_msi.name
    shutil.copy2(output_msi, dist_msi)

    msi_size_kb = output_msi.stat().st_size / 1024
    print(f"""
============================================================
      MSI PACKAGE BUILT SUCCESSFULLY! [OK]
============================================================
  Output Files:
    1. {output_msi}
    2. {dist_msi}
  Size: {msi_size_kb:.1f} KB

  Features:
    [+] Double-click to install with Windows Installer wizard
    [+] Custom folder destination dialog
    [+] Works without admin rights (per-user installation)
    [+] Auto-launches setup and model download on finish
    [+] Registered in Windows Add/Remove Programs
    [+] Auto-unregisters from ~/.nuke/init.py on uninstall
""")


if __name__ == "__main__":
    build_msi()
