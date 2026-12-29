import unittest

from pymtiger.native_ui import Window
from pymtiger.ui import App, Field, Page, TextArea


class EditorLocalTests(unittest.TestCase):
    def setUp(self):
        self.field = TextArea("doc", "Documento")
        self.view = Window(App("Teste", Page("A", (self.field,)), pixel_font=True))
        self.key = self.view.focus = ("f", 0)
        self.values = self.view.session.values

    def press(self, key):
        self.view.edit(self.field, key, False, True)

    def test_reverse_drag_highlights_exact_copied_range(self):
        text = "WiWi convite 123"
        v = Window(App("Teste", Page("A", (Field("code", "Código", default=text),))))
        x, y, _, _ = v.boxes[self.key]
        start = x + 12 + v._field_width("WiWi ", 16)
        end = x + 12 + v._field_width("WiWi convite", 16)
        v.pointer(end, y+18, None, True)
        v.mouse_move(start, y+18)
        v.pointer(start, y+18, None, False)
        copied = []
        v.system_copy = copied.append
        v.key("Ctrl+c")
        self.assertEqual(copied, ["convite"])
        self.assertIn((start, y+9, end-start, 21, "#1559bf"),
                      [c.args[:5] for c in v.frame.commands if c.operation == "rect"])
        self.assertIn(">convite<", v.svg.decode())
        v.key("X")
        self.assertEqual(v.session.values["code"], "WiWi X 123")
        self.assertNotIn("#1559bf", v.svg.decode())

    def test_select_all_includes_empty_line(self):
        self.values["doc"] = "ação\n\nfim"
        self.view.key("Ctrl+a")
        bands = [c for c in self.view.frame.commands
                 if c.operation == "rect" and c.args[4] == "#1559bf"]
        self.assertEqual(len(bands), 3)

    def test_drag_uses_new_viewport_and_stops_on_release(self):
        v = self.view
        self.values["doc"] = "\n".join("abcdefgh")
        v.refresh()
        x, y, _, h = v.boxes[self.key]
        v.pointer(x+10, y+8, None, True)
        v.mouse_move(x+10, y+h+1)
        self.assertEqual((v.area_start[self.key], v.anchor, v.cursor), (1, 0, 10))
        v._drag_tick = 0
        v.expire()
        self.assertEqual((v.area_start[self.key], v.cursor), (2, 12))
        v.mouse_move(x+10, y-1)
        self.assertEqual((v.area_start[self.key], v.cursor), (1, 2))
        v.pointer(x+10, y-1, None, False)
        v.expire()
        self.assertEqual((v.anchor, v.cursor, v.text_drag), (0, 2, None))

    def test_selection_released_over_another_field(self):
        fields = (TextArea("a", "A", default="texto"), TextArea("b", "B", default="original"))
        v = Window(App("Teste", Page("A", fields), pixel_font=True))
        x, y, _, _ = v.boxes["f", 0]
        v.pointer(x+10, y+8, None, True)
        x, y, _, _ = v.boxes["f", 1]
        v.mouse_move(x+100, y+8)
        v.pointer(x+100, y+8, None, False)
        self.assertEqual(v.session.values["b"], "original")
        self.assertEqual((v.anchor, v.cursor), (0, 5))

    def test_horizontal_drag_advances_by_whole_groups(self):
        v = self.view
        self.values["doc"] = "e\u0301" * 200
        v.refresh()
        x, y, w, _ = v.boxes[self.key]
        v.pointer(x+10, y+8, None, True)
        v.mouse_move(x+w, y+8)
        first = v.cursor
        v.expire()
        self.assertGreater(v.cursor, first)
        self.assertEqual(v.cursor % 2, 0)
        v.mouse_move(x-1, y+8)
        self.assertLess(v.cursor, first)
        self.assertEqual(v.cursor % 2, 0)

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

    def test_hangul_boundaries(self):
        from unicodedata import normalize
        from pymtiger.editing import boundaries

        syllables = "".join(map(chr, range(0xAC00, 0xD7A4)))
        decomposed = normalize("NFD", syllables)
        offsets = boundaries(decomposed)
        self.assertEqual(len(offsets), len(syllables) + 1)
        for start, end, expected in zip(offsets, offsets[1:], syllables):
            self.assertEqual(normalize("NFC", decomposed[start:end]), expected)

    def test_unicode_navigation(self):
        groups = ["a", "e\u0301", "🇧🇷", "🇵🇹", "👩🏽‍💻", "\r\n", "क्ष", "z"]
        groups.extend(["\u1112\u1161\u11ab", "\u1100\u1173\u11af", "가\u11a8",
                       "각", "\ua960\ud7b0\ud7cb", "x"])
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
