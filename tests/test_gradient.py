import os
import sys
import unittest
from unittest.mock import patch

from pymtiger import opencl_shadow as gpu
from pymtiger.drawing import Drawing
from pymtiger.gradient import strip
from pymtiger.repaint import damage, interpolate
from pymtiger.svg import render


class GradientTests(unittest.TestCase):
    def test_alpha_and_animation(self):
        a, b = Drawing(100, 80), Drawing(100, 80)
        for frame, x, alpha in ((a, 10, 0), (b, 20, 1)):
            frame.gradient(x, 10, 40, 20, "#000000", "#ffffff", steps=None,
                           horizontal=True, opacity=alpha, end_opacity=0)
        mid = interpolate(a, b, .5, "linear")
        self.assertEqual(damage(a, b), (8, 8, 62, 32))
        self.assertEqual(mid.commands[0].args[0], 15)
        self.assertIn('stop-opacity="0.5"', render(mid))
        self.assertIn('stop-opacity="0.0"', render(mid))
        with self.assertRaises(ValueError):
            a.gradient(0, 0, 1, 1, "#000000", "#ffffff", end_opacity=1.1)

    def test_bands(self):
        d = Drawing(4, 3)
        d.gradient(0, 0, 4, 3, "#ff0000", "#000000", opacity=0, end_opacity=1)
        self.assertEqual([c.args[-1] for c in d.commands], [0, .5, 1])

    def test_strip(self):
        self.assertEqual(strip(3, "#ff0000", "#0000ff", 0, 1),
                         bytes([0, 0, 0, 0, 64, 0, 64, 128, 255, 0, 0, 255]))
        self.assertEqual(strip(1, "#123456", "#ffffff", 1, 0), bytes.fromhex("563412ff"))

    def test_fallback(self):
        args = (513, "#774455", "#fedcba", .8, .1)
        with patch.dict(os.environ, PYMTIGER_GPU="0"):
            expected = strip.__wrapped__(*args)
        with patch.dict(os.environ, PYMTIGER_GPU="1"), patch.object(gpu, "render", return_value=None) as call:
            self.assertEqual(strip.__wrapped__(*args), expected)
            call.assert_called_once()

    @unittest.skipUnless(os.getenv("PYMTIGER_TEST_GPU") == "1", "Requer GPU OpenCL")
    def test_opencl(self):
        for extent in (512, 513, 1920, 4096):
            with patch.dict(os.environ, PYMTIGER_GPU="0"):
                expected = strip.__wrapped__(extent, "#fa2080", "#07efff", 1, 0)
            actual = gpu.render(extent, (128, 32, 250, 255), (255, 239, 7, 0), gradient=True)
            self.assertEqual(actual, expected)

    @unittest.skipUnless(sys.platform == "win32", "GDI")
    def test_composition(self):
        from pymtiger.win32_ui import bind, draw_region, gdi, I, P, w
        pixel = bind(gdi, "GetPixel", w.DWORD, P, I, I)
        dc = gdi.CreateCompatibleDC(None)
        bitmap = gdi.CreateBitmap(1024, 1024, 1, 32, None)
        old = gdi.SelectObject(dc, bitmap)
        try:
            for horizontal in (True, False):
                frame = Drawing(512, 512)
                frame.rect(0, 0, 512, 512, "#ff0000")
                frame.gradient(0, 0, 512, 512, "#0000ff", "#0000ff", steps=None,
                               opacity=0, end_opacity=1, horizontal=horizontal)
                for dpi in (96, 120, 192):
                    side = 512*dpi//96
                    draw_region(dc, frame, (0, 0, side, side), dpi)
                    self.assertEqual(pixel(dc, 0, 0), 255)
                    self.assertEqual(pixel(dc, side-1, side-1), 0xff0000)
                    x, y = (side//2, 10) if horizontal else (10, side//2)
                    color = pixel(dc, x, y)
                    self.assertAlmostEqual(color >> 16, 128, delta=1)
                    gdi.SetPixelV(dc, x, y, 0)
                    draw_region(dc, frame, (x-3, y-3, x+4, y+4), dpi)
                    self.assertEqual(pixel(dc, x, y), color)
        finally:
            gdi.SelectObject(dc, old)
            gdi.DeleteObject(bitmap)
            gdi.DeleteDC(dc)
