import unittest
from io import StringIO
from math import copysign

from pymtiger import LivePlot


class SessionStreamTests(unittest.TestCase):
    def test_empty_shared_selection_exports_headers_only(self):
        a = LivePlot("A", "V", 0, 5, capacity=4)
        b = LivePlot("B", "V", 0, 5, capacity=4, view=a.view)
        bounds = a.view.bounds

        self.assertEqual(a.selection_session_csv([b]),
                         ("index,value\r\n", "index,value\r\n"))
        self.assertEqual(a.view.bounds, bounds)

    def test_write_session_emits_each_sample_to_the_open_stream(self):
        class ObservedPlot(LivePlot):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                self.read_indices = []

            def sample(self, index):
                self.read_indices.append(index)
                return super().sample(index)

        class ObservedStream:
            def __init__(self, plot):
                self.plot = plot
                self.parts = []
                self.reads_at_write = []

            def write(self, value):
                self.parts.append(value)
                self.reads_at_write.append(len(self.plot.read_indices))
                return len(value)

        plot = ObservedPlot("A", "V", 0, 5, capacity=4)
        plot.extend([1, None, 3])
        stream = ObservedStream(plot)

        self.assertEqual(LivePlot.write_session([(plot, stream)]), (0, 3))
        self.assertEqual(stream.reads_at_write, [0, 1, 2, 3])
        self.assertEqual(plot.read_indices, [0, 1, 2])
        self.assertEqual("".join(stream.parts),
                         "index,value\r\n0,1.0\r\n1,\r\n2,3.0\r\n")

    def test_session_csv_round_trip_preserves_signed_zero_and_float_precision(self):
        values = (-0.0, 5e-324, 1.2345678901234567)
        source = [LivePlot(name, "V", -2, 2, capacity=8) for name in "AB"]
        for plot in source:
            plot.extend(values)

        files = LivePlot.session_csv(source, index_offset=40)
        restored = [LivePlot(name, "V", -2, 2, capacity=8) for name in "AB"]
        streams = [StringIO(data) for data in files]
        batches = list(LivePlot.replay_session(
            list(zip(restored, streams)), batch_size=2))

        self.assertEqual(batches, [(40, 0, 2), (42, 2, 1)])
        for plot in restored:
            self.assertEqual(tuple(plot.sample(i) for i in range(3)), values)
            self.assertEqual(copysign(1.0, plot.sample(0)), -1.0)


if __name__ == "__main__":
    unittest.main()
