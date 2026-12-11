"""
One-click installer for CorridorKey 2.0 Nuke Plugin.
Adds the plugin path to ~/.nuke/init.py cleanly.
"""
import shutil
from pathlib import Path

MARKER = "# --- CorridorKey 2.0 Plugin ---"


def registration_lines(plugin_path):
    path = plugin_path.as_posix()
    return f"nuke.pluginAddPath({path!r})", f'nuke.pluginAddPath(r"{path}")'


def install(plugin_path=None):
    if plugin_path is None:
        plugin_path = Path(__file__).resolve().parent
    nuke_user_dir = Path.home() / ".nuke"
    nuke_user_dir.mkdir(parents=True, exist_ok=True)

    init_py = nuke_user_dir / "init.py"
    target_line, legacy_line = registration_lines(plugin_path)

    content = ""
    if init_py.exists():
        with open(init_py, "r", encoding="utf-8") as f:
            content = f.read()

    if any(line in (target_line, legacy_line) for line in content.splitlines()):
        print(f"[CorridorKey] Plugin is already registered in {init_py}")
        return True

    # Backup existing init.py
    if init_py.exists():
        backup_path = nuke_user_dir / "init.py.corridorkey_backup"
        shutil.copy2(init_py, backup_path)
        print(f"[CorridorKey] Created backup of init.py at {backup_path}")

    # Append plugin entry
    with open(init_py, "a", encoding="utf-8") as f:
        f.write(f"\n{MARKER}\n{target_line}\n")

    print(f"[CorridorKey] Successfully installed to {init_py}!")
    print(f"[CorridorKey] Registered plugin path: {plugin_path.as_posix()}")
    return True

if __name__ == "__main__":
    install()
