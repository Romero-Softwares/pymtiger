import unittest
from xml.etree import ElementTree

from pymtiger import Border, Button, Card, Dashboard, Drawing, Icon, Panel, Picture, Screen
from pymtiger.borders import STYLES
from pymtiger.desktop import Desktop
from pymtiger.icons import window_pixels
from pymtiger.native_ui import Window
from pymtiger.svg import render
from pymtiger.ui import App, Dialog, Field, Page, Slider
from pymtiger import web


class BorderTests(unittest.TestCase):
    def test_styles(self):
        self.assertEqual(len(STYLES), 15)
        results = set()
        for style in STYLES:
            with self.subTest(style=style):
                frame = Drawing(160, 90)
                b = Border(style, width=4, opacity=.8)
                frame.border(10, 10, 140, 70, b, phase=.25)
                self.assertEqual(bool(frame.commands), style != "none")
                ElementTree.fromstring(render(frame, "Arial"))
                results.add(tuple(frame.commands))
                css = b.css("button")
                self.assertEqual(css.count("{"), css.count("}"))
        self.assertEqual(len(results), len(STYLES))

    def test_validation(self):
        for args in (dict(style="invalid"), dict(width=-1), dict(width=True),
                     dict(width=(1, 2)), dict(radius=float("nan")), dict(glow=129),
                     dict(color="#abcdef;"), dict(opacity=1.1), dict(speed=0),
                     dict(colors=("#abcdef",)), dict(hover="red")):
            with self.assertRaises((ValueError, TypeError)):
                Border(**args)
        with self.assertRaises(TypeError):
            Card("A", "B", border=True)

    def test_sides_and_corners(self):
        d = Drawing(100, 50)
        d.border(0, 0, 100, 50, Border(width=(3, 0, 0, 0)))
        self.assertEqual(len(d.commands), 1)
        self.assertEqual(d.commands[0].args[:4], (0, 0, 100, 3))
        d.border(0, 0, 100, 50, Border(width=2, radius=(4, 6, 8, 10)))
        arcs = [c for c in d.commands if c.operation == "line"]
        self.assertEqual(len(arcs), 8)
        for c in arcs:
            points, _, thickness, dashed = c.args
            self.assertEqual(thickness, 2)
            self.assertFalse(dashed)
            self.assertTrue(all(1 <= x <= 99 and 1 <= y <= 49 for x, y in points))
        strips = [c.args[:4] for c in d.commands[1:] if c.operation == "overlay"]
        expected = [(4, 0, 90, 2), (98, 6, 2, 36), (10, 48, 82, 2), (0, 4, 2, 36)]
        self.assertEqual(len(strips), 4)
        for actual, target in zip(strips, expected):
            for coordinate, value in zip(actual, target):
                self.assertAlmostEqual(coordinate, value, places=10)
        tiny = Drawing(2, 2)
        tiny.border(0, 0, 2, 2, Border("neon", width=12, radius=500))
        self.assertTrue(tiny.commands)

    def test_animation(self):
        b = Border("animated", colors=("#000000", "#ffffff"))
        frame = Drawing(48, 48)
        frame.border(0, 0, 48, 48, b, phase=0)
        frame.border(0, 0, 48, 48, b, phase=.5)
        self.assertEqual(frame.commands[0].args[4], "#000000")
        self.assertEqual(frame.commands[-1].args[4], "#ffffff")

    def test_components(self):
        b = Border("neon", "#00ffff", 3, 16, glow=8)
        pic = Picture(b"P3 1 1 255 1 2 3", border=b)
        card = Card("Produto", "R$ 150", image=pic, border=b)
        screen = Screen("Loja", Panel(card, border=b), border=b)
        self.assertIn("#00ffff", screen.svg())
        icon = Icon(((1, 1), (23, 23)), border=b)
        self.assertEqual(len(window_pixels(icon, "#112233")), 4096)
        d = Drawing(32, 32)
        d.icon(4, 4, "search", "#000000", border=b)
        self.assertIn("#00ffff", render(d))

    def test_form(self):
        b = Border("animated", focus=Border(color="#123456"),
                   disabled=Border("none"), pressed=Border(color="#654321"))
        self.assertEqual(b.resolve(pressed=True, focus=True), b.pressed)
        self.assertEqual(b.resolve(disabled=True, pressed=True), b.disabled)
        app = App("Loja", Page("Venda", (Field("nome", "Nome", border=b),
                                         Slider("qtd", "Qtd", border=b)),
                               (Button("Salvar", border=b),)))
        view = Window(app)
        view.focus = ("f", 0)
        view.reduce_motion = False
        view.refresh()
        self.assertIn("#123456", render(view.frame))
        self.assertTrue(view.shimmer)
        view.reduce_motion = True
        view.session.dialog = Dialog("Salvar", "Confirmar?", border=Border(color="#abc123"))
        view.refresh()
        self.assertFalse(view.shimmer)
        self.assertIn("#abc123", render(view.frame))
        html = web.render(view.session, "token")
        for fragment in ('data-field="nome"', 'button[value="a0"]:active',
                         "prefers-reduced-motion", "#abc123", "@keyframes pulse"):
            self.assertIn(fragment, html)

    def test_dashboard(self):
        board = Dashboard("Loja")
        board.button("Salvar", lambda: None, border=Border("dashed", "#abc123"))
        self.assertIn("#abc123", board.html("token"))
        self.assertIn(b"#abc123", Desktop(board).svg)
