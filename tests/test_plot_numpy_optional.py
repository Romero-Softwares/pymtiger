import unittest

from pymtiger import LivePlot


class OptionalNumpyPlotTests(unittest.TestCase):
    def test_vectorized_index_and_gaps_after_wrapping_a_full_batch(self):
        try:
            import numpy as np
        except ModuleNotFoundError as exc:
            if exc.name != "numpy":
                raise
            self.skipTest("NumPy opcional")

        plot = LivePlot("A", "V", 0, 16384, capacity=16384)
        plot.extend(np.zeros(16384, dtype=np.float64))
        values = np.arange(16384, dtype=np.float64)
        values[:64] = np.nan
        values[-1] = np.inf
        plot.extend(values)
        self.assertEqual(plot.interval(), (16384, 32768))
        self.assertEqual(plot.extrema_points(), ((16448, 64.0), (32766, 16382.0)))
        self.assertEqual(plot.statistics()["missing"], 65)
        self.assertTrue(np.isinf(values[-1]))

    def test_float64_array_matches_scalar_push_after_ring_wrap(self):
        try:
            import numpy as np
        except ImportError:
            self.skipTest("NumPy opcional")

        values = np.arange(130, dtype=np.float64) / 7.0
        values[63] = np.nan
        values[127] = np.inf
        batched = LivePlot("A", "V", 0, 20, capacity=8)
        scalar = LivePlot("A", "V", 0, 20, capacity=8)

        batched.extend(values)
        for value in values:
            scalar.push(value)

        self.assertEqual(batched.interval(), scalar.interval())
        start, stop = batched.interval()
        self.assertEqual([batched.sample(i) for i in range(start, stop)],
                         [scalar.sample(i) for i in range(start, stop)])
        self.assertEqual(batched.sample(126), values[126])
        self.assertIsNone(batched.sample(127))


if __name__ == "__main__":
    unittest.main()
