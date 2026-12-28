import os
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

from exemplos.cenas.exemplo_solar import criar_painel
from pymtiger import Dashboard
from pymtiger.desktop import Desktop


class DesktopTest(unittest.TestCase):
    def test_keyboard_after_action_removal(self):
        board = Dashboard("Teclado")
        calls = []
        for label in ("A", "B", "C"):
            board.button(label, lambda name=label: calls.append(name))
        view = Desktop(board)
        for key, label in (("End", "C"), ("Right", "A"), ("Left", "C"),
                           ("Home", "A"), ("Right", "B")):
            view.key(key)
            self.assertEqual(view.focus, label)
        del board.actions["B"]
        view.key("Return")
        self.assertIsNone(view.focus)
        self.assertEqual(calls, [])
        view.key("Tab", True)
        view.key("KP_Enter")
        self.assertEqual(calls, ["C"])

    def test_interrupted_click_at_fractional_scale(self):
        board = Dashboard("Escala")
        calls = []
        board.button("A", lambda: calls.append("A"))
        board.button("B", lambda: calls.append("B"))
        view = Desktop(board)
        x, y, w = view.buttons["A"]
        for scale in (0.75, 1.25, 1.75):
            size = (view.width * scale, view.height * scale + 80)
            point = ((x + w / 2) * scale, (y + 19) * scale + 40)
            view.pointer(*point, size, True)
            view.key("Right")
            view.pointer(*point, size, False)
            self.assertEqual(view.focus, "B")
            view.pointer(*point, size, True)
            view.pointer(0, 0, (0, 0), False)
            view.pointer(*point, size, False)
            self.assertEqual(view.focus, "A")
        self.assertEqual(calls, [])

    def test_navigation(self):
        view = Desktop(criar_painel())
        view.key("Tab", True)
        view.key("Return")
        self.assertIsNone(view.board.widgets[1].signal.value)
        view.key("Tab")
        view.key("space")
        self.assertEqual(view.board.widgets[1].signal.value, 85)
        ElementTree.fromstring(view.svg)

    def test_scaled_click_and_cancel(self):
        for scale in (1, 1.5, 2):
            view = Desktop(criar_painel())
            size = (view.width * scale + 100, view.height * scale)
            x, y, _ = view.buttons["Noite"]
            point = ((x + 5) * scale + 50, (y + 5) * scale)
            view.pointer(*point, size, True)
            view.pointer(0, 0, size, False)
            self.assertEqual(view.board.widgets[1].signal.value, 60)
            view.pointer(*point, size, True)
            view.pointer(*point, size, False)
            self.assertEqual(view.board.widgets[1].signal.value, 30)

    def test_wrapping(self):
        board = Dashboard("Teste")
        view = Desktop(board)
        view.key("Tab")
        self.assertIsNone(view.focus)
        for label in ("Primeiro", "Segundo", "Longo" * 20):
            board.button(label, lambda: None)
        view.refresh()
        self.assertGreater(view.buttons["Longo" * 20][1], view.buttons["Primeiro"][1])
        with self.assertRaises(ValueError):
            board.run(backend="invalid")

    @unittest.skipUnless(os.getenv("PYMTIGER_TEST_X11") == "1", "Requer sessão X11")
    def test_form_partial_pixels(self):
        import ctypes as c
        from exemplos.interface.exemplo_layout import app
        from pymtiger import x11
        from pymtiger.native_ui import Window
        from pymtiger.repaint import damage, interpolate

        libs = x11.bindings()
        cairo = libs[1]
        cairo.cairo_image_surface_create.argtypes = [x11.I] * 3
        cairo.cairo_image_surface_create.restype = x11.P
        cairo.cairo_image_surface_get_data.argtypes = [x11.P]
        cairo.cairo_image_surface_get_data.restype = x11.P
        view = Window(app)
        size = view.width, view.height
        surface = cairo.cairo_image_surface_create(0, *size)  # ARGB32
        self.addCleanup(cairo.cairo_surface_destroy, surface)
        # A superfície de memória tem dimensões fixas e não pertence ao Xlib.
        cairo.cairo_xlib_surface_set_size = lambda *args: None

        def pixels(frame, bounds=None):
            x11.paint(view, size, surface, libs, frame=frame, bounds=bounds)
            return c.string_at(cairo.cairo_image_surface_get_data(surface), 4*size[0]*size[1])

        start = view.frame
        original = pixels(start)
        x, y, _, _ = view.boxes["f", 1]
        view.mouse_move(x+3, y+3)
        end = view.frame
        previous = start
        for frame in (interpolate(start, end, .5), end, start):
            partial = pixels(frame, damage(previous, frame))
            self.assertTrue(partial == pixels(frame))
            self.assertEqual(partial == original, frame is start)
            previous = frame

    @unittest.skipUnless(os.getenv("PYMTIGER_TEST_X11") == "1", "Requer sessão X11")
    def test_native_window(self):
        from pymtiger import x11
        import ctypes as c

        board = criar_painel()
        libs = x11.bindings()
        x, cairo, _, _ = libs
        painted = []
        destination = []
        original = x11.paint

        def capture(view, size, surface, libraries):
            original(view, size, surface, libraries)
            painted.append(board.widgets[1].signal.value)
            if len(painted) != 1:
                return
            cairo.cairo_xlib_surface_get_display.argtypes = [x11.P]
            cairo.cairo_xlib_surface_get_display.restype = x11.P
            cairo.cairo_xlib_surface_get_drawable.argtypes = [x11.P]
            cairo.cairo_xlib_surface_get_drawable.restype = x11.L
            display = cairo.cairo_xlib_surface_get_display(surface)
            window = cairo.cairo_xlib_surface_get_drawable(surface)
            x.XSendEvent.argtypes = [x11.P, x11.L, x11.I, c.c_long, x11.P]
            x.XKeysymToKeycode.argtypes = [x11.P, x11.L]
            x.XKeysymToKeycode.restype = c.c_ubyte
            event = x11.Event()
            event.input.display = display
            event.input.window = window
            destination.append((display, window, event))
            bx, by, _ = view.buttons["Nublado"]
            event.input.x, event.input.y = bx + 10, by + 10
            event.input.code = 1
            for kind in (x11.DOWN, x11.UP):
                event.type = kind
                self.assertTrue(x.XSendEvent(display, window, 0, 0, c.byref(event)))
            for symbol in (0xff09, 0xff0d):  # Tab, Return
                event.type = x11.KEY
                event.input.code = x.XKeysymToKeycode(display, symbol)
                self.assertTrue(x.XSendEvent(display, window, 0, 0, c.byref(event)))

        def finish():
            display, window, event = destination.pop()
            event.input.code = x.XKeysymToKeycode(display, 0xff1b)  # Escape
            self.assertTrue(x.XSendEvent(display, window, 0, 0, c.byref(event)))
            x.XFlush(display)

        with patch.object(x11, "bindings", return_value=libs), patch.object(x11, "paint", capture):
            board.run(finish, backend="x11")
        self.assertEqual(painted[0], 60)
        self.assertEqual(painted[-1], 30)
