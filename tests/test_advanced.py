import math
import random
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from urllib.parse import urlencode
from unittest.mock import patch

from pymtiger import LivePlot, PlotRange
from pymtiger.accounts import Accounts
from pymtiger.native_ui import Window
from pymtiger.ui import App, Page, TextArea


class GraphTests(unittest.TestCase):
    def test_svg_reuses_segments_until_view_changes(self):
        plot = LivePlot("A", "V", -2, 2, capacity=64)
        plot.extend([0, 1, None, -1, 0])
        first = plot.svg()
        segments = plot._curve(*plot.interval())[1]
        self.assertEqual(len(segments), 2)
        for segment in segments:
            expected = " ".join(f"{x:g},{y:g}" for x, y in segment)
            self.assertEqual(vars(segment)["svg_points"], expected)
            self.assertIn(f'points="{expected}"', first)
        plot.view.probe(1)
        self.assertNotEqual(first, plot.svg())
        self.assertIs(segments, plot._curve(*plot.interval())[1])
        plot.view.select(0, 2)
        zoomed = plot.svg()
        self.assertNotIn(segments[0].svg_points, zoomed)
        self.assertNotIn(segments[1].svg_points, zoomed)

    def test_curve_reuse_and_invalidation(self):
        plot = LivePlot("A", "V", -5, 5, capacity=8)
        plot.extend([1, None, 2, 3, 4])
        plot.view.select(0, 5)
        with patch.object(plot, "envelope", wraps=plot.envelope) as envelope:
            original = plot.svg()
            plot.view.probe(2)
            self.assertNotEqual(original, plot.svg())
            plot.push(5)
            plot.svg()
            self.assertEqual(envelope.call_count, 1)
            plot.extend([0, 1, 2])
            wrapped = plot.svg()
            self.assertEqual(envelope.call_count, 2)
            plot.auto_y = True
            self.assertNotEqual(wrapped, plot.svg())
            plot.view.select(2, 5)
            zoom = plot.svg()
            plot._curve_cache = None
            self.assertEqual(zoom, plot.svg())

    def test_finite_block_sum_overflow_is_not_a_gap(self):
        from array import array
        plot = LivePlot("A", "V", -1, 1, capacity=64)
        plot.extend(array("d", [1e308] * 32 + [-1e308] * 32))
        self.assertEqual(list(plot.envelope(1)), [(0, 1e308), (32, -1e308)])

    def test_large_buffer_skips_overwritten_turns(self):
        from array import array
        plot, reference = [LivePlot("A", "V", -2, 2, capacity=256) for _ in range(2)]
        values = array("d", (i % 29 for i in range(4096)))
        values[-80] = math.inf
        with patch.object(plot, "_index_batch", wraps=plot._index_batch) as index:
            plot.extend(values)
            index.assert_called_once_with(256)
        self.assertEqual(plot._levels[:5], [None] * 5)
        for value in values:
            reference.push(value)
        for extra in (values[:17], values[:-6], values[:83]):
            for width in (1, 8, 64, 128, 256):
                self.assertEqual(list(plot.envelope(width)), list(reference.envelope(width)))
            plot.extend(extra)
            for value in extra:
                reference.push(value)
            self.assertEqual(plot.count, reference.count)
            self.assertEqual(plot.signal.history, reference.signal.history)
            self.assertEqual(plot.extrema_points(), reference.extrema_points())
            self.assertEqual(plot.crossing(12), reference.crossing(12))

    def test_repeated_buffers_match_push_after_zoom_and_wrap(self):
        from array import array
        rng = random.Random(81)
        for capacity in (64, 128, 1024):
            batch, stream = [LivePlot("A", "V", -2, 2, capacity=capacity) for _ in range(2)]
            for n in (17, 111, 64, 832, 0, 192, 513, 2304, 1, 63):
                values = array("d", (rng.choice([-1., 0., 1., math.inf, math.nan])
                                     for _ in range(n)))
                batch.extend(values)
                for value in values:
                    stream.push(value)
                self.assertEqual(batch.count, stream.count)
                self.assertEqual(batch.signal.history, stream.signal.history)
                self.assertEqual(batch.crossing(0), stream.crossing(0))
                self.assertEqual(batch.extrema_points(), stream.extrema_points())
                for width in (1, 3, 8, 16, 32, 64, 128, 256, 512, 1024):
                    self.assertEqual(list(batch.envelope(width)), list(stream.envelope(width)))

    def test_buffer_nonfinite_at_block_boundary(self):
        from array import array
        for n in (63, 64, 65, 128, 129):
            values = array("d", [1.0]) * n
            values[-2:] = array("d", [math.inf, -math.inf])
            plot = LivePlot("A", "V", -2, 2, capacity=256)
            plot.extend(values)
            self.assertEqual(plot.extrema(), (1.0, 1.0))
            self.assertIsNone(plot.sample(n - 1))
            self.assertIsNone(plot.sample(n - 2))
            self.assertEqual(list(plot.signal.history), [None, None])
            self.assertEqual(values[-1], -math.inf)

    def test_batch_matches_stream_through_zoom_and_wrap(self):
        from array import array
        rng = random.Random(42)
        values = [float("nan")] * 64 + [rng.choice([-1., 0., 1., math.inf])
                                       for _ in range(330)]
        for n in (1, 63, 65, 127, 128, 149):
            for source in (iter(values[:n]), array("d", values[:n])):
                batch, stream = [LivePlot("A", "V", -2, 2, capacity=128) for _ in range(2)]
                batch.extend(source)
                for value in values[:n]:
                    stream.push(value)
                for stop in (n, 157, 263, 394):
                    for value in values[batch.count:stop]:
                        batch.push(value)
                        stream.push(value)
                    self.assertEqual(batch.signal.history, stream.signal.history)
                    for p in (batch, stream):
                        p.view.select(max(0, stop - 128), stop)
                    self.assertEqual(batch.crossing(0), stream.crossing(0))
                    for width in (1, 3, 8, 16, 32, 64, 128):
                        self.assertEqual(list(batch.envelope(width)), list(stream.envelope(width)))

    def test_envelope_wrap_gaps_and_partial_blocks(self):
        plot = LivePlot("A", "V", -10, 10, capacity=16)
        plot.extend([0] * 13 + [2, 4, 3, 9, None, -2, 9] +
                    [None] * 4 + [5, 5, 5, 5, 7])
        self.assertEqual(list(plot.envelope(4)), [
            (13, 2), (14, 4), (15, 3), None, (16, 9), None,
            (18, -2), None, None, (24, 5), (28, 7)])
        plot.view.select(15, 27)
        self.assertEqual(list(plot.envelope(20)), [
            None if plot.sample(i) is None else (i, plot.sample(i))
            for i in range(15, 27)])

    def test_trigger_and_peaks_after_wrap(self):
        rng = random.Random(34)
        plot = LivePlot("A", "V", -2, 2, capacity=64)
        data = []
        for i in range(350):
            data.append(rng.choice([None, -1, 0, 0, 1]))
            plot.push(data[-1])
            start = rng.randrange(max(0, i - 63), i + 1)
            stop = rng.randrange(start + 1, i + 2)
            plot.view.select(start, stop)
            valid = [j for j in range(start, stop) if data[j] is not None]
            expected = tuple((j, data[j]) for j in
                             (f(valid, key=data.__getitem__) for f in (min, max))) if valid else None
            self.assertEqual(plot.extrema_points(), expected)
            after = rng.randrange(start, stop)
            for rising in (True, False):
                expected = next((j for j in range(after + 1, stop)
                                 if None not in data[j-1:j+1] and
                                 (data[j-1] < 0 <= data[j] if rising else data[j-1] > 0 >= data[j])), None)
                self.assertEqual(plot.crossing(0, after=after, rising=rising), expected)

    def test_measure_selection(self):
        p = LivePlot("A", "V", -10, 10, capacity=8)
        p.extend([9] * 7 + [3, None, -4, 9])
        p.view.select(7, 10)
        self.assertEqual(p.statistics(), dict(count=2, missing=1, minimum=-4,
                         maximum=3, mean=-0.5, rms=math.sqrt(12.5)))
        p.view.select(8, 9)
        self.assertIsNone(p.statistics())

    def test_hann(self):
        p = LivePlot("A", "V", -10, 10, capacity=128)
        p.extend(5 + 2 * math.sin(i * math.pi / 8) for i in range(128))
        bins = p.spectrum(128, window="hann", detrend=True)
        self.assertAlmostEqual(bins[0][1], 0)
        self.assertAlmostEqual(bins[8][1], 2)
        self.assertAlmostEqual(bins[7][1], 1)
        with self.assertRaises(ValueError):
            p.spectrum(128, window="invalid")

    def test_visible_extrema(self):
        p = LivePlot("A", "V", -1, 1, capacity=8, auto_y=True)
        self.assertIsNone(p.extrema())
        p.extend([100, -100, None, 8, None, 3, -4, None, 7, 7])
        self.assertEqual(p.extrema(), (-4, 8))
        p.view.select(4, 8)
        self.assertEqual(p.extrema(), (-4, 3))
        p.view.select(7, 10)
        self.assertIn("7 a 7", p.svg())
        self.assertEqual((p.signal.low, p.signal.high), (-1, 1))
        p.view.select(4, 5)
        self.assertIsNone(p.extrema())

    def test_ring(self):
        p = LivePlot("A", "V", 0, 1, capacity=64)
        rng = random.Random(20)
        data = [rng.random() for _ in range(300)]
        for i, value in enumerate(data):
            p.push(value)
            start = rng.randrange(max(0, i - 63), i + 1)
            p.view.select(start, i + 1)
            points = list(p.envelope(4))
            self.assertEqual(points, sorted(points))
            values = [v for j, v in points]
            raw = data[start:i + 1]
            self.assertEqual((min(values), max(values)), (min(raw), max(raw)))
        with self.assertRaises(IndexError):
            p.sample(0)

    def test_link(self):
        view = PlotRange()
        events = []
        disconnect = view.connect(lambda v: events.append(v.bounds))
        p, q = [LivePlot(name, "V", -2, 2, view=view, capacity=128) for name in "AB"]
        for plot in (p, q):
            plot.extend(math.sin(i * math.pi / 8) for i in range(128))
        view.select(0, 128)
        view.zoom(2)
        view.pan(-16)
        disconnect()
        view.probe(22)
        self.assertEqual(events[-1], (16, 80))
        self.assertEqual(p.interval(), q.interval())
        self.assertIn("#22", q.svg())
        freq, amplitude = max(p.spectrum(64), key=lambda pair: pair[1])
        self.assertEqual(freq, 4)
        self.assertAlmostEqual(amplitude, 1)
        view.follow()
        p.extend([None, 1, None, -1])
        self.assertIn(None, list(p.envelope(1)))
        with self.assertRaises(ValueError):
            p.spectrum(64)


