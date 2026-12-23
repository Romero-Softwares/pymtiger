import unittest

from pymtiger import AnalyzedTelemetry, Inbox, LivePlot, Sample, SampleArchive, Telemetry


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

    def test_recover_overflow_from_archive_without_replaying_into_live_alarm(self):
        live = LivePlot("Atual", "V", 0, 10, capacity=4)
        signal = Telemetry("Sensor", "V", 0, 10, alarm=8, plot=live, clock=lambda: 12)
        queue = Inbox(signal, capacity=2)
        samples = [Sample(2, 1, "a"), Sample(3, 9, "a", "uncertain"),
                   Sample(5, 6, "a"), Sample(6, 10, "a", "bad"),
                   Sample(11, 7, "a"), Sample(12, 9, "a")]
        self.assertEqual(self.db.collect(samples, {"a": queue}), 6)
        self.assertEqual((queue.dropped, queue.drain()), (4, 2))
        self.assertTrue(signal.acknowledge())
        original = (queue.stats(), signal.latest, tuple(signal.events), live.csv())

        history = LivePlot("Histórico", "V", 0, 10, capacity=8)
        rows = self.db.read("a", start=2, end=13)
        history.extend(s.value if s.quality == "good" else None for s in rows)

        self.assertEqual(history.csv().splitlines()[1:],
                         ["0,1.0", "1,", "2,6.0", "3,", "4,7.0", "5,9.0"])
        self.assertEqual(live.csv().splitlines()[1:], ["0,7.0", "1,9.0"])
        self.assertEqual(original, (queue.stats(), signal.latest, tuple(signal.events), live.csv()))
        self.assertEqual((signal.state, signal.acknowledged), ("Alarme", True))

    def test_plot_receives_quality_gaps_while_archive_keeps_original_values(self):
        plot = LivePlot("Pressão", "bar", 0, 10, capacity=8)
        signal = AnalyzedTelemetry("Pressão", "bar", 0, 10, plot=plot,
                                   clock=lambda: 10, ttl=5, capacity=2)
        queue = Inbox(signal)
        batch = [Sample(4, 9, "a"), Sample(6, 2, "a"), Sample(7, 7, "a", "bad"),
                 Sample(8, 8, "a", "uncertain"), Sample(9, None, "a"), Sample(10, 3, "a")]
        self.assertEqual(self.db.collect(batch, {"a": queue}), 6)
        self.assertEqual(self.db.collect(batch, {"a": queue}), 0)
        self.assertEqual(plot.count, 0)
        self.assertEqual(queue.drain(), 6)
        self.assertEqual(list(self.db.read("a")), batch)
        self.assertEqual(plot.csv().splitlines()[1:], ["0,", "1,2.0", "2,", "3,", "4,", "5,3.0"])
        self.assertEqual(list(signal.history), [None, 3])
        self.assertEqual(signal.smoothed.value, 3)
        self.assertEqual(signal.stats.count, 2)

    def test_plot_expiry_once_then_reconnect_after_rejected_samples(self):
        now = 10
        plot = LivePlot("A", "V", 0, 10, capacity=4)
        signal = Telemetry("A", "V", 0, 10, clock=lambda: now, ttl=3, alarm=9, plot=plot)
        queue = Inbox(signal)
        for stamp in (7, 8, 10, 10, 9, 11):
            queue.put(Sample(stamp, 9))
        self.assertEqual(queue.drain(), 3)
        self.assertEqual(queue.stats().rejected, 3)
        self.assertTrue(signal.acknowledge())
        self.assertEqual(plot.count, 3)
        now += 3
        self.assertFalse(signal.acknowledge())
        queue.drain()
        queue.drain()
        self.assertEqual(plot.count, 4)
        self.assertTrue(signal.push(4))
        self.assertEqual(signal.state, "Normal")
        self.assertEqual(plot.csv().splitlines()[1:], ["1,9.0", "2,9.0", "3,", "4,4.0"])

    def test_plot_destination_is_validated_before_acquisition(self):
        with self.assertRaises(TypeError):
            Telemetry("A", "V", 0, 10, plot=object())
