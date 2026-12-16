import unittest
from xml.etree import ElementTree

from pymtiger.drawing import Drawing
from pymtiger.icons import ICON_NAMES
from pymtiger.native_ui import Window
from pymtiger.svg import render
from pymtiger.ui import Action, App, Page, Row
from pymtiger.web import render as html


class IconTests(unittest.TestCase):
    def test_catalog(self):
        for name in ICON_NAMES:
            with self.subTest(name=name):
                d = Drawing(48, 48)
                d.icon(4, 6, name, "#123456", 32)
                self.assertTrue(d.commands)
                for cmd in d.commands:
                    self.assertIn(cmd.operation, ("line", "circle", "bezier"))
                    self.assertIn("#123456", cmd.args)
                ElementTree.fromstring(render(d, "Sans"))

    def test_scale(self):
        d = Drawing(64, 64)
        d.icon(2, 5, "add", "#ffffff", 48)
        points, _, thickness, _ = d.commands[0].args
        self.assertEqual(points, ((10, 29), (42, 29)))
        self.assertAlmostEqual(thickness, 4.8)

    def test_invalid(self):
        d = Drawing(20, 20)
        for size in (0, -1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                d.icon(0, 0, "check", "#ffffff", size)
        self.assertFalse(d.commands)
        with self.assertRaises(ValueError):
            Page("A", icon="unknown")
        with self.assertRaises(ValueError):
            Action("A", print, icon="unknown")

    def test_navigation_and_actions(self):
        action = Action("A & B", print, icon="search")
        for page in (Page("A", actions=(action,), icon="list"),
                     Page("A", layout=Row(action), icon="list")):
            app = App("Demo", page, Page("B", icon="home"))
            view = Window(app)
            self.assertIn(b"<path", view.svg)
            left, top, _, _ = view.boxes["a", 0]
            self.assertEqual(view.hit_test(left + 20, top + 19), ("a", 0))
            markup = html(app.session(), "token")
            self.assertEqual(markup.count('<svg aria-hidden="true"'), 3)
            self.assertIn("currentColor", markup)
            self.assertIn("A &amp; B", markup)
