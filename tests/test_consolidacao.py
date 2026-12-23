import hashlib
import statistics
import unittest
from xml.etree import ElementTree

from exemplos.dados.exemplo_analytics import painel
from pymtiger import (BloomFilter, Drawing, Histogram, MovingAverage, RunningStats,
                      Signal, raster)
from pymtiger.repaint import damage
from pymtiger.svg import _lens, _lens_texture


class AnalyticsTests(unittest.TestCase):
    def test_stats(self):
        s = RunningStats()
        self.assertIsNone(s.variance)
        self.assertIsNone(s.stddev)
        self.assertFalse(s.is_outlier(0))
        data = [10**10 + x for x in range(8)]
        s.update(iter(data))
        self.assertEqual((s.minimum, s.maximum), (min(data), max(data)))
        self.assertEqual(s.mean, statistics.mean(data))
        self.assertAlmostEqual(s.stddev, statistics.pstdev(data))
        self.assertTrue(s.is_outlier(0))
        with self.assertRaises(ValueError):
            s.is_outlier(0, 0)
        with self.assertRaises(ValueError):
            s.add(float("inf"))
        self.assertEqual(s.count, 8)

    def test_window(self):
        for size in [0, -1, True, 1.5]:
            with self.assertRaises(ValueError):
                MovingAverage(size)
        m = MovingAverage(3)
        self.assertEqual([m.add(i) for i in range(6)], [0, .5, 1, 2, 3, 4])
        with self.assertRaises(ValueError):
            m.add(float("nan"))
        self.assertEqual(m.add(6), 5)

    def test_clear(self):
        f = BloomFilter(100)
        f.update(range(100))
        size = f.size_bytes
        f.clear()
        self.assertNotIn(4, f)
        self.assertEqual(f.estimated_false_positive_rate, 0)
        self.assertEqual(f.size_bytes, size)
        self.assertTrue(f.add(4))

    def test_histogram(self):
        s = Signal("A", "V", 0, 10)
        with self.assertRaises(ValueError):
            Histogram(s, bins=0)
        for x in [None, -1, 0, 5, 10, 11]:
            s.push(x)
        tile = Histogram(s, bins=2).drawing()
        bars = [c.args[3] for c in tile.commands if c.operation == "rect" and c.args[2] == 158]
        self.assertEqual(bars, [64, 128])

    def test_histogram_csv(self):
        import csv
        s = Signal("A", "V", -2, 4)
        histogram = Histogram(s, bins=3)
        self.assertEqual(histogram.counts(), (0, 0, 0))
        for value in (None, -3, -2, 2, 4, 5):
            s.push(value)
        rows = csv.reader(histogram.csv().splitlines())
        self.assertEqual(next(rows), ["low", "high", "count"])
        self.assertEqual([tuple(map(float, row)) for row in rows],
                         [(-2, 0, 1), (0, 2, 0), (2, 4, 2)])

    def test_histogram_live_bars_match_csv(self):
        import csv
        signal = Signal("A", "V", 0, 3)
        histogram = Histogram(signal, bins=3)
        for value in (0, 3, None, 1, 2, 1):
            signal.push(value)
            counts = [int(row["count"]) for row in csv.DictReader(histogram.csv().splitlines())]
            bars = [c.args[:4] for c in histogram.drawing().commands
                    if c.operation == "rect" and c.args[2] in (104, 105)]
            expected = []
            for i, count in enumerate(counts):
                if count:
                    height = round(128 * count / max(counts))
                    expected.append(((20, 127, 233)[i], 202-height, (105, 104, 105)[i], height))
            self.assertEqual(bars, expected)

    def test_histogram_fractional_cut(self):
        s = Signal("A", "V", 0, 1)
        histogram = Histogram(s, bins=50)
        s.push(0.58)
        self.assertEqual(histogram.counts()[29], 1)

    def test_example(self):
        board = painel()
        ElementTree.fromstring(board.svg())
        self.assertIn("n = 120", board.svg())
        self.assertIn("isEqualNode", board.html("x", True))
        self.assertNotIn("refreshBoard", board.html("x"))


class RenderTests(unittest.TestCase):
    def test_pixel_reference(self):
        buf = bytearray(32*32*4)
        raster.rect(buf, (32, 32), (1, 2, 30, 29), "#123456", 5)
        raster.circle(buf, (32, 32), 13, 14, 8, "#abcdef")
        self.assertEqual(hashlib.sha256(buf).hexdigest(),
                         "0ecd147c43415f1e9058233714dcd3f60b8dd27e5601cc3cc43ee075a666121f")

    def test_lens_cache(self):
        _lens_texture.cache_clear()
        self.assertNotEqual(_lens(0, 0, 20, 20, 1), _lens(1, 2, 30, 30, 2))
        self.assertEqual(_lens_texture.cache_info().hits, 1)

    def test_bounds(self):
        a, b = Drawing(100, 100), Drawing(100, 100)
        for d, x in [(a, 5.5), (b, 30)]:
            d.circle(x, 20, 5, "#ffffff")
            d.ellipse(x, 50, 10, 5, "#ffffff")
            d.segment(x, 10, 60, 40, "#ffffff", 3)
        self.assertEqual(damage(a, b), (0, 5, 65, 57))
