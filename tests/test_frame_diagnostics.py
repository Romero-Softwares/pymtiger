import unittest

from pymtiger.diagnostics import FrameDiagnostics
from pymtiger.game import FrameMonitor


class DiagnosticsTests(unittest.TestCase):
    def setUp(self):
        self.panel = FrameDiagnostics()

    def test_empty(self):
        self.assertEqual(self.panel.refresh(), {})
        self.assertIn("Aguardando quadros", self.panel.board.svg())

    def test_distinct_frames_and_pause(self):
        frame = object()
        for item, time, playing in [(frame, 0, True), (frame, .005, True),
                                    (object(), .01, True), (object(), .02, False),
                                    (object(), 2, True)]:
            self.panel.present(item, time, playing)
        self.assertEqual(self.panel.refresh()["fps"], 100)
        self.assertIn("Meta atingida", self.panel.board.svg())

    def test_tail_latency(self):
        self.panel.monitor.intervals.extend([10] * 18 + [30] * 2)
        self.assertGreater(self.panel.refresh()["fps"], 60)
        self.assertIn("Abaixo da meta", self.panel.board.svg())
        self.assertEqual(self.panel.signals["p95"].value, 30)

    def test_reset(self):
        self.panel.present(object(), 0, True)
        self.panel.present(object(), 1, True)
        self.panel.refresh()
        self.panel.reset()
        self.panel.present(object(), 2, True)
        self.assertFalse(self.panel.refresh())
        self.assertIsNone(self.panel.signals["fps"].value)

    def test_bounded(self):
        monitor = FrameMonitor(2)
        panel = FrameDiagnostics(monitor)
        for i in range(150):
            panel.present(object(), i / 100, True)
            panel.refresh()
        self.assertEqual(len(monitor.intervals), 2)
        self.assertEqual(len(panel.signals["fps"].history), 120)
