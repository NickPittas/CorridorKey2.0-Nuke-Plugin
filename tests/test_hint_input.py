"""Regression tests for automatic Nuke Hint input discovery."""
import unittest
from unittest.mock import patch

from corridor_key_plugin.core import nuke_bridge


class _Knob:
    def __init__(self, value):
        self._value = value

    def value(self):
        return self._value

    def evaluate(self):
        return self._value


class _Format:
    def width(self):
        return 1920

    def height(self):
        return 1080


class _Node:
    def __init__(self, name, node_class, inputs=(), file_path=None):
        self._name = name
        self._class = node_class
        self._inputs = list(inputs)
        self._knobs = {}
        if file_path is not None:
            self._knobs["file"] = _Knob(file_path)
            self._knobs["first"] = _Knob(1001)
            self._knobs["last"] = _Knob(1010)

    def name(self):
        return self._name

    def Class(self):
        return self._class

    def inputs(self):
        return len(self._inputs)

    def input(self, index):
        return self._inputs[index] if index < len(self._inputs) else None

    def __getitem__(self, name):
        return self._knobs[name]

    def format(self):
        return _Format()


class _Root:
    _knobs = {
        "fps": _Knob(24.0),
        "first_frame": _Knob(1001),
        "last_frame": _Knob(1010),
    }

    def __getitem__(self, name):
        return self._knobs[name]

    def format(self):
        return _Format()


class _Nuke:
    @staticmethod
    def root():
        return _Root()


def _inspect_with_hint(hint):
    source = _Node("SourceRead", "Read", file_path="D:/shot/source.%04d.exr")
    gizmo = _Node("CorridorKey1", "Group", inputs=(source, hint))
    with patch.object(nuke_bridge, "HAS_NUKE", True), patch.object(
        nuke_bridge, "nuke", _Nuke(), create=True
    ):
        return nuke_bridge.inspect_node(gizmo)


class HintInputTests(unittest.TestCase):
    def test_hint_read_behind_dot_is_discovered(self):
        hint_read = _Node("HintRead", "Read", file_path="D:/shot/hint.%04d.exr")
        hint_dot = _Node("HintDot", "Dot", inputs=(hint_read,))

        info = _inspect_with_hint(hint_dot)

        self.assertTrue(info["has_hint"])
        self.assertTrue(info["hint_is_read"])
        self.assertFalse(info["hint_is_comp_stream"])
        self.assertEqual(info["hint_path"], "D:/shot/hint.%04d.exr")


    def test_procedural_hint_is_marked_for_nuke_cache(self):
        roto = _Node("HintRoto", "Roto")

        info = _inspect_with_hint(roto)

        self.assertTrue(info["has_hint"])
        self.assertFalse(info["hint_is_read"])
        self.assertTrue(info["hint_is_comp_stream"])
        self.assertEqual(info["hint_path"], "[Nuke Hint Stream from HintRoto]")


if __name__ == "__main__":
    unittest.main()
