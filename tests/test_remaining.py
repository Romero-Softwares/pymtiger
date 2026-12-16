import os
import tempfile
import unittest
from pathlib import Path

from pymtiger.ui import App, Page, Field, Tabs, FilePicker, Column, Action
from pymtiger.native_ui import Window
from pymtiger.pixel_font import fit, measure
from pymtiger.web import control


class Extensions(unittest.TestCase):
    def test_clusters(self):
        view = Window(App("Editor", Page("P", (Field("a", "A"),))))
        view.set_focus(("f", 0))
        for text in ("e\u0301", "🇧🇷", "👩🏽‍💻", "❤️"):
            view.edit(view.control(view.focus), "Drop", False, False, text)
            view.key("Left")
            self.assertEqual(view.cursor, 0)
            view.key("Right", True)
            self.assertEqual(view.cursor, len(text))
            view.key("BackSpace")
            self.assertEqual(view.session.values["a"], "")
            self.assertEqual(fit(text, measure(text, 14), 14), text if text != "e\u0301" else "é")

    def test_tabs(self):
        tabs = Tabs("tab", "Abas", ("A", "B"), content={
            "A": Field("a", "Nome", required=True), "B": [Field("b", "Email")]})
        for page in (Page("P", (tabs,)), Page("P", layout=Column(tabs))):
            view = Window(App("Teste", page))
            self.assertIn(("f", 1), view.boxes)
            view.session.values["a"] = "Ana"
            view.set_focus(("f", 0))
            view.key("Right")
            self.assertIn(("f", 2), view.boxes)
            self.assertNotIn(("f", 1), view.boxes)
            view.key("Left")
            self.assertEqual(view.session.values["a"], "Ana")
            self.assertIn('name="b"', control(tabs, "A", view.session))
        page = Page("P", (tabs,), (Action("Ok", lambda s, v: "ok"),))
        session = App("Teste", page).session()
        session.submit("a0", {"tab": "B", "b": "oi"})
        self.assertFalse(session.error)

    def test_picker(self):
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root, "dir")
            folder.mkdir()
            (folder/"a.txt").touch()
            field = FilePicker("file", "Arquivo", root, recursive=True)
            view = Window(App("Teste", Page("P", (field,))))
            view.set_focus(("f", 0))
            for key in ("Return", "Down", "Return", "Return"):
                view.key(key)
            self.assertEqual(view.folder, "")
            for key in ("Down", "Return", "Down", "Return"):
                view.key(key)
            self.assertEqual(view.session.values["file"], "dir/a.txt")

    def test_transition(self):
        view = Window(App("Teste", Page("A"), Page("B")))
        view.activate("p", 1)
        view.refresh()
        self.assertIsNotNone(view.page_start)
        view.page_start -= 1
        self.assertTrue(view.expire())
        self.assertIsNone(view.page_start)

    @unittest.skipUnless(os.getenv("PYMTIGER_TEST_WAYLAND") == "1", "Wayland")
    def test_direct(self):
        from pymtiger.wayland_direct import show
        view = Window(App("Direto", Page("P", (Field("a", "A"),)), sidebar=True))
        self.assertEqual(show(view, once=True), "shm")
