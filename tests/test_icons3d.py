import unittest
from xml.etree import ElementTree

from pymtiger import Border, Drawing, ICON_NAMES, Icon3D
from pymtiger.icons import window_pixels
from pymtiger.svg import render
from pymtiger.ui import Action
from pymtiger.web import caption


class Icon3DTests(unittest.TestCase):
    def test_catalog(self):
        for name in ICON_NAMES:
            with self.subTest(name=name):
                d = Drawing(48, 48)
                symbol = Icon3D(name)
                d.icon(0, 0, symbol, "#1199cc", 48)
                self.assertGreaterEqual(len({c.args[1] for c in d.commands}), 3)
                ElementTree.fromstring(render(d, "Sans"))
                self.assertNotEqual(window_pixels(symbol, "#123456"),
                                    window_pixels(name, "#123456"))

    def test_fill_and_border(self):
        d = Drawing(48, 48)
        d.icon(0, 0, Icon3D("home", border=Border("solid", color="#abcdef")), "#1199cc", 48)
        svg = render(d, "Sans")
        self.assertIn('fill="#1199cc"', svg)
        self.assertIn("#abcdef", svg)

    def test_web(self):
        html = caption(Action("Salvar", print, icon=Icon3D("save")), "Salvar")
        self.assertIn("currentColor", html)
        self.assertIn("<polygon", html)

    def test_invalid(self):
        for name in ("unknown", None, 42):
            with self.assertRaises(ValueError):
                Icon3D(name)
