"""
CorridorKey 2.0 - Nuke Plugin Initialization
"""
import sys
from pathlib import Path
import nuke

plugin_dir = Path(__file__).resolve().parent

# Ensure the plugin directory is on Python's module path
if str(plugin_dir) not in sys.path:
    sys.path.insert(0, str(plugin_dir))

# Add plugin subdirectories to Nuke's search paths
nuke.pluginAddPath(str(plugin_dir / "gizmos").replace("\\", "/"))
nuke.pluginAddPath(str(plugin_dir / "icons").replace("\\", "/"))

# Default name prefix for CorridorKey nodes in Nuke DAG
try:
    nuke.knobDefault("CorridorKey.name", "CorridorKey1")
except Exception:
    pass
