import unittest

from exemplo_layout import Records, app
from pymtiger.native_ui import Window
from pymtiger.ui import Action, App, Column, DataTable, Field, Grid, Label, Page, Row, Theme
from pymtiger.web import render


class LayoutTests(unittest.TestCase):
    def test_responsive(self):
        view = Window(app)
        a, b = view.boxes["f", 0], view.boxes["f", 1]
        self.assertEqual(a[1], b[1])
        self.assertLess(a[0] + a[2], b[0])
        view.activate("f", 1)
        view.refresh()
        self.assertEqual(view.boxes["o", 0][0::2], b[0::2])
        view.resize(300, 520)
        self.assertLess(view.boxes["f", 0][1], view.boxes["f", 1][1])
        self.assertIn(app.theme.background.encode(), view.svg)

    def test_events(self):
        view = Window(app)
        s = view.session
        log = []
        field = s.page.fields[0]
        off = s.on(field, "change", lambda session, target, value: log.append(value))
        s.on(field, "focus", lambda *_: log.append("focus"))
        s.on(s.page.actions[0], "submit", lambda *_: log.append("saved"))
        view.key("Tab")
        view.key("A")
        off()
        view.key("B")
        view.key("Return")
        self.assertEqual(log, ["focus", "A", "saved"])
        self.assertEqual(s.state["name"], "AB")

    def test_virtual_table(self):
        reads = []

        class Counting(Records):
            def __getitem__(self, index):
                reads.append(index)
                return super().__getitem__(index)

        page = Page("List", actions=(Action("OK", lambda *_: None),),
                    table=DataTable(("ID",), lambda _: Counting()))
        view = Window(App("Test", page))
        self.assertTrue(0 < len(reads) <= 17)
        reads.clear()
        view.mouse_move(*view.boxes["a", 0][:2])
        self.assertEqual(reads, [])
        view.wheel(view.limit)
        self.assertEqual(reads[-1], 99999)
        self.assertLessEqual(len(reads), 17)

    def test_web(self):
        s = app.session()
        html = render(s, "test")
        self.assertIn("grid-template-columns", html)
        self.assertIn(app.theme.background, html)
        self.assertNotIn("Estação 101<", html)
        s.submit("next", {"nome": "<abc>"})
        html = render(s, "test")
        self.assertIn("Estação 101<", html)
        self.assertIn("&lt;abc&gt;", html)
        s.submit("prev", s.values)
        self.assertEqual(s.offset, 0)

    def test_validation(self):
        with self.assertRaises(ValueError):
            Theme(ink="red;")
        with self.assertRaises(ValueError):
            Grid((), columns=0)
        with self.assertRaises(ValueError):
            Page("X", layout=Column(Label("X"), Row(Field("x", "A"), Field("x", "B"))))
