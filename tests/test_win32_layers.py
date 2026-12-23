import sys
import unittest

from pymtiger.drawing import Drawing
from pymtiger.dashboard import Dashboard
from pymtiger.qt import Window


class Board(Dashboard):
    def drawing(self):
        d = Drawing(96, 64)
        d.segment(1, 4, 9, 4, "#ffffff")
        d.background_layer().rect(0, 0, 96, 64, self.theme.background)
        return d


class Layers(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "win32", "Win32")
    def test_wait_only_before_early_copy(self):
        from unittest.mock import patch
        from pymtiger import win32_ui as win

        frame = Window(Board("Teste")).frame
        events = []
        with patch.object(win, "monotonic", side_effect=[1.0, 1.006]), \
                patch.object(win, "sleep", side_effect=events.append), \
                patch.object(win.gdi, "BitBlt", side_effect=lambda *args: events.append("copy") or 1):
            for due in (1.005, 0.99, None):
                win.draw_region(None, frame, (0, 0, 96, 64), present_at=due)
        self.assertAlmostEqual(events[0], .005)
        self.assertEqual(events[1:], ["copy"] * 3)

    @unittest.skipUnless(sys.platform == "win32", "Win32")
    def test_frame_deadline_recovers_without_burst(self):
        from pymtiger.win32_ui import _next_frame
        period = 1 / 60
        self.assertAlmostEqual(_next_frame(1, 1.003, period), 1 + period)
        self.assertAlmostEqual(_next_frame(1, 3, period), 3 + period)

    def test_without_controls_or_shadows(self):
        view = Window(Board("Teste"), layered_controls=True)
        self.assertEqual(view.frame.commands[view.frame.dynamic_start].operation, "segment")
        view.static_pixels["key"] = 42
        view.panel.board.theme = view.panel.board.theme.customize(background="#123456")
        view.invalidate((0, 0, 96, 64))
        self.assertFalse(view.static_pixels)
        self.assertEqual(view.frame.commands[view.frame.dynamic_start-1].args[4], "#123456")
        with self.assertRaises(ValueError):
            view.invalidate((1, 2, 0, 4))


