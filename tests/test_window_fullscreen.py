import sys
import unittest
from unittest.mock import Mock, patch

from pymtiger.native_ui import Window
from pymtiger.ui import App, Field, Page


class WindowFullscreenTests(unittest.TestCase):
    def test_clear_frame_blocks_hidden_controls_until_refresh(self):
        view = Window(App("Teste", Page("Página", (Field("nome", "Nome"),))))
        boxes = view.boxes.copy()
        key = ("f", 0)
        x, y, width, height = boxes[key]
        view.hover = view.focus = view.pressed = key
        view.scroll_grab = 1
        view.text_drag = (key, 0, 0)
        view.clear_frame()
        self.assertFalse(view.frame.commands)
        self.assertFalse(view.boxes)
        self.assertIsNone(view.text_drag)
        self.assertIsNone(view.scroll_grab)
        self.assertIsNone(view.pressed)
        view.mouse_move(x + width // 2, y + height // 2)
        view.pointer(x, y, None, True)
        view.pointer(x, y, None, False)
        view.wheel(60)
        view.key("Tab")
        self.assertIsNone(view.focus)
        self.assertEqual(view.mouse_cursor, "default")
        view.refresh(reuse=True)
        self.assertEqual(view.boxes, boxes)

    @unittest.skipUnless(sys.platform == "win32", "Win32")
    def test_escape_restores_window(self):
        from pymtiger.win32_ui import w

        view = Window(App("Teste", Page("Página")))
        view._hwnd = 1
        api = Mock()
        api.GetWindowLongW.side_effect = [0x10CF0000, 0, 0x10000000]

        def bounds(hwnd, rect):
            rect._obj.left, rect._obj.top = 30, 40
            rect._obj.right, rect._obj.bottom = 830, 640
            return True

        def monitor(handle, info):
            info._obj.monitor = w.RECT(-1920, 0, 0, 1080)
            return True

        api.GetWindowRect.side_effect = bounds
        api.GetMonitorInfoW.side_effect = monitor
        with patch("pymtiger.win32_ui.user", api):
            view.fullscreen()
            api.SetWindowPos.assert_called_with(1, -1, -1920, 0, 1920, 1080, 32)
            view.clear_frame()
            view.key("Escape")
            self.assertFalse(view.full)
            api.SetWindowLongW.assert_called_with(1, -16, 0x10CF0000)
            api.SetWindowPos.assert_called_with(1, -2, 30, 40, 800, 600, 32)
