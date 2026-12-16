import unittest
from xml.etree import ElementTree

from exemplo_optica import glass, studio
from pymtiger import Light3D, LiquidGlass, PointerGloss, Material3D
from pymtiger.effect_pixels import paint
from pymtiger.native_ui import Window
from pymtiger.ui import Action, App, Page
from pymtiger.webgl import _geometry


class Optics(unittest.TestCase):
    def test_lens(self):
        buffer = bytearray(b"".join(bytes([x, 0, 0, 255]) for x in range(21))*21)
        original = buffer[:]
        paint(buffer, (21, 21), (0, 0, 21, 21), 0, LiquidGlass(blur=0, strength=5))
        self.assertGreater(buffer[4*210], original[4*210])
        self.assertEqual(buffer[4*220], original[4*220])
        self.assertLess(buffer[4*230], original[4*230])
        svg = glass()
        ElementTree.fromstring(svg)
        self.assertIn("feDisplacementMap", svg)
        self.assertIn("pointermove", svg)

    def test_move(self):
        action = Action("Teste", lambda s, v: None, effects=PointerGloss())
        view = Window(App("Teste", Page("A", (), (action,))))

        def gloss():
            return next(c.args for c in view.frame.commands if c.operation == "effect")

        x, y, w, h = gloss()[:4]
        view.mouse_move(x+w*.25, y+h*.5)
        self.assertEqual(gloss()[-1].center, (.25, .5))
        self.assertTrue(view.mouse_move(x+w*.75, y+h*.5))
        self.assertEqual(gloss()[-1].center, (.75, .5))
        view.mouse_leave()
        self.assertEqual(gloss()[-1].center, (.5, .5))

    def test_mesh_and_lights(self):
        scene = studio()
        rows = _geometry(scene)
        self.assertTrue(all(len(row) == 16 for row in rows))
        self.assertEqual(len(rows), 4+2+24)
        self.assertEqual(rows[1][3], .77)
        self.assertEqual(rows[2][10], 1.48)
        scene.models[1].scale = (2, 1, 1)
        self.assertGreater(len(_geometry(scene)), len(rows))
        scene.title = "</script>"
        self.assertIn("&lt;/script&gt;", scene.html())

    def test_bounds(self):
        for make in (lambda: Light3D(intensity=-1), lambda: Material3D(ior=.5),
                     lambda: Material3D(roughness=1.1), lambda: LiquidGlass(strength=-1),
                     lambda: studio().html(bounces=9), lambda: PointerGloss(center=(0, 2))):
            with self.assertRaises(ValueError):
                make()
