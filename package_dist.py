#!/usr/bin/env python3
"""
Packages CorridorKey 2.0 Nuke Plugin into a clean, lightweight zip archive (< 1 MB)
ready to send to colleagues and other VFX artists.

Excludes:
  - cache/ (render frames, temp files)
  - __pycache__ and *.pyc
  - CorridorKey2.0/ repo clone if placed inside
  - .git folders and venvs
"""
import os
import shutil
import zipfile
from pathlib import Path

from legal_files import prepare_legal_files


VERSION = "2.0.13"


EXCLUDE_DIRS = {
    "cache",
    "__pycache__",
    ".git",
    "venv",
    ".venv",
    "CorridorKey2.0",
    "dist",
    "build_msi",
    "python_portable",
    "release_assets",
    "tests",
}

EXCLUDE_EXTS = {
    ".pyc",
    ".pyo",
    ".pyd",
    ".zip",
    ".log",
    ".tmp",
}

EXCLUDE_FILES = {
    ".gitattributes",
    ".gitignore",
    "corridorkey_config.json",
    "install_to_nuke.py",
    "PROJECT_HANDOFF.md",
    "PUBLISHING_WITH_ANTIGRAVITY.md",
    "RELEASE_NOTES_v2.0.12.md",
    "RELEASE_NOTES_v2.0.13.md",
}


def create_package():
    plugin_dir = Path(__file__).resolve().parent
    parent_dir = plugin_dir.parent
    prepare_legal_files(plugin_dir)
    output_zip = parent_dir / f"CorridorKey2.0_Nuke_Plugin_Setup_v{VERSION}.zip"

    print("=" * 60)
    print("      CorridorKey 2.0 - Creating Clean Distribution Zip")
    print("=" * 60)
    print(f"Source folder: {plugin_dir}")
    print(f"Output zip:    {output_zip}\n")

    files_added = 0
    total_uncompressed_bytes = 0

    with zipfile.ZipFile(output_zip, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for root, dirs, files in os.walk(plugin_dir):
            rel_root = Path(root).relative_to(plugin_dir)

            # Filter out excluded directories
            dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS and not d.startswith(".")]

            for file in files:
                file_path = Path(root) / file
                rel_path = file_path.relative_to(plugin_dir)

                if file in EXCLUDE_FILES:
                    continue
                if file_path.suffix.lower() in EXCLUDE_EXTS:
                    continue
                if any(part in EXCLUDE_DIRS for part in rel_path.parts):
                    continue

                archive_name = f"Corridor_key_plugin/{rel_path.as_posix()}"
                zf.write(file_path, archive_name)
                files_added += 1
                total_uncompressed_bytes += file_path.stat().st_size

    zip_size_kb = output_zip.stat().st_size / 1024
    uncompressed_mb = total_uncompressed_bytes / (1024 * 1024)

    # Also place a copy inside plugin's dist/ directory
    dist_dir = plugin_dir / "dist"
    dist_dir.mkdir(parents=True, exist_ok=True)
    dist_zip = dist_dir / output_zip.name
    shutil.copy2(output_zip, dist_zip)

    print(f"[OK] Added {files_added} files ({uncompressed_mb:.2f} MB uncompressed).")
    print(f"[OK] Distribution package created: {output_zip}")
    print(f"[OK] Distribution copy placed:    {dist_zip}")
    print(f"[OK] Archive size: {zip_size_kb:.1f} KB")
    print("\nYou can now share this lightweight zip file with anyone!")


if __name__ == "__main__":
    create_package()
