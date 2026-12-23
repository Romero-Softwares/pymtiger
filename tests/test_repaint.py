import sys
import unittest

from pymtiger.native_ui import Window
from pymtiger.ui import App, Page
from pymtiger.web import render


class MotionTests(unittest.TestCase):
    def test_duration(self):
        for invalid in (-1, True, "30"):
            with self.assertRaises(ValueError):
                App("Demo", Page("A"), hover_ms=invalid)
        html = render(App("Demo", Page("A"), hover_ms=0).session(), "token")
        self.assertIn("box-shadow 0ms", str(html))
        self.assertIn("prefers-reduced-motion", str(html))


@unittest.skipUnless(sys.platform == "win32", "Requer GDI")
class RepaintTests(unittest.TestCase):
    def setUp(self):
        from exemplos.interface.exemplo_layout import app
        self.view = Window(app)
        self.before = self.view.frame
        x, y, _, _ = self.view.boxes["f", 1]
        self.view.mouse_move(x+3, y+3)
        self.after = self.view.frame

    def test_bounds(self):
        from pymtiger.win32_ui import damage
        a, b = self.before, self.after
        self.assertIsNone(damage(a, a))
        x, y, width, height = self.view.boxes["f", 1]
        self.assertEqual(damage(a, b), (x-3, y-3, x+width+3, y+height+3))
        self.view.wheel(120)
        self.assertEqual(damage(b, self.view.frame), (0, 0, b.width, b.height))

    def test_mouse_and_bounds(self):
        from pymtiger.win32_ui import mouse_point, scale_bounds
        self.assertEqual(scale_bounds((1, 2, 7, 9), 96, 120), (1, 2, 9, 12))
        self.assertEqual(mouse_point(0xffffffff, 144), (-1, -1))
        for dpi in (96, 120, 144, 168, 192):
            for n in range(1, 100):
                edge = (n * dpi + 48) // 96
                self.assertEqual(mouse_point(edge | ((edge-1) << 16), dpi), (n, n-1))

    def test_partial_matches_full(self):
        for dpi in (96, 120, 144, 168, 192):
            with self.subTest(dpi=dpi):
                self.check_paint(dpi)

    def test_monitor_change_without_size_event(self):
        from unittest.mock import patch
        from pymtiger import win32_ui as win
        view = self.view
        with patch.object(win, "user") as api, patch.object(win, "window_dpi", return_value=96), \
                patch.object(win, "client_bounds", return_value=(0, 0, 840, 660)), \
                patch.object(win, "set_awareness", return_value=123) as awareness:
            api.CreateIcon.return_value = api.LoadCursorW.return_value = 1
            api.LoadImageW.return_value = 2
            api.CreateWindowExW.return_value = 42

            def change_monitor(*args):
                cls = api.RegisterClassW.call_args.args[0]._obj
                rect = win.w.RECT(-900, 20, -40, 720)
                cls.callback(42, 0x02E0, 144 | (144 << 16), win.c.addressof(rect))
                return 0

            api.GetMessageW.side_effect = change_monitor
            win.show(view)
            api.SetWindowPos.assert_called_once_with(42, None, -900, 20, 860, 700, 0x14)
            api.InvalidateRect.assert_any_call(42, None, False)
            awareness.assert_called_with(123)
            self.assertEqual((view.width, view.height), (560, 440))

    def check_paint(self, dpi):
        from pymtiger.win32_ui import scale_bounds
        from pymtiger.win32_ui import bind, c, damage, draw_region, gdi, interpolate, I, P
        a, b = self.before, self.after
        mid = interpolate(a, b, 0.5)
        self.assertNotEqual(mid.commands, b.commands)
        self.assertIs(interpolate(a, b, 1), b)
        create = bind(gdi, "CreateBitmap", P, I, I, I, I, P)
        read = bind(gdi, "GetBitmapBits", I, P, I, P)
        full = scale_bounds((0, 0, a.width, a.height), 96, dpi)
        data = c.create_string_buffer(full[2]*full[3]*4)
        dc = gdi.CreateCompatibleDC(None)
        bitmap = create(full[2], full[3], 1, 32, None)
        old = gdi.SelectObject(dc, bitmap)

        def pixels():
            self.assertEqual(read(bitmap, len(data), data), len(data))
            return data.raw

        try:
            draw_region(dc, a, full, dpi)
            original = pixels()
            for start, end in ((a, mid), (mid, b), (b, a)):
                draw_region(dc, end, scale_bounds(damage(start, end), 96, dpi), dpi)
                partial = pixels()
                draw_region(dc, end, full, dpi)
                self.assertTrue(partial == pixels())
                self.assertEqual(partial == original, end is a)
        finally:
            gdi.SelectObject(dc, old)
            gdi.DeleteObject(bitmap)
            gdi.DeleteDC(dc)
