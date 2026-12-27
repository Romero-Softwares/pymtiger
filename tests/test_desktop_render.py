import os
import unittest
from unittest.mock import patch

from pymtiger import Drawing, Slides
from pymtiger.diagnostics import DesktopMonitor
from pymtiger.effect_pixels import paint, _cached_gradient
from pymtiger.effects import Gradient, Glass, Bloom, Reflection
from pymtiger.native_ui import Window
from pymtiger.repaint import damage
from pymtiger.slide_window import SlideWindow
from pymtiger.ui import App, Page


class DesktopRenderTests(unittest.TestCase):
    gradient = Gradient(("#123456", "#fedcba"), 35)

    def test_cache_and_crop(self):
        _cached_gradient.cache_clear()
        full = bytearray(20*16*4)
        crop = bytearray(4*3*4)
        paint(full, (20, 16), (0, 0, 20, 16), 0, self.gradient)
        paint(crop, (4, 3), (-3, -5, 17, 11), 0, self.gradient)
        self.assertEqual(_cached_gradient.cache_info().hits, 1)
        self.assertEqual(crop, b"".join(full[i:i+16] for i in (412, 492, 572)))

    def test_gpu_fallback(self):
        _cached_gradient.cache_clear()
        a, b = bytearray(16384), bytearray(16384)
        with patch.dict(os.environ, PYMTIGER_GPU="1"), patch(
                "pymtiger.opencl_shadow.render", return_value=None) as render:
            paint(a, (64, 64), (0, 0, 64, 64), 0, self.gradient)
            self.assertTrue(render.call_args.kwargs["ramp"])
        with patch.dict(os.environ, PYMTIGER_GPU="0"):
            paint(b, (64, 64), (0, 0, 64, 64), 0, self.gradient)
        self.assertEqual(a, b)

    def test_damage(self):
        for effect in (self.gradient, Glass(), Bloom(), Reflection()):
            a, b = Drawing(100, 100), Drawing(100, 100)
            for frame, x in ((a, 10), (b, 20)):
                frame.effect(0, 0, 100, 40, effect)
                frame.circle(x, 20, 4, "#000000")
            expected = (4, 14, 26, 26) if effect is self.gradient else (0, 0, 100, 100)
            self.assertEqual(damage(a, b), expected)

    def test_background(self):
        view = Window(App("Teste", Page("A"), effects=(self.gradient,)))
        first = view.frame.commands[1]
        view.refresh(reuse=True)
        self.assertIs(view.frame.commands[1], first)
        view.width += 1
        view.refresh()
        self.assertIsNot(view.frame.commands[1], first)

    def test_idle_and_resume(self):
        now = 0
        deck = Slides(200, 100, interval=0, clock=lambda: now)
        deck.add(Drawing(200, 100), (Drawing(20, 20), 12))
        view = SlideWindow(deck, "Teste")
        self.assertFalse(view.shimmer)
        view.mouse_move(190, 50)
        self.assertTrue(view.shimmer)
        now = 2
        view.refresh()
        self.assertFalse(view.shimmer)
        view.mouse_move(10, 50)
        self.assertTrue(view.shimmer)

    def test_autoplay_wait(self):
        now = 0
        deck = Slides(200, 100, interval=4, clock=lambda: now)
        deck.add(Drawing(200, 100)).add(Drawing(200, 100))
        view = SlideWindow(deck, "Teste")
        self.assertEqual(view.slide_wait, 4)
        now = 4
        view.refresh()
        self.assertEqual(deck.index, 1)
        self.assertEqual(view.slide_wait, 0)
        now = 5
        view.refresh()
        self.assertAlmostEqual(view.slide_wait, 3.55)

    def test_monitor(self):
        monitor = DesktopMonitor()
        for t in (1, 1.02):
            monitor.before_paint(t)
            monitor.present(object(), t+.004, True)
        self.assertAlmostEqual(monitor.summary()["fps"], 50)
        self.assertAlmostEqual(monitor.summary()["paint_ms"], 4)
