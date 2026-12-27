import sys
import unittest

from pymtiger import raster
from pymtiger.drawing import Drawing


class RasterTests(unittest.TestCase):
    def test_moving_ellipse_matches_clipped_reference(self):
        size = (80, 64)
        for x in (-3.5, 0, 21.25, 65.75, 83):
            for y in (-2.25, 16, 44.5, 65):
                actual = bytearray(bytes(range(256))*80)
                expected = actual.copy()
                args = size, x, y, 19.75, 16.25
                raster.ellipse(actual, *args, "#15aa68")
                raster._paint_runs(expected, raster._ellipse_runs(*args), "#15aa68")
                self.assertEqual(actual, expected, (x, y))

    def test_zoom_cursor_reuses_dash_rows_at_fractional_dpi(self):
        size = (64, 420)
        raster._vertical_rows.cache_clear()
        raster._axis_mask.cache_clear()
        for dpi in (96, 120, 144, 168, 192):
            scale = dpi / 96
            for width in (8192, 16384, 32768, 65536):
                x = (20 + 160/(width-1))*scale
                points = [(x, 60*scale), (x, 196*scale)]
                actual = bytearray(bytes(range(256))*420)
                expected = actual.copy()
                raster.line(actual, size, points, "#4087cc", scale, 5*scale)
                raster.line(expected, size, points + points[-1:], "#4087cc", scale, 5*scale)
                self.assertEqual(actual, expected, (dpi, width))
        info = raster._vertical_rows.cache_info()
        self.assertEqual((info.misses, info.hits), (5, 15))

    def test_bgra_coverage_preserves_neighbor_pixels_and_rounding(self):
        src = bytes((3, 217, 164, 255))
        original = bytes(range(12))
        for alpha in range(256):
            buf = memoryview(bytearray(original))
            raster._cover(buf, 4, src, alpha)
            expected = bytes(round((s*alpha + d*(255-alpha))/255)
                             for s, d in zip(src, original[4:7]))
            self.assertEqual(bytes(buf), original[:4] + expected +
                             bytes([255 if alpha else original[7]]) + original[8:])

    def test_vertical_mask_matches_general_path(self):
        for x in (4, 4.125, 4.5, 4.999):
            for thickness in (0.5, 1.25, 4):
                for dash in (0, 6.25):
                    points = [(x, 4.75), (x, 28.125)]
                    actual = bytearray(bytes(range(256))*16)
                    expected = actual.copy()
                    raster.line(actual, (32, 32), points, "#abcdef", thickness, dash)
                    raster.line(expected, (32, 32), points + [points[-1]], "#abcdef", thickness, dash)
                    self.assertEqual(actual, expected)

    def test_moving_fractional_cursor_matches_uncached_path(self):
        for shift in (0, 4, 13, 27):
            points = [(shift+3.75, 26.25), (shift+3.75, 4.5)]
            actual = bytearray(32*32*4)
            expected = actual.copy()
            raster.line(actual, (32, 32), points, "#abcdef", 1.25, 6.25)
            raster.line(expected, (32, 32), points + [points[-1]], "#abcdef", 1.25, 6.25)
            self.assertEqual(actual, expected)

    def test_ellipse_coverage(self):
        buf = bytearray(20*20*4)
        raster.ellipse(buf, (20, 20), 10, 10, 9, 5, "#ffffff")
        self.assertAlmostEqual(sum(buf[::4])/255, 141.37, delta=1)
        self.assertEqual(buf[::4], buf[-4::-4])
        self.assertTrue(any(0 < v < 255 for v in buf[::4]))
        raster.circle(buf, (20, 20), 0, 0, 4, "#ff0000")
        self.assertEqual(buf[:4], bytes.fromhex("0000ffff"))
        self.assertEqual(len(buf), 1600)

    def test_concave_polygon(self):
        buf = bytearray(8*8*4)
        points = [(-2, 0), (8, 0), (8, 8), (5, 8), (5, 3), (2, 3), (2, 8), (-2, 8)]
        raster.polygon(buf, (8, 8), points, "#ffffff")
        self.assertEqual(sum(buf[::4]), 49*255)
        self.assertEqual(list(buf[-32::4]), [255, 255, 0, 0, 0, 255, 255, 255])

    def test_bezier_midpoints(self):
        for controls, y in [([(10, 16)], 8), ([(2, 16), (18, 16)], 12)]:
            buf = bytearray(20*20*4)
            raster.bezier(buf, (20, 20), [(2, 0), *controls, (18, 0)], "#ffffff", 2)
            self.assertGreater(buf[4*(20*y+10)], 180)
            self.assertEqual(buf[40], 0)

    def test_vector_svg(self):
        from pymtiger.svg import render
        frame = Drawing(20, 20)
        frame.circle(4, 5, 2, "#111111")
        frame.ellipse(8, 9, 4, 2, "#222222")
        points = [(1, 2), (3, 4), (5, 6)]
        frame.polygon(iter(points), "#333333")
        frame.bezier(points, "#444444")
        frame.bezier(points+[(7, 8)], "#555555", 2, True)
        svg = render(frame)
        for part in ('<circle', '<ellipse', 'fill-rule="evenodd"', 'Q3 4', 'C3 4', 'stroke-dasharray'):
            self.assertIn(part, svg)
        with self.assertRaises(ValueError):
            frame.bezier(points[:2], "#ffffff")
        with self.assertRaises(ValueError):
            frame.ellipse(1, 2, -1, 4, "#ffffff")

    def test_rounded_border(self):
        buf = bytearray(16*16*4)
        raster.rect(buf, (16, 16), (0, 0, 16, 16), "#ff0000", 8, "#0000ff", 2)
        self.assertEqual(buf[0], 0)
        self.assertTrue(any(0 < b < 255 for b in buf[:64:4]))
        self.assertEqual(buf[32:36], bytes.fromhex("ff0000ff"))
        self.assertEqual(buf[544:548], bytes.fromhex("0000ffff"))
        self.assertEqual(buf[:64], buf[-64:])

    def test_dash_phase(self):
        buf = bytearray(20*4)
        raster.line(buf, (20, 1), [(0, 0), (7, 0), (20, 0)], "#ffffff", 2, 5)
        self.assertEqual(list(buf[::4]), ([255]*5 + [0]*5)*2)

    def test_shared_edge_and_clip(self):
        def render(n, shift):
            buf = bytearray(n*n*4)
            raster.rect(buf, (n, n), (-shift, -shift, 20-shift, 20-shift), "#ffffff", 10)
            points = [(-shift, -shift), (20-shift, 20-shift)]
            raster.line(buf, (n, n), points + points[::-1], "#000000")
            return buf
        full = render(20, 0)
        self.assertTrue(0 < full[4*(10*20+11)] < 255)
        rows = [(y*20+3)*4 for y in range(3, 15)]
        self.assertEqual(render(12, 3), b"".join(full[i:i+48] for i in rows))

    @unittest.skipUnless(sys.platform == "win32", "Requer Win32")
    def test_native_repaint(self):
        from pymtiger.win32_ui import bind, c, draw_region, gdi, I, P
        read = bind(gdi, "GetBitmapBits", I, P, I, P)
        dc = gdi.CreateCompatibleDC(None)
        bitmap = gdi.CreateBitmap(128, 128, 1, 32, None)
        old = gdi.SelectObject(dc, bitmap)
        try:
            frame = Drawing(64, 64)
            frame.rect(0, 0, 64, 64, "#ffffff")
            frame.rect(3, 4, 48, 35, "#448811", 12, "#000000", 2)
            frame.line([(0, 0), (20, 30), (40, 18)], "#990011", 2, True)
            frame.segment(4, 9, 54, 23, "#222222")
            frame.circle(11, 13, 7, "#1c71d8")
            frame.ellipse(26.5, 19, 12, 5, "#448811")
            frame.polygon([(3, 25), (19, 8), (37, 34)], "#113355", "#ffffff")
            frame.bezier([(1, 12), (10, 35), (24, 4), (43, 27)], "#ff3300", 2, True)
            buf = c.create_string_buffer(128*128*4)
            for dpi in (96, 120, 144, 168, 192):
                side = 64*dpi//96
                draw_region(dc, frame, (0, 0, side, side), dpi)
                self.assertEqual(read(bitmap, len(buf), buf), len(buf))
                original = buf.raw
                draw_region(dc, frame, (9, 7, 57, 49), dpi)
                self.assertEqual(read(bitmap, len(buf), buf), len(buf))
                self.assertTrue(original == buf.raw, dpi)
        finally:
            gdi.SelectObject(dc, old)
            gdi.DeleteObject(bitmap)
            gdi.DeleteDC(dc)
