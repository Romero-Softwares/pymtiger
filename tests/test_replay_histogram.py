from io import StringIO
import unittest

from pymtiger import LivePlot


class ReplayHistogramTests(unittest.TestCase):
    def setUp(self):
        self.a = LivePlot("A", "V", 0, 10, capacity=8)
        self.b = LivePlot("B", "V", 0, 10, capacity=4, view=self.a.view)
        data = StringIO("index,A,B\n10,2,1\n11,7,1\n12,0,1\n13,4,1\n"
                        "40,,1\n41,5,1\n42,10,\n43,11,1\n44,-1,1\n45,2,1\n")
        self.batches = list(LivePlot.replay_table(
            {"A": self.a, "B": self.b}, data, batch_size=3, allow_gaps=True))

    def test_original_indices_after_wrap_and_discontinuity(self):
        a = self.a
        a.view.select(3, 6)
        a.view.probe(4)
        self.assertEqual(a.replay_histogram(iter(self.batches), 10, 46, 2), (3, 2))
        self.assertEqual(a.replay_histogram(self.batches, 13, 42, 2), (1, 1))
        self.assertEqual(a.replay_histogram(self.batches, 14, 41, 2), (0, 0))
        self.assertEqual(a.replay_histogram(self.batches, 12, 46, 2, visible_only=True),
                         (1, 1))
        self.assertEqual((a.view.bounds, a.view.cursor), ((3, 6), 4))

    def test_common_history_tracks_eviction_but_keeps_peer_gaps(self):
        a, b = self.a, self.b
        self.assertEqual(a.replay_histogram(self.batches, 10, 46, 2, common_with=iter([b])),
                         (1, 1))
        b.push(1)
        self.assertEqual(a.replay_histogram(self.batches, 10, 46, 2, common_with=[b]),
                         (1, 0))

    def test_csv_for_shared_visible_interval_and_empty_interval(self):
        self.a.view.select(5, 9)
        options = dict(common_with=[self.b], visible_only=True)
        text = self.a.replay_histogram_csv(self.batches, 10, 46, 2, **options)
        self.assertEqual(text.splitlines(), ["low,high,count", "0,5.0,0", "5.0,10,1"])
        out = StringIO(newline="")
        self.a.write_replay_histogram_csv(out, iter(self.batches), 10, 46, 2,
                                          header=False, **options)
        self.assertEqual(out.getvalue().splitlines(), text.splitlines()[1:])
        self.assertEqual(self.a.replay_histogram_csv([], 12, 12, 2).splitlines(),
                         ["low,high,count", "0,5.0,0", "5.0,10,0"])

    def test_invalid_replay_never_writes_a_partial_histogram(self):
        out = StringIO()
        with self.assertRaises(ValueError):
            self.a.write_replay_histogram_csv(out, iter([*self.batches, (45, 9, 1)]), 10, 46)
        self.assertEqual(out.getvalue(), "")
        with self.assertRaises(ValueError):
            self.a.replay_histogram(self.batches, 42, 41)
        with self.assertRaises(ValueError):
            self.a.replay_histogram(self.batches, 10, 46, bins=0)
        with self.assertRaises(ValueError):
            self.a.replay_histogram(self.batches, 10, 46, common_with=[LivePlot("C", "V", 0, 10)])
