"""
CorridorKey 2.0 - Nuke Menu Registration
"""
from pathlib import Path
import nuke

plugin_dir = Path(__file__).resolve().parent
icon_path = str(plugin_dir / "icons/corridorkey_icon.png").replace("\\", "/")

# Function to safely create node or launch GUI
def create_corridorkey_node():
    node = None
    try:
        node = nuke.createNode("CorridorKey")
    except Exception:
        gizmo_file = plugin_dir / "gizmos" / "CorridorKey.gizmo"
        node = nuke.nodePaste(str(gizmo_file).replace("\\", "/"))

    if node and node.name().lower().startswith("gizmo"):
        try:
            node.setName("CorridorKey1")
        except Exception:
            pass
    return node

def launch_corridorkey_studio():
    import corridor_key_plugin
    selected = nuke.selectedNode() if nuke.selectedNodes() else None
    return corridor_key_plugin.launch_gui(selected)

# 1. Add to Nodes Toolbar
nodes_toolbar = nuke.menu("Nodes")
ck_toolbar_menu = nodes_toolbar.addMenu("CorridorKey", icon=icon_path)
ck_toolbar_menu.addCommand("CorridorKey 2.0", create_corridorkey_node, icon=icon_path)
ck_toolbar_menu.addCommand("Launch Studio GUI", launch_corridorkey_studio, icon=icon_path)

# Also add entry into standard Keyer toolbar menu
keyer_menu = nodes_toolbar.findItem("Keyer")
if keyer_menu:
    keyer_menu.addCommand("CorridorKey 2.0", create_corridorkey_node, icon=icon_path)

# 2. Add to Top Application Menu
top_menu = nuke.menu("Nuke")
ck_top_menu = top_menu.addMenu("CorridorKey")
ck_top_menu.addCommand("Create CorridorKey Node", create_corridorkey_node)
ck_top_menu.addCommand("Launch Studio GUI", launch_corridorkey_studio)
