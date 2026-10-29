#!/usr/bin/env python3
"""
CorridorKey 2.0 for Foundry Nuke — Plugin Uninstaller.
Removes CorridorKey plugin path registration from ~/.nuke/init.py.
"""
from __future__ import annotations

import os
import shutil
from pathlib import Path


def uninstall():
    print("=" * 60)
    print("      CorridorKey 2.0 - Nuke Plugin Uninstaller")
    print("=" * 60)

    nuke_user_dir = Path.home() / ".nuke"
    init_py = nuke_user_dir / "init.py"

    if not init_py.exists():
        print(f"[INFO] No Nuke init.py found at {init_py}. Nothing to remove.")
        return

    with open(init_py, "r", encoding="utf-8") as f:
        lines = f.readlines()

    plugin_dir = Path(__file__).resolve().parent
    posix_path = plugin_dir.as_posix()

    new_lines = []
    removed_count = 0
    skip_next_empty = False

    for line in lines:
        if "CorridorKey" in line or posix_path in line:
            removed_count += 1
            skip_next_empty = True
            continue
        if skip_next_empty and line.strip() == "":
            skip_next_empty = False
            continue
        skip_next_empty = False
        new_lines.append(line)

    if removed_count > 0:
        backup = nuke_user_dir / "init.py.bak_before_ck_uninstall"
        shutil.copy2(init_py, backup)
        print(f"[OK] Backed up original init.py to {backup.name}")

        with open(init_py, "w", encoding="utf-8") as f:
            f.writelines(new_lines)
        print(f"[OK] Removed {removed_count} CorridorKey line(s) from {init_py}")
    else:
        print(f"[INFO] CorridorKey path was not found in {init_py}.")

    config_file = plugin_dir / "corridorkey_config.json"
    if config_file.exists():
        try:
            config_file.unlink()
            print(f"[OK] Removed {config_file.name}")
        except Exception as e:
            print(f"[WARN] Could not remove {config_file.name}: {e}")

    print("\n[DONE] CorridorKey 2.0 has been successfully unregistered from Nuke.")


if __name__ == "__main__":
    uninstall()
