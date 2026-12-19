import math
import unittest

from pymtiger import LivePlot
from pymtiger.scope import spectrogram_html


class SpectrogramTests(unittest.TestCase):
    def test_wrap_and_gap(self):
        plot = LivePlot("</script>", "V", -5, 5, capacity=128)
        plot.extend(None if i == 149 else 2 + 1.5 * math.sin(math.tau * i / 8)
                    for i in range(256))
        plot.view.select(132, 251)
        frames = list(plot.spectrogram(320, size=32))
        self.assertEqual([i for i, _ in frames], [132, 148, 164, 180, 196, 212])
        self.assertEqual([i for i, v in frames if v is None], [132, 148])
        for _, values in frames[2:]:
            self.assertAlmostEqual(values[0], 0)
            self.assertAlmostEqual(values[4], 1.5)
        html = spectrogram_html(plot, 320, size=32)
        self.assertEqual(html.count("</script>"), 1)
        self.assertIn('width="6" height="17"', html)
        self.assertEqual(plot.view.bounds, (132, 251))

    def test_nyquist_and_dc(self):
        plot = LivePlot("A", "V", -5, 5)
        plot.extend([3, 1] * 8)
        frames = plot.spectrogram(16, size=16, window="rectangular", detrend=False)
        self.assertEqual(list(frames), [(0, [2] + [0] * 7 + [1])])

    def test_invalid_or_short(self):
        plot = LivePlot("A", "V", -1, 1)
        for args in (dict(size=7), dict(hop=0), dict(hop=257), dict(window="bad")):
            with self.assertRaises(ValueError):
                list(plot.spectrogram(10, **args))
        with self.assertRaises(ValueError):
            spectrogram_html(plot, 10)
