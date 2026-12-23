import unittest
from xml.etree import ElementTree as ET

from exemplos.graficos.exemplo_efeitos import desenho
from pymtiger import (Card, Dashboard, Drawing, Glass, Gloss, Glow, Gradient, InnerShadow,
                     Material3D, Mesh, Metal, Progress, Reflection, Scene3D, Screen,
                     Shimmer, Signal, Trend)
from pymtiger.desktop import Desktop
from pymtiger.effect_pixels import paint
from pymtiger.native_ui import Window
from pymtiger.repaint import damage
from pymtiger.svg import render
from pymtiger.ui import App, Page, Action
from pymtiger.web import render as html


class Materials(unittest.TestCase):
    def test_demo(self):
        svg = render(desenho(), "Arial")
        root = ET.fromstring(svg)
        ids = [e.get("id") for e in root.iter() if "id" in e.attrib]
        self.assertEqual(len(ids), len(set(ids)))
        for tag in ("radialGradient", "animateTransform", "feGaussianBlur", "mask", "feComposite"):
            self.assertIn("<"+tag, svg)

    def test_blur_and_mirror(self):
        black = bytes([0, 0, 0, 255])
        white = bytes([255]*4)
        buf = bytearray((black+white+black)*3)
        paint(buf, (3, 3), (1, 1, 2, 2), 0, Glass(blur=1))
        self.assertEqual(buf[16:20], bytes([85, 85, 85, 255]))
        self.assertEqual(buf[:12], black+white+black)
        buf = bytearray(black+white+black*2)
        paint(buf, (1, 4), (0, 2, 1, 4), 0, Reflection(1))
        self.assertEqual(buf[8:12], bytes([191]*3+[255]))
        self.assertEqual(buf[12:], black)

    def test_disjoint_glass(self):
        frame = Drawing(400, 100)
        tile = Drawing(100, 100)
        tile.effect(0, 0, 100, 100, Glass())
        for x in (0, 200, 220):
            frame.group(x, 0, tile)
        svg = render(frame, "Arial")
        ET.fromstring(svg)
        self.assertEqual(svg.count('layer"/>'), 1)

    def test_native_layers(self):
        for e in (Metal(), Gloss(), InnerShadow(), Shimmer(), Gradient(("#000000", "#ffffff"), radial=True)):
            gray = bytes([128, 128, 128, 255])
            buf = bytearray(gray*81)
            paint(buf, (9, 9), (0, 0, 9, 9), 3, e)
            self.assertEqual(buf[:4], gray)
            if isinstance(e, InnerShadow):
                self.assertLess(buf[4*4], buf[40*4])
            self.assertGreater(len(set(buf[::4])), 2)
        d = Drawing(9, 9)
        d.rect(0, 0, 2, 2, "#ffffff")
        d.effect(0, 0, 9, 9, Glass())
        other = Drawing(9, 9)
        other.rect(0, 0, 2, 2, "#000000")
        other.effect(0, 0, 9, 9, Glass())
        self.assertEqual(damage(d, other), (0, 0, 9, 9))

    def test_components(self):
        for item in (Card("A", 1, effects=Glass()), Progress("B", .8, effects=Metal())):
            svg = Screen("A", item, effects=Gloss()).svg()
            ET.fromstring(svg)
            self.assertIn("linearGradient", svg)
        board = Dashboard("B", Trend(Signal("T", "C", 0, 10), effects=Glass()))
        board.button("C", lambda: None, effects=(Glow(), Gloss()))
        self.assertIn("box-shadow", board.html("token"))
        svg = Desktop(board).svg
        ET.fromstring(svg)
        self.assertIn(b"feGaussianBlur", svg)
        action = Action("A", lambda s, v: None, effects=Metal())
        view = Window(App("Test", Page("A", (), (action,)), effects=Gloss()))
        self.assertIn("background-image", html(view.session, "token"))
        self.assertEqual(sum(c.operation == "effect" for c in view.frame.commands), 2)

    def test_material(self):
        scene = Scene3D()
        model = scene.add(Mesh.box())
        before = list(scene._faces())
        model.material = Material3D(0, 0)
        self.assertEqual(before, list(scene._faces()))
        model.material = Material3D()
        self.assertNotEqual(before, list(scene._faces()))

    def test_validation(self):
        for constructor in (lambda: Glass(blur=33), lambda: Shimmer(phase=-1),
                            lambda: Material3D(gloss=2), lambda: Gradient(("#123456",)),
                            lambda: Gradient(("#123456", "red")), lambda: Reflection(-1)):
            with self.assertRaises(ValueError):
                constructor()
