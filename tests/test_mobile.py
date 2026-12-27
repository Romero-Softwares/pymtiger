import unittest
from unittest.mock import Mock

from pymtiger.layout import AdaptiveRow
from pymtiger.mobile import Insets, MobileScreen


class MobileTests(unittest.TestCase):
    def setUp(self):
        self.second = Mock()
        self.screen = MobileScreen("Teste", AdaptiveRow(Mock(), self.second),
                                   width=1080, height=2400, density=3)

    def test_rotation_and_density(self):
        self.screen.drawing()
        self.assertEqual(self.second.paint.call_args.args[2:6], (20, 437, 320, 343))
        self.screen.resize(1600, 720, density=2)
        self.screen.drawing()
        self.assertEqual(self.second.paint.call_args.args[2:6], (408, 78, 372, 262))
        event = self.screen.touch("down", 7, 816, 156)
        self.assertEqual((event.x, event.y), (408, 78))

    def test_safe_rotation(self):
        s = self.screen
        s.resize(1080, 2400, insets=Insets(top=96, bottom=60))
        frame = s.drawing()
        self.assertEqual((frame.width, frame.height), (360, 748))
        self.assertEqual(self.second.paint.call_args.args[2:6], (20, 411, 320, 317))
        s.touch("down", 0, 60, 1329)
        s.resize(1600, 720, density=2, insets=Insets(left=64, right=16, bottom=24))
        s.drawing()
        self.assertEqual(self.second.paint.call_args.args[2:6], (388, 78, 352, 250))
        event = s.touch("down", 0, 840, 156)
        self.assertEqual((event.x, event.y), (388, 78))

    def test_safe_edges(self):
        s = self.screen
        s.resize(1080, 2400, insets=Insets(30, 60, 15, 90))
        for x, y in ((29, 60), (30, 59), (1065, 60), (30, 2310)):
            with self.assertRaises(ValueError):
                s.touch("down", 0, x, y)
        self.assertTrue(s.touch("down", 0, 30, 60).inside)
        self.assertFalse(s.touch("move", 0, 0, 60).inside)
        self.assertEqual(s.touch("up", 0, 0, 60).contacts, 0)

    def test_invalid_insets_preserve_gesture(self):
        for value in (-1, float("inf"), float("nan")):
            with self.assertRaises(ValueError):
                Insets(top=value)
        s = self.screen
        s.touch("down", 0, 30, 60)
        with self.assertRaises(ValueError):
            s.resize(600, 900, density=2, insets=Insets(left=600))
        self.assertEqual(s.touch("move", 0, 30, 60).x, 10)
        self.assertEqual((s.width, s.height, s.insets), (360, 800, Insets()))

    def test_preview(self):
        from exemplos.mobile.previa import Preview

        preview = Preview()
        preview.contact("down", 1, 80, 100)
        preview.contact("down", 0, 160, 100)
        preview.contact("move", 0, 200, 100)
        self.assertEqual(preview.zoom, 1.5)
        self.assertTrue(preview.image().startswith(b"\x89PNG"))
        preview.cancel()
        preview.contact("up", 0, 200, 100)
        preview.contact("down", 1, 80, 100)
        preview.rotate()
        self.assertFalse(preview.points)
        self.assertTrue(preview.image().startswith(b"\x89PNG"))
        self.assertEqual(preview.zoom, 1.5)

    def test_pinch_and_release(self):
        touch = self.screen.touch
        touch("down", 9, 0, 0)
        touch("down", 3, 30, 0)
        self.assertEqual(touch("move", 3, 60, 0).scale, 2)
        self.assertEqual(touch("move", 9, 30, 0).scale, 0.5)
        self.assertEqual(touch("up", 3, 60, 0).contacts, 1)
        self.assertEqual(touch("move", 9, 45, 0).scale, 1)
        self.assertEqual(touch("cancel", 9, 45, 0).contacts, 0)

    def test_coincident_and_third_contact(self):
        touch = self.screen.touch
        for pointer in range(2):
            touch("down", pointer, 0, 0)
        self.assertEqual(touch("move", 0, 12, 0).scale, 1)
        touch("down", 2, 20, 0)
        self.assertEqual(touch("move", 0, 24, 0).scale, 1)
        self.screen.cancel_all()
        self.assertEqual(touch("down", 0, 0, 0).contacts, 1)

    def test_invalid_input_and_resize(self):
        self.screen.touch("down", 1, 0, 0)
        for phase, x in (("down", 0), ("move", float("nan")), ("bad", 0)):
            with self.assertRaises(ValueError):
                self.screen.touch(phase, 1, x, 0)
        with self.assertRaises(ValueError):
            self.screen.resize(500, 300, density=0)
        self.assertEqual(self.screen.touch("move", 1, 30, 0).x, 10)
        self.screen.resize(2400, 1080)
        with self.assertRaises(ValueError):
            self.screen.touch("move", 1, 30, 0)
