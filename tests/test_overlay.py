import sys
import unittest

from pymtiger.drawing import Drawing
from pymtiger.repaint import damage, interpolate
from pymtiger.svg import render


class OverlayTests(unittest.TestCase):
    def test_shadow(self):
        from pymtiger.shadow import pixels
        data = pixels(21, 19, 5, 2, "#ff0000")
        self.assertEqual(len(data), 33 * 31 * 4)
        alpha = data[3::4]
        self.assertEqual(alpha, data[2::4])
        self.assertEqual(alpha, alpha[::-1])
        edge = alpha[15*33:15*33+17]
        self.assertEqual(edge[-1], 255)
        self.assertEqual(list(edge), sorted(edge))
        self.assertGreater(len(set(edge)), 8)
        self.assertLess(alpha[6*33+6], edge[6])
        a, b = Drawing(100, 100), Drawing(100, 100)
        a.shadow(20, 20, 40, 30, blur=0)
        b.shadow(20, 20, 40, 30, blur=4)
        self.assertNotIn("filter", render(a))
        self.assertIn('stdDeviation="2"', render(interpolate(a, b, .5, "linear")))
        self.assertEqual(damage(a, b), (6, 6, 74, 64))
        for blur in (-1, 33, True, 1.5):
            with self.assertRaises(ValueError):
                a.shadow(0, 0, 10, 10, blur=blur)

    def test_animation(self):
        a, b = Drawing(100, 80), Drawing(100, 80)
        a.overlay(10, 10, 40, 20, "#000000", 0, 4)
        b.overlay(20, 10, 40, 20, "#ffffff", 1, 8)
        mid = interpolate(a, b, .5, "linear")
        self.assertEqual(mid.commands[0].args, (15, 10, 40, 20, "#808080", 6, .5))
        self.assertEqual(damage(a, b), (8, 8, 62, 32))
        self.assertIn('fill-opacity="0.5"', render(mid))
        for opacity in (-1, 1.1, float("nan")):
            with self.assertRaises(ValueError):
                a.overlay(0, 0, 10, 10, "#ffffff", opacity)

    @unittest.skipUnless(sys.platform == "win32", "GDI")
    def test_pixels(self):
        from pymtiger.win32_ui import bind, c, draw_region, gdi, I, P, w
        create = bind(gdi, "CreateBitmap", P, I, I, I, I, P)
        pixel = bind(gdi, "GetPixel", w.DWORD, P, I, I)
        dc = gdi.CreateCompatibleDC(None)
        bitmap = create(160, 80, 1, 32, None)
        old = gdi.SelectObject(dc, bitmap)
        try:
            frame = Drawing(80, 40)
            frame.rect(0, 0, 80, 40, "#ffffff")
            frame.rect(40, 0, 40, 40, "#ff0000")
            frame.overlay(10, 10, 60, 20, "#000000", .5, 10)
            for dpi in (96, 120, 144, 168, 192):
                full = (0, 0, 80*dpi//96, 40*dpi//96)
                draw_region(dc, frame, full, dpi)
                gray = pixel(dc, 20*dpi//96, 20*dpi//96)
                red = pixel(dc, 60*dpi//96, 20*dpi//96)
                self.assertIn(gray, (0x7f7f7f, 0x808080))
                self.assertIn(red, (127, 128))
                self.assertEqual(pixel(dc, 10*dpi//96, 10*dpi//96), 0xffffff)
                read = bind(gdi, "GetBitmapBits", I, P, I, P)
                buf = c.create_string_buffer(160*80*4)
                self.assertEqual(read(bitmap, len(buf), buf), len(buf))
                expected = buf.raw
                draw_region(dc, frame, (14, 13, 66, 36), dpi)
                self.assertEqual(read(bitmap, len(buf), buf), len(buf))
                self.assertTrue(expected == buf.raw)
                shadow = Drawing(80, 40)
                shadow.rect(0, 0, 80, 40, "#ffffff")
                shadow.shadow(10, 10, 60, 20, "#ff0000", 1, 5, 2)
                draw_region(dc, shadow, full, dpi)
                self.assertEqual(pixel(dc, 30*dpi//96, 20*dpi//96), 255)
                outer = pixel(dc, 30*dpi//96, 9*dpi//96)
                self.assertTrue(255 < outer < 0xffffff)
                read(bitmap, len(buf), buf)
                expected = buf.raw
                draw_region(dc, shadow, (13, 8, 67, 37), dpi)
                read(bitmap, len(buf), buf)
                self.assertTrue(expected == buf.raw)
        finally:
            gdi.SelectObject(dc, old)
            gdi.DeleteObject(bitmap)
            gdi.DeleteDC(dc)
