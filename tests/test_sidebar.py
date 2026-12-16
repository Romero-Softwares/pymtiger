import unittest

from pymtiger.native_ui import Window
from pymtiger.ui import App, Page, Field
from pymtiger.web import render


class NavigationTests(unittest.TestCase):
    def setUp(self):
        self.view = Window(App("Agenda", Page("Fila", fields=(Field("name", "Nome"),)),
                               Page("Oculta", enabled=False), Page("Feitas"), sidebar=True))

    def click(self, key):
        v = self.view
        x, y, w, h = v.boxes[key]
        for down in (True, False):
            v.pointer(x + w // 2, y + h // 2, None, down)

    def test_sidebar_and_resize(self):
        v = self.view
        self.assertLess(v.boxes["p", 0][0], v.boxes["f", 0][0])
        self.click(("p", 1))
        self.assertEqual(v.session.index, 0)
        v.resize(360, 320)
        self.click(v.menu_key)
        self.assertTrue(v.menu)
        self.assertIn(b"Feitas", v.svg)
        self.click(("p", 2))
        self.assertEqual(v.session.index, 2)
        self.assertFalse(v.menu)
        v.resize(840, 660)
        self.assertNotIn(v.menu_key, v.boxes)

    def test_outside_and_escape(self):
        v = self.view
        v.resize(360, 320)
        self.click(v.menu_key)
        for down in (True, False):
            v.pointer(310, 130, None, down)
        self.assertFalse(v.menu)
        self.assertEqual(v.focus, v.menu_key)
        v.key("Return")
        v.key("Escape")
        self.assertFalse(v.menu)
        self.assertEqual(v.focus, v.menu_key)

    def test_short_window_keyboard(self):
        v = self.view
        v.resize(800, 140)
        for key in ("Tab", "Return", "Down"):
            v.key(key)
        self.assertIn(("p", 2), v.boxes)
        v.key("Return")
        self.assertEqual(v.session.index, 2)

    def test_titlebar_commands(self):
        v = self.view
        self.assertNotIn(("window", 2), v.boxes)
        v.titlebar = True
        v.resize(300, 400)
        for i, command in enumerate(("minimize", "maximize", "close")):
            self.click(("window", i))
            self.assertEqual(v.window_command, command)
        v.maximized = True
        v.refresh()
        self.click(("window", 1))
        self.assertEqual(v.window_command, "restore")
        v.window_command = None
        v.pointer(274, 28, None, True)
        v.pointer(120, 28, None, False)
        self.assertIsNone(v.window_command)

    @unittest.skipUnless(__import__("sys").platform == "win32", "Win32")
    def test_frame_hit(self):
        from pymtiger.win32_ui import frame_hit
        v = self.view
        v.titlebar = True
        v.resize(300, 400)
        self.assertEqual(frame_hit(v, 25, 28), 1)
        self.assertEqual(frame_hit(v, 120, 28), 2)
        self.assertEqual(frame_hit(v, 274, 28), 1)
        self.assertEqual(frame_hit(v, 299, 399), 17)
        v.maximized = True
        self.assertEqual(frame_hit(v, 299, 399), 1)

    def test_web_navigation(self):
        html = render(self.view.session, "token")
        self.assertIn('popovertarget="pages"', html)
        self.assertIn('value="p1" disabled', html)
        self.assertIn('value="p0" aria-current="page"', html)
