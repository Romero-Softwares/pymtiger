import unittest

from pymtiger.drawing import Drawing
from pymtiger.native_ui import Window
from pymtiger.repaint import damage, interpolate
from pymtiger.ui import Action, App, Page
from pymtiger.web import render


class EffectsTests(unittest.TestCase):
    def test_gradient(self):
        d = Drawing(20, 20)
        d.gradient(2, 3, 7, 5, "#000000", "#ffffff", steps=3)
        self.assertEqual([c.args[:5] for c in d.commands], [
            (2, 3, 7, 1, "#000000"), (2, 4, 7, 2, "#808080"),
            (2, 6, 7, 2, "#ffffff")])

    def test_narrow_gradient(self):
        d = Drawing(2, 10)
        d.gradient(0, 0, 2, 10, "#000000", "#ffffff", horizontal=True)
        self.assertEqual([c.args[:4] for c in d.commands], [(0, 0, 1, 10), (1, 0, 1, 10)])
        for steps in (0, True, 257):
            with self.assertRaises(ValueError):
                d.gradient(0, 0, 2, 10, "#000000", "#ffffff", steps=steps)

    def test_shadow_motion(self):
        button = Action("OK", lambda state, values: None)
        view = Window(App("Demo", Page("A", (), (button,))))
        x, y, w, h = view.boxes["a", 0]
        start = view.frame
        view.mouse_move(x + 3, y + 3)
        end = view.frame
        mid = interpolate(start, end, 0.5, "linear")
        self.assertIn((x+1, y+3, w-2, h), [c.args[:4] for c in mid.commands])
        self.assertEqual(damage(start, end), (x-8, y-4, x+w+8, y+h+12))
        self.assertIsNone(view.hit_test(x+3, y+h+1))
        self.assertIn('button[value^="a"]:enabled:hover', str(render(view.session, "token")))
