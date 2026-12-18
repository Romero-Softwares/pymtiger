import unittest

from pymtiger import AnalyzedTelemetry, Inbox, Sample, SampleArchive


class CollectTest(unittest.TestCase):
    def setUp(self):
        self.db = SampleArchive(":memory:")
        self.addCleanup(self.db.close)
        self.queues = {key: Inbox(AnalyzedTelemetry(key, "", 0, 10, clock=lambda: 2), capacity=1)
                       for key in ("a", "b")}

    def test_routing_and_duplicate(self):
        batch = [Sample(1, 2, "a"), Sample(1, 3, "b")]
        self.assertEqual(self.db.collect(batch, self.queues), 2)
        self.assertEqual(self.db.collect(batch, self.queues), 0)
        for item in batch:
            queue = self.queues[item.source]
            self.assertEqual(queue.dropped, 0)
            self.assertEqual(queue.drain(), 1)
            self.assertEqual(queue.signal.latest, item)

    def test_unknown_source_rolls_back(self):
        with self.assertRaises(KeyError):
            self.db.collect([Sample(1, 2, "a"), Sample(1, 3, "x")], self.queues)
        self.assertEqual(self.db.sources(), [])
        self.assertEqual(self.queues["a"].drain(), 0)

    def test_overflow_keeps_history(self):
        batch = [Sample(1, 2, "a"), Sample(2, 4, "a")]
        self.db.collect(iter(batch), self.queues)
        self.assertEqual(list(self.db.read("a")), batch)
        self.assertEqual(self.queues["a"].dropped, 1)
