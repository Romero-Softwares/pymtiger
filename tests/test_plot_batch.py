import unittest
from array import array

from pymtiger import LivePlot


class BatchTests(unittest.TestCase):
    def test_large_batches_match_push(self):
        try:
            import numpy
        except ImportError:
            self.skipTest("NumPy opcional")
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