class Integration(unittest.TestCase):
    def test_idle_preconnect(self):
        from socket import create_connection
        from threading import Thread
        from urllib.request import urlopen
        from pymtiger import Dashboard
        with Dashboard("Painel").server() as server:
            handler = server.RequestHandlerClass
            handler.timeout = 0.3
            thread = Thread(target=server.serve_forever, args=(0.02,), daemon=True)
            thread.start()
            try:
                with patch.object(handler, "log_error") as errors:
                    with create_connection(server.server_address, timeout=2) as idle:
                        self.assertEqual(idle.recv(1), b"")
                    errors.assert_not_called()
                    with create_connection(server.server_address, timeout=2) as partial:
                        partial.sendall(b"GET / HTTP")
                        self.assertEqual(partial.recv(1), b"")
                    errors.assert_called_once()
                    with urlopen(f"http://127.0.0.1:{server.server_port}/", timeout=2) as response:
                        self.assertIn(b"Painel", response.read())
            finally:
                server.shutdown()
                thread.join()

    def test_wayland_focus_loss(self):
        from unittest.mock import Mock
        from pymtiger.wayland_direct import Keyboard
        keyboard = Keyboard.__new__(Keyboard)
        keyboard.held = (10, "a", False)
        keyboard.compose = 1
        keyboard.api = Mock()
        view = Mock()
        keyboard.event(view, 2, ())
        self.assertEqual(keyboard.repeat(view, 1), 1)
        view.key.assert_not_called()
        view.release_controls.assert_called_once()
        keyboard.api.xkb_compose_state_reset.assert_called_once_with(1)

    def test_demo(self):
        from exemplos.dados.exemplo_sinais import demo
        board = demo()
        for action, width in zip(("Ampliar", "Próximo", "Anterior", "Reduzir", "Tudo"),
                                 (4096, 4096, 4096, 8192, 65536)):
            before = board.svg()
            board.actions[action]()
            self.assertNotEqual(board.svg(), before)
            for plot in board.widgets:
                a, b = plot.interval()
                self.assertEqual(b - a, width)
                self.assertEqual(plot.view.cursor, (a + b) // 2)

    def setUp(self):
        self.field = TextArea("note", "Texto")
        self.app = App("Painel", Page("A", (self.field,)))

    def test_large_area(self):
        w = Window(self.app)
        key = w.focus = ("f", 0)
        text = "abc\n" * 100000
        w.session.values["note"] = text
        w.cursor, w.anchor = len(text), 0
        start, lines = w.area_lines(key, text, 300, 15)
        self.assertEqual(start, 99996)
        self.assertEqual(lines, ["abc"] * 4 + ["⟧"])
        offsets = w.line_offsets(key, text)
        w.boxes = {key: (0, 0, 320, 120)}
        w.area_start = {key: start}
        self.assertEqual(w.text_position(key, 10, 27), len(text)-12)
        self.assertIs(w.line_offsets(key, text), offsets)
        w.text_drag = key, 0, 1
        w.anchor = 5
        self.assertEqual(w.area_lines(key, text, 300, 15), (1, ["a⟦bc"] + ["abc"]*4))
        w.text_drag = None
        w.cursor, w.anchor = 0, 3
        self.assertEqual(w.area_lines(key, "a\nb", 300, 15), (0, ["⟦a", "b⟧"]))
        w.focus = None
        self.assertEqual(w.area_lines(key, text, 300, 15), (0, ["abc"]*5))

    def test_editor(self):
        w = Window(self.app)
        original = "um\ndois um"
        w.session.values["note"] = original
        w.cursor = 0
        def press(key):
            w.edit(self.field, "Ctrl+" + key, False, True)
        press("d")
        self.assertEqual((w.anchor, w.cursor), (0, 2))
        press("l")
        self.assertEqual((w.anchor, w.cursor), (0, 3))
        press("a")
        press("i")
        self.assertEqual(w.session.values["note"], "    um\n    dois um")
        press("u")
        self.assertEqual(w.session.values["note"], original)
        self.assertTrue(w.find_text(self.field, "dois"))
        self.assertEqual(w.replace_all(self.field, "um", "três", multiline=True), 2)
        self.assertEqual(w.session.values["note"], "três\ndois três")
        press("z")
        self.assertEqual(w.session.values["note"], original)

    def test_login(self):
        with tempfile.TemporaryDirectory() as root:
            accounts = Accounts(Path(root) / "auth.db")
            password = "exemplo para teste de conta"
            accounts.set_password("ana", password)
            web = self.app.wsgi(accounts=accounts, user_db=Path(root) / "state.db")

            def request(cookie="", scheme="https", **fields):
                data = urlencode(fields).encode()
                env = {"PATH_INFO": "/", "REQUEST_METHOD": "POST" if fields else "GET",
                       "wsgi.url_scheme": scheme, "HTTP_COOKIE": cookie, "REMOTE_USER": "forjado",
                       "CONTENT_LENGTH": str(len(data)), "wsgi.input": BytesIO(data)}
                response = []
                body = b"".join(web(env, lambda s, h: response.extend([s, dict(h)])))
                return response[0][:3], response[1].get("Set-Cookie", "").split(";")[0], body

            self.assertEqual(request(scheme="http")[0], "403")
            for logout in (True, False):
                _, challenge, form = request()
                self.assertIn(b"Entrar", form)
                code, cookie, _ = request(challenge, _login=challenge.split("=")[1],
                                          _name="ana", _password=password)
                self.assertEqual(code, "303")
                self.assertNotEqual(cookie, challenge)
                self.assertIn(b"Sair", request(cookie)[2])
                self.assertEqual(request(cookie, _logout=1, _token="x")[0], "403")
                if logout:
                    token = web.sessions[cookie.split("=")[1]][2]
                    self.assertEqual(request(cookie, _logout=1, _token=token)[0], "303")
                else:
                    accounts.revoke("ana")
                self.assertIn(b"Entrar", request(cookie)[2])
            with patch("pymtiger.accounts.time", return_value=10):
                for _ in range(5):
                    self.assertIsNone(accounts.login("ana", "falha"))
                self.assertIsNone(accounts.login("ana", password))
            self.assertTrue(accounts.login("ana", password))
