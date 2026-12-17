import struct
import unittest
import zlib
from xml.etree import ElementTree

from pymtiger import (ICON_GROUPS, ICON_NAMES, Card, Dashboard, Drawing, Icon,
                      Picture, Row, Screen)
from pymtiger.ui import Action, App, ImageView, Page
from pymtiger.web import render


STRIP = b"P3\n3 1\n255\n255 0 0  0 255 0  0 0 255"


class PictureTests(unittest.TestCase):
    def test_fit(self):
        for mode, expected in (("contain", (0, 10, 10, 10)),
                               ("stretch", (0, 0, 10, 30)),
                               ("cover", (0, 0, 30, 30))):
            d = Drawing(30, 30)
            d.image(0, 0, 30, 30, Picture(STRIP, fit=mode))
            self.assertEqual(d.commands[0].args[:4], expected)
            if mode == "cover":
                self.assertEqual(len(d.commands), 1)
                self.assertEqual(d.commands[0].args[4], "#00ff00")

    def test_alpha(self):
        def chunk(tag, data):
            return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag+data))

        png = (b"\x89PNG\r\n\x1a\n" +
               chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 1, 8, 6, 0, 0, 0)) +
               chunk(b"IDAT", zlib.compress(bytes([0, 1, 2, 3, 0, 4, 5, 6, 128]))) +
               chunk(b"IEND", b""))
        d = Drawing(20, 10)
        d.image(0, 0, 20, 10, png)
        cmd, = d.commands
        self.assertEqual(cmd.operation, "overlay")
        self.assertEqual(cmd.args, (10, 0, 10, 10, "#040506", 0, 128/255))

    def test_integration(self):
        pic = Picture(STRIP)
        screen = Screen("Loja", Row(pic, Card("Item", "ABC", image=pic)))
        for panel in (screen, Dashboard("Loja", pic)):
            svg = panel.svg()
            ElementTree.fromstring(svg)
            self.assertIn("#00ff00", svg)
            self.assertTrue(any(c.operation == "rect" and c.args[4] == "#00ff00"
                                for c in panel.drawing().flattened()))
        field = ImageView("pic", "Produto", pic)
        app = App("Loja", Page("Item", fields=(field,)))
        self.assertIn("#00ff00", render(app.session(), "token"))

    def test_invalid(self):
        with self.assertRaises(ValueError):
            Picture(STRIP, fit="bad")
        with self.assertRaises(ValueError):
            Picture(b"P3 1 1 255 0 1")
        with self.assertRaises(ValueError):
            Picture(STRIP, resolution=0)

    def test_symbols(self):
        self.assertEqual(sorted(n for group in ICON_GROUPS.values() for n in group),
                         list(ICON_NAMES))
        self.assertGreaterEqual(len(ICON_NAMES), 135)
        symbol = Icon([(2, 3), (12, 10), (19, 6)])
        action = Action("Teste", print, icon=symbol)
        app = App("Teste", Page("A", actions=(action,)), icon=symbol)
        self.assertIn("currentColor", render(app.session(), "token"))
        with self.assertRaises(ValueError):
            Icon([(0, 0), (25, 10)])
