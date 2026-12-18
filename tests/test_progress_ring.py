import unittest
from unittest.mock import patch

from pymtiger.native_ui import Window
from pymtiger.ui import App, Column, DARK, LIGHT, Page, ProgressRing
from pymtiger.web import control


class RingTest(unittest.TestCase):
    def window(self, ring, theme=LIGHT):
        return Window(App("Teste", Page("Painel", layout=Column(ring)),
                          initial={"carga": 30}, theme=theme))

    def test_state_and_themes(self):
        ring = ProgressRing("carga", "Carga", minimum=10, maximum=50, remember=True)
        for theme in (LIGHT, DARK):
            view = self.window(ring, theme)
            self.assertIn("50%", view.svg.decode())
            self.assertFalse(view.session.is_enabled(ring))
            html = control(ring, "30", view.session)
            self.assertIn(theme.accent, html)
            self.assertIn('aria-valuenow="50"', html)
            self.assertIn("0%", control(ring, "10", view.session))
            self.assertIn("100%", control(ring, "50", view.session))

    def test_gradient(self):
        ring = ProgressRing("carga", "Carga", gradient=("#ff0000", "#00ff00"),
                            size=120, thickness=12, show_percent=False)
        html = control(ring, "80", self.window(ring).session)
        self.assertIn("#ff0000", html)
        self.assertIn("#00ff00", html)
        self.assertNotIn("80%", html)
        self.assertEqual(ring.height, 156)

    def test_rotation(self):
        ring = ProgressRing("carga", "Espera", indeterminate=True)
        view = self.window(ring)
        html = control(ring, "0", view.session)
        self.assertNotIn("aria-valuenow", html)
        self.assertIn('class="spinning"', html)
        self.assertTrue(view.shimmer)
        with patch("pymtiger.panels.monotonic", return_value=view.effect_start):
            view.refresh()
            start = view.svg
        with patch("pymtiger.panels.monotonic", return_value=view.effect_start + 0.25):
            view.refresh()
            self.assertNotEqual(start, view.svg)
            view.reduce_motion = True
            view.refresh()
            self.assertFalse(view.shimmer)
            self.assertEqual(start, view.svg)

    def test_invalid_options(self):
        for options in (dict(size=0), dict(thickness=25), dict(gradient=("red", "blue")),
                        dict(default="101")):
            with self.assertRaises(ValueError):
                ProgressRing("carga", "Carga", **options)
