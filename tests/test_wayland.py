import os
import struct
import unittest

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

    @unittest.skipUnless(os.getenv("PYMTIGER_TEST_WAYLAND") == "1", "Wayland")
    def test_present(self):
        mode = show(self.view, once=True)
        print("Wayland:", mode)
        self.assertIn(mode, ("accelerated", "software"))
