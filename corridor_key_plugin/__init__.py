"""
CorridorKey 2.0 Plugin for Foundry Nuke.
"""
from __future__ import annotations

import sys
from typing import Optional

__version__ = "2.0.12"

_active_dialog = None


def launch_gui(node=None):
    """
    Open the CorridorKey 2.0 Studio GUI dialog.
    Can be called from Nuke's node button, toolbar menu, or standalone script.
    """
    global _active_dialog

    try:
        from PySide6 import QtWidgets
    except ImportError:
        from PySide2 import QtWidgets

    import importlib
    from .core import config, nuke_bridge, runner
    from .ui import styles, wipe_viewer, timeline_widget, main_dialog
    try:
        importlib.reload(config)
        importlib.reload(nuke_bridge)
        importlib.reload(runner)
        importlib.reload(styles)
        importlib.reload(wipe_viewer)
        importlib.reload(timeline_widget)
        importlib.reload(main_dialog)
    except Exception:
        pass

    CorridorKeyDialog = main_dialog.CorridorKeyDialog
    get_nuke_main_window = nuke_bridge.get_nuke_main_window

    # Auto-rename node if it is currently named Gizmo1/Gizmo
    if node and hasattr(node, "name") and hasattr(node, "setName"):
        try:
            if node.name().lower().startswith("gizmo"):
                node.setName("CorridorKey1")
        except Exception:
            pass

    # Ensure QApplication exists
    app = QtWidgets.QApplication.instance()
    if not app:
        app = QtWidgets.QApplication(sys.argv)

    main_window = get_nuke_main_window()

    # Reuse or create dialog
    if _active_dialog is not None:
        try:
            _active_dialog.close()
        except Exception:
            pass

    _active_dialog = CorridorKeyDialog(nuke_node=node, parent=main_window)
    _active_dialog.show()
    _active_dialog.raise_()
    _active_dialog.activateWindow()
    return _active_dialog
