import unittest
from unittest.mock import Mock, patch

from pymtiger import x11
from pymtiger.native_ui import Window
from pymtiger.repaint import easing
from pymtiger.ui import App, Page
from pymtiger.web import render


class FormPainterTests(unittest.TestCase):
    def setUp(self):
        from exemplos.interface.exemplo_layout import app
        self.view = Window(app)
        self.painter = x11.FormPainter(self.view)
        self.x, self.y, self.w, self.h = self.view.boxes["f", 1]
        self.bounds = self.x-3, self.y-3, self.x+self.w+3, self.y+self.h+3

    def test_curves(self):
        for name, expected in (("linear", .25), ("ease-in", .015625),
                               ("ease-out", .578125), ("ease-in-out", .15625)):
            self.assertEqual(easing(.25, name), expected)
            app = App("Demo", Page("A"), hover_curve=name)
            self.assertIn("box-shadow 120ms " + name, str(render(app.session(), "token")))
        with self.assertRaises(ValueError):
            App("Demo", Page("A"), hover_curve="unknown")

    @patch("pymtiger.x11.paint")
    def test_partial_and_expose(self, paint):
        update = self.painter.update
        update(0, None, True, None, None)
        self.view.mouse_move(self.x+4, self.y+4)
        update(1, True, False, None, None)
        self.assertEqual(paint.call_count, 1)
        self.assertIsNotNone(self.painter.next_frame)
        update(1.06, None, False, None, None)
        self.assertEqual(paint.call_args.kwargs["bounds"], self.bounds)
        self.assertNotEqual(self.painter.displayed.commands, self.view.frame.commands)
        update(1.15, None, False, None, None)
        self.assertIsNone(self.painter.next_frame)
        self.assertIs(self.painter.displayed, self.view.frame)
        update(2, False, False, None, None)
        self.assertEqual(paint.call_count, 3)
        update(3, False, True, None, None)
        self.assertEqual(paint.call_args.kwargs["bounds"], (0, 0, 840, 660))

    @patch("pymtiger.x11.paint")
    def test_reverse_and_cancel(self, paint):
        update = self.painter.update
        update(0, None, True, None, None)
        self.view.mouse_move(self.x+4, self.y+4)
        update(1, True, False, None, None)
        update(1.05, None, False, None, None)
        midway = self.painter.displayed
        self.view.mouse_leave()
        update(1.06, True, False, None, None)
        self.assertIs(self.painter.displayed, midway)
        self.view.resize(600, 500)
        update(1.07, False, True, None, None)
        self.assertIsNone(self.painter.next_frame)
        self.assertEqual(paint.call_args.kwargs["bounds"], (0, 0, 600, 500))

    def test_clip_before_background_and_svg(self):
        libs = None, Mock(), Mock(), Mock()
        _, cairo, svg, objects = libs
        cairo.cairo_status.return_value = 0
        x11.paint(self.view, (840, 660), 42, libs, frame=self.view.frame, bounds=self.bounds)
        ctx = cairo.cairo_create.return_value
        cairo.cairo_rectangle.assert_called_once_with(ctx, self.x-3, self.y-3, self.w+6, self.h+6)
        calls = [call[0] for call in cairo.method_calls]
        self.assertLess(calls.index("cairo_clip"), calls.index("cairo_paint"))
        svg.rsvg_handle_render_document.assert_called_once()
        objects.g_object_unref.assert_called_once()
        cairo.cairo_destroy.assert_called_once_with(ctx)