@unittest.skipUnless(sys.platform == "win32", "Win32")
class GDI(unittest.TestCase):
    def test_paced_bands_reset_each_bitmap_and_skip_unchanged_frames(self):
        from unittest.mock import Mock, call, patch
        from tools import benchmark_panel_memory as bench

        damage = Mock(side_effect=[None, (0, 12, 80, 40)])
        full = (0, 0, 100, 120)
        with patch.object(bench, "draw_region") as draw, patch.object(bench.gdi, "GdiFlush"):
            repaint = bench._bands(120, damage)
            for i in range(3):
                repaint(1, i, full, i)
            bench._bands(120, damage)(2, 3, full, 0)
        self.assertEqual(damage.call_args_list, [call(0, 1), call(1, 2)])
        self.assertEqual(draw.call_args_list, [call(1, 0, full, 120),
                                               call(1, 2, (0, 15, 100, 50), 120),
                                               call(2, 3, full, 120)])

    def test_bands_release_superseded_frames_after_zoom_and_pan(self):
        from functools import partial
        from unittest.mock import patch
        from weakref import ref
        from pymtiger.win32_ui import damage
        from tools import benchmark_panel_memory as bench

        window = Window(bench.fragmented_panel(), client_size=True)
        previous = None
        for zoom in (False, True):
            paint = bench._bands(120, damage)

            def repaint(dc, frame, full, index):
                nonlocal previous
                paint(dc, frame, full, index)
                if previous:
                    self.assertIsNone(previous())
                previous = ref(frame)

            monitor = partial(bench.PanelMonitor, frames=6, warmup=1)
            with patch.object(bench, "PanelMonitor", monitor):
                bench._measure(window, zoom, False, 120, "fragmented", repaint=repaint)
            self.assertIs(previous(), window.frame)

    def test_paced_budget_excludes_sleep_and_counts_wake_delay(self):
        from unittest.mock import patch
        from tools import benchmark_panel_memory as bench

        budget = bench.FrameBudget()
        stamps = (0, .005, .005, .020, .034, .034, .055)
        with patch.object(bench, "perf_counter", side_effect=stamps), \
                patch.object(bench, "sleep") as wait:
            for measured, paint_start in ((False, .003), (True, .025), (True, .044)):
                budget.begin()
                budget.end(measured, paint_start)
        wait.assert_called_once_with(1/60 - .005)
        self.assertEqual(budget.missed, 2)
        self.assertEqual([round(t*1000) for t in budget.work], [14, 21])
        self.assertEqual([(round(g*1000), round(p*1000)) for g, p in budget.phases],
                         [(5, 9), (10, 11)])
        self.assertEqual(budget.due, .055)

    def test_cpu_cursor_fonts_follow_bitmap_and_dpi(self):
        from unittest.mock import patch
        from weakref import ref
        from exemplos.dados.exemplo_sinais import demo
        from pymtiger import win32_ui as win

        window = Window(demo(), client_size=True)
        plot = window.panel.board.widgets[0]
        previous = None
        for dpi in (120, 192, 96, 120):
            bounds = (0, 0, window.width * dpi // 96, window.height * dpi // 96)
            for index, samples in enumerate((37246, 64006, 37246)):
                plot.focus_samples(samples, 32768)
                window.invalidate()
                with patch.object(win.gdi, "CreateFontW", wraps=win.gdi.CreateFontW) as create, \
                        patch.object(win.gdi, "BitBlt", return_value=1):
                    win.draw_region(None, window.frame, bounds, dpi)
                bitmap = ref(window.frame.static_pixels["bitmap"])
                if index == 0:
                    if previous:
                        self.assertIsNone(previous())
                    self.assertFalse(bitmap().fonts)
                else:
                    self.assertIs(bitmap(), previous())
                    self.assertEqual(len(bitmap().fonts), 2)
                    self.assertEqual(create.call_count, 2 if index == 1 else 0)
                previous = bitmap
        window.frame.static_pixels.clear()
        self.assertIsNone(previous())

    def test_profile_excludes_warmup_and_restores_functions(self):
        from contextlib import redirect_stdout
        from functools import partial
        from io import StringIO
        from unittest.mock import patch
        from pymtiger import LivePlot, win32_ui
        from tools import benchmark_panel_memory as bench

        lib = win32_ui._plot_gdiplus()
        if lib is None:
            self.skipTest("GDI+ indisponível")
        lines, envelope = lib.GdipDrawLines, LivePlot.envelope
        convert = win32_ui._gdiplus_vertices
        monitor = partial(bench.PanelMonitor, frames=4, warmup=2)
        with patch.object(bench, "PanelMonitor", monitor), redirect_stdout(StringIO()):
            rows = bench.profile(120, True, 2)
        self.assertEqual([row[0] for row in rows], [36864, 65536, 36864, 8192] * 2)
        self.assertTrue(all(len(row) == 5 and min(row[1:]) > 0 for row in rows))
        self.assertIs(win32_ui._gdiplus_vertices, convert)
        self.assertIs(lib.GdipDrawLines, lines)
        self.assertIs(LivePlot.envelope, envelope)

    def test_clips_skip_only_dynamic_curves_outside_each_half(self):
        from contextlib import redirect_stdout
        from functools import partial
        from io import StringIO
        from unittest.mock import patch
        from pymtiger import win32_ui as win
        from tools import benchmark_panel_memory as bench

        monitor = partial(bench.PanelMonitor, frames=4, warmup=2)
        batches = []
        smooth = win._smooth_curves

        def track(surface, commands, color, left, top):
            batches.append((left, top, {cmd.args[0][0][0] < 384 for cmd in commands}))
            return smooth(surface, commands, color, left, top)

        with patch.object(bench, "PanelMonitor", monitor), redirect_stdout(StringIO()), \
                patch.object(win, "_smooth_curves", track):
            rows = bench.clips(120, True)
        self.assertEqual([len(times) for times in rows.values()], [4, 4, 4])
        self.assertEqual(batches[-3:], [(0, 0, {True}), (0, 0, {False}), (0, 0, {True, False})])

    def test_curve_clip_includes_crossings_and_dot_edges(self):
        from pymtiger.win32_ui import _curve_visible
        frame = Drawing(64, 64)
        frame.line([(0, 20), (63, 20)], "#ffffff", 1.5)
        frame.line([(3, 5), (60, 7)], "#ffffff", 1.5)
        frame.circle(15, 20, 2, "#ffffff")
        frame.circle(9, 20, 2, "#ffffff")
        self.assertEqual([_curve_visible(cmd, (16, 16, 32, 32)) for cmd in frame.commands],
                         [True, False, True, False])

    def test_translated_curve_clip_matches_uncached_line(self):
        from pymtiger.drawing import _Polyline
        from pymtiger.win32_ui import _curve_visible

        line = _Polyline([(0, -8), (60, 8)] * 16)
        frame = Drawing(80, 80)
        for source in (line, tuple(line)):
            frame.line(source, "#ffffff", 1.5)
        cached, plain = frame.flattened(5, 20)
        self.assertEqual(cached.args[0].y_bounds, (12, 28))
        for y in (8, 8.5, 15, 31.5, 32):
            for x in (1, 30, 70):
                clip = x, y, x + 1, y + 1
                self.assertEqual(_curve_visible(cached, clip), _curve_visible(plain, clip))

    def test_dense_plot_partial_repaint_preserves_pixels_and_exterior(self):
        import ctypes as c
        from exemplos.dados.exemplo_sinais import demo
        from pymtiger import win32_ui as win

        board = demo()
        window = Window(board)
        plot = board.widgets[0]
        width, height = window.width * 2, window.height * 2
        dc = win.gdi.CreateCompatibleDC(None)
        bits = win.P()
        header = (win.I * 10)(40, width, -height, (32 << 16) | 1)
        bitmap = win.gdi.CreateDIBSection(dc, header, 0, c.byref(bits), None, 0)
        old = win.gdi.SelectObject(dc, bitmap)
        try:
            self.assertTrue(old and bits.value)
            for dpi in (120, 192, 144, 96, 168):
                right, bottom = window.width * dpi // 96, window.height * dpi // 96
                top, stop = 72 * dpi // 96, 322 * dpi // 96
                left = 0 if dpi == 120 else 13
                for step in (18, 29, 75):
                    with self.subTest(dpi=dpi, step=step):
                        plot.focus_samples(8192, 4096 + step * 57344 // 75)
                        window.invalidate()
                        win.draw_region(dc, window.frame, (0, 0, right, bottom), dpi)
                        win.gdi.GdiFlush()
                        full = c.string_at(bits, width * height * 4)
                        for row in range(bottom):
                            c.memset(bits.value + row * width * 4, 0, right * 4)
                        for x, end in ((0, right // 2), (right // 2, right)):
                            win.draw_region(dc, window.frame, (x, 0, end, bottom), dpi)
                        win.gdi.GdiFlush()
                        self.assertTrue(c.string_at(bits, len(full)) == full)
                        # A faixa deve ser idêntica e os pixels externos não pertencem ao painel.
                        c.memset(bits, 123, top * width * 4)
                        for row in range(top, stop):
                            c.memset(bits.value + row * width * 4, 123, left * 4)
                        expected = c.string_at(bits, width * height * 4)
                        cached = window.frame.static_pixels["bitmap"]
                        for cold in (False, True):
                            if cold:
                                window.panel.board = Dashboard(
                                    board.title, *board.widgets, columns=2)
                                window.panel.board.status = board.status
                                window.invalidate()
                                self.assertFalse(window.frame.static_pixels)
                            c.memset(bits.value + (top * width + left) * 4, 0, (right - left) * 4)
                            win.draw_region(dc, window.frame, (left, top, right, stop), dpi)
                            win.gdi.GdiFlush()
                            self.assertTrue(c.string_at(bits, len(expected)) == expected, cold)
                            if not cold:
                                self.assertIs(window.frame.static_pixels["bitmap"], cached)
        finally:
            win.gdi.SelectObject(dc, old)
            win.gdi.DeleteObject(bitmap)
            win.gdi.DeleteDC(dc)

    def test_cpu_damage_repaints_old_and_new_curves_including_gaps(self):
        import ctypes as c
        from pymtiger import win32_ui as win
        from tools import benchmark_panel_memory as bench

        cases = [(None, False), (None, True), ("fragmented", True),
                 ("isolated", False), ("mixed", True), ("sharp", True)]
        for pattern, zoom in cases:
            board = bench._board(pattern)
            window = Window(board, client_size=True)
            monitor = bench.PanelMonitor(window, lambda: None, lambda: None,
                                         frames=8, warmup=1, zoom=zoom, pan=not zoom)
            for dpi in ((96, 120, 144, 168, 192) if pattern is None else (120, 192)):
                full = win.scale_bounds((0, 0, window.width, window.height), 96, dpi)
                w, h = full[2:]
                dc = win.gdi.CreateCompatibleDC(None)
                bits = win.P()
                header = (win.I * 10)(40, w, -h, (32 << 16) | 1)
                bitmap = win.gdi.CreateDIBSection(dc, header, 0, c.byref(bits), None, 0)
                old = win.gdi.SelectObject(dc, bitmap)
                try:
                    self.assertTrue(old and bits.value)
                    win.draw_region(dc, window.frame, full, dpi)
                    monitor.index = -1
                    partial = 0
                    for step in range(9):
                        before = window.frame
                        monitor.advance()
                        window.invalidate()
                        area = win.damage(before, window.frame)
                        if area:
                            bounds = win.scale_bounds(area, 96, dpi)
                            partial += bounds != full
                            win.draw_region(dc, window.frame, bounds, dpi)
                        win.gdi.GdiFlush()
                        actual = c.string_at(bits, w*h*4)
                        win.draw_region(dc, window.frame, full, dpi)
                        win.gdi.GdiFlush()
                        self.assertTrue(c.string_at(bits, w*h*4) == actual, (pattern, zoom, dpi, step))
                    self.assertGreaterEqual(partial, 7, (pattern, zoom, dpi))
                    self.assertIsNone(win.damage(window.frame, window.frame))
                finally:
                    win.gdi.SelectObject(dc, old)
                    win.gdi.DeleteObject(bitmap)
                    win.gdi.DeleteDC(dc)

    def test_damage_refreshes_static_background_after_theme_or_panel_change(self):
        from tools import benchmark_panel_memory as bench
        from pymtiger import win32_ui as win

        board = bench.demo()
        window = Window(board, client_size=True)
        board.widgets[0].focus_samples(32768)
        window.invalidate()
        full = (0, 0, window.width, window.height)
        before = window.frame
        board.theme = board.theme.customize(background="#010203")
        window.invalidate()
        self.assertEqual(win.damage(before, window.frame), full)
        before = window.frame
        window.panel.board = bench.fragmented_panel()
        window.invalidate()
        self.assertEqual(win.damage(before, window.frame), full)

    def test_damage_excludes_fixed_labels_until_cursor_enters_gap(self):
        from tools import benchmark_panel_memory as bench
        from pymtiger import win32_ui as win

        board = bench.demo()
        window = Window(board, client_size=True)
        plot = board.widgets[0]
        plot.focus_samples(16384, 32768)
        window.invalidate()
        before = window.frame
        plot.focus_samples(32768, 32768)
        window.invalidate()
        label_y = max(cmd.args[1] for cmd in window.frame.commands[window.frame.dynamic_start:]
                      if cmd.operation == "text")
        self.assertLess(win.damage(before, window.frame)[3], label_y)
        before = window.frame
        plot.focus_samples(32768, 32300)
        window.invalidate()
        self.assertGreater(win.damage(before, window.frame)[3], label_y)
        self.assertTrue(any(cmd.operation == "text" and "—" in cmd.args[2]
                            for cmd in window.frame.commands))

    def test_zoom_gap_and_return_match_fresh_panel_pixels_at_each_dpi(self):
        import ctypes as c
        from pymtiger import LivePlot, win32_ui as win

        plot = LivePlot("A", "V", 0, 7, capacity=128)
        plot.extend([0, 7] * 32 + [None] * 32 + [7, 0] * 16)
        board = Dashboard("Zoom", plot)
        window = Window(board)
        width, height = window.width * 2, window.height * 2
        dc = win.gdi.CreateCompatibleDC(None)
        bits = win.P()
        header = (win.I * 10)(40, width, -height, (32 << 16) | 1)
        bitmap = win.gdi.CreateDIBSection(dc, header, 0, c.byref(bits), None, 0)
        old = win.gdi.SelectObject(dc, bitmap)
        size = width * height * 4

        def pixels(frame, bounds, dpi):
            win.draw_region(dc, frame, bounds, dpi)
            win.gdi.GdiFlush()
            return c.string_at(bits, size)

        try:
            self.assertTrue(old and bits.value)
            for dpi in (96, 120, 144, 168, 192):
                right, bottom = window.width * dpi // 96, window.height * dpi // 96
                full = (0, 0, right, bottom)
                clip = (17, 11, right * 2 // 3, bottom * 2 // 3)
                for bounds in (full, clip):
                    for span, center in ((32, 32), (15, 32), (1, 32), (1, 80), (1, 96), (8, 110)):
                        with self.subTest(dpi=dpi, bounds=bounds, span=span, center=center):
                            plot.focus_samples(span, center)
                            window.invalidate()
                            reference = Window(board).frame
                            reference.static_pixels = None
                            expected = pixels(reference, full, dpi)
                            # Apague só o recorte. Uma cópia omitida também deve falhar.
                            x, y, end, stop = bounds
                            for row in range(y, stop):
                                c.memset(bits.value + (row * width + x) * 4, 0, (end - x) * 4)
                            self.assertTrue(pixels(window.frame, bounds, dpi) == expected)
        finally:
            win.gdi.SelectObject(dc, old)
            win.gdi.DeleteObject(bitmap)
            win.gdi.DeleteDC(dc)

    def test_gdiplus_pointf_bytes_include_origin_and_fractional_offsets(self):
        from array import array
        from pymtiger.win32_ui import _gdiplus_vertices

        points = [(0, 0), (1, -3.2), (175.25, 88.875), (320, 196)]
        for dpi in (96, 120, 144, 168, 192):
            scale = dpi / 96
            for left, top in ((0, 0), (10, 0), (0, 16), (123, 42)):
                expected = array("f")
                for x, y in points:
                    expected.append(x * scale - left)
                    expected.append(y * scale - top)
                self.assertEqual(_gdiplus_vertices(points, scale, left, top), expected.tobytes())

    def test_plot_fallback_and_pen_lifetime(self):
        from unittest.mock import patch
        from pymtiger import win32_ui as win

        frame = Drawing(64, 64)
        for y in (8, 16, 24):
            frame.line([(i, y) for i in range(16)], "#ffffff", 1.5)
        frame.cpu_curves = set(map(id, frame.commands))
        blit = patch.object(win.gdi, "BitBlt", return_value=1)
        blit.start()
        self.addCleanup(blit.stop)
        with patch.object(win, "_plot_gdiplus", return_value=None), \
                patch.object(win.FastSurface, "_stroke") as fallback:
            win.draw_region(None, frame, (0, 0, 64, 64))
            self.assertEqual(fallback.call_count, 3)

        lib = win._plot_gdiplus()
        if lib is None:
            return
        with patch.object(lib, "GdipCreatePen1", wraps=lib.GdipCreatePen1) as create, \
                patch.object(lib, "GdipDeletePen", wraps=lib.GdipDeletePen) as delete, \
                patch.object(lib, "GdipDrawLines", side_effect=[0, 1]), \
                patch.object(win.FastSurface, "_stroke") as fallback:
            win.draw_region(None, frame, (0, 0, 64, 64))
            create.assert_called_once()
            delete.assert_called_once()
            self.assertEqual([call.args[1] for call in fallback.call_args_list],
                             [cmd.args[0] for cmd in frame.commands[1:]])

    def test_isolated_samples_fallback_and_brush_lifetime(self):
        from unittest.mock import call, patch
        from pymtiger import win32_ui as win

        frame = Drawing(64, 64)
        for x in (8, 16, 24):
            frame.circle(x, 8, 2, "#ffffff")
        frame.cpu_curves = set(map(id, frame.commands))
        circles = [call(*cmd.args) for cmd in frame.commands]
        blit = patch.object(win.gdi, "BitBlt", return_value=1)
        blit.start()
        self.addCleanup(blit.stop)
        with patch.object(win, "_plot_gdiplus", return_value=None), \
                patch.object(win.Surface, "circle") as fallback:
            win.draw_region(None, frame, (0, 0, 64, 64))
            self.assertEqual(fallback.call_args_list, circles)
        lib = win._plot_gdiplus()
        if lib is None:
            self.skipTest("GDI+ indisponível")
        with patch.object(lib, "GdipCreateSolidFill", wraps=lib.GdipCreateSolidFill) as create, \
                patch.object(lib, "GdipDeleteBrush", wraps=lib.GdipDeleteBrush) as delete, \
                patch.object(lib, "GdipFillEllipse", side_effect=[0, 1]), \
                patch.object(win.Surface, "circle") as fallback:
            win.draw_region(None, frame, (0, 0, 64, 64))
            create.assert_called_once()
            delete.assert_called_once()
            self.assertEqual(fallback.call_args_list, circles[1:])

    def test_interleaved_curves_share_context_and_keep_order(self):
        from unittest.mock import patch
        from pymtiger import win32_ui as win

        lib = win._plot_gdiplus()
        if lib is None:
            self.skipTest("GDI+ indisponível")
        frame = Drawing(64, 64)
        for i, thickness in enumerate((1.5, 1.5, 2)):
            frame.circle(10, 8 + i * 10, 2, "#ffffff")
            frame.line([(20, 8 + i * 10), (30, 9 + i * 10)], "#ffffff", thickness)
        frame.circle(40, 40, 2, "#00ff00")
        frame.cpu_curves = set(map(id, frame.commands))
        events = []
        with patch.object(win.gdi, "BitBlt", return_value=1), \
                patch.object(lib, "GdipDeleteGraphics", wraps=lib.GdipDeleteGraphics) as release, \
                patch.object(lib, "GdipDeleteBrush", wraps=lib.GdipDeleteBrush) as brush, \
                patch.object(lib, "GdipDeletePen", wraps=lib.GdipDeletePen) as pen, \
                patch.object(lib, "GdipFillEllipse", side_effect=lambda *a: events.append("dot")), \
                patch.object(lib, "GdipDrawLines", side_effect=lambda *a: events.append("line")):
            win.draw_region(None, frame, (0, 0, 64, 64))
        self.assertEqual(events, ["dot", "line"] * 3 + ["dot"])
        self.assertEqual((release.call_count, brush.call_count, pen.call_count), (2, 2, 2))

    def test_isolated_samples_antialiasing_gaps_and_partial_repaint(self):
        frame = Drawing(64, 64)
        frame.rect(0, 0, 64, 64, "#000000")
        for x in (9.25, 22.75, 42.5, 56.25):
            frame.circle(x, 17.5, 2, "#ffffff")
        self.check_partial_repaint(frame)

    def test_plot_antialiasing_gaps_and_partial_repaint(self):
        frame = Drawing(64, 64)
        frame.rect(0, 0, 64, 64, "#000000")
        for offset in (1, 37):
            frame.line([(offset + i * 1.5, 11.25 + i * .75) for i in range(16)],
                       "#ffffff", 1.5)
        self.check_partial_repaint(frame)

    def test_cached_bands_restore_only_requested_rows_in_any_order(self):
        import ctypes as c
        from unittest.mock import patch
        from pymtiger import win32_ui as win

        frame = Drawing(64, 64)
        frame.rect(0, 0, 64, 64, "#123456")
        frame.line([(0, 0), (63, 63)], "#ffffff", 1.5)
        frame.cpu_curves = {id(frame.commands[-1])}
        frame.reuse_bitmap = True
        frame.dynamic_start = 1
        frame.static_pixels = {}
        with patch.object(win.gdi, "BitBlt", return_value=1):
            for dpi in (96, 120, 144, 168, 192):
                side = 64 * dpi // 96
                stride = side * 4
                win.draw_region(None, frame, (0, 0, side, side), dpi)
                win.gdi.GdiFlush()
                bits = frame.static_pixels["bitmap"].bits
                expected = c.string_at(bits, side * stride)
                c.memset(bits, 0, len(expected))
                for top, bottom in ((side-1, side), (1, side-1), (0, 1), (7, 23)):
                    with patch.object(c, "memmove", wraps=c.memmove) as move:
                        win.draw_region(None, frame, (0, top, side, bottom), dpi)
                    win.gdi.GdiFlush()
                    self.assertEqual(move.call_args.args[-1], stride * (bottom-top))
                    self.assertTrue(c.string_at(bits.value + top*stride, (bottom-top)*stride)
                                    == expected[top*stride:bottom*stride])
                win.draw_region(None, frame, (0, 0, side, side), dpi)
                win.gdi.GdiFlush()
                self.assertTrue(c.string_at(bits, len(expected)) == expected)

    def check_partial_repaint(self, frame):
        from pymtiger import win32_ui as win
        from ctypes import byref, string_at

        if win._plot_gdiplus() is None:
            self.skipTest("GDI+ indisponível")
        frame.cpu_curves = set(map(id, frame.commands[1:]))
        dc = win.gdi.CreateCompatibleDC(None)
        bits = win.P()
        header = (win.I * 10)(40, 128, -128, (32 << 16) | 1)
        bitmap = win.gdi.CreateDIBSection(dc, header, 0, byref(bits), None, 0)
        old = win.gdi.SelectObject(dc, bitmap)
        try:
            for dpi in (96, 120, 144, 168, 192):
                with self.subTest(dpi=dpi):
                    side = 64 * dpi // 96
                    win.draw_region(dc, frame, (0, 0, side, side), dpi)
                    win.gdi.GdiFlush()
                    full = string_at(bits, 128 * 128 * 4)
                    rows = [full[y*512:y*512 + side*4:4] for y in range(side)]
                    self.assertTrue(any(0 < p < 255 for row in rows for p in row))
                    # Em 96 DPI o traço de 1,5 px pode não cobrir um pixel inteiro.
                    self.assertGreater(max(max(row[:side//2]) for row in rows), 192)
                    self.assertGreater(max(max(row[side//2:]) for row in rows), 192)
                    self.assertTrue(all(row[side//2] == 0 for row in rows))
                    win.draw_region(dc, frame, (7, 5, side - 5, side - 3), dpi)
                    win.gdi.GdiFlush()
                    self.assertTrue(full == string_at(bits, len(full)))
        finally:
            win.gdi.SelectObject(dc, old)
            win.gdi.DeleteObject(bitmap)
            win.gdi.DeleteDC(dc)

    def test_order_and_styles(self):
        from pymtiger.win32_ui import batches
        d = Drawing(96, 64)
        for x in (1, 11):
            d.segment(x, 1, x+4, 1, "#123456")
        d.segment(2, 2, 4, 2, "#123456", 3)
        d.segment(1, 2, 4, 3, "#123456", 3, True)
        d.rect(0, 0, 5, 5, "#ff3300")
        d.segment(1, 1, 4, 1, "#123456")
        ops = list(batches(d.commands, 0, len(d.commands)))
        self.assertEqual([c.operation for c in ops],
                         ["segments", "segments", "segment", "rect", "segments"])
        self.assertEqual(ops[0].args[0], ((1, 1), (5, 1), (11, 1), (15, 1)))

    def test_cache_and_factory(self):
        import ctypes as c
        from pymtiger import win32_ui as win
        gdi = win.gdi
        dc = gdi.CreateCompatibleDC(None)
        bits = win.P()
        header = (win.I * 10)(40, 192, -128, (32 << 16) | 1)
        bitmap = gdi.CreateDIBSection(dc, header, 0, c.byref(bits), None, 0)
        old = gdi.SelectObject(dc, bitmap)
        frame = Window(Board("Teste")).frame
        frame.polygon([(2, 2), (42, 4), (8, 15)], "#abcdef", "#123456", 2)

        def draw(scale, factory):
            win.draw_region(dc, frame, (0, 0, 192, 128), scale, factory)
            gdi.GdiFlush()
            return c.string_at(bits, 192*128*4)

        def broken(*args):
            raise RuntimeError()

        try:
            for scale in (96, 120, 144, 192):
                for factory in (win.Surface, win.FastSurface):
                    frame.static_pixels = None
                    reference = draw(scale, factory)
                    frame.static_pixels = {}
                    self.assertEqual(draw(scale, factory), reference)
                    self.assertTrue(frame.static_pixels)
                    with self.assertRaises(RuntimeError):
                        draw(scale, broken)
                    self.assertEqual(draw(scale, factory), reference)
        finally:
            gdi.SelectObject(dc, old)
            gdi.DeleteObject(bitmap)
            gdi.DeleteDC(dc)
