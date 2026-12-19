import unittest
from unittest.mock import Mock, patch

from tools.benchmark_panel_fps import PanelMonitor, report


class PanelTiming(unittest.TestCase):
    def test_zoom_updates_shared_view_once_per_frame(self):
        from pymtiger import LivePlot
        plot = LivePlot("A", "V", -1, 1, capacity=64)
        other = LivePlot("B", "V", -1, 1, capacity=64, view=plot.view)
        with self.assertRaises(ValueError):
            plot.focus_samples(16)
        for item in (plot, other):
            item.extend([0] * 80)
        self.assertEqual(plot.focus_samples(128), (16, 80))
        self.assertEqual(plot.focus_samples(16, 0), (16, 32))
        self.assertEqual(plot.focus_samples(16, 100), (64, 80))
        window = Mock()
        window.panel.board.widgets = [plot, other]
        events = []
        plot.view.connect(lambda view: events.append((other.interval(), view.cursor)))
        monitor = PanelMonitor(window, Mock(), Mock(), frames=4, warmup=0, zoom=True)
        for _ in range(5):
            monitor.present(None, 0, True)
        self.assertEqual(events, [((28, 68), 48), ((16, 80), 48),
                                  ((28, 68), 48), ((40, 56), 48)])
        self.assertEqual(window.invalidate.call_count, 4)

    def test_pan_tracks_retained_samples(self):
        from pymtiger import LivePlot
        window = Mock()
        plot = LivePlot("A", "V", -1, 1, capacity=64)
        plot.extend([0] * 80)
        plot.view.select(32, 48)
        window.panel.board.widgets = [plot]
        monitor = PanelMonitor(window, Mock(), Mock(), frames=4, warmup=0, pan=True)
        for start in (40, 64, 40, 16):
            self.assertEqual(monitor.advance(), start + 8)
            self.assertEqual(plot.interval(), (start, start + 16))
        self.assertIsNone(monitor.advance())

    def test_warmup_cursor_and_close(self):
        window = Mock()
        plot = Mock()
        plot.interval.return_value = (500, 800)
        window.panel.board.widgets = [plot]
        sync, close = Mock(), Mock()
        monitor = PanelMonitor(window, sync, close, frames=2, warmup=1)
        with patch("tools.benchmark_panel_fps.perf_counter", side_effect=[0, 10, 11, 13]):
            for _ in range(5):
                monitor.present(None, 0, True)
        self.assertEqual(monitor.times, [1, 2])
        self.assertEqual(sync.call_count, 4)
        self.assertEqual(window.invalidate.call_count, 3)
        positions = [call.args[0] for call in plot.view.probe.call_args_list]
        self.assertEqual(positions, [500, 573, 646])
        close.assert_called_once_with()

    def test_qt_loop_uses_same_cursor_and_wraps(self):
        window = Mock()
        plot = Mock()
        plot.interval.return_value = (100, 200)
        window.panel.board.widgets = [plot]
        monitor = PanelMonitor(window, Mock(), Mock(), frames=2, warmup=0)
        with patch("tools.benchmark_panel_fps.perf_counter", side_effect=[0, .01, .04]):
            self.assertEqual(monitor.advance(), 173)
            self.assertEqual(monitor.advance(), 146)
            self.assertIsNone(monitor.advance())
        window.invalidate.assert_not_called()
        monitor.close.assert_called_once_with()
        with patch("builtins.print") as output:
            report(monitor, "Qt", True)
        output.assert_called_once_with(
            "Qt DWM 2 quadros, 50.0 FPS, mediana 20.000 ms, p95 30.000 ms")

    def test_partial_run_has_no_fps(self):
        window = Mock()
        window.panel.board.widgets = [Mock()]
        monitor = PanelMonitor(window, Mock(), Mock())
        with self.assertRaisesRegex(RuntimeError, "interrompida"):
            report(monitor, "Qt", False)
