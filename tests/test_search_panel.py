import unittest

from pymtiger.native_ui import Window
from pymtiger.ui import App, Page, TextArea


class SearchTests(unittest.TestCase):
    def setUp(self):
        field = TextArea("doc", "Texto", default="a\u0301 a\na")
        self.view = Window(App("Teste", Page("Editor", (field,))))
        self.view.set_focus(("f", 0))
        self.view.cursor = 0
        self.view.key("Ctrl+f")

    def test_find(self):
        v = self.view
        v.key("a")
        v.key("Return")
        self.assertEqual((v.anchor, v.cursor), (3, 4))
        v.key("Return", True)
        self.assertEqual((v.anchor, v.cursor), (5, 6))
        v.key("Escape")
        v.key("Ctrl+h")
        v.key("b")
        v.key("Return")
        self.assertEqual(v.session.values["doc"], "a\u0301 a\nb")
        v.key("Escape")
        v.key("Ctrl+z")
        self.assertEqual(v.session.values["doc"], "a\u0301 a\na")

    def test_pointer_all(self):
        v = self.view
        for key in ("a", "Tab", "b"):
            v.key(key)
        x, y, w, h = v.search.boxes[5]
        for down in (True, False):
            v.pointer(x + w//2, y + h//2, (v.width, v.height), down)
        self.assertEqual(v.session.values["doc"], "a\u0301 b\nb")
        self.assertIn("2", v.search.status)
        v.key("Escape")
        v.key("Ctrl+z")
        self.assertEqual(v.session.values["doc"], "a\u0301 a\na")

    def test_empty_and_missing(self):
        v = self.view
        for key in ("Return", "x", "Return"):
            v.key(key)
        self.assertEqual(v.search.status, "Nenhuma ocorrência")
        self.assertFalse(v.history)
