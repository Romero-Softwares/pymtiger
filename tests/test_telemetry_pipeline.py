import asyncio
import unittest

from pymtiger import LivePlot
from tools.carga_async import medir


class PipelineTests(unittest.TestCase):
    def test_async_fifo(self):
        report = asyncio.run(medir(1))
        self.assertTrue(report["aprovado"], report)
        self.assertEqual(report["delivered"], 1000)
        self.assertGreaterEqual(report["segundos"], 1)
        for metric in ("atraso_fonte", "latencia_fila"):
            self.assertLessEqual(report[metric + "_p95_ms"], report[metric + "_max_ms"])

    def test_invalid_duration(self):
        for duration in (0, -1, True, 1.5):
            with self.assertRaises(ValueError):
                asyncio.run(medir(duration))

    def test_list_batches_across_ring(self):
        fast, slow = [LivePlot("A", "V", 0, 30, capacity=512) for _ in range(2)]
        for batch in ([1], list(range(128)), tuple(range(317)),
                      [None, 1] * 80, [float("inf"), 0, 2.5] * 6001):
            fast.extend(batch)
            for value in batch:
                slow.push(value)
            self.assertEqual(fast.count, slow.count)
            self.assertEqual(fast.signal.history, slow.signal.history)
            for width in (1, 7, 32, 128, 512):
                self.assertEqual(list(fast.envelope(width)), list(slow.envelope(width)))
