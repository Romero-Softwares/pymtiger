import os
import sys
import unittest
from unittest.mock import Mock

from pymtiger import Dashboard, LivePlot
from pymtiger.plot_gl import _pack, plot_session, PanelCurves


class PlotGLTests(unittest.TestCase):
    def test_replacing_board_releases_layer_before_next_paint(self):
        import weakref
        from pymtiger.qt import Window

        def panel(value):
            plot = LivePlot("A", "V", -1, 1, capacity=32)
            plot.extend([0, value] * 16)
            return Dashboard("Mesmo título", plot)

        for curves in (None, PanelCurves(Mock(size=(320, 136)))):
            with self.subTest(gl=curves is not None):
                window = Window(panel(1), curves=curves)
                initial_split = window.frame.dynamic_start
                cache = window.frame.static_pixels
                cache["bitmap"] = Mock()
                previous = weakref.ref(cache["bitmap"])
                window.invalidate()
                self.assertIsNotNone(previous())
                window.panel.board = panel(-1)
                window.invalidate()
                self.assertIsNone(previous())
                self.assertFalse(cache)
                self.assertIsNone(window._moving_probes)
                self.assertEqual(window.frame.dynamic_start, initial_split)

    def test_window_drops_previous_backend_data_and_removed_curves(self):
        import weakref
        from pymtiger.qt import Window

        plot = LivePlot("A", "V", -1, 1, capacity=64)
        plot.extend([0, 1, 0, -1] * 16)
        board = Dashboard("Teste", plot)
        window = Window(board)
        plot.focus_samples(32)
        window.invalidate()
        curve = weakref.ref(window._last_cpu_curves[0])
        self.assertIsNotNone(window._moving_probes)
        window._plot_pixels["key"] = window._last_cpu_curves
        window.panel.curves = PanelCurves(Mock(size=(320, 136)))
        window.invalidate()
        self.assertIsNone(curve())
        self.assertIsNone(window._moving_probes)
        self.assertEqual(len(window._last_tiles), 1)
        window.panel.curves = None
        window.invalidate()
        self.assertFalse(window._last_tiles)
        self.assertTrue(window._last_cpu_curves)
        window._plot_pixels["pixels"] = b"old"
        board.widgets.clear()
        window.invalidate()
        self.assertFalse(window._last_cpu_curves)
        self.assertFalse(window._plot_pixels)

    def test_cache_releases_removed_plot(self):
        import gc
        import weakref

        renderer = Mock(size=(320, 136))
        cache = PanelCurves(renderer)
        plot = LivePlot("A", "V", -1, 1)
        plot.extend([0, 1])
        ref = weakref.ref(plot)
        cache(plot, plot._curve(0, 2)[1], Dashboard("Teste", plot).theme)
        self.assertEqual(len(cache.frames), 1)
        renderer.reset_mock()
        del plot
        gc.collect()
        self.assertIsNone(ref())
        self.assertFalse(cache.frames)

    def test_failed_read_retries_without_replacing_last_frame(self):
        renderer = Mock(size=(320, 136))
        renderer.read.side_effect = [b"old", RuntimeError("read"), b"new"]
        cache = PanelCurves(renderer)
        plot = LivePlot("A", "V", -1, 1)
        theme = Dashboard("Teste", plot).theme
        plot.extend([0, 1, 0])
        old = plot._curve(0, 3)[1]
        self.assertEqual(cache(plot, old, theme), b"old")
        plot.view.select(0, 2)
        new = plot._curve(0, 2)[1]
        with self.assertRaises(RuntimeError):
            cache(plot, new, theme)
        self.assertEqual(cache(plot, old, theme), b"old")
        self.assertEqual(cache(plot, new, theme), b"new")
        self.assertEqual(renderer.read.call_count, 3)

    def test_panel_cache(self):
        from pymtiger.qt import Window
        a = LivePlot("A", "V", -1, 1)
        b = LivePlot("B", "V", -1, 1, view=a.view)
        a.extend([0, 1, 0])
        b.extend([1, None, 1])
        board = Dashboard("Teste", a, b, columns=2)
        renderer = Mock(size=(320, 136))
        view = Window(board, curves=PanelCurves(renderer))
        def tiles():
            return [cmd.args[:4] for cmd in view.frame.commands if cmd.operation == "plot_bgra"]
        self.assertEqual(tiles(), [(36, 132, 320, 136), (412, 132, 320, 136)])
        a.view.probe(1)
        view.invalidate()
        frame = view.frame
        self.assertEqual([cmd.operation for cmd in frame.commands[frame.dynamic_start:]],
                         ["segment", "text", "text"] * 2)
        static = frame.commands[:frame.dynamic_start]
        a.view.probe(2)
        view.invalidate()
        self.assertIs(view.frame.static_pixels, frame.static_pixels)
        self.assertEqual(view.frame.commands[:view.frame.dynamic_start], static)
        self.assertEqual(renderer.read.call_count, 2)
        a.push(1)
        view.refresh()
        self.assertEqual(renderer.read.call_count, 3)
        a.view.select(0, 2)
        view.refresh()
        self.assertEqual(renderer.read.call_count, 5)
        board.theme = board.theme.customize(panel="#112233")
        view.refresh()
        self.assertEqual(renderer.read.call_count, 7)
        self.assertIn("<svg", board.svg())

    @unittest.skipUnless(sys.platform == "win32" and os.getenv("PYMTIGER_TEST_GL") == "1", "WGL")
    def test_native_paint(self):
        from pymtiger.qt import Window
        from pymtiger.win32_ui import gdi, c, I, P, draw_region
        plot = LivePlot("A", "V", -1, 1)
        plot.extend([0.5, 0.5, -0.5, None, 0.25])
        plot.view.select(0, 2)
        board = Dashboard("Teste", plot)

        def render(renderer):
            view = Window(board, curves=PanelCurves(renderer))
            dc = gdi.CreateCompatibleDC(None)
            bits = P()
            header = (I * 10)(40, 400, -360, (32 << 16) | 1)
            bitmap = gdi.CreateDIBSection(dc, header, 0, c.byref(bits), None, 0)
            old = gdi.SelectObject(dc, bitmap)
            try:
                draw_region(dc, view.frame, (0, 0, 400, 360))
                gdi.GdiFlush()
                def color(y):
                    return c.string_at(bits.value + (y*400 + 100)*4, 3)[::-1].hex()
                self.assertIn(board.theme.secondary[1:], [color(y) for y in range(164, 169)])
                self.assertEqual(color(210), board.theme.panel[1:])
                bitmap_cache = view.frame.static_pixels["bitmap"]
                for index in (0, 1, 2, 3, 4, None):
                    if index in (2, 3, 4):
                        plot.view.select(index - 1, index + 1)
                    plot.view.probe(index)
                    view.invalidate()
                    draw_region(dc, view.frame, (0, 0, 400, 360))
                    self.assertIs(view.frame.static_pixels["bitmap"], bitmap_cache)
                    if index == 2:
                        moving_background = view.frame.static_pixels["pixels"]
                    elif index in (3, 4):
                        self.assertIs(view.frame.static_pixels["pixels"], moving_background)
                    gdi.GdiFlush()
                    cached = c.string_at(bits, 400*360*4)
                    from pymtiger.drawing import Drawing
                    reference = Drawing(400, 360)
                    reference.commands.extend(view.panel.frame.flattened())
                    draw_region(dc, reference, (0, 0, 400, 360))
                    gdi.GdiFlush()
                    self.assertTrue(cached == c.string_at(bits, 400*360*4), index)
                draw_region(dc, view.frame, (10, 10, 370, 330), dpi=120)
                self.assertIsNot(view.frame.static_pixels["bitmap"], bitmap_cache)
            finally:
                gdi.SelectObject(dc, old)
                gdi.DeleteObject(bitmap)
                gdi.DeleteDC(dc)

        plot_session((320, 136), render)

    def test_resolution_and_ranges(self):
        plot = LivePlot("A", "V", -1, 1, capacity=64)
        plot.extend([0, 0, None, 1, None, -1, -1])
        segments = plot._curve(0, 7, 64)[1]
        self.assertIs(segments, plot._curve(0, 7, 64)[1])
        self.assertIsNot(segments, plot._curve(0, 7)[1])
        data, starts, counts, singles = _pack(segments, 64, 32)
        self.assertEqual((list(starts), list(counts), singles), ([0, 2], [2, 2], 1))
        self.assertEqual(data.tolist()[-2:], [0, 31 / 32])
        self.assertEqual(data[0], -63 / 64)
        with self.assertRaises(ValueError):
            plot_session((0, 32), None)

    @unittest.skipUnless(os.getenv("PYMTIGER_TEST_GL") == "1", "OpenGL")
    def test_pixels_and_uploads(self):
        plot = LivePlot("A", "V", -1, 1, capacity=64)
        plot.extend([0, 0, None, 1, None, -1, -1])

        def render(renderer):
            renderer.upload = Mock(wraps=renderer.upload)
            frame = renderer.pixels(plot)
            self.assertEqual(len(frame), 61 * 31 * 4)
            def green(x, y):
                return frame[(y * 61 + x) * 4 + 1]
            self.assertGreater(green(5, 15), 180)
            self.assertGreater(green(30, 30), 180)
            self.assertGreater(green(55, 0), 180)
            self.assertFalse(any(green(20, y) for y in range(31)))
            plot.view.probe(2)
            self.assertEqual(renderer.pixels(plot)[20 * 4], 255)
            self.assertEqual(renderer.upload.call_count, 1)
            plot.view.select(0, 2)
            renderer.draw(plot)
            self.assertEqual(renderer.upload.call_count, 2)
            blank = renderer.pixels(LivePlot("B", "V", -1, 1))
            self.assertFalse(any(blank[1::4]))

        plot_session((61, 31), render)
