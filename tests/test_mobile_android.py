import unittest

from exemplos.mobile.android.src.main.python.painel import Painel


class AndroidPanelTest(unittest.TestCase):
    def test_picture_buffer_and_downsampling(self):
        from unittest.mock import Mock
        from pymtiger.mobile.android_ui import _visual
        from pymtiger.ui import ImageView

        view = Mock()
        for width in (1024, 1025):
            item = ImageView("foto", "Foto", f"P3 {width} 1 255 ".encode()
                             + b"0 1 2 " * (width - 1) + b"3 4 5")
            _visual(view, item, "Foto")
            args = view.picture.call_args.args
            self.assertEqual(args[1:3], (1024, 1))
            self.assertEqual(args[3], b"\0\1\2\xff" * 1023 + b"\3\4\5\xff")
            if width == 1024:
                self.assertIs(args[3], item.picture._data)

    def test_window_sizes_with_system_bars(self):
        panel = Painel()
        for width, height in [(720, 1096), (1280, 536), (360, 280)]:
            panel.resize(width, height, 2)
            frame = panel.screen.drawing()
            self.assertAlmostEqual(frame.width * panel.screen.density, width)
            self.assertAlmostEqual(frame.height * panel.screen.density, height)

    def test_rotation_and_recreation(self):
        panel = Painel()
        panel.resize(720, 1280, 2)
        panel.touch("down", 7, 100, 200)
        panel.touch("down", 2, 200, 200)
        panel.touch("move", 2, 250, 200)
        self.assertEqual(panel.zoom, 1.5)
        panel.resize(1280, 720, 2)
        self.assertEqual(panel.points, {})
        self.assertEqual(panel.screen.width, 640)
        restored = Painel(panel.zoom)
        self.assertEqual(restored.zoom, 1.5)
        self.assertEqual(restored.points, {})

    def test_cancel_and_late_events(self):
        panel = Painel()
        panel.touch("down", 4, -1, 200)
        panel.touch("move", 4, 100, 100)
        self.assertFalse(panel.points)
        panel.touch("down", 4, 10, 10)
        panel.cancel()
        panel.touch("up", 4, 10, 10)
        panel.touch("down", 4, 50, 50)
        self.assertEqual(panel.points, {4: (50, 50)})
