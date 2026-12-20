import sys
import unittest

from pymtiger.drawing import Drawing
from pymtiger.dashboard import Dashboard
from pymtiger.qt import Window


class Board(Dashboard):
    def drawing(self):
        d = Drawing(96, 64)
        d.segment(1, 4, 9, 4, "#ffffff")
        d.background_layer().rect(0, 0, 96, 64, self.theme.background)
        return d


class Layers(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "win32", "Win32")
    def test_wait_only_before_early_copy(self):
        from unittest.mock import patch
        from pymtiger import win32_ui as win

        frame = Window(Board("Teste")).frame
        events = []
        with patch.object(win, "monotonic", side_effect=[1.0, 1.006]), \
                patch.object(win, "sleep", side_effect=events.append), \
                patch.object(win.gdi, "BitBlt", side_effect=lambda *args: events.append("copy") or 1):
            for due in (1.005, 0.99, None):
                win.draw_region(None, frame, (0, 0, 96, 64), present_at=due)
        self.assertAlmostEqual(events[0], .005)
        self.assertEqual(events[1:], ["copy"] * 3)

    @unittest.skipUnless(sys.platform == "win32", "Win32")
    def test_frame_deadline_recovers_without_burst(self):
        from pymtiger.win32_ui import _next_frame
        period = 1 / 60
        self.assertAlmostEqual(_next_frame(1, 1.003, period), 1 + period)
        self.assertAlmostEqual(_next_frame(1, 3, period), 3 + period)

    def test_without_controls_or_shadows(self):
        view = Window(Board("Teste"), layered_controls=True)
        self.assertEqual(view.frame.commands[view.frame.dynamic_start].operation, "segment")
        view.static_pixels["key"] = 42
        view.panel.board.theme = view.panel.board.theme.customize(background="#123456")
        view.invalidate((0, 0, 96, 64))
        self.assertFalse(view.static_pixels)
        self.assertEqual(view.frame.commands[view.frame.dynamic_start-1].args[4], "#123456")
        with self.assertRaises(ValueError):
            view.invalidate((1, 2, 0, 4))


@unittest.skipUnless(sys.platform == "win32", "Win32")
class GDI(unittest.TestCase):
    def test_order_and_styles(self):
        from pymtiger.win32_ui import batches
        d = Drawing(96, 64)
        for x in (1, 11):
            d.segment(x, 1, x+4, 1, "#123456")
        d.segment(2, 2, 4, 2, "#123456", 3)
        d.segment(1, 2, 4, 3, "#123456", 3, True)
        d.rect(0, 0, 5, 5, "#ff3300")
        d.segment(1, 1, 4, 1, "#123456")
        ops = list(batches(d.commands, 0, len(d.commands)))
        self.assertEqual([c.operation for c in ops],
                         ["segments", "segments", "segment", "rect", "segments"])
        self.assertEqual(ops[0].args[0], ((1, 1), (5, 1), (11, 1), (15, 1)))

    def test_cache_and_factory(self):
        import ctypes as c
        from pymtiger import win32_ui as win
        gdi = win.gdi
        dc = gdi.CreateCompatibleDC(None)
        bits = win.P()
        header = (win.I * 10)(40, 192, -128, (32 << 16) | 1)
        bitmap = gdi.CreateDIBSection(dc, header, 0, c.byref(bits), None, 0)
        old = gdi.SelectObject(dc, bitmap)
        frame = Window(Board("Teste")).frame
        frame.polygon([(2, 2), (42, 4), (8, 15)], "#abcdef", "#123456", 2)

        def draw(scale, factory):
            win.draw_region(dc, frame, (0, 0, 192, 128), scale, factory)
            gdi.GdiFlush()
            return c.string_at(bits, 192*128*4)

        def broken(*args):
            raise RuntimeError()

        try:
            for scale in (96, 120, 144, 192):
                for factory in (win.Surface, win.FastSurface):
                    frame.static_pixels = None
                    reference = draw(scale, factory)
                    frame.static_pixels = {}
                    self.assertEqual(draw(scale, factory), reference)
                    self.assertTrue(frame.static_pixels)
                    with self.assertRaises(RuntimeError):
                        draw(scale, broken)
                    self.assertEqual(draw(scale, factory), reference)
        finally:
            gdi.SelectObject(dc, old)
            gdi.DeleteObject(bitmap)
            gdi.DeleteDC(dc)
