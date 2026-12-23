import cmath
import math
import unittest
from unittest.mock import Mock

from pymtiger import LivePlot
from pymtiger.scope import spectrogram_html


def direct_dft(values):
    n = len(values)
    return [sum(v * cmath.exp(-1j * math.tau * k * j / n)
                for j, v in enumerate(values)) for k in range(n // 2 + 1)]


class SpectrogramTests(unittest.TestCase):
    def check_transform(self, transform):
        plot = LivePlot("A", "V", -10, 10, capacity=32)
        plot.extend([None] * 8)
        plot.extend(3 + (-1)**i + 2 * math.sin(math.tau * 4.25 * i / 32)
                    for i in range(32))
        for window in ("rectangular", "hann"):
            for detrend in (True, False):
                with self.subTest(window=window, detrend=detrend):
                    args = dict(window=window, detrend=detrend)
                    expected = plot.spectrum(320, **args)
                    actual = plot.spectrum(320, rfft=transform, **args)
                    self.assertEqual(len(actual), 17)
                    for (hz, amplitude), (f, a) in zip(actual, expected):
                        self.assertEqual(hz, f)
                        self.assertAlmostEqual(amplitude, a, places=11)
        actual = plot.spectral_peak(320, interpolate=True, rfft=transform)
        for value, expected in zip(actual, plot.spectral_peak(320, interpolate=True)):
            self.assertAlmostEqual(value, expected, places=10)

    def test_direct_dft_matches_builtin_fft(self):
        self.check_transform(direct_dft)

    def test_spectrogram_skips_gaps_before_external_fft(self):
        plot = LivePlot("A", "V", -5, 5, capacity=16)
        plot.extend([0] * 8 + [None] * 8 + [3, 1] * 4)
        transform = Mock(side_effect=direct_dft)
        frames = list(plot.spectrogram(16, size=8, window="rectangular",
                                       detrend=False, rfft=transform))
        self.assertEqual(frames[:2], [(8, None), (12, None)])
        self.assertEqual(frames[2][0], 16)
        transform.assert_called_once_with([3, 1] * 4)
        for actual, expected in zip(frames[2][1], [2, 0, 0, 0, 1]):
            self.assertAlmostEqual(actual, expected)

    def test_invalid_external_coefficients_preserve_selection(self):
        plot = LivePlot("A", "V", -5, 5)
        plot.extend([1, 2, 3, 4, 5])
        plot.focus_samples(4, 3)
        for values in ([1, 2], [0, 0, math.nan], [math.inf, 0, 0]):
            with self.subTest(values=values), self.assertRaisesRegex(ValueError, "rfft"):
                plot.spectrum(10, rfft=lambda data: values)
        self.assertEqual(plot.interval(), (1, 5))
        self.assertEqual(plot.view.cursor, 3)
        self.assertEqual(plot.spectrum(1e308)[-1][0], 5e307)

    def test_numpy_fft_optional(self):
        try:
            from numpy.fft import rfft
        except ModuleNotFoundError as exc:
            if exc.name != "numpy":
                raise
            self.skipTest("NumPy opcional")
        self.check_transform(rfft)

    def test_scipy_fft_optional(self):
        try:
            from scipy.fft import rfft
        except ModuleNotFoundError as exc:
            if exc.name != "scipy":
                raise
            self.skipTest("SciPy opcional")
        self.check_transform(rfft)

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
