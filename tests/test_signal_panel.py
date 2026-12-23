import math
import re
import threading
import unittest
from urllib.request import urlopen

from exemplos.dados.exemplo_sinais import demo
from pymtiger import LivePlot


class SignalPanelTests(unittest.TestCase):
    def test_statistics_wrap_and_pan(self):
        plot = LivePlot("Teste", "V", -10, 10, capacity=1024)
        samples = [None if i % 13 == 0 else math.sin(i) for i in range(4352)]
        for stop in range(1024, len(samples) + 1, 256):
            plot.extend(samples[plot.count:stop])
            for start, end in ((stop - 1024, stop), (stop - 937, stop - 11)):
                plot.view.select(start, end)
                values = [v for v in samples[start:end] if v is not None]
                result = plot.statistics()
                self.assertEqual(result["missing"], end - start - len(values))
                self.assertAlmostEqual(result["mean"], math.fsum(values) / len(values))
                self.assertAlmostEqual(result["rms"], math.sqrt(math.fsum(
                    v * v for v in values) / len(values)))
                self.assertEqual(result, plot.statistics())

    def test_statistics_scale(self):
        for value in (1e-250, 1e250, 0.0):
            plot = LivePlot("Teste", "V", -1, 1, capacity=1024)
            plot.extend([None] * 512 + [0.0] * 256 + [value] * 256)
            result = plot.statistics()
            self.assertEqual(result["rms"], value * math.sqrt(0.5))
            self.assertEqual(result["mean"], value * 0.5)

    def test_peak(self):
        plot = LivePlot("Teste", "V", -10, 10)
        plot.extend([5.0] * 128)
        self.assertIsNone(plot.spectral_peak(128))
        plot.extend(5 + 2 * math.sin(math.tau * 8 * i / 128) for i in range(128))
        plot.view.select(128, 256)
        hz, amplitude = plot.spectral_peak(128)
        self.assertEqual(hz, 8)
        self.assertAlmostEqual(amplitude, 2)

    def test_interpolated_peak(self):
        for tone in (31.65, 32.0, 32.35):
            plot = LivePlot("Teste", "V", -10, 10)
            plot.extend(3 + 2 * math.sin(math.tau * tone * i / 1024) for i in range(1024))
            self.assertEqual(plot.spectral_peak(2048)[0], 64)
            hz, amplitude = plot.spectral_peak(2048, interpolate=True)
            self.assertAlmostEqual(hz, 2 * tone, places=4)
            self.assertAlmostEqual(amplitude, 2, places=4)
        with self.assertRaises(ValueError):
            plot.spectral_peak(2048, window="rectangular", interpolate=True)
        plot.extend([1, -1] * 512)
        plot.view.select(1024, 2048)
        self.assertEqual(plot.spectral_peak(2048, interpolate=True), (1024, 1))

    def test_panel(self):
        board = demo()
        with board.server(port=0) as server:
            thread = threading.Thread(target=server.serve_forever, args=(0.05,))
            thread.start()
            try:
                url = f"http://127.0.0.1:{server.server_port}/"
                with urlopen(url, timeout=5) as response:
                    html = response.read().decode()
                for label in board.actions:
                    path = re.search(r'formaction="([^"]+)"[^>]*>' + re.escape(label), html)[1]
                    with urlopen(url + path[1:], data=b"", timeout=5) as response:
                        html = response.read().decode()
                    self.assertIn(board.status, html)
                self.assertIn("Pico FFT", board.status)
            finally:
                server.shutdown()
                thread.join()
