import unittest
from array import array

from pymtiger import LivePlot


class BatchTests(unittest.TestCase):
    def test_missing_sentinel_preserves_positions_without_equality(self):
        class Missing:
            def __eq__(self, other):
                raise AssertionError("sentinela comparada por igualdade")

            def __bool__(self):
                raise AssertionError("sentinela usada como condição")

        missing = Missing()
        for capacity in (4, 128):
            with self.subTest(capacity=capacity):
                plot = LivePlot("A", "V", -5, 5, capacity=capacity)
                plot.extend(iter([missing] * capacity + [1, missing]), missing=missing)
                plot.extend([None, -2, float("inf"), missing], missing=missing)
                plot.view.select(capacity, capacity + 6)
                expected = [1, None, None, -2, None, None][-capacity:]
                self.assertEqual([plot.sample(i) for i in range(*plot.interval())], expected)
                self.assertEqual(plot.extrema_points()[0], (capacity + 3, -2))
                self.assertEqual(plot.csv().splitlines()[-1], f"{capacity + 5},")

    def test_nullable_pandas_series_optional(self):
        try:
            import pandas as pd
        except ModuleNotFoundError as exc:
            if exc.name != "pandas":
                raise
            self.skipTest("Pandas opcional")
        plot = LivePlot("A", "V", 0, 10, capacity=4)
        for dtype in ("Int64", "Float64"):
            series = pd.Series([0, 1, pd.NA, 3, 4], dtype=dtype, index=[4, 3, 2, 1, 0])
            plot.extend(series, missing=pd.NA)
            self.assertEqual([plot.sample(i) for i in range(*plot.interval())],
                             [1.0, None, 3.0, 4.0])
        self.assertEqual(plot.csv().splitlines()[1:], ["6,1.0", "7,", "8,3.0", "9,4.0"])

    def test_large_batches_match_push(self):
        values = array("d", (i % 17 for i in range(32768)))
        values[64:128] = array("d", [float("nan")]) * 64
        values[600] = float("inf")
        fast, slow = [LivePlot("A", "V", 0, 17, capacity=32768) for _ in range(2)]
        for plot in (fast, slow):
            plot.push(5)
        for batch in (values, values[:20001]):
            fast.extend(batch)
            for value in batch:
                slow.push(value)
            for width in (1, 512, 4096):
                self.assertEqual(list(fast.envelope(width)), list(slow.envelope(width)))
