import os
import struct
import unittest
from unittest.mock import Mock, patch
from pymtiger.editing import Editor
from pymtiger.wayland_direct import TextInput, encode, pixel_size, shortcut

from pymtiger.native_ui import Window
from pymtiger.ui import App, Page, Field
from pymtiger.wayland import dispatch, show


class WaylandTest(unittest.TestCase):
    def setUp(self):
        self.view = Window(App("PyMTiger", Page("Página", (Field("nome", "Nome"),))))

    def test_events(self):
        self.view.set_focus(("f", 0))
        dispatch(self.view, struct.pack("=I8x32s", 0x303, "ação".encode()), None)
        self.assertEqual(self.view.session.values["nome"], "ação")
        dispatch(self.view, struct.pack("=I16xiH", 0x300, 8, 0), None)
        self.assertEqual(self.view.session.values["nome"], "açã")
        dispatch(self.view, struct.pack("=I8xB3xii", 0x200, 6, 550, 360), None)
        self.assertEqual(self.view.width, 550)
        self.assertFalse(dispatch(self.view, struct.pack("=I", 0x100), None))

    def test_fractional(self):
        self.view.resize(801, 602)
        self.assertEqual(pixel_size(self.view, 150), (1001, 753))
        self.assertEqual(pixel_size(self.view, 120), (801, 602))

    def test_composition(self):
        view = self.view
        view.set_focus(("f", 0))
        ime = TextInput(Mock(), 5, 6)
        ime.event(view, 0, encode(10))
        ime.event(view, 2, encode("ni")+bytes(8))
        ime.event(view, 5, encode(1))
        self.assertIn("ni", view.marked(""))
        self.assertEqual(view.session.values["nome"], "")
        ime.event(view, 3, encode("你好"))
        ime.event(view, 5, encode(1))
        self.assertEqual(view.session.values["nome"], "你好")
        ime.event(view, 3, encode("x"))
        ime.event(view, 1, encode(10))
        ime.event(view, 5, encode(1))
        self.assertEqual(view.session.values["nome"], "你好")
        view.key("Ctrl+z")
        self.assertEqual(view.session.values["nome"], "")

    @patch.object(Editor, "clipboard", "")
    @patch("pymtiger.wayland_direct.subprocess.run")
    def test_clipboard(self, run):
        self.view.set_focus(("f", 0))
        run.return_value.stdout = "ação".encode()
        shortcut(self.view, "Ctrl+v", False)
        self.view.key("Ctrl+a")
        shortcut(self.view, "Ctrl+x", False)
        self.assertEqual(run.call_args.kwargs["input"], "ação".encode())
        self.assertEqual(self.view.session.values["nome"], "")
        run.side_effect = FileNotFoundError
        shortcut(self.view, "Ctrl+v", False)
        self.assertEqual(self.view.session.values["nome"], "ação")

    @unittest.skipUnless(os.getenv("PYMTIGER_TEST_WAYLAND") == "1", "Wayland")
    def test_present(self):
        mode = show(self.view, once=True)
        print("Wayland:", mode)
        self.assertIn(mode, ("accelerated", "software"))
