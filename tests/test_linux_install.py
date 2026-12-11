import os
import subprocess
import sys
import tempfile
import unittest
import venv
from pathlib import Path
from unittest.mock import patch

import install
import uninstall
from corridor_key_plugin.core import config


@unittest.skipUnless(sys.platform == "linux", "Linux virtual environment layout")
class LinuxInstallTests(unittest.TestCase):
    def test_registration_keeps_venv_launcher_and_other_nuke_entries(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            home = Path(temp_dir)
            plugin = home / "Nuke plugins" / 'CorridorKey "Linux"'
            plugin.mkdir(parents=True)
            backend = home / "backend"
            venv_dir = backend / "venv"
            venv.EnvBuilder(symlinks=True).create(venv_dir)
            interpreter = venv_dir / "bin" / "python"

            init = home / ".nuke" / "init.py"
            init.parent.mkdir()
            existing_entry = "nuke.pluginAddPath('/other/CorridorKey')"
            init.write_text(existing_entry + "\n", encoding="utf-8")
            with patch.object(Path, "home", return_value=home), patch.object(config, "PLUGIN_ROOT", plugin):
                install.register_in_nuke(plugin, backend, interpreter)
                install.register_in_nuke(plugin, backend, interpreter)
                content = init.read_text(encoding="utf-8")
                compile(content, str(init), "exec")
                self.assertEqual(content.count("# --- CorridorKey 2.0 Plugin ---"), 1)

                selected = config.get_python_executable()
                self.assertEqual(Path(selected), interpreter)
                prefix = subprocess.check_output(
                    [selected, "-c", "import sys; print(sys.prefix)"], text=True
                ).strip()
                self.assertEqual(Path(prefix), venv_dir)

                with patch.object(uninstall, "__file__", os.fspath(plugin / "uninstall.py")):
                    uninstall.uninstall()
                self.assertEqual(init.read_text(encoding="utf-8").strip(), existing_entry)
                self.assertFalse((plugin / "corridorkey_config.json").exists())
