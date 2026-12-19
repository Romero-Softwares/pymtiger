import unittest

from pymtiger.native_ui import Window
from pymtiger.ui import App, Page, TextArea


class EditorLocalTests(unittest.TestCase):
    def setUp(self):
        self.field = TextArea("doc", "Documento")
        self.view = Window(App("Teste", Page("A", (self.field,)), pixel_font=True))
        self.key = self.view.focus = ("f", 0)
        self.values = self.view.session.values

    def press(self, key):
        self.view.edit(self.field, key, False, True)

    def test_history_range_and_branch(self):
        self.values["doc"] = "A🐯\nB"
        self.view.anchor, self.view.cursor = 3, 1
        self.view.line_offsets(self.key, self.values["doc"])
        self.view.edit(self.field, "Drop", False, True, "\u0301\nx\n")
        for action, expected, cursor, offsets in (
            ("Ctrl+z", "A🐯\nB", 1, [0, 3]),
            ("Ctrl+y", "A\u0301\nx\nB", 5, [0, 3, 5]),
        ):
            self.press(action)
            self.assertEqual((self.values["doc"], self.view.cursor), (expected, cursor))
            cached, index = self.view._line_cache[self.key]
            self.assertIs(cached, self.values["doc"])
            self.assertEqual(list(index), offsets)
        self.press("Ctrl+z")
        self.press("!")
        self.press("Ctrl+y")
        self.assertEqual(self.values["doc"], "A!🐯\nB")

    def test_external_document_invalidates_history(self):
        self.press("x")
        self.values["doc"] = "novo"
        self.press("Ctrl+z")
        self.press("Ctrl+y")
        self.assertEqual(self.values["doc"], "novo")

    def test_history_limit(self):
        for _ in range(101):
            self.press("x")
        for _ in range(101):
            self.press("Ctrl+z")
        self.assertEqual(self.values["doc"], "x")
        for _ in range(101):
            self.press("Ctrl+y")
        self.assertEqual(self.values["doc"], "x" * 101)

    def test_unicode_navigation(self):
        groups = ["a", "e\u0301", "🇧🇷", "🇵🇹", "👩🏽‍💻", "\r\n", "क्ष", "z"]
        self.values["doc"] = "".join(groups)
        self.view.cursor = pos = 0
        for group in groups:
            self.press("Right")
            pos += len(group)
            self.assertEqual(pos, self.view.cursor)
        for group in reversed(groups):
            self.press("BackSpace")
            pos -= len(group)
            self.assertEqual(pos, self.view.cursor)
            self.assertEqual(pos, len(self.values["doc"]))

    def test_search_wrap_and_replace(self):
        self.values["doc"] = "casa e\u0301 e 🇧🇷"
        self.view.cursor = 2
        self.assertTrue(self.view.find_text(self.field, "casa"))
        self.assertEqual((self.view.anchor, self.view.cursor), (0, 4))
        self.assertFalse(self.view.find_text(self.field, "🇧"))
        self.assertEqual(self.view.replace_all(self.field, "e", "X", multiline=True), 1)
        self.assertEqual(self.values["doc"], "casa e\u0301 X 🇧🇷")
        self.press("Ctrl+z")
        self.assertEqual(self.values["doc"], "casa e\u0301 e 🇧🇷")

    def test_index_after_edits(self):
        for count, position in ((10, 2), (10000, 1), (10000, 19998)):
            original = self.values["doc"] = "a\n" * count
            self.view.cursor = position
            self.view.line_offsets(self.key, original)
            for action in ("Return", "x", "Delete", "BackSpace", "Ctrl+z", "Ctrl+y"):
                self.press(action)
                value = self.values["doc"]
                expected = [0] + [i+1 for i, c in enumerate(value) if c == "\n"]
                self.assertEqual(list(self.view.line_offsets(self.key, value)), expected)
