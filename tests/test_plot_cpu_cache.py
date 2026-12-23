import csv
import unittest
from fractions import Fraction
from io import StringIO

from pymtiger import Dashboard, LivePlot
from pymtiger.qt import Window


class CpuCacheTests(unittest.TestCase):
    def test_translated_curve_bounds_follow_gaps_scroll_and_scale(self):
        from pymtiger.drawing import Drawing

        plot = LivePlot("A", "V", -1, 1, capacity=128)
        plot.extend([0] * 9 + [2, -2] + [0] * 14 + [None, .2, -.3, None] + [.5] * 35)
        for auto in (False, True):
            plot.auto_y = auto
            drawing = Drawing(360, 240)
            for segment in plot._curve(*plot.interval())[1]:
                drawing.line(segment, "#ffffff")
            for dy in (-107.5, 52):
                lines = list(drawing.flattened(17, dy))
                self.assertEqual(len(lines), 3)
                for source, cmd in zip(drawing.commands, lines):
                    points = cmd.args[0]
                    self.assertEqual(points, tuple((x + 17, y + dy) for x, y in source.args[0]))
                    if len(points) > 2:
                        ys = [y for _, y in points]
                        self.assertEqual(points.y_bounds, (min(ys), max(ys)))
                    self.assertIsNone(source.args[0].y_bounds)

    def test_fixed_projection_matches_signal_at_scale_edges_after_pan_and_zoom(self):
        from math import nextafter, inf

        for low, high in ((-2, 2), (-1.5e308, 1.7e308), (0., 5e-324), (.1, .9)):
            plot = LivePlot("A", "V", low, high, capacity=32)
            plot.extend([nextafter(low, -inf), low, nextafter(low, high), None,
                         nextafter(high, low), high, nextafter(high, inf), .5] * 4)
            for width, center in ((32, 16), (12, 10), (12, 15), (32, 16)):
                a, b = plot.focus_samples(width, center)
                segments = plot._curve(a, b)[1]
                self.assertEqual([pt for line in segments for pt in line], [
                    (20 + 320 * (i - a) / (b - a - 1), 196 - 136 * plot.signal.ratio(value))
                    for i in range(a, b) if (value := plot.sample(i)) is not None])

    def test_custom_projection_keeps_its_own_scale(self):
        plot = LivePlot("A", "V", 0, 10)
        plot.signal.ratio = lambda value: .25
        plot.extend([1, 9])
        self.assertEqual([y for _, y in plot._curve(0, 2)[1][0]], [162, 162])

    def test_fractional_csv_neighbors_after_zoom_pan(self):
        from math import inf, nextafter

        for low, high in [(0.1, 801.3), (-1.2e308, 0.3), (-0.7, -0.01)]:
            plot = LivePlot("A", "V", low, high, capacity=256)
            edges = [float((Fraction(low)*(80-i) + Fraction(high)*i)/80)
                     for i in range(81)]
            plot.extend([low])
            for edge in edges[1:-1]:
                plot.extend([nextafter(edge, -inf), edge, nextafter(edge, inf)])
            plot.view.select(0, 474)
            plot.view.zoom(2, center=0)
            plot.view.pan(1)
            rows = plot.selection_histogram_csv(80).splitlines()[1:]
            self.assertEqual([tuple(map(float, row.split(","))) for row in rows],
                             list(zip(edges, edges[1:], [1] + [3]*78 + [2])))

    def test_positive_integer_edges_after_pan(self):
        plot = LivePlot("A", "V", 1, 801, capacity=128)
        plot.extend([801] + list(range(1, 801, 10)))
        plot.view.select(0, 80)
        plot.view.pan(1)
        self.assertEqual(plot.selection_histogram(80), (1,) * 80)

    def test_selection_csv_after_scale_eviction(self):
        from pymtiger.widgets import Histogram

        plot = LivePlot("A", "V", -7, 18, capacity=4)
        plot.extend([1, 2, -7, None])
        plot.view.select(0, 6)
        plot.view.zoom(2, center=0)
        plot.extend([0, 18])
        plot.view.pan(3)
        before = plot.selection_histogram_csv(80)
        cuts = Histogram(plot.signal, bins=80)._cuts()
        for high in range(100, 164):
            Histogram._scale_cuts(0, high, 80)
        out = StringIO(newline="")
        plot.write_selection_histogram_csv(out, 80)
        self.assertIsNot(cuts, Histogram(plot.signal, bins=80)._cuts())
        self.assertEqual(out.getvalue(), before)
        counts = [int(row.split(",")[2]) for row in before.splitlines()[1:]]
        self.assertEqual(counts, [int(i in (22, 79)) for i in range(80)])

        plot.extend([-7, 18])
        for delta, occupied in [(-1, (22,)), (-1, ()), (3, (0, 22, 79))]:
            plot.view.pan(delta)
            rows = plot.selection_histogram_csv(80).splitlines()[1:]
            self.assertEqual([int(row.split(",")[2]) for row in rows],
                             [int(i in occupied) for i in range(80)])

    def test_histogram_reuses_only_scale_cuts(self):
        from pymtiger.widgets import Histogram
        signal = LivePlot("A", "V", -7, 18).signal
        h = Histogram(signal, bins=25)
        self.assertIs(h._cuts(), Histogram(signal, bins=25)._cuts())
        self.assertEqual(h.counts(values=[0])[7], 1)
        self.assertEqual(h.counts(values=[-1])[7], 0)
        self.assertEqual(Histogram(signal, bins=2)._cuts(), (5.5,))
        for low, high, cut in [(-8, 18, 5), (-7, 19, 6)]:
            other = LivePlot("B", "V", low, high)
            self.assertEqual(Histogram(other.signal, bins=2)._cuts(), (cut,))

    def test_zero_cut_after_pan(self):
        plot = LivePlot("A", "V", -7, 18, capacity=4)
        plot.extend([18, -5e-324, 0, 5e-324])
        plot.view.select(0, 6)
        plot.view.zoom(2, center=0)
        plot.view.pan(1)
        self.assertEqual(plot.selection_histogram(25)[6:8], (1, 2))

    def test_shared_asymmetric_cuts_after_pan(self):
        low, high = -1.2e308, 8e307
        a = LivePlot("A", "V", low, high, capacity=128)
        b = LivePlot("B", "V", low, high, capacity=256, view=a.view)
        edges = [float((Fraction(low) * (80-i) + Fraction(high) * i) / 80)
                 for i in range(81)]
        a.extend([high] * 200 + edges)
        b.extend([low] * 200 + edges[::-1])
        a.view.select(152, 154)
        a.view.zoom(2, center=152)
        for i in range(-1, 81):
            if i >= 0:
                a.view.pan(48 if i == 0 else 1)
            for plot, index in ((a, i), (b, 80-i)):
                expected = [0] * 80
                if i >= 0:
                    expected[min(index, 79)] = 1
                with self.subTest(i=i, index=index):
                    self.assertEqual(plot.selection_histogram(80, common_with=(a, b)),
                                     tuple(expected))

    def test_negative_histogram_edges_after_pan(self):
        plot = LivePlot("A", "V", -81, -1, capacity=256)
        plot.extend([None] * 82 + list(range(-81, 0)))
        plot.view.select(0, 164)
        plot.view.zoom(2, center=41)
        plot.view.pan(62)
        self.assertEqual(plot.view.bounds, (82, 164))
        rows = plot.selection_histogram_csv(80).splitlines()[1:]
        self.assertEqual([tuple(map(float, row.split(","))) for row in rows],
                         [(i, i + 1, 1 + (i == -2)) for i in range(-81, -1)])

    def test_histogram_finite_edges_across_float_range(self):
        plot = LivePlot("A", "V", -1e308, 1e308, capacity=8)
        plot.extend([None, None, -1e308, -5e307, 0, 5e307, 1e308])
        plot.view.select(0, 10)
        plot.view.zoom(2, center=0)
        plot.view.pan(2)
        self.assertEqual(plot.selection_histogram(4), (1, 1, 1, 2))
        rows = plot.selection_histogram_csv(4).splitlines()[1:]
        self.assertEqual([float(row.split(",")[1]) for row in rows],
                         [-5e307, 0, 5e307, 1e308])

    def test_asymmetric_histogram_after_wrap(self):
        low, high = -1.2e308, 8e307
        plot = LivePlot("A", "V", low, high, capacity=128)
        plot.extend([high] * 80)
        plot.extend([(i - 47.5) * 2.5e306 for i in range(80)])
        plot.view.select(0, 160)
        plot.view.zoom(2, center=0)
        plot.view.pan(80)
        self.assertEqual(plot.selection_histogram(80), (1,) * 80)
        rows = plot.selection_histogram_csv(80).splitlines()[1:]
        for i, row in enumerate(rows, 1):
            expected = float((Fraction(low) * (80 - i) + Fraction(high) * i) / 80)
            self.assertEqual(float(row.split(",")[1]), expected)

    def test_negative_histogram_neighbors_after_pan(self):
        from math import inf, nextafter

        plot = LivePlot("A", "V", -81, -1, capacity=256)
        for edge in range(-81, 0):
            plot.extend([nextafter(edge, -inf), edge, nextafter(edge, inf)])
        plot.view.select(0, 6)
        plot.view.zoom(2, center=0)
        for index in range(81):
            if index:
                plot.view.pan(3)
            expected = [0] * 80
            if index:
                expected[index - 1] = 1
            if index < 80:
                expected[index] = 2
            else:
                expected[-1] += 1  # Inclusive upper bound.
            with self.subTest(edge=index - 81):
                self.assertEqual(plot.selection_histogram(80), tuple(expected))

    def test_histogram_csv_zoom_pan_after_wrap(self):
        a = LivePlot("A", "V", 0, 10, capacity=4)
        a.extend([3, 4, 0, None])
        a.view.select(0, 6)
        a.view.zoom(2, center=2)
        a.extend([5, 10])
        for delta, occupied in [(0, [0]), (1, [0, 40]), (1, [40, 79]), (-4, [])]:
            a.view.pan(delta)
            for bins in (1, 80):
                with self.subTest(bounds=a.view.bounds, bins=bins):
                    out = StringIO(newline="")
                    a.write_selection_histogram_csv(out, bins)
                    self.assertEqual(out.getvalue(), a.selection_histogram_csv(bins))
                    rows = out.getvalue().splitlines()[1:]
                    expected = [len(occupied)] if bins == 1 else [
                        int(i in occupied) for i in range(80)]
                    self.assertEqual([int(row.split(",")[2]) for row in rows], expected)

    def test_histogram_validation_before_writing(self):
        a = LivePlot("A", "V", 0, 10)
        other = LivePlot("B", "V", 0, 10)
        for bins, channels in [(0, []), (81, []), (True, []), (2, [other])]:
            with self.subTest(bins=bins):
                out = StringIO(newline="")
                out.write("anterior\n")
                with self.assertRaises(ValueError):
                    a.write_selection_histogram_csv(out, bins, common_with=channels)
                self.assertEqual(out.getvalue(), "anterior\n")

    def test_histogram_csv_empty_overlap_and_inclusive_max(self):
        a = LivePlot("A", "V", 0, 10)
        b = LivePlot("B", "V", 0, 10, view=a.view)
        a.extend([0, 5, None, 10])
        a.view.select(0, 3)

        def rows():
            lines = a.selection_histogram_csv(2, common_with=iter([a, b])).splitlines()
            out = StringIO(newline="")
            a.write_selection_histogram_csv(out, 2, common_with=[b])
            a.write_selection_histogram_csv(out, 2, common_with=[b], header=False)
            self.assertEqual(out.getvalue().splitlines(), lines + lines[1:])
            self.assertEqual(lines[0], "low,high,count")
            return [tuple(map(float, line.split(","))) for line in lines[1:]]

        self.assertEqual(rows(), [(0, 5, 0), (5, 10, 0)])
        b.extend([1, 2, 3])
        self.assertEqual(rows(), [(0, 5, 1), (5, 10, 1)])
        b.push(4)
        self.assertEqual(rows(), [(0, 5, 1), (5, 10, 1)])
        a.view.select(0, 4)
        self.assertEqual(rows(), [(0, 5, 1), (5, 10, 2)])

    def test_measurement_malformed_batch(self):
        plot = LivePlot("A", "V", 0, 10)
        for batch in (None, 3, (), (1, 2), (1, 2, 3, 4)):
            with self.subTest(batch=batch), self.assertRaisesRegex(ValueError, "origem"):
                plot.view.measurement_csv({"A": plot}, 1, 2, batches=[batch])

    def test_measurement_after_multiple_wraps(self):
        for size in (1, 4, 16):
            with self.subTest(batch_size=size):
                a = LivePlot("A", "V", 0, 30, capacity=4)
                b = LivePlot("B", "V", 0, 40, capacity=8, view=a.view)
                channels = {"A": a, "B": b}
                data = "index,A,B\n" + "".join(
                    f"{92+i},{i},{2*i}\n" for i in range(21))
                batches = list(LivePlot.replay_table(channels, StringIO(data), batch_size=size))

                def measure(start, end):
                    return a.view.measurement_csv(
                        channels, start, end, batches=batches).splitlines()[1:]

                self.assertEqual(measure(108, 112), [
                    "A,108,expired,,112,value,20.0,",
                    "B,108,value,32.0,112,value,40.0,8.0"])
                self.assertEqual(measure(112, 110), [
                    "A,112,value,20.0,110,value,18.0,-2.0",
                    "B,112,value,40.0,110,value,36.0,-4.0"])

    def test_measurement_readings(self):
        a = LivePlot("A", "V", 0, 10)
        a.extend([1, None, 7])
        a.view.cursor = 1
        read = a.view.measurement_readings
        self.assertEqual(read({"A": a}, 2, 0),
                         {"A": (("value", 7.0), ("value", 1.0), -6.0)})
        self.assertEqual(read({"A": a}, 1, 3),
                         {"A": (("gap", None), ("unavailable", None), None)})
        self.assertEqual(a.view.cursor, 1)

    def test_measurement_gap_at_retention_boundary(self):
        a = LivePlot("A", "V", 0, 10, capacity=2)
        b = LivePlot("B", "V", 0, 10, capacity=4, view=a.view)
        channels = {"A": a, "B": b}
        for plot in channels.values():
            plot.extend([0, 1, 2, None, 4])
        rows = a.view.measurement_csv(channels, 3, 4)
        self.assertEqual(rows.splitlines()[1:], [
            "A,3,gap,,4,value,4.0,", "B,3,gap,,4,value,4.0,"])
        for plot in channels.values():
            plot.extend([5])
        rows = a.view.measurement_csv(channels, 3, 4)
        self.assertEqual(rows.splitlines()[1:], [
            "A,3,expired,,4,value,4.0,", "B,3,gap,,4,value,4.0,"])
        a.view.cursor = 3
        self.assertEqual(a.view.cursor_csv(channels).splitlines()[1:], [
            "3,A,expired,", "3,B,gap,"])
        for plot in channels.values():
            plot.extend([6, 7])
        self.assertEqual(a.view.cursor_csv(channels).splitlines()[1:], [
            "3,A,expired,", "3,B,expired,"])
        self.assertEqual(a.view.measurement_csv(channels, 3, 4).splitlines()[1:], [
            "A,3,expired,,4,expired,,", "B,3,expired,,4,value,4.0,"])
        self.assertEqual(a.view.cursor, 3)

    def test_measurement_eviction_across_parts(self):
        a = LivePlot("A", "V", 0, 10, capacity=2)
        b = LivePlot("B", "V", 0, 10, capacity=4, view=a.view)
        channels = {"A": a, "B": b}
        parts = [("first", StringIO("index,A,B\n100,1,2\n101,2,3\n")),
                 ("last", StringIO("index,A,B\n110,7,8\n111,9,6\n"))]
        replay = LivePlot.replay_table_parts(channels, parts, allow_gaps=True)
        rows = a.view.measurement_csv(channels, 101, 110, batches=replay)
        self.assertEqual(rows.splitlines()[1:], [
            "A,101,expired,,110,value,7.0,",
            "B,101,value,3.0,110,value,8.0,5.0"])

    def test_zoom_survives_whole_part_eviction(self):
        plot = LivePlot("A", "V", 0, 10, capacity=4)
        channels = {"A": plot}
        parts = [("first", StringIO("index,A\n100,1\n101,2\n")),
                 ("last", StringIO("index,A\n110,7\n111,9\n"))]
        batches = list(LivePlot.replay_table_parts(channels, parts, allow_gaps=True))
        view = plot.view
        view.select(0, 4)
        view.zoom(2, center=view.probe_original(110, batches))

        def visible():
            output = StringIO()
            LivePlot.write_replay_table(channels, output, batches, 100, 114, visible_only=True)
            return output.getvalue().splitlines()

        self.assertEqual(visible(), ["index,A", "101,2.0", "110,7.0"])
        batches.extend(LivePlot.replay_table(channels, StringIO("index,A\n112,4\n113,5\n")))
        self.assertEqual(visible(), ["index,A", "110,7.0"])
        self.assertEqual(view.cursor, 2)
        for delta, rows, expected in [
            (-1, [], (None, None, None)),
            (3, ["111,9.0", "112,4.0"], (6.5, 112, 111)),
            (-2, ["110,7.0"], (7.0, 110, 110)),
        ]:
            view.pan(delta)
            self.assertEqual(visible(), ["index,A", *rows])
            self.assertEqual(view.cursor, 2)
            stats = LivePlot.replay_table_stats(
                channels, batches, 100, 114, visible_only=True, include_indices=True)["A"]
            self.assertEqual(stats["count"], len(rows))
            self.assertEqual((stats["mean"], stats["min_index"], stats["max_index"]), expected)

    def test_zoom_pan_with_unequal_retention(self):
        a = LivePlot("A", "V", 0, 10, capacity=4)
        b = LivePlot("B", "V", 0, 10, capacity=8, view=a.view)
        channels = {"A": a, "B": b}
        parts = [("first", StringIO("index,A,B\n100,1,2\n101,2,3\n")),
                 ("last", StringIO("index,A,B\n110,7,8\n111,9,6\n"))]
        batches = list(LivePlot.replay_table_parts(channels, parts, allow_gaps=True))
        a.view.select(0, 4)
        a.view.zoom(2, center=a.view.probe_original(110, batches))
        batches.extend(LivePlot.replay_table(
            channels, StringIO("index,A,B\n112,4,5\n113,5,2\n114,3,1\n")))
        for delta, rows in [(-1, []), (3, ["111,9.0,6.0", "112,4.0,5.0"]), (-2, [])]:
            a.view.pan(delta)
            for channel in channels.values():
                csv = channel.selection_histogram_csv(1, common_with=channels.values())
                self.assertEqual(int(csv.splitlines()[1].split(",")[2]), len(rows))
            output = StringIO()
            LivePlot.write_replay_table(channels, output, batches, 100, 114, visible_only=True)
            self.assertEqual(output.getvalue().splitlines(), ["index,A,B", *rows])
            stats = LivePlot.replay_table_stats(channels, batches, 100, 115, visible_only=True)
            for name in channels:
                self.assertEqual(stats[name]["count"], len(rows))
            self.assertEqual((stats["A"]["mean"], stats["B"]["mean"]),
                             (6.5, 5.5) if rows else (None, None))
            reverse = LivePlot.replay_table_stats(
                {"B": b, "A": a}, batches, 100, 115, visible_only=True, include_indices=True)
            for name in channels:
                self.assertEqual((reverse[name]["min_index"], reverse[name]["max_index"]),
                                 (112, 111) if rows else (None, None))
        solo = LivePlot.replay_table_stats({"B": b}, batches, 100, 115, visible_only=True)
        self.assertEqual((solo["B"]["count"], solo["B"]["mean"]), (2, 5.5))
        self.assertEqual(b.view.measurement_csv(channels, 110, 111, batches=batches).splitlines()[1:], [
            "A,110,expired,,111,value,9.0,",
            "B,110,value,8.0,111,value,6.0,-2.0"])
        a.view.pan(4)
        ordered = {"B": b, "A": a}
        output = StringIO()
        LivePlot.write_replay_table(ordered, output, batches, 100, 115, visible_only=True)
        self.assertEqual(output.getvalue().splitlines(), [
            "index,B,A", "113,2.0,5.0", "114,1.0,3.0"])
        b.view.zoom(2, center=b.view.probe_original(114, batches))
        for stop, expected in [(114, []), (115, ["114,1.0,3.0"])]:
            visible = StringIO()
            LivePlot.write_replay_table(ordered, visible, batches, 100, stop, visible_only=True)
            self.assertEqual(visible.getvalue().splitlines(), ["index,B,A", *expected])
            stats = LivePlot.replay_table_stats(
                ordered, batches, 100, stop, visible_only=True, include_indices=True)
            for name, value in [("B", 1), ("A", 3)]:
                row = stats[name]
                self.assertEqual((row["count"], row["mean"], row["min_index"], row["max_index"]),
                                 (1, value, 114, 114) if expected else (0, None, None, None))
        first = LivePlot("B", "V", 0, 10)
        restored = {"B": first, "A": LivePlot("A", "V", 0, 10, view=first.view)}
        output.seek(0)
        replay = list(LivePlot.replay_table(restored, output))
        first.view.select(0, 2)
        local = first.view.probe_original(114, replay)
        self.assertEqual(local, 1)
        first.view.zoom(2, center=local)
        for shift, expected in [(0, "114,1.0,3.0"), (-1, "113,2.0,5.0"), (1, "114,1.0,3.0")]:
            first.view.pan(shift)
            result = StringIO()
            LivePlot.write_replay_table(restored, result, replay, 113, 115, visible_only=True)
            self.assertEqual(result.getvalue().splitlines(), ["index,B,A", expected])
        original = b.view.measurement_csv(ordered, 113, 114, batches=batches)
        recovered = first.view.measurement_csv(restored, 113, 114, batches=replay)
        self.assertEqual(recovered, original)
        self.assertEqual(recovered.splitlines()[1:], [
            "B,113,value,2.0,114,value,1.0,-1.0",
            "A,113,value,5.0,114,value,3.0,-2.0"])

    def test_reordered_crop_preserves_zero_and_gap_during_pan(self):
        a = LivePlot("A", "V", 0, 10)
        b = LivePlot("B", "V", 0, 10, view=a.view)
        source = StringIO("index,A,B\n112,4,5\n113,0,\n114,,0\n")
        batches = list(LivePlot.replay_table({"A": a, "B": b}, source))
        crop = StringIO()
        LivePlot.write_replay_table({"B": b, "A": a}, crop, batches, 113, 115)
        first = LivePlot("B", "V", 0, 10)
        channels = {"B": first, "A": LivePlot("A", "V", 0, 10, view=first.view)}
        crop.seek(0)
        replay = list(LivePlot.replay_table(channels, crop))
        view = first.view
        view.select(0, 2)
        view.zoom(2, center=view.probe_original(114, replay))
        for shift, index, zero in [(0, 114, "B"), (-1, 113, "A"), (1, 114, "B")]:
            view.pan(shift)
            output = StringIO()
            LivePlot.write_replay_table(channels, output, replay, 113, 115, visible_only=True)
            expected = "114,0.0," if zero == "B" else "113,,0.0"
            self.assertEqual(output.getvalue().splitlines(), ["index,B,A", expected])
            stats = LivePlot.replay_table_stats(
                channels, replay, 113, 115, visible_only=True, include_indices=True)
            for name, row in stats.items():
                self.assertEqual((row["count"], row["mean"], row["min_index"], row["max_index"]),
                                 (1, 0, index, index) if name == zero else (0, None, None, None))

        for start, stop, expected in [
            (113, 114, ["B,113,gap,,114,value,0.0,", "A,113,value,0.0,114,gap,,"]),
            (114, 113, ["B,114,value,0.0,113,gap,,", "A,114,gap,,113,value,0.0,"]),
        ]:
            measured = view.measurement_csv(channels, start, stop, batches=replay)
            self.assertEqual(measured.splitlines()[1:], expected)
            self.assertEqual(measured, a.view.measurement_csv(
                {"B": b, "A": a}, start, stop, batches=batches))

    def test_cursor_between_repeated_replay_indices(self):
        b = LivePlot("B", "V", 0, 10, capacity=4)
        a = LivePlot("A", "V", 0, 10, capacity=4, view=b.view)
        channels = {"B": b, "A": a}
        view = b.view
        first = list(LivePlot.replay_table(
            channels, StringIO("index,B,A\n113,,0\n114,0,\n")))
        self.assertEqual(view.probe_original(114, first), 1)
        second = list(LivePlot.replay_table(
            channels, StringIO("index,B,A\n113,4,5\n114,,7\n")))
        old = ["114,B,value,0.0", "114,A,gap,"]
        new = ["114,B,gap,", "114,A,value,7.0"]
        self.assertEqual(view.cursor_csv(channels, batches=first).splitlines()[1:], old)
        with self.assertRaises(ValueError):
            view.cursor_csv(channels, batches=second)
        for batches, position, rows in [(second, 3, new), (first, 1, old), (second, 3, new)]:
            self.assertEqual(view.probe_original(114, batches), position)
            self.assertEqual(view.cursor_csv(channels, batches=batches).splitlines()[1:], rows)

        view.select(2, 4)
        view.zoom(2, center=view.cursor)
        for shift, visible, hidden, row in [
            (-2, first, second, "114,0.0,"),
            (2, second, first, "114,,7.0"),
        ]:
            view.pan(shift)
            for batches, expected in [(visible, [row]), (hidden, [])]:
                output = StringIO()
                LivePlot.write_replay_table(
                    channels, output, batches, 113, 115, visible_only=True)
                self.assertEqual(output.getvalue().splitlines(), ["index,B,A", *expected])
            self.assertEqual(view.cursor, 3)
            self.assertEqual(view.cursor_csv(channels, batches=second).splitlines()[1:], new)

        for plot in channels.values():
            plot.push(8)
        for start, end, delta in [(113, 114, 2), (114, 113, -2)]:
            old_pair = (("expired", None), ("value", 0))
            if start == 114:
                old_pair = old_pair[::-1]
            self.assertEqual(view.measurement_readings(
                channels, start, end, batches=iter(first))["B"], (*old_pair, None))
            retained = view.measurement_readings(channels, start, end, batches=iter(second))
            self.assertEqual(retained["A"][2], delta)
            self.assertIsNone(retained["B"][2])
        for plot in channels.values():
            plot.push(9)
        self.assertEqual(view.cursor, 3)
        self.assertEqual(view.cursor_csv(channels, batches=second).splitlines()[1:], new)
        self.assertEqual(view.probe_original(114, first), 1)
        self.assertEqual(view.cursor_csv(channels, batches=first).splitlines()[1:], [
            "114,B,expired,", "114,A,expired,"])
        self.assertEqual(view.probe_original(114, second), 3)
        self.assertEqual(view.cursor_csv(channels, batches=second).splitlines()[1:], new)

        for batches, expected in [
            (first, ["B,113,expired,,114,expired,,", "A,113,expired,,114,expired,,"]),
            (second, ["B,113,value,4.0,114,gap,,", "A,113,value,5.0,114,value,7.0,2.0"]),
        ]:
            csv = view.measurement_csv(channels, 113, 114, batches=iter(batches))
            self.assertEqual(csv.splitlines()[1:], expected)
            self.assertEqual(view.cursor, 3)

        b.push(10)
        self.assertEqual(view.measurement_readings(channels, 113, 114, batches=second), {
            "B": (("expired", None), ("gap", None), None),
            "A": (("value", 5), ("value", 7), 2),
        })
        self.assertEqual(view.cursor_csv(channels, batches=second).splitlines()[1:], new)

        for shift, rows in [(-1, []), (1, ["114,,7.0"])]:
            view.pan(shift)
            output = StringIO()
            LivePlot.write_replay_table(
                channels, output, iter(second), 113, 115, visible_only=True)
            self.assertEqual(output.getvalue().splitlines(), ["index,B,A", *rows])
            self.assertEqual(view.cursor, 3)
            common = LivePlot.replay_table_stats(
                channels, iter(second), 113, 115, visible_only=True, include_indices=True)
            single = a.replay_stats(
                iter(second), 113, 115, visible_only=True, include_indices=True)
            self.assertEqual(common["B"]["count"], 0)
            self.assertEqual(common["A"]["mean"], 7 if rows else None)
            self.assertEqual((single["min_index"], single["mean"]),
                             (114, 7) if rows else (113, 5))

        view.zoom(0.5, center=4)
        self.assertEqual(view.bounds, (2, 4))
        common = LivePlot.replay_table_stats(
            channels, iter(second), 113, 115, visible_only=True, include_indices=True)
        single = a.replay_stats(
            iter(second), 113, 115, visible_only=True, include_indices=True)
        self.assertEqual((single["count"], single["mean"], single["min_index"]), (2, 6, 113))
        self.assertEqual((common["A"]["count"], common["A"]["mean"],
                          common["A"]["min_index"]), (1, 7, 114))
        self.assertEqual((common["B"]["count"], common["B"]["mean"]), (0, None))
        for group, rows in [
            (channels, ["index,B,A", "114,,7.0"]),
            ({"A": a}, ["index,A", "113,5.0", "114,7.0"]),
        ]:
            output = StringIO()
            LivePlot.write_replay_table(group, output, second, 113, 115, visible_only=True)
            self.assertEqual(output.getvalue().splitlines(), rows)
        self.assertEqual(view.cursor, 3)

        b.push(8)
        expired = LivePlot.replay_table_stats(
            channels, iter(second), 113, 115, visible_only=True, include_indices=True)
        for stats in expired.values():
            self.assertEqual((stats["count"], stats["mean"], stats["min_index"]),
                             (0, None, None))
        self.assertEqual(a.replay_stats(
            second, 113, 115, visible_only=True, include_indices=True), single)
        self.assertEqual((view.bounds, view.cursor), ((2, 4), 3))
        for group, expected in [
            (channels, ["index,B,A"]),
            ({"A": a, "B": b}, ["index,A,B"]),
            ({"A": a}, ["index,A", "113,5.0", "114,7.0"]),
        ]:
            output = StringIO()
            LivePlot.write_replay_table(
                group, output, iter(second), 113, 115, visible_only=True)
            self.assertEqual(output.getvalue().splitlines(), expected)

        for index, local, other, value in [(113, 2, 114, 5), (114, 3, 113, 7)]:
            self.assertEqual(view.probe_original(index, a.retained_batches(iter(second))), local)
            self.assertIsNone(view.probe_original(other, b.retained_batches(iter(second))))
            self.assertIsNone(a.probe_retained(other, iter(second), common_with=[b]))
            self.assertIsNone(b.probe_retained(other, iter(second), common_with=[a]))
            self.assertEqual(view.cursor_csv(channels, batches=iter(second)).splitlines()[1:], [
                f"{index},B,expired,", f"{index},A,value,{value}.0"])
            readings = view.measurement_readings(channels, index, other, batches=iter(second))
            self.assertEqual(readings["B"], (("expired", None), ("expired", None), None))
            self.assertEqual(readings["A"][2], 2 if index == 113 else -2)
            self.assertEqual((view.bounds, view.cursor), ((2, 4), local))

        a.push(6)
        self.assertIsNone(a.probe_retained(113, second))
        self.assertEqual(a.probe_retained(114, second), 3)
        self.assertEqual(a.replay_stats(second, 113, 115, visible_only=True)["mean"], 7)
        a.push(10)
        for plot in channels.values():
            self.assertEqual(list(plot.retained_batches(second)), [])
            self.assertIsNone(plot.probe_retained(113, second))
            self.assertIsNone(plot.probe_retained(114, second))
        self.assertEqual(view.cursor_csv(channels, batches=second).splitlines()[1:], [
            "114,B,expired,", "114,A,expired,"])
        self.assertEqual((view.bounds, view.cursor), ((2, 4), 3))

        resumed = list(LivePlot.replay_table(
            channels, StringIO("index,B,A\n113,0,9\n114,6,3\n"), batch_size=1))
        self.assertEqual((view.bounds, view.cursor), ((2, 4), 3))
        self.assertEqual(a.probe_retained(114, resumed, common_with=[b]), 9)
        self.assertIsNone(a.probe_retained(114, second))
        self.assertEqual(view.cursor_csv(channels, batches=resumed).splitlines()[1:], [
            "114,B,value,6.0", "114,A,value,3.0"])
        view.pan(6)
        view.zoom(2, center=8)
        for shift, row in [(0, "113,0.0,9.0"), (1, "114,6.0,3.0")]:
            view.pan(shift)
            output = StringIO()
            LivePlot.write_replay_table(channels, output, resumed, 113, 115, visible_only=True)
            self.assertEqual(output.getvalue().splitlines(), ["index,B,A", row])
            self.assertEqual(view.cursor, 9)

        view.zoom(0.5, center=10)
        self.assertEqual((view.bounds, view.cursor), ((8, 10), 9))
        for batches, means in [(second, (None, None)), (resumed, (3, 6))]:
            stats = LivePlot.replay_table_stats(
                channels, iter(batches), 113, 115, visible_only=True)
            self.assertEqual((stats["B"]["mean"], stats["A"]["mean"]), means)
        readings = view.measurement_readings(channels, 113, 114, batches=iter(resumed))
        self.assertEqual(readings["B"], (("value", 0), ("value", 6), 6))
        self.assertEqual(readings["A"], (("value", 9), ("value", 3), -6))

    def test_retry_first_batch_preserves_existing_history(self):
        a = LivePlot("A", "V", 0, 10, capacity=4)
        b = LivePlot("B", "V", 0, 10, capacity=4, view=a.view)
        channels = {"A": a, "B": b}
        def replay(rows):
            return list(LivePlot.replay_table(
                channels, StringIO("index,A,B\n" + rows), batch_size=2, check_history=True))

        batches = replay("39,1,2\n")
        a.view.select(0, 1)
        a.probe_retained(39, batches, common_with=[b])
        with self.assertRaises(ValueError):
            replay("40,9,8\n41,erro,4\n")
        self.assertEqual((a.count, b.count, a.view.cursor), (1, 1, 0))
        batches.extend(replay("40,0,3\n41,,4\n"))
        a.view.zoom(1 / 3, center=0)
        output = StringIO()
        LivePlot.write_replay_table(channels, output, batches, 39, 42, visible_only=True)
        self.assertEqual(output.getvalue().splitlines(), [
            "index,A,B", "39,1.0,2.0", "40,0.0,3.0", "41,,4.0"])

    def test_resume_from_first_uncommitted_row_after_partial_batch(self):
        self._check_partial_resume(False)

    def test_resume_partial_batch_in_second_part(self):
        self._check_partial_resume(True)

    def test_resume_after_gap_between_parts(self):
        a = LivePlot("A", "V", 0, 10, capacity=4)
        channels = {"A": a}

        def replay(value, start):
            parts = [("p1", StringIO("index,A\n40,1\n41,2\n")),
                     ("p2", StringIO(f"index,A\n50,0\n51,{value}\n"))]
            return LivePlot.replay_table_parts(
                channels, parts, start=start, allow_gaps=True, check_history=True)

        broken = replay("erro", 40)
        batches = [next(broken)]
        with self.assertRaisesRegex(ValueError, "^Parte p2:"):
            next(broken)
        self.assertEqual(a.count, 2)
        batches.extend(replay("", 50))
        self.assertEqual(batches, [(40, 0, 2), (50, 2, 2)])
        a.view.select(0, 2)
        a.view.pan(2)
        output = StringIO()
        LivePlot.write_replay_table(channels, output, batches, 40, 52, visible_only=True)
        self.assertEqual(output.getvalue().splitlines(), ["index,A", "50,0.0", "51,"])

    def test_zoom_after_gap_resume_with_unequal_history(self):
        a = LivePlot("A", "V", 0, 10, capacity=2)
        b = LivePlot("B", "V", 0, 10, capacity=4, view=a.view)
        channels = {"A": a, "B": b}

        def replay(start, last):
            parts = [("p1", StringIO("index,A,B\n40,1,3\n41,2,4\n")),
                     ("p2", StringIO(f"index,A,B\n50,0,\n51,{last},6\n"))]
            return LivePlot.replay_table_parts(
                channels, parts, start=start, allow_gaps=True, check_history=True)

        broken = replay(40, "erro")
        batches = [next(broken)]
        a.view.cursor = 1
        with self.assertRaisesRegex(ValueError, "^Parte p2:"):
            next(broken)
        batches.extend(replay(50, "5"))

        def visible_b():
            stream = StringIO()
            LivePlot.write_replay_table(
                {"B": b}, stream, batches, 40, 52, visible_only=True)
            return stream.getvalue().splitlines()

        a.view.select(0, 2)
        a.view.pan(2)
        self.assertEqual(visible_b(), ["index,B", "50,", "51,6.0"])
        self.assertEqual(b.replay_stats(batches, 40, 52, visible_only=True)["mean"], 6.0)
        a.view.zoom(0.5, center=4)
        common = LivePlot.replay_table_stats(
            channels, batches, 40, 52, visible_only=True)
        self.assertEqual((common["A"]["mean"], common["B"]["mean"]), (2.5, 6.0))
        self.assertAlmostEqual(
            b.replay_stats(batches, 40, 52, visible_only=True)["mean"], 13 / 3)
        self.assertEqual(visible_b(), [
            "index,B", "40,3.0", "41,4.0", "50,", "51,6.0"])
        output = StringIO()
        LivePlot.write_replay_table(channels, output, batches, 40, 52, visible_only=True)
        self.assertEqual(output.getvalue().splitlines(), [
            "index,A,B", "50,0.0,", "51,5.0,6.0"])
        self.assertEqual(a.view.bounds, (0, 4))
        self.assert_cpu_svg_segments([[(20, 196), (340, 128)]], plot=a)
        self.assert_cpu_svg_segments([
            [(20, 155.2), (126.666667, 141.6)], [(340, 114.4)]], plot=b)
        self.assertEqual(a.view.cursor_csv(channels).splitlines()[1:], [
            "1,A,expired,", "1,B,value,4.0"])
        self.assertEqual(a.view.measurement_csv(channels, 1, 3).splitlines()[1:], [
            "A,1,expired,,3,value,5.0,", "B,1,value,4.0,3,value,6.0,2.0"])

        self.assertEqual(a.probe_retained(51, batches, common_with=[b]), 3)
        self.assertEqual(a.view.cursor_csv(channels, batches=batches).splitlines()[1:], [
            "51,A,value,5.0", "51,B,value,6.0"])
        for plot in (a, b):
            drawing = plot.drawing()
            marker = drawing.commands[drawing.cpu_probe_start]
            self.assertEqual(marker.args[:4], (340, 60, 340, 196))
            self.assertTrue(marker.args[-1])
            self.assertIn('<line x1="340.0" y1="60" x2="340.0" y2="196"', plot.svg())
            self.assertIn(">#3</text>", plot.svg())

        a.view.zoom(2, center=4)
        a.view.pan(-2)
        self.assertEqual(a.view.bounds, (0, 2))
        self.assertEqual(visible_b(), ["index,B", "40,3.0", "41,4.0"])
        for plot in (a, b):
            self.assertNotIn(">#3</text>", plot.svg())
        self.assertEqual(a.view.cursor_csv(channels, batches=batches).splitlines()[1:], [
            "51,A,value,5.0", "51,B,value,6.0"])
        self.assertIn("Sem amostras no intervalo", a.svg())
        self.assertFalse(hasattr(a.drawing(), "cpu_curve_start"))
        self.assert_cpu_svg_segments([[(20, 155.2), (340, 141.6)]], plot=b)
        expired = StringIO()
        LivePlot.write_replay_table(channels, expired, batches, 40, 52, visible_only=True)
        self.assertEqual(expired.getvalue().splitlines(), ["index,A,B"])
        a.view.pan(2)
        restored = StringIO()
        LivePlot.write_replay_table(channels, restored, batches, 40, 52, visible_only=True)
        self.assertEqual(restored.getvalue(), output.getvalue())
        self.assert_cpu_svg_segments([[(20, 196), (340, 128)]], plot=a)
        self.assert_cpu_svg_segments([[(340, 114.4)]], plot=b)

        for plot in (a, b):
            self.assertIn(">#3</text>", plot.svg())
            drawing = plot.drawing()
            self.assertEqual(drawing.commands[drawing.cpu_probe_start].args[:4],
                             (340, 60, 340, 196))

        measured = a.view.measurement_csv(channels, 50, 51, batches=batches)
        self.assertEqual(measured.splitlines()[1:], [
            "A,50,value,0.0,51,value,5.0,5.0",
            "B,50,gap,,51,value,6.0,"])

        reverse = a.view.measurement_csv(channels, 51, 50, batches=batches)
        self.assertEqual(reverse.splitlines()[1:], [
            "A,51,value,5.0,50,value,0.0,-5.0",
            "B,51,value,6.0,50,gap,,"])
        self.assertEqual(a.view.bounds, (2, 4))
        self.assertEqual(a.view.cursor, 3)

        across = a.view.measurement_csv(channels, 41, 51, batches=iter(batches))
        self.assertEqual(across.splitlines()[1:], [
            "A,41,expired,,51,value,5.0,",
            "B,41,value,4.0,51,value,6.0,2.0"])

        absent = a.view.measurement_csv(channels, 45, 51, batches=iter(batches))
        self.assertEqual(absent.splitlines()[1:], [
            "A,45,unavailable,,51,value,5.0,",
            "B,45,unavailable,,51,value,6.0,"])

        self.assertEqual(a.view.measurement_readings(channels, 1, 3),
                         a.view.measurement_readings(channels, 41, 51, batches=batches))
        for mapping, index in ((None, 3), (batches, 51)):
            rows = a.view.cursor_csv(channels, batches=mapping).splitlines()
            self.assertEqual(rows[1:], [
                f"{index},A,value,5.0", f"{index},B,value,6.0"])

        for start, end in ((42, 49), (49, 42)):
            with self.subTest(start=start, end=end):
                readings = a.view.measurement_readings(
                    channels, start, end, batches=iter(batches))
                missing = (("unavailable", None), ("unavailable", None), None)
                self.assertEqual(readings, {"A": missing, "B": missing})
                self.assertEqual(a.view.bounds, (2, 4))
                self.assertEqual(a.view.cursor, 3)

        a.view.follow()
        for origin, expected in ((60, ["51,A,expired,", "51,B,value,6.0"]),
                                 (70, ["51,A,expired,", "51,B,expired,"])):
            part = StringIO(f"index,A,B\n{origin},7,8\n{origin+1},9,10\n")
            batches.extend(LivePlot.replay_table_parts(
                channels, [("next", part)], start=origin, allow_gaps=True))
            self.assertIsNone(a.view.bounds)
            self.assertEqual(a.view.cursor, 3)
            self.assertEqual(a.view.cursor_csv(
                channels, batches=iter(batches)).splitlines()[1:], expected)

        self.assertEqual(a.probe_retained(71, batches, common_with=[b]), 7)
        self.assertIsNone(b.probe_retained(61, batches, common_with=[a]))
        self.assertEqual(a.view.cursor_csv(channels, batches=batches).splitlines()[1:],
                         ["71,A,value,9.0", "71,B,value,10.0"])
        for plot in (a, b):
            self.assertIn(">#7</text>", plot.svg())

        def visible_table(selected):
            stream = StringIO()
            LivePlot.write_replay_table(
                selected, stream, iter(batches), 40, 72, visible_only=True)
            return stream.getvalue().splitlines()

        latest = ["index,A,B", "70,7.0,8.0", "71,9.0,10.0"]
        self.assertEqual(visible_table(channels), latest)
        self.assertEqual(visible_table({"B": b}), [
            "index,B", "60,8.0", "61,10.0", "70,8.0", "71,10.0"])
        a.view.select(4, 8)
        a.view.zoom(2, center=8)
        self.assertEqual(visible_table(channels), latest)
        a.view.pan(-2)
        self.assertEqual(visible_table(channels), ["index,A,B"])
        self.assertEqual(visible_table({"B": b}), ["index,B", "60,8.0", "61,10.0"])
        a.view.follow()
        self.assertEqual(visible_table(channels), latest)
        self.assertEqual(a.view.cursor, 7)

        restored = LivePlot("A", "V", 0, 10)
        peer = LivePlot("B", "V", 0, 10, view=restored.view)
        copies = {"A": restored, "B": peer}
        source = StringIO("\n".join(visible_table(channels)) + "\n")
        mapping = list(LivePlot.replay_table(copies, source, batch_size=1))
        self.assertEqual(restored.probe_retained(71, mapping, common_with=[peer]), 1)
        self.assertEqual(restored.view.cursor_csv(copies, batches=mapping),
                         a.view.cursor_csv(channels, batches=batches))
        self.assertIsNone(peer.probe_retained(61, mapping))
        self.assertEqual(restored.view.measurement_csv(
            copies, 71, 70, batches=iter(mapping)).splitlines()[1:], [
                "A,71,value,9.0,70,value,7.0,-2.0",
                "B,71,value,10.0,70,value,8.0,-2.0"])
        self.assertEqual(restored.view.cursor, 1)
        self.assertEqual(a.view.cursor, 7)
        exported = StringIO()
        LivePlot.write_replay_table(copies, exported, iter(mapping), 40, 72,
                                    visible_only=True)
        self.assertEqual(exported.getvalue().splitlines(), latest)

        individual = visible_table({"B": b})
        solo = LivePlot("B", "V", 0, 10)
        only_b = {"B": solo}
        stream = StringIO("\n".join(individual) + "\n")
        runs = list(LivePlot.replay_table(only_b, stream, allow_gaps=True))
        self.assertEqual(runs, [(60, 0, 2), (70, 2, 2)])
        self.assertEqual(solo.probe_retained(61, runs), 1)
        for missing in range(62, 70):
            self.assertIsNone(solo.probe_retained(missing, runs))
        self.assertEqual(solo.view.cursor_csv(only_b, batches=runs).splitlines()[1:],
                         ["61,B,value,10.0"])

        def solo_rows():
            output = StringIO()
            LivePlot.write_replay_table(only_b, output, iter(runs), 60, 72,
                                        visible_only=True)
            return output.getvalue().splitlines()

        solo.view.select(0, 4)
        solo.view.zoom(2, center=4)
        self.assertEqual(solo_rows(), [individual[0], *individual[3:]])
        solo.view.pan(-1)
        self.assertEqual(solo_rows(), [individual[0], *individual[2:4]])
        visible = solo.replay_stats(iter(runs), 60, 72, include_indices=True,
                                    visible_only=True)
        self.assertEqual((visible["count"], visible["mean"]), (2, 9))
        self.assertEqual((visible["min_index"], visible["max_index"]), (70, 61))
        def table_stats(start, stop):
            return LivePlot.replay_table_stats(
                only_b, iter(runs), start, stop, include_indices=True, visible_only=True)["B"]

        self.assertEqual(table_stats(60, 72), visible)
        empty = table_stats(62, 70)
        self.assertEqual(empty["count"], 0)
        for key in ("mean", "min_index", "max_index"):
            self.assertIsNone(empty[key])
        self.assertEqual(table_stats(61, 70)["mean"], 10)
        self.assertEqual(table_stats(62, 71)["mean"], 8)
        self.assertEqual(solo.view.cursor, 1)
        solo.view.pan(-1)
        self.assertEqual(solo_rows(), individual[:3])
        left = table_stats(60, 72)
        self.assertEqual((left["count"], left["min_index"], left["max_index"]), (2, 60, 61))
        solo.view.follow()
        restored = table_stats(60, 72)
        self.assertEqual(restored["count"], 4)
        self.assertEqual((restored["min_index"], restored["max_index"]), (60, 61))
        self.assertEqual(solo_rows(), individual)
        self.assertEqual((solo.view.cursor, a.view.cursor), (1, 7))

    def _check_partial_resume(self, multipart):
        a = LivePlot("A", "V", 0, 10, capacity=4)
        b = LivePlot("B", "V", 0, 10, capacity=4, view=a.view)
        channels = {"A": a, "B": b}
        prefix = "index,A,B\n40,1,2\n41,3,4\n"
        def replay(rows, **options):
            if multipart:
                parts = [("inicio", StringIO(prefix)), ("fim", StringIO("index,A,B\n" + rows))]
                return LivePlot.replay_table_parts(channels, parts, batch_size=3, **options)
            return LivePlot.replay_table(channels, StringIO(prefix + rows), batch_size=2, **options)

        broken = replay("42,9,0\n43,5,erro\n")
        batches = [next(broken)]
        a.view.select(0, 2)
        a.probe_retained(41, batches, common_with=[b])
        with self.assertRaisesRegex(ValueError, "^Parte fim:" if multipart else "."):
            next(broken)
        self.assertEqual((a.count, b.count), (2, 2))
        batches.extend(replay("42,7,0\n43,,6\n", start=42, check_history=True))
        self.assertEqual(batches, [(40, 0, 2), (42, 2, 2)])
        self.assertEqual((a.count, b.count), (4, 4))
        self.assertEqual((a.view.bounds, a.view.cursor), ((0, 2), 1))
        a.view.pan(2)
        output = StringIO()
        LivePlot.write_replay_table(channels, output, batches, 40, 44, visible_only=True)
        self.assertEqual(output.getvalue().splitlines(), ["index,A,B", "42,7.0,0.0", "43,,6.0"])
        a.view.zoom(0.5, center=4)
        self.assertEqual((a.view.bounds, a.view.cursor), ((0, 4), 1))
        restored = StringIO()
        LivePlot.write_replay_table(channels, restored, batches, 40, 44, visible_only=True)
        self.assertEqual(restored.getvalue().splitlines(), [
            "index,A,B", "40,1.0,2.0", "41,3.0,4.0", "42,7.0,0.0", "43,,6.0"])

    def test_resume_visible_replay_after_invalid_channel(self):
        a = LivePlot("A", "V", 0, 10, capacity=4)
        b = LivePlot("B", "V", 0, 10, capacity=4, view=a.view)
        channels = {"A": a, "B": b}
        broken = LivePlot.replay_table(
            channels, StringIO("index,A,B\n40,1,2\n41,9,erro\n"), batch_size=1)
        batches = [next(broken)]
        a.view.select(0, 1)
        self.assertEqual(a.probe_retained(40, batches, common_with=[b]), 0)
        with self.assertRaises(ValueError):
            next(broken)
        corrected = StringIO("index,A,B\n40,1,2\n41,3,0\n42,,6\n")
        batches.extend(LivePlot.replay_table(channels, corrected, start=41))
        self.assertEqual((a.view.bounds, a.view.cursor), ((0, 1), 0))
        for index, row in enumerate(["40,1.0,2.0", "41,3.0,0.0", "42,,6.0"]):
            if index:
                a.view.pan(1)
            output = StringIO()
            LivePlot.write_replay_table(channels, output, batches, 40, 43, visible_only=True)
            self.assertEqual(output.getvalue().splitlines(), ["index,A,B", row])
        self.assertEqual(a.view.cursor, 0)

    def test_pan_after_partial_replay_expiry(self):
        b = LivePlot("B", "V", 0, 10, capacity=2)
        a = LivePlot("A", "V", 0, 10, capacity=4, view=b.view)
        channels = {"B": b, "A": a}
        replay = list(LivePlot.replay_table(
            channels, StringIO("index,B,A\n113,,0\n114,0,\n")))
        view = b.view
        view.select(0, 2)
        view.zoom(2, center=view.probe_original(114, replay))
        for plot in channels.values():
            plot.push(9)
        self.assertEqual(view.measurement_csv(channels, 113, 114, batches=replay).splitlines()[1:], [
            "B,113,expired,,114,value,0.0,", "A,113,value,0.0,114,gap,,"])
        for shift, rows in [(-1, []), (1, ["114,0.0,"])]:
            view.pan(shift)
            output = StringIO()
            LivePlot.write_replay_table(channels, output, replay, 113, 115, visible_only=True)
            self.assertEqual(output.getvalue().splitlines(), ["index,B,A", *rows])
            stats = LivePlot.replay_table_stats(
                channels, replay, 113, 115, visible_only=True, include_indices=True)
            self.assertEqual(stats["B"]["min_index"], 114 if rows else None)
            self.assertEqual(stats["A"]["count"], 0)

        for plot in channels.values():
            plot.push(8)
        stats = LivePlot.replay_table_stats(channels, replay, 113, 115, include_indices=True)
        for name in channels:
            row = stats[name]
            self.assertEqual((row["count"], row["mean"], row["min_index"], row["max_index"]),
                             (0, None, None, None))
        self.assertEqual(a.replay_stats(replay, 113, 115)["mean"], 0)

    def test_pan_across_missing_capture_indices(self):
        plot = LivePlot("A", "V", 0, 10)
        channels = {"A": plot}
        parts = [("first", StringIO("index,A\n100,1\n101,2\n")),
                 ("last", StringIO("index,A\n110,7\n111,9\n"))]
        batches = list(LivePlot.replay_table_parts(channels, parts, allow_gaps=True))
        view = plot.view
        view.select(0, 2)
        self.assertEqual(view.probe_original(101, batches), 1)
        for delta, rows in [(1, ["101,2.0", "110,7.0"]),
                            (1, ["110,7.0", "111,9.0"]),
                            (-2, ["100,1.0", "101,2.0"])]:
            view.pan(delta)
            output = StringIO()
            LivePlot.write_replay_table(channels, output, batches, 100, 112, visible_only=True)
            self.assertEqual(output.getvalue().splitlines(), ["index,A", *rows])
            self.assertIsNone(view.probe_original(105, batches))
            self.assertEqual(view.cursor, 1)

        for original, value in [(101, 2.0), (110, 7.0)]:
            view.select(1, 3)
            center = view.probe_original(original, batches)
            view.zoom(2, center=center)
            stats = LivePlot.replay_table_stats(
                channels, batches, 100, 112, visible_only=True, include_indices=True)["A"]
            self.assertEqual((stats["count"], stats["mean"]), (1, value))
            self.assertEqual((stats["min_index"], stats["max_index"]), (original, original))
            self.assertEqual(view.cursor, center)

    def test_measurement_across_parts(self):
        for size in (1, 8):
            with self.subTest(batch_size=size):
                plot = LivePlot("A", "V", 0, 10)
                channels = {"A": plot}
                parts = [("first", StringIO("index,A\n100,1\n101,2\n")),
                         ("last", StringIO("index,A\n110,7\n111,9\n"))]
                batches = list(LivePlot.replay_table_parts(
                    channels, parts, batch_size=size, allow_gaps=True))

                def row(start, end):
                    return plot.view.measurement_csv(
                        channels, start, end, batches=batches).splitlines()[1]

                self.assertEqual(row(110, 101), "A,110,value,7.0,101,value,2.0,-5.0")
                self.assertEqual(row(102, 109), "A,102,unavailable,,109,unavailable,,")

    def test_measurement_replay_gaps_and_eviction(self):
        a = LivePlot("A", "V", 0, 10, capacity=2)
        b = LivePlot("B", "V", 0, 10, view=a.view)
        a.extend([1, None, 6])
        b.extend([2, None, 7])
        batches = [(10, 0, 2), (20, 2, 1)]

        def rows(start, end, spans=batches):
            return a.view.measurement_csv({"A": a, "B": b}, start, end,
                                          batches=spans).splitlines()[1:]

        self.assertEqual(rows(10, 20), ["A,10,expired,,20,value,6.0,",
                                        "B,10,value,2.0,20,value,7.0,5.0"])
        self.assertEqual(rows(11, 12)[0], "A,11,gap,,12,unavailable,,")
        for invalid in [(20, 3, 1), (21, 2, 1), (21, 3, 0), (21, 3, True)]:
            with self.assertRaises(ValueError):
                rows(10, 20, batches + [invalid])

    def test_measurement_original_indices(self):
        a = LivePlot("A", "V", 0, 10)
        a.extend([9, 8])
        channels = {"A": a}
        batches = LivePlot.replay_table(channels, StringIO("index,A\n103,2\n104,7\n"), 1)
        a.view.probe(0)
        rows = a.view.measurement_csv(channels, 104, 103, batches=batches)
        self.assertEqual(rows.splitlines()[1], "A,104,value,7.0,103,value,2.0,-5.0")
        self.assertEqual(a.view.cursor, 0)

    def test_measurement_csv_direction_and_validation(self):
        a = LivePlot("A", "V", 0, 10)
        b = LivePlot("B", "V", 0, 10)
        a.extend([0, 3])
        export = a.view.measurement_csv
        self.assertEqual(export({"A": a}, 1, 0).splitlines()[1],
                         "A,1,value,3.0,0,value,0.0,-3.0")
        for invalid in (-1, True, 1.5, None):
            with self.assertRaises(ValueError):
                export({"A": a}, 0, invalid)
        with self.assertRaisesRegex(ValueError, "compartilhar o cursor"):
            export({"A": a, "B": b}, 0, 1)
        self.assertIsNone(a.view.cursor)

    def test_external_zoom_measurements_with_unequal_retention(self):
        short = LivePlot("A", "V", 0, 10, capacity=4)
        view = short.view
        long = LivePlot("B", "A", 0, 10, capacity=8, view=view)
        channels = {"A": short, "B": long}
        short.extend(range(7))
        long.extend(range(7, 0, -1))
        view.select(4, 12)
        view.zoom(2, center=-4)
        view.probe(3)
        self.assertEqual(view.measurement_readings(channels, 0, 3), {
            "A": (("expired", None), ("value", 3), None),
            "B": (("value", 7), ("value", 4), -3),
        })
        self.assertEqual((view.bounds, view.cursor), ((0, 4), 3))
        view.pan(-2)
        view.zoom(2, center=10)
        self.assertEqual(view.measurement_csv(channels, 5, 4).splitlines()[1:], [
            "A,5,value,5.0,4,value,4.0,-1.0",
            "B,5,value,2.0,4,value,3.0,1.0",
        ])
        self.assertEqual((view.bounds, view.cursor), ((4, 6), 3))

    def test_fixed_zoom_measurement_after_eviction_and_gap(self):
        a = LivePlot("A", "V", 0, 10, capacity=4)
        b = LivePlot("B", "A", 0, 10, capacity=8, view=a.view)
        a.extend(range(6))
        b.extend([0, 1, 2, 3, None, 5])
        view = a.view
        view.select(0, 4)
        view.zoom(2, center=8)
        view.probe(4)
        channels = {"A": a, "B": b}
        self.assertEqual(view.measurement_readings(channels, 4, 5)["A"][2], 1)
        for channel in channels.values():
            channel.extend([6, 7, 8])
        self.assertEqual(view.measurement_readings(channels, 4, 5), {
            "A": (("expired", None), ("value", 5), None),
            "B": (("gap", None), ("value", 5), None),
        })
        self.assertEqual((view.bounds, view.cursor), ((4, 6), 4))

    def test_follow_after_zoom_eviction_with_unequal_histories(self):
        a = LivePlot("A", "V", 0, 10, capacity=4)
        b = LivePlot("B", "A", 0, 10, capacity=8, view=a.view)
        a.extend(range(6))
        b.extend([0, 1, 2, 3, None, 5])
        view = a.view
        view.select(0, 4)
        view.zoom(2, center=8)
        view.probe(4)
        a.extend([6, 7, 8])
        b.extend([6, 7])

        def indices(plot, *others):
            rows = plot.selection_csv(common_with=others).splitlines()[1:]
            return [int(row.split(",")[0]) for row in rows]

        self.assertEqual(indices(a, b), [5])
        view.follow()
        self.assertEqual((view.bounds, view.cursor), (None, 4))
        self.assertEqual(indices(a), [5, 6, 7, 8])
        self.assertEqual(indices(b), list(range(8)))
        self.assertEqual(indices(b, a), [5, 6, 7])
        b.extend([None])
        self.assertEqual(indices(a, b), [5, 6, 7, 8])
        self.assertEqual(b.selection_csv(common_with=(a,)).splitlines()[-1], "8,")
        self.assertEqual(view.measurement_readings({"A": a, "B": b}, 7, 8), {
            "A": (("value", 7), ("value", 8), 1),
            "B": (("value", 7), ("gap", None), None),
        })
        view.select(5, 9)
        view.zoom(2, center=7)
        view.pan(2)
        self.assertEqual((view.bounds, view.cursor), ((8, 10), 4))
        self.assertEqual(indices(b, a), [8])
        a.extend([9, 10])
        b.extend([9, 10])
        self.assertEqual(indices(a, b), [8, 9])
        self.assertEqual(b.selection_csv(common_with=(a,)).splitlines()[1:],
                         ["8,", "9,9.0"])
        for plot, other in ((a, b), (b, a)):
            rows = plot.selection_csv(common_with=(other,)).splitlines()[1:]
            samples = {int(i): float(v) for i, v in csv.reader(rows) if v}
            stats = plot.selection_stats(include_indices=True, common_with=(other,))
            self.assertEqual(stats["min_index"], min(samples, key=samples.get))
            self.assertEqual(stats["max_index"], max(samples, key=samples.get))

    def test_measurement_csv_after_pan(self):
        a = LivePlot("A", "V", 0, 10, capacity=2)
        b = LivePlot("B", "V", 0, 10, view=a.view)
        a.extend([1, None, 5])
        b.extend([4, None, 2])
        view = a.view
        view.select(0, 4)
        view.pan(5)
        view.probe(1)
        channels = {"A": a, "B,V": b}
        self.assertEqual(view.measurement_csv(channels, 0, 2).splitlines(), [
            "channel,start,start_state,start_value,end,end_state,end_value,delta",
            "A,0,expired,,2,value,5.0,",
            '"B,V",0,value,4.0,2,value,2.0,-2.0'])
        self.assertEqual(view.measurement_csv(channels, 1, 3).splitlines()[1],
                         "A,1,gap,,3,unavailable,,")
        self.assertEqual((view.bounds, view.cursor), ((5, 9), 1))

    def test_cursor_csv_rejects_independent_views_at_same_index(self):
        a = LivePlot("A", "V", 0, 10)
        b = LivePlot("B", "V", 0, 10)
        for plot in (a, b):
            plot.extend([1, 2])
            plot.view.probe(1)
        with self.assertRaisesRegex(ValueError, "compartilhar o cursor"):
            a.view.cursor_csv({"A": a, "B": b})
        self.assertEqual((a.view.cursor, b.view.cursor), (1, 1))

    def test_cursor_csv_preserves_states_outside_view(self):
        a = LivePlot("A", "V", 0, 10, capacity=2)
        b = LivePlot("B", "V", 0, 10, view=a.view)
        channels = {"A,V": a, "B": b}
        view = a.view
        self.assertEqual(view.cursor_csv(channels).splitlines(),
                         ["index,channel,state,value", ',"A,V",unset,', ',B,unset,'])
        view.select(4, 8)
        view.probe(0)
        a.extend([1.5])
        self.assertEqual(view.cursor_csv(channels).splitlines()[1:],
                         ['0,"A,V",value,1.5', '0,B,unavailable,'])
        a.extend([2, 3])
        b.extend([None])
        self.assertEqual(view.cursor_csv(channels).splitlines()[1:],
                         ['0,"A,V",expired,', '0,B,gap,'])
        self.assertEqual((view.bounds, view.cursor), ((4, 8), 0))

    def test_table_waits_for_late_channel_at_cursor(self):
        a = LivePlot("A", "V", 0, 10)
        b = LivePlot("B", "V", 0, 10, view=a.view)
        channels = {"A": a, "B": b}
        a.extend(range(9))
        b.extend(range(8))
        a.view.probe(8)
        a.view.select(0, 8)
        a.view.zoom(2)
        self.assertEqual(LivePlot.table_csv(channels, start=8).splitlines(), ["index,A,B"])
        b.extend([None])
        a.view.pan(3)
        data = LivePlot.table_csv(channels, start=8)
        self.assertEqual(list(LivePlot.read_table(StringIO(data), ("A", "B"))),
                         [(8, (8, None))])

    def test_future_cursor_receives_channels_during_pan(self):
        a = LivePlot("A", "V", 0, 10)
        view = a.view
        b = LivePlot("B", "V", 0, 10, view=view)
        channels = (a, b)
        for plot in channels:
            plot.extend(range(8))
        view.select(0, 8)
        view.zoom(2)
        view.probe(8)
        missing = ("unavailable", None)
        self.assertEqual(view.cursor_readings(channels), (missing, missing))
        a.extend([8])
        self.assertEqual(view.cursor_readings(channels), (("value", 8), missing))
        b.extend([None])
        view.pan(3)
        self.assertIn(">#8<", a.svg())
        self.assertEqual(view.cursor_readings(channels), (("value", 8), ("gap", None)))

    def test_gap_expires_at_capacity_boundary_during_pan(self):
        a = LivePlot("A", "V", 0, 10, capacity=8)
        view = a.view
        b = LivePlot("B", "V", 0, 10, capacity=16, view=view)
        channels = (a, b)
        for plot in channels:
            plot.extend([0, 1, None, 3, 4, 5, 6, 7])
        view.select(0, 8)
        view.probe(2)
        view.zoom(2)
        view.pan(1)
        for plot in channels:
            plot.extend([8, 9])
        gap = ("gap", None)
        self.assertEqual(view.cursor_readings(channels), (gap, gap))
        for plot in channels:
            plot.extend([10])
        expected = (("expired", None), gap)
        self.assertEqual(view.cursor_readings(channels), expected)
        view.pan(-1)
        view.zoom(0.5)
        self.assertEqual(view.cursor, 2)
        self.assertEqual(view.cursor_readings(channels), expected)

    def test_replay_cursor_edges_after_pan(self):
        a = LivePlot("A", "V", 0, 10)
        b = LivePlot("B", "V", 0, 10, view=a.view)
        source = StringIO("index,A,B\n104,4,\n105,5,5\n")
        batches = list(LivePlot.replay_table({"A": a, "B": b}, source, 2))
        a.view.select(0, 4)
        a.view.zoom(2)
        b.view.pan(-1)
        for index, x in ((105, 340), (104, 20), (105, 340)):
            a.probe_retained(index, batches, common_with=[b])
            for plot in (a, b):
                svg = plot.svg()
                self.assertRegex(svg, rf'<line x1="{x}(?:\.0)?" y1="60" '
                                      rf'x2="{x}(?:\.0)?" y2="196" [^>]*stroke-dasharray')
                self.assertIn(f">#{index - 104}<", svg)
            delta = 1 if index == 104 else -1
            b.view.pan(delta)
            for plot in (a, b):
                hidden = plot.svg()
                self.assertNotRegex(hidden, r'<line [^>]*y1="60" [^>]*y2="196" [^>]*stroke-dasharray')
                self.assertNotIn(f">#{index - 104}<", hidden)
                self.assertEqual(plot.view.cursor, index - 104)
            a.view.pan(-delta)
            for plot in (a, b):
                restored = plot.svg()
                self.assertIn(f">#{index - 104}<", restored)
                self.assertRegex(restored, rf'<line x1="{x}(?:\.0)?" y1="60" [^>]*y2="196" [^>]*stroke-dasharray')

    def test_zoom_restores_shared_cursor_without_reprobing(self):
        a = LivePlot("A", "V", 0, 10)
        b = LivePlot("B", "V", 0, 10, view=a.view)
        a.extend(range(8))
        b.extend(range(7, -1, -1))
        a.view.select(0, 8)
        for index in (1, 6):
            b.view.probe(index)
            before = [plot.svg() for plot in (a, b)]
            a.view.zoom(2)
            self.assertEqual(b.view.bounds, (2, 6))
            for plot in (a, b):
                svg = plot.svg()
                self.assertNotIn(f">#{index}<", svg)
                self.assertNotRegex(svg, r'<line [^>]*y1="60" [^>]*y2="196" [^>]*stroke-dasharray')
            b.view.zoom(0.5)
            self.assertEqual(a.view.cursor, index)
            self.assertEqual([plot.svg() for plot in (a, b)], before)

    def test_eviction_during_zoom_and_pan(self):
        short = LivePlot("A", "V", 0, 10, capacity=8)
        long = LivePlot("B", "V", 0, 10, capacity=16, view=short.view)
        view = short.view
        for plot in (short, long):
            plot.extend(range(8))
        view.select(0, 8)
        view.probe(2)
        view.zoom(2)
        for plot in (short, long):
            self.assertIn(">#2<", plot.svg())
        view.pan(1)
        for plot in (short, long):
            plot.extend([8, 9, 10])
            self.assertNotIn(">#2<", plot.svg())
        view.pan(-1)
        self.assertNotIn(">#2<", short.svg())
        self.assertIn(">#2<", long.svg())
        view.zoom(0.5)
        self.assertIn(">#2<", long.svg())
        self.assertNotIn(">#2<", short.svg())
        self.assertEqual(view.cursor, 2)

    def test_shared_probe_survives_expired_draw(self):
        short = LivePlot("A", "V", 0, 5, capacity=4)
        view = short.view
        long = LivePlot("B", "V", 0, 5, capacity=8, view=view)
        for plot in (short, long):
            plot.extend(range(6))
        view.select(0, 2)
        view.probe(1)
        self.assertNotIn(">#1<", short.svg())
        self.assertIn(">#1<", long.svg())
        view.select(2, 4)
        view.probe(3)
        for plot in (short, long):
            self.assertIn(">#3<", plot.svg())

    def test_shared_pan_expires_only_short_ring(self):
        short = LivePlot("A", "V", 0, 5, capacity=4)
        view = short.view
        long = LivePlot("B", "V", 0, 5, capacity=8, view=view)
        view.select(2, 4)
        for plot in (short, long):
            plot.extend(range(6))
            plot.drawing()
        view.pan(-2)
        long.drawing()
        retained = long._curve_cache
        self.assertIsNotNone(retained)
        short.drawing()
        self.assertIsNone(short._curve_cache)
        self.assertEqual(long.interval(), (0, 2))
        long.drawing()
        self.assertIs(long._curve_cache, retained)
        view.pan(2)
        for plot in (short, long):
            self.assertEqual(plot.interval(), (2, 4))
            plot.drawing()
            self.assertIsNotNone(plot._curve_cache)

    def test_expired_draw_then_follow(self):
        plot = LivePlot("A", "V", 0, 5, capacity=4, auto_y=True)
        plot.extend([-99, 1, 2, 3])
        plot.view.select(0, 2)
        plot.drawing()
        self.assertIsNotNone(plot._curve_cache)
        plot.extend([4, 5])
        self.assertEqual(plot.interval(), (2, 2))
        plot.drawing()
        self.assertIsNone(plot._curve_cache)
        plot.view.follow()
        plot.drawing()
        self.assertEqual(plot._curve_cache[1][0], (2, 5))

    def test_zoom_pan_after_ring_overwrite(self):
        plot = LivePlot("A", "V", 0, 5, capacity=8, auto_y=True)
        plot.extend([0, 1, -99, None, 4, 5, 6, 7])
        plot.view.select(0, 8)
        plot.view.zoom(2)
        before = plot._curve(*plot.interval())
        self.assertEqual(before[0], (-99, 5))
        plot.extend([None, 12, 15, 16])
        self.assertEqual(plot.interval(), (4, 6))
        clipped = plot._curve(*plot.interval())
        self.assertEqual(clipped[0], (4, 5))
        self.assertIsNot(clipped, before)
        plot.view.pan(5)
        self.assertEqual(plot.interval(), (7, 11))
        curve = plot._curve(*plot.interval())
        self.assertEqual(curve[0], (7, 15))
        self.assertEqual([len(s) for s in curve[1]], [1, 2])
        self.assertIs(plot._curve(*plot.interval()), curve)

    def test_extreme_vertical_scale_after_zoom_and_pan(self):
        for auto, ys in [(False, (196, 128, 60)), (True, (189.2, 128, 66.8))]:
            with self.subTest(auto_y=auto):
                plot = LivePlot("A", "V", -1.2e308, 8e307, capacity=8, auto_y=auto)
                plot.extend([None, None, -1.2e308, -2e307, 8e307, None])
                plot.view.select(0, 6)
                plot.view.zoom(2, center=0)
                plot.view.pan(2)
                self.assertEqual(plot.interval(), (2, 5))
                self.assert_cpu_svg_segments([list(zip((20, 180, 340), ys))], plot=plot)

    def test_auto_y_subnormal_range_keeps_both_margins(self):
        plot = LivePlot("A", "V", 0, 1, auto_y=True)
        plot.extend([0, 5e-324, 1e-323])
        self.assert_cpu_svg_segments([[(20, 189.2), (180, 128), (340, 66.8)]], plot=plot)

    def test_auto_y_pan_across_empty_zoom(self):
        plot = LivePlot("A", "V", 0, 5, auto_y=True)
        plot.extend([-7, 2, None, None, None, None, 8, 13])
        plot.view.select(0, 8)
        self.assertEqual(plot._curve(*plot.interval())[0], (-7, 13))
        plot.view.zoom(2)
        for delta, start, bounds in ((0, 2, None), (2, 4, (8, 13)),
                                     (-2, 2, None), (-2, 0, (-7, 2))):
            plot.view.pan(delta)
            self.assertEqual(plot.interval(), (start, start + 4))
            curve = plot._curve(*plot.interval())
            self.assertEqual(curve[0], bounds)
            self.assertEqual([len(s) for s in curve[1]], [2] if bounds else [])
            self.assertIs(plot._curve(*plot.interval()), curve)

    def test_zoom_retries_after_interrupted_curve(self):
        from unittest.mock import patch

        plot = LivePlot("A", "V", 0, 10)
        plot.extend(range(10))
        plot.view.select(0, 10)
        plot._curve(*plot.interval())
        plot.view.zoom(2, center=5)
        interval = plot.interval()
        with patch.object(plot, "envelope", side_effect=RuntimeError("interrompido")):
            with self.assertRaisesRegex(RuntimeError, "interrompido"):
                plot._curve(*interval)
        self.assertIsNone(plot._curve_cache)
        curve = plot._curve(*interval)
        self.assertEqual(len(curve[1][0]), interval[1] - interval[0])
        self.assertIs(plot._curve(*interval), curve)

    def test_pan_releases_cache_before_building_new_segments(self):
        plot = LivePlot("A", "V", 0, 5)
        plot.extend([1, 2, None, 3, 4])
        plot.view.select(0, 4)
        old = plot._curve(*plot.interval())
        envelope = plot.envelope

        def checked_envelope(*args, **kwargs):
            self.assertIsNone(plot._curve_cache)
            return envelope(*args, **kwargs)

        plot.envelope = checked_envelope
        plot.view.pan(1)
        new = plot._curve(*plot.interval())
        self.assertEqual(list(map(len, old[1])), [2, 1])
        self.assertEqual(list(map(len, new[1])), [1, 2])
        self.assertIs(plot._curve(*plot.interval()), new)

    def test_isolated_points_around_cached_line(self):
        plot = LivePlot("A", "V", 0, 5)
        plot.extend([1, None, 2, 3, None, 4])
        curve = plot._curve(*plot.interval())
        first, line, last = curve[1]
        self.assertEqual([len(first), len(line), len(last)], [1, 2, 1])
        self.assertEqual([first[0][0], last[0][0]], [20, 340])
        self.assertIs(type(first), tuple)
        self.assertIs(type(last), tuple)
        self.assertIs(line.svg_points, line.svg_points)
        self.assertIs(plot._curve(*plot.interval()), curve)

    def test_alternating_gaps_after_wrap_zoom_and_pan(self):
        plot = LivePlot("A", "V", 0, 10000, capacity=4096)
        plot.extend(i if i % 2 else None for i in range(6001))
        plot.view.select(0, 6000)

        def check(start, stop):
            self.assertEqual(plot.interval(), (start, stop))
            expected = [(i, i) if i % 2 else None for i in range(start, stop)]
            for pixels in (1, 280, 4096):
                with self.subTest(start=start, pixels=pixels):
                    self.assertEqual(list(plot.envelope(pixels, preserve_runs=True)), expected)

        check(1905, 6000)
        plot.view.zoom(3, center=4096)
        check(2731, 4731)
        plot.view.pan(1364)
        check(4095, 6001)
        plot.view.pan(-2501)
        check(1905, 3594)

    def test_zoom_pairs_after_wrap_skip_fine_index_and_keep_gaps(self):
        from array import array
        from math import nan

        plot = LivePlot("A", "V", 0, 5, capacity=128)
        plot.extend(array("d", [0] * 64 + [2, 2, nan, 4, 3, nan, nan, nan,
                                           5, 1, 2, 4, nan, 1, 0, 0] * 8))
        # As duas bordas são amostras avulsas. O centro cruza o fim físico.
        plot.view.select(113, 131)
        self.assertIsNone(plot._levels[0])
        self.assertEqual(list(plot.envelope(9, preserve_runs=True)), [
            (113, 2), None, (115, 4), (116, 3), None, None,
            (120, 5), (121, 1), (122, 2), (123, 4), None, (125, 1),
            (126, 0), (128, 2), None,
        ])
        self.assertIsNone(plot._levels[0])

    def test_mixed_block_extrema_in_acquisition_order(self):
        plot = LivePlot("A", "V", 0, 5, capacity=16)
        plot.extend([None, 4, 3, 1, None, 2, 2, None,
                     3, None, None, 1, 3, 5, 4, None])
        self.assertEqual(list(plot.envelope(1, preserve_runs=True)), [
            None, (1, 4), (3, 1), None, (5, 2), None,
            (8, 3), None, (11, 1), (13, 5), None,
        ])

    def test_zoom_fraction_and_invalid_factors(self):

        view = self.plot.view
        view.select(0, 4)
        view.probe(1)
        view.zoom(Fraction(10**400, 3), center=1)
        self.assertEqual(view.bounds, (1, 2))
        for factor in (0, -1, -10**400, float("inf"), float("nan")):
            with self.subTest(factor=factor):
                with self.assertRaises(ValueError):
                    view.zoom(factor)
                self.assertEqual((view.bounds, view.cursor), ((1, 2), 1))

    def test_zoom_at_large_absolute_index_then_pan_to_data(self):
        view = self.plot.view
        base = 10**400 + 1
        view.probe(3)
        view.select(base, base + 8)
        view.zoom(2, center=base + 2)
        self.assertEqual(view.bounds, (base + 1, base + 5))
        view.pan(-base)
        self.assertEqual(view.bounds, (1, 5))
        self.assertEqual(list(self.other.envelope(100)), [(1, 2), (2, 3), (3, 4)])
        self.assertEqual(view.cursor, 3)

    def test_zoom_large_integer_then_pan(self):
        view = self.plot.view
        view.select(0, 4)
        view.zoom(10**400, center=1)
        self.assertEqual(view.bounds, (1, 2))
        self.assertEqual(list(self.plot.envelope(100)), [(1, 1)])
        view.pan(2)
        self.assertEqual(list(self.other.envelope(100)), [(3, 4)])

    def setUp(self):
        self.plot = LivePlot("A", "V", 0, 5)
        self.plot.extend([0, 1, None, 4])
        self.other = LivePlot("B", "A", 0, 5, view=self.plot.view)
        self.other.extend([1, 2, 3, 4])
        self.window = Window(Dashboard("Teste", self.plot, self.other, columns=2))

    def layers(self):
        self.window.invalidate()
        frame = self.window.frame
        expected = list(self.window.panel.frame.flattened(0, -self.window.offset))
        # CanvasWindow desenha o fundo da janela antes do painel.
        self.assertEqual(frame.commands[0].operation, "rect")
        self.assertCountEqual(frame.commands[1:], expected)
        # A frame without cursor commands can be entirely static.
        split = getattr(frame, "dynamic_start", len(frame.commands))
        return frame.commands[:split], frame.commands[split:]

    def test_csv_selection(self):
        self.plot.view.select(1, 3)
        self.assertEqual(self.plot.csv().splitlines(), ["index,value", "1,1.0", "2,"])

    def test_csv_wrapped_stream(self):
        from io import StringIO
        plot = LivePlot("A", "V", 0, 5, capacity=4)
        self.assertEqual(plot.csv().splitlines(), ["index,value"])
        plot.extend(range(6))
        stream = StringIO(newline="")
        plot.write_csv(stream)
        self.assertEqual(stream.getvalue().splitlines(),
                         ["index,value", "2,2.0", "3,3.0", "4,4.0", "5,5.0"])

    def expired_panel(self):
        short = LivePlot("A", "V", 0, 5, capacity=4)
        view = short.view
        long = LivePlot("B", "V", 0, 5, capacity=8, view=view)
        self.window = Window(Dashboard("Teste", short, long, columns=2))
        for plot in (short, long):
            plot.extend(range(4))
        view.select(0, 2)
        view.probe(1)
        before, probes = self.layers()
        self.assertEqual(len(probes), 6)
        short.extend([4, 5])
        after, remaining = self.layers()
        self.assertNotEqual(before, after)
        self.assertIsNone(short._curve_cache)
        self.assertEqual(remaining, probes[3:])
        return view

    def test_incremental_expiration_invalidates_panel(self):
        self.expired_panel()
        self.assertEqual(len(self.layers()[1]), 3)

    def test_pan_recovers_expired_panel(self):
        view = self.expired_panel()
        view.pan(2)
        self.layers()
        view.probe(3)
        fixed, probes = self.layers()
        self.assertEqual([c.operation for c in probes], ["segment", "text", "text"] * 2)
        view.probe(2)
        updated, moved = self.layers()
        self.assertEqual(updated, fixed)
        self.assertNotEqual(moved, probes)

    def test_zoom_round_trip_after_expiration(self):
        view = self.expired_panel()
        expired, cursor = self.layers()
        view.zoom(0.5, center=0)
        self.layers()
        view.probe(3)
        expanded, both = self.layers()
        self.assertNotEqual(expanded, expired)
        self.assertEqual(len(both), 6)
        view.zoom(2, center=0)
        view.probe(1)
        self.layers()
        self.assertEqual(self.layers(), (expired, cursor))

    def fully_expired_panel(self):
        first = LivePlot("A", "V", 0, 5, capacity=4)
        view = first.view
        second = LivePlot("B", "V", 0, 5, capacity=4, view=view)
        self.window = Window(Dashboard("Teste", first, second, columns=2))
        for plot in (first, second):
            plot.extend(range(4))
        view.select(0, 2)
        view.probe(1)
        before, cursors = self.layers()
        self.assertEqual(len(cursors), 6)
        for plot in (first, second):
            plot.extend([4, 5])
        after, cursors = self.layers()
        self.assertNotEqual(before, after)
        self.assertFalse(cursors)
        for plot in (first, second):
            self.assertIsNone(plot._curve_cache)
        return first, second

    def test_both_series_expire_before_redraw(self):
        self.fully_expired_panel()
        self.assertFalse(self.layers()[1])

    def test_gap_replay_rejects_nonincreasing_indices(self):
        for index in (8, 7):
            with self.subTest(index=index):
                plot = LivePlot("A", "V", 0, 5, capacity=4)
                source = StringIO(f"index,value\n4,4\n8,2\n{index},3\n")
                batches = plot.replay_csv(source, allow_gaps=True)
                self.assertEqual(next(batches), (4, 0, 1))
                with self.assertRaises(ValueError):
                    list(batches)
                self.assertEqual(plot.count, 1)

    def test_replay_disjoint_clip(self):
        source = "index,value\n4,4\n5,5\n8,2\n9,\n10,4\n"
        plot = LivePlot("A", "V", 0, 5, capacity=4)
        batches = list(plot.replay_csv(StringIO(source), start=5, stop=10, allow_gaps=True))
        self.assertEqual(batches, [(5, 0, 1), (8, 1, 2)])
        output = StringIO()
        plot.write_replay_csv(output, batches, 5, 10)
        self.assertEqual(output.getvalue().splitlines(), ["index,value", "5,5.0", "8,2.0", "9,"])

    def test_pan_replay_across_batches(self):
        fast, slow = self.fully_expired_panel()
        fast.extend([0, None, 2, None, 4])
        view = fast.view
        view.select(2, 10)
        view.zoom(4, center=5)
        replica = LivePlot("Replay", "V", 0, 5, capacity=4)
        batches = list(replica.replay_csv(StringIO(slow.csv()), batch_size=1))
        view.pan(4)
        batches.extend(replica.replay_csv(StringIO(fast.csv()), batch_size=1))
        self.assertEqual(batches, [(4, 0, 1), (5, 1, 1), (8, 2, 1), (9, 3, 1)])
        output = StringIO()
        replica.write_replay_csv(output, iter(batches), 4, 10)
        with self.assertRaises(ValueError):
            list(LivePlot.read_csv(StringIO(output.getvalue())))
        self.assertEqual(list(LivePlot.read_csv(StringIO(output.getvalue()), allow_gaps=True)),
                         [(4, 4), (5, 5), (8, 2), (9, None)])

    def test_disjoint_csv_roundtrip(self):
        fast, slow = self.fully_expired_panel()
        fast.extend([0, None, 2, None, 4])
        view = fast.view

        def read(plot):
            return list(LivePlot.read_csv(StringIO(plot.csv())))

        view.select(2, 10)
        view.zoom(4, center=5)
        self.assertEqual(read(fast), [])
        self.assertEqual(read(slow), [(4, 4), (5, 5)])
        view.pan(4)
        self.assertEqual(read(fast), [(8, 2), (9, None)])
        self.assertEqual(read(slow), [])
        view.follow()
        self.assertEqual(read(fast), [(7, None), (8, 2), (9, None), (10, 4)])
        self.assertEqual(read(slow), [(i, i) for i in range(2, 6)])

    def test_disjoint_csv_zoom_pan_follow(self):
        fast, slow = self.fully_expired_panel()
        fast.extend(range(5))
        view = fast.view

        def check(a, b):
            for plot, indices in ((fast, a), (slow, b)):
                rows = plot.csv().splitlines()
                self.assertEqual(rows[0], "index,value")
                self.assertEqual([int(row.split(",")[0]) for row in rows[1:]], list(indices))

        view.select(2, 10)
        view.zoom(4, center=5)
        check([], [4, 5])
        view.pan(2)
        check([7], [])
        view.follow()
        check(range(7, 11), range(2, 6))

    def test_expire_while_cursor_offscreen(self):
        fast, slow = self.fully_expired_panel()
        view = fast.view
        view.select(4, 6)
        view.probe(5)
        self.layers()
        view.pan(-2)
        self.layers()
        fast.extend(range(4))
        self.layers()
        view.pan(2)
        cursor = self.layers()[1]
        self.assertEqual(sum(c.operation == "segment" for c in cursor), 1)
        self.assertEqual(view.cursor_readings((fast, slow)),
                         (("expired", None), ("value", 5)))

    def test_pan_keeps_offscreen_readings(self):
        fast, slow = self.fully_expired_panel()
        view = fast.view
        fast.extend([1, 2])
        view.select(4, 6)
        view.probe(5)
        for delta, lines in ((0, 2), (2, 0), (-4, 0), (2, 2)):
            view.pan(delta)
            cursor = self.layers()[1]
            self.assertEqual(sum(c.operation == "segment" for c in cursor), lines)
            self.assertEqual(view.cursor_readings((fast, slow)), (("value", 5),) * 2)

    def test_zoom_pan_disjoint_readings(self):
        fast, slow = self.fully_expired_panel()
        view = fast.view
        fast.extend(range(5))
        view.select(2, 10)
        view.zoom(4, center=5)
        expired = ("expired", None)
        future = ("unavailable", None)
        for delta, index, expected, lines in (
            (0, 5, (expired, ("value", 5)), 1),
            (2, 6, (expired, future), 0),
            (2, 8, (("value", 2), future), 1),
        ):
            view.pan(delta)
            view.probe(index)
            cursor = self.layers()[1]
            self.assertEqual(sum(c.operation == "segment" for c in cursor), lines)
            self.assertEqual(view.cursor_readings((fast, slow)), expected)
        view.follow()
        slow.extend([1, 2, 3])
        self.assertEqual(sum(c.operation == "segment" for c in self.layers()[1]), 2)
        self.assertEqual(view.cursor_readings((fast, slow)), (("value", 2), ("value", 3)))

    def test_follow_disjoint_cursors(self):
        fast, slow = self.fully_expired_panel()
        view = fast.view
        view.follow()
        fast.extend([0, 1, 2, 3, 4])
        background, _ = self.layers()
        for index, count in ((5, 1), (6, 0), (7, 1)):
            with self.subTest(index=index):
                view.probe(index)
                static, cursor = self.layers()
                self.assertEqual(static, background)
                self.assertEqual(sum(c.operation == "segment" for c in cursor), count)
                self.assertEqual(sum(c.operation == "text" for c in cursor), 4)
        slow.extend([4, 5])
        self.assertEqual(sum(c.operation == "segment" for c in self.layers()[1]), 2)

    def test_follow_uneven_updates(self):
        fast, slow = self.fully_expired_panel()
        fast.view.follow()
        previous, _ = self.layers()
        for active in (fast, fast, slow, fast):
            idle = slow if active is fast else fast
            cached = idle._curve_cache
            interval = idle.interval()
            start, end = active.interval()
            active.push(end % 6)
            current, _ = self.layers()
            self.assertNotEqual(current, previous)
            self.assertEqual(active.interval(), (start + 1, end + 1))
            self.assertEqual(idle.interval(), interval)
            self.assertIs(idle._curve_cache, cached)
            previous = current

    def test_follow_after_both_series_expire(self):
        first, second = self.fully_expired_panel()
        expired, _ = self.layers()
        first.view.follow()
        first.view.probe(5)
        resumed, cursors = self.layers()
        self.assertNotEqual(resumed, expired)
        self.assertEqual(len(cursors), 6)
        for plot in (first, second):
            self.assertIsNotNone(plot._curve_cache)
            plot.push(0)
        updated, _ = self.layers()
        self.assertNotEqual(updated, resumed)
        first.view.probe(6)
        fixed, moved = self.layers()
        self.assertEqual(fixed, updated)
        self.assertEqual(len(moved), 6)
        self.assertNotEqual(moved, cursors)

    def test_cursor_reuses_static_layer(self):
        self.plot.view.probe(1)
        static, dynamic = self.layers()
        self.assertEqual([c.operation for c in dynamic], ["segment", "text", "text"] * 2)
        self.plot.view.probe(2)
        updated, cursor = self.layers()
        self.assertEqual(static, updated)
        self.assertNotEqual(dynamic, cursor)

    def test_new_sample_changes_static_layer(self):
        static, _ = self.layers()
        self.plot.push(5)
        self.assertNotEqual(static, self.layers()[0])

    def test_zoom_changes_static_layer(self):
        static, _ = self.layers()
        self.plot.view.select(0, 2)
        self.assertNotEqual(static, self.layers()[0])

    def test_pan_then_probe_restores_static_curves(self):
        self.plot.extend([0, 2, 4, 1, 3] * 80)
        self.plot.view.select(10, 110)
        self.layers()
        self.plot.view.select(11, 111)
        background, moving = self.layers()
        self.assertEqual(moving[0].operation, "line")
        self.assertIn(id(moving[0]), self.window.frame.cpu_curves)
        self.plot.view.select(12, 112)
        self.assertEqual(background, self.layers()[0])
        self.plot.view.probe(50)
        fixed, cursor = self.layers()
        self.assertGreater(len(fixed), len(background))
        self.assertFalse(any(c.operation == "line" for c in cursor))
        self.plot.view.probe(51)
        self.assertEqual(fixed, self.layers()[0])

    def test_same_position_during_slow_pan_keeps_background_until_probe_changes(self):
        self.plot = LivePlot("A", "V", 0, 7, capacity=32)
        self.plot.extend(range(32))
        self.window = Window(Dashboard("Teste", self.plot))
        self.plot.focus_samples(16, 8)
        self.layers()
        self.plot.focus_samples(16, 9)
        background, moving = self.layers()
        self.assertTrue(any(c.operation == "line" for c in moving))
        for center in (9, 9, 10, 10, 11):
            self.plot.focus_samples(16, center)
            fixed, moving = self.layers()
            self.assertEqual(fixed, background)
            self.assertTrue(any(c.operation == "line" for c in moving))
        self.plot.view.probe(12)
        fixed, probe = self.layers()
        self.assertFalse(any(c.operation == "line" for c in probe))
        self.assertEqual(self.layers()[0], fixed)

    def test_periodic_pan_changes_index_without_rebuilding_background(self):
        a = LivePlot("A", "V", 0, 7, capacity=128)
        b = LivePlot("B", "V", 0, 7, capacity=128, view=a.view)
        a.extend([0, None, 7, None] * 32)
        b.extend([1, 2, None, 5] * 32)
        self.window = Window(Dashboard("Período", a, b, columns=2))
        a.focus_samples(64, 32)
        background, _ = self.layers()
        for center in (36, 37, 41, 41, 40, 36, 32):
            a.focus_samples(64, center)
            fixed, moving = self.layers()
            self.assertEqual(len(fixed), len(background))
            self.assertEqual(fixed, background)
            self.assertEqual(sum(c.operation == "text" and c.args[2] == f"#{center}"
                                 for c in moving), 2)
        a.view.probe(33)
        fixed, cursor = self.layers()
        self.assertGreater(len(fixed), len(background))
        self.assertFalse(any(c.operation in ("line", "circle") for c in cursor))
        a.view.probe(34)
        self.assertEqual(self.layers()[0], fixed)

    def test_moving_zoom_crosses_single_sample_and_full_gap_without_stale_curve(self):
        plot = LivePlot("A", "V", 0, 7, capacity=128)
        plot.extend([0, 7] * 32 + [None] * 32 + [7, 0] * 16)
        self.window = Window(Dashboard("Zoom", plot))
        plot.focus_samples(32, 32)
        background, _ = self.layers()
        for width, center, kind in ((16, 32, "line"), (15, 32, "line"), (2, 32, "line"),
                                    (1, 32, "circle"), (1, 80, None), (1, 96, "circle"),
                                    (8, 110, "line"), (16, 110, "line")):
            plot.focus_samples(width, center)
            fixed, moving = self.layers()
            self.assertEqual(fixed, background)
            self.assertEqual([c.operation for c in moving if c.operation in ("circle", "line")],
                             [kind] if kind else [])
            if kind is None:
                self.assertFalse(self.window._last_cpu_curves)
                self.assertTrue(any(c.operation == "text" and c.args[2] == "— V" for c in moving))
        plot.view.probe(111)
        fixed, cursor = self.layers()
        self.assertGreater(len(fixed), len(background))
        self.assertFalse(any(c.operation == "line" for c in cursor))

    def test_short_peak_lines_stay_accelerated_on_both_sides_of_zoom_threshold(self):
        self.plot = LivePlot("A", "V", 0, 7, capacity=32)
        self.plot.extend([0, 7] * 16)
        self.window = Window(Dashboard("Teste", self.plot))
        for width in (17, 16, 15, 12, 2):
            with self.subTest(width=width):
                self.plot.focus_samples(width, 16)
                self.layers()
                frame = self.window.frame
                line, = self.window._last_cpu_curves
                self.assertEqual(line.operation, "line")
                self.assertEqual(len(line.args[0]), width)
                self.assertIn(id(line), frame.cpu_curves)

    def test_moving_layer_keeps_tile_order_across_empty_plot_and_group(self):
        a = LivePlot("A", "V", 0, 7, capacity=128)
        b = LivePlot("B", "V", 0, 7, capacity=128, view=a.view)
        empty = LivePlot("Vazio", "V", 0, 7, capacity=128, view=a.view)
        a.extend([0, None, 7, None] * 32)
        b.extend([1, 2, None, 5] * 16 + [3, 4, None, 6] * 16)
        empty.extend([None] * 128)
        board = Dashboard("Teste", a, empty, columns=2)
        board.group("Segundo grupo", b)
        board.button("Medir", lambda: None)
        self.window = Window(board)
        a.focus_samples(64, 32)
        fixed, moving = self.layers()
        curves = self.window._last_cpu_curves
        self.assertEqual(tuple(moving[:len(curves)]), curves)
        self.assertEqual([cmd.operation for cmd in curves[:32]], ["circle"] * 32)
        self.assertEqual([cmd.operation for cmd in curves[32:]], ["line"] * 16 + ["circle"])
        self.assertEqual(sum(cmd.operation == "segment" for cmd in moving[len(curves):]), 3)
        self.assertTrue(any(cmd.operation == "text" and cmd.args[2] == "Medir" for cmd in fixed))
        a.view.pan(4)
        self.assertEqual(fixed, self.layers()[0])
        a.view.probe(35)
        still, cursor = self.layers()
        self.assertEqual([c for c in still if id(c) in self.window.frame.cpu_curves],
                         list(self.window._last_cpu_curves))
        self.assertFalse(any(c.operation in ("line", "circle") for c in cursor))

    def test_zoom_across_sixteen_dots_uses_one_style_for_each_mixed_run(self):
        plot = LivePlot("A", "V", 0, 5, capacity=128)
        plot.extend([2, None, 1, 2, 3, 4, 5, None] * 16)
        self.window = Window(Dashboard("Teste", plot))
        for count in (16, 15, 2, 1, 16):
            with self.subTest(count=count):
                plot.focus_samples(count * 8, 0)
                self.layers()
                curves = self.window._last_cpu_curves
                self.assertEqual([c.operation for c in curves], ["circle", "line"] * count)
                self.assertEqual(self.window.frame.cpu_curves, set(map(id, curves)))

    def test_isolated_samples_move_without_rebuilding_background(self):
        self.plot = LivePlot("A", "V", 0, 7, capacity=128)
        self.plot.extend([0, None, 7, None] * 32)
        self.window = Window(Dashboard("Teste", self.plot))
        view = self.plot.view
        view.select(0, 128)
        self.layers()
        view.zoom(2, center=0)
        background, moving = self.layers()
        points = [c for c in moving if c.operation == "circle"]
        self.assertEqual(len(points), 32)
        self.assertEqual(self.window.frame.cpu_curves, set(map(id, points)))
        self.assertFalse(any(c.operation == "line" for c in moving))
        view.pan(1)
        static, moving = self.layers()
        self.assertEqual(static, background)
        shifted = [c for c in moving if c.operation == "circle"]
        self.assertEqual(len(shifted), 32)
        self.assertNotEqual(shifted, points)
        view.probe(1)
        fixed, cursor = self.layers()
        self.assertFalse(any(c.operation == "circle" for c in cursor))
        self.assertTrue(any(c.operation == "text" and c.args[2] == "— V" for c in cursor))
        view.probe(2)
        self.assertEqual(fixed, self.layers()[0])

    def test_fragmented_zoom_and_pan_keep_each_short_run_separate(self):
        self.plot = LivePlot("A", "V", 0, 7, capacity=128)
        self.plot.extend([0, 1, 2, 3, 4, 5, 6, None] * 16)
        self.window = Window(Dashboard("Teste", self.plot))
        view = self.plot.view
        view.select(0, 128)
        self.layers()
        view.zoom(2, center=0)
        background, moving = self.layers()
        lines = [cmd for cmd in moving if cmd.operation == "line"]
        self.assertEqual([len(cmd.args[0]) for cmd in lines], [7] * 8)
        self.assertEqual(self.window.frame.cpu_curves, set(map(id, lines)))
        view.pan(2)
        static, moving = self.layers()
        self.assertEqual(static, background)
        self.assertEqual([len(cmd.args[0]) for cmd in moving if cmd.operation == "line"],
                         [5] + [7] * 7 + [2])
        view.probe(7)
        fixed, cursor = self.layers()
        self.assertFalse(any(c.operation == "line" for c in cursor))
        view.probe(8)
        self.assertEqual(fixed, self.layers()[0])

    def test_gap_keeps_isolated_sample_and_separate_lines(self):
        self.plot.extend([1] * 40 + [None, 3, None] + [2] * 40)
        self.plot.view.select(5, 85)
        self.layers()
        self.plot.view.select(6, 86)
        _, moving = self.layers()
        self.assertEqual([c.operation for c in moving[:3]], ["line", "circle", "line"])
        self.assertEqual(self.window.frame.cpu_curves, set(map(id, moving[:3])))

    def assert_cpu_svg_segments(self, expected, *, plot=None):
        from xml.etree import ElementTree
        from pymtiger.core import DARK

        plot = self.plot if plot is None else plot
        drawing = plot.drawing()
        commands = drawing.commands[drawing.cpu_curve_start:drawing.cpu_probe_start]
        cpu = [list(c.args[0]) if c.operation == "line" else [c.args[:2]]
               for c in commands]
        self.assertEqual([[(round(x, 6), round(y, 6)) for x, y in segment]
                          for segment in cpu], expected)
        svg = []
        for node in ElementTree.fromstring("<svg>" + plot.svg() + "</svg>").iter():
            if node.tag == "polyline" and node.get("stroke") == DARK.secondary:
                svg.append([tuple(map(float, pair.split(",")))
                            for pair in node.get("points").split()])
            elif node.tag == "circle" and node.get("fill") == DARK.secondary:
                svg.append([(float(node.get("cx")), float(node.get("cy")))])
        # Only polylines use six significant digits. Circles keep full precision.
        self.assertEqual(svg, [
            segment if len(segment) == 1 else
            [(float(f"{x:g}"), float(f"{y:g}")) for x, y in segment]
            for segment in cpu])

    def test_zoom_to_single_gap_svg(self):
        self.plot.extend([None, 5])
        view = self.plot.view
        view.select(4, 6)
        self.assert_cpu_svg_segments([[(340, 60)]])
        view.zoom(2, center=4)
        self.assertEqual(self.plot.interval(), (4, 5))
        self.assert_cpu_svg_segments([])
        self.assertNotIn("Sem amostras no intervalo", self.plot.svg())

    def test_svg_reading_after_pan_back_to_gap(self):
        self.plot.view.select(2, 3)
        for step, reading, segments in [(0, "— V", []), (1, "4 V", [[(20, 87.2)]]),
                                        (-1, "— V", [])]:
            with self.subTest(step=step):
                self.plot.view.pan(step)
                self.assert_cpu_svg_segments(segments)
                self.assertIn(f">{reading}</text>", self.plot.svg())

    def assert_svg_cursor_x(self, plot, expected):
        from xml.etree import ElementTree
        lines = [node for node in ElementTree.fromstring(f"<svg>{plot.svg()}</svg>").iter()
                 if node.tag.endswith("line") and node.get("stroke-dasharray")
                 and node.get("y1") == "60" and node.get("y2") == "196"]
        drawing = plot.drawing()
        a, b = plot.interval()
        start = drawing.cpu_probe_start if a < b else 0
        markers = [c.args for c in drawing.commands[start:]
                   if c.operation == "segment" and c.args[-1]]
        count = int(expected is not None)
        self.assertEqual(len(lines), count)
        self.assertEqual(len(markers), count)
        if count:
            for key, index in (("x1", 0), ("x2", 2)):
                self.assertAlmostEqual(float(lines[0].get(key)), expected)
                self.assertAlmostEqual(markers[0][index], expected)

    def test_single_sample_center_projection(self):
        plot = LivePlot("A", "V", 0, 5)
        plot.extend([1, None, 3, 4])
        view = plot.view
        for index in range(4):
            with self.subTest(index=index):
                view.select(0, 4)
                view.probe(index)
                view.zoom(4, center=index)
                self.assertEqual(plot.interval(), (index, index + 1))
                self.assert_svg_cursor_x(plot, 20)
                for step in (-1, 1):
                    neighbor = index + step
                    if 0 <= neighbor < 4:
                        view.pan(step)
                        self.assertEqual(plot.interval(), (neighbor, neighbor + 1))
                        self.assert_svg_cursor_x(plot, None)
                        self.assertEqual(view.cursor, index)
                        view.pan(-step)
                        self.assert_svg_cursor_x(plot, 20)

    def test_single_sample_eviction_during_pan(self):
        short = LivePlot("A", "V", 0, 5, capacity=4)
        view = short.view
        long = LivePlot("B", "V", 0, 5, capacity=8, view=view)
        for plot in (short, long):
            plot.extend([1, 2, 3, 4])
        view.select(0, 4)
        view.zoom(4, center=0)
        view.probe(0)
        self.assert_svg_cursor_x(short, 20)
        view.pan(1)
        for plot in (short, long):
            plot.extend([5])
        view.pan(-1)
        self.assert_svg_cursor_x(short, None)
        self.assert_svg_cursor_x(long, 20)
        channels = {"A": short, "B": long}
        self.assertEqual(view.cursor_csv(channels).splitlines()[1:],
                         ["0,A,expired,", "0,B,value,1.0"])
        view.pan(1)
        view.probe(1)
        self.assertEqual(view.cursor_csv(channels).splitlines()[1:],
                         ["1,A,value,2.0", "1,B,value,2.0"])
        for plot in (short, long):
            self.assert_svg_cursor_x(plot, 20)

        view.zoom(Fraction(1, 3))
        self.assertEqual(short.interval(), (1, 3))
        self.assertEqual(long.interval(), (0, 3))
        self.assert_svg_cursor_x(short, 20)
        self.assert_svg_cursor_x(long, 180)
        view.pan(1)
        for plot in (short, long):
            self.assertEqual(plot.interval(), (1, 4))
            self.assert_svg_cursor_x(plot, 20)
        view.pan(-1)
        self.assert_svg_cursor_x(short, 20)
        self.assert_svg_cursor_x(long, 180)
        self.assertEqual(view.cursor, 1)
        short.extend([None])
        long.extend([0])
        self.assertEqual(short.interval(), (2, 3))
        self.assert_svg_cursor_x(short, None)
        self.assert_svg_cursor_x(long, 180)
        self.assertEqual(view.cursor_csv(channels).splitlines()[1:],
                         ["1,A,expired,", "1,B,value,2.0"])
        for plot in (short, long):
            plot.extend([1])
        self.assert_svg_cursor_x(short, None)
        self.assert_svg_cursor_x(long, 180)
        view.pan(3)
        view.probe(4)
        for plot in (short, long):
            self.assertEqual(plot.interval(), (3, 6))
            self.assert_svg_cursor_x(plot, 180)
        self.assertEqual(short.selection_stats(include_indices=True),
                         dict(count=2, min=4, max=5, mean=4.5, min_index=3, max_index=4))
        self.assertEqual(long.selection_stats(include_indices=True),
                         dict(count=3, min=0, max=5, mean=3, min_index=5, max_index=4))
        self.assertEqual(LivePlot.table_csv(channels, shared_view=True).splitlines(),
                         ["index,A,B", "3,4.0,4.0", "4,5.0,5.0", "5,,0.0"])
        self.assertEqual(view.cursor, 4)

        view.zoom(3, center=5)
        view.probe(5)
        self.assertEqual(view.bounds, (5, 6))
        self.assertEqual(view.cursor_csv(channels).splitlines()[1:],
                         ["5,A,gap,", "5,B,value,0.0"])
        self.assertEqual(short.selection_stats()["count"], 0)
        self.assertEqual(long.selection_stats()["mean"], 0)
        view.pan(-1)
        self.assertEqual(view.cursor, 5)
        for plot in (short, long):
            self.assert_svg_cursor_x(plot, None)
            self.assertEqual(plot.selection_stats()["mean"], 5)
        view.pan(1)
        self.assertEqual(LivePlot.table_csv(channels, shared_view=True).splitlines(),
                         ["index,A,B", "5,,0.0"])
        for plot in (short, long):
            plot.extend([2, 3, 4])
        self.assertEqual(view.cursor_csv(channels).splitlines()[1:],
                         ["5,A,expired,", "5,B,value,0.0"])
        self.assertEqual(view.bounds, (5, 6))
        self.assertEqual(short.selection_stats()["count"], 0)
        self.assertEqual(long.selection_stats(include_indices=True)["min_index"], 5)
        view.pan(1)
        self.assertEqual(LivePlot.table_csv(channels, shared_view=True).splitlines(),
                         ["index,A,B", "6,1.0,1.0"])
        self.assertEqual(view.measurement_csv(channels, 5, 6).splitlines()[1:], [
            "A,5,expired,,6,value,1.0,", "B,5,value,0.0,6,value,1.0,1.0"])
        self.assertEqual(view.measurement_csv(channels, 6, 5).splitlines()[1:], [
            "A,6,value,1.0,5,expired,,", "B,6,value,1.0,5,value,0.0,-1.0"])
        self.assertEqual((view.bounds, view.cursor), ((6, 7), 5))

        exported = LivePlot.table_csv(channels, shared_view=True)
        a = LivePlot("A", "V", 0, 5)
        b = LivePlot("B", "A", 0, 5, view=a.view)
        restored = {"A": a, "B": b}
        batches = list(LivePlot.replay_table(restored, StringIO(exported)))
        self.assertEqual(a.view.probe_original(6, batches), 0)
        self.assertEqual(a.view.cursor_csv(restored, batches=batches).splitlines()[1:],
                         ["6,A,value,1.0", "6,B,value,1.0"])

        self.assertIsNone(a.view.probe_original(5, batches))
        self.assertEqual(a.view.cursor, 0)
        output = StringIO()
        LivePlot.write_replay_table(restored, output, batches, 5, 7)
        self.assertEqual(output.getvalue(), exported)

        a.view.select(0, 1)
        for delta, expected in [(1, "index,A,B"), (-1, exported.strip())]:
            a.view.pan(delta)
            visible = StringIO()
            LivePlot.write_replay_table(restored, visible, batches, 5, 7, visible_only=True)
            self.assertEqual(visible.getvalue().splitlines(), expected.splitlines())
            stats = LivePlot.replay_table_stats(
                restored, batches, 5, 7, visible_only=True, include_indices=True)
            for name in restored:
                row = stats[name]
                self.assertEqual(row["count"], 0 if delta > 0 else 1)
                if delta < 0:
                    self.assertEqual((row["min_index"], row["max_index"]), (6, 6))
                    self.assertEqual(row["mean"], 1.0)
            self.assertEqual(a.view.cursor, 0)

    def test_shared_cursor_zoom_unequal_retention(self):
        view = self.plot.view
        short = LivePlot("Short", "V", 0, 5, capacity=4, view=view)
        long = LivePlot("Long", "A", 0, 5, capacity=8, view=view)
        for channel in (short, long):
            channel.extend([1] * 7)
        view.select(0, 8)
        view.zoom(2, center=4)
        view.cursor = 4
        self.assertEqual(short.interval(), (3, 6))
        self.assertEqual(long.interval(), (2, 6))
        self.assert_svg_cursor_x(short, 180)
        self.assert_svg_cursor_x(long, 20 + 640 / 3)
        view.pan(1)
        for channel in (short, long):
            self.assert_svg_cursor_x(channel, 20 + 320 / 3)
        view.pan(-2)
        for channel in (short, long):
            self.assert_svg_cursor_x(channel, 340)
        view.pan(-1)
        for channel in (short, long):
            self.assertNotIn(">#4</text>", channel.svg())
        view.pan(2)
        self.assert_svg_cursor_x(short, 180)
        self.assert_svg_cursor_x(long, 20 + 640 / 3)

        for channel in (short, long):
            channel.extend([2, 3])
        self.assertEqual(short.interval(), (5, 6))
        self.assertNotIn(">#4</text>", short.svg())
        self.assertEqual(view.cursor, 4)
        self.assert_svg_cursor_x(long, 20 + 640 / 3)

        view.follow()
        self.assert_svg_cursor_x(short, None)
        self.assert_svg_cursor_x(long, 20 + 960 / 7)
        for channel in (short, long):
            channel.extend([3] * 4)
            self.assert_svg_cursor_x(channel, None)
            self.assertNotIn(">#4</text>", channel.svg())
        self.assertEqual(view.cursor, 4)

        view.select(5, 9)
        self.assertIsNone(long.probe_selection_start(common_with=[short]))
        self.assertEqual(view.cursor, 4)
        view.follow()
        self.assertEqual(long.probe_selection_start(common_with=[short]), 9)
        self.assert_svg_cursor_x(short, 20)
        self.assert_svg_cursor_x(long, 20 + 1280 / 7)

    def test_probe_selection_start_notifications(self):
        view = self.plot.view
        empty = LivePlot("Empty", "A", 0, 5, view=view)
        events = []
        self.addCleanup(view.connect(lambda state: events.append(state.cursor)))
        self.assertIsNone(self.plot.probe_selection_start(common_with=[empty]))
        self.assertEqual(events, [])
        self.assertEqual(self.plot.probe_selection_start(common_with=[self.other]), 0)
        self.assertEqual(events, [0])

    def test_recover_partial_batch_cpu(self):
        self.check_batch_retention(False, 1, ["11,A,value,1.0", "11,B,value,2.0"])

    def test_recover_expired_batch_cpu(self):
        self.check_batch_retention(True, 2, ["40,A,gap,", "40,B,value,3.0"])

    def check_batch_retention(self, expire_first, cursor, expected):
        from io import StringIO
        a = LivePlot("A", "V", 0, 5, capacity=4)
        b = LivePlot("B", "V", 0, 5, capacity=8, view=a.view)
        channels = {"A": a, "B": b}
        parts = [("first", StringIO("index,A,B\n10,0,1\n11,1,2\n")),
                 ("last", StringIO("index,A,B\n40,,3\n41,4,4\n42,5,5\n"))]
        if expire_first:
            parts.append(("tail", StringIO("index,A,B\n43,2,1\n")))
        batches = list(LivePlot.replay_table_parts(channels, parts))
        view = a.view
        view.select(0, 4)
        self.assertEqual(a.probe_selection_start(common_with=[b]), cursor)
        self.assertEqual(view.cursor_csv(channels, batches=batches).splitlines()[1:], expected)
        if expire_first:
            view.select(0, 1)
            self.assertIsNone(b.probe_selection_start(common_with=[a]))
            self.assertEqual(view.cursor, 2)
            self.assertEqual(view.cursor_csv(channels, batches=batches).splitlines()[1:], expected)
            rows = view.measurement_csv(channels, 11, 43, batches=iter(batches))
            self.assertEqual(rows.splitlines()[1:], [
                "A,11,expired,,43,value,2.0,",
                "B,11,value,2.0,43,value,1.0,-1.0",
            ])
            self.assertEqual(view.cursor, 2)
            view.select(0, 4)
        view.zoom(2, center=3)
        self.assertEqual(a.probe_selection_start(common_with=[b]), 2)
        for delta, position in [(1, None), (-1, 20)]:
            view.pan(delta)
            for channel in channels.values():
                self.assert_svg_cursor_x(channel, position)
            self.assertEqual(view.cursor_csv(channels, batches=iter(batches)).splitlines()[1:],
                             ["40,A,gap,", "40,B,value,3.0"])

        rows = view.measurement_csv(channels, 10, 41, batches=iter(batches))
        self.assertEqual(rows.splitlines()[1:], [
            "A,10,expired,,41,value,4.0,",
            "B,10,value,1.0,41,value,4.0,3.0",
        ])
        self.assertEqual(view.cursor, 2)

        if expire_first:
            view.probe(5)
            for delta, position in [(2, 340), (-1, None)]:
                view.pan(delta)
                for channel in channels.values():
                    self.assert_svg_cursor_x(channel, position)
                self.assertEqual(view.cursor_csv(channels, batches=batches).splitlines()[1:],
                                 ["43,A,value,2.0", "43,B,value,1.0"])

    def test_both_channels_expire_cursor_cpu(self):
        from io import StringIO

        a = LivePlot("A", "V", 0, 5, capacity=4)
        b = LivePlot("B", "V", 0, 5, capacity=4, view=a.view)
        channels = {"A": a, "B": b}
        view = a.view
        parts = [("old", StringIO("index,A,B\n42,5,5\n43,2,1\n")),
                 ("new", StringIO("index,A,B\n70,,3\n71,4,4\n72,5,5\n73,2,1\n"))]
        replay = LivePlot.replay_table_parts(channels, parts)
        batches = [next(replay)]
        view.probe(1)
        view.select(0, 1)
        batches.extend(replay)
        self.assertIsNone(a.probe_selection_start(common_with=[b]))
        self.assertEqual(view.cursor_csv(channels, batches=batches).splitlines()[1:],
                         ["43,A,expired,", "43,B,expired,"])
        view.select(0, 5)
        self.assertEqual(b.probe_selection_start(common_with=[a]), 2)
        self.assertEqual(view.cursor_csv(channels, batches=batches).splitlines()[1:],
                         ["70,A,gap,", "70,B,value,3.0"])
        view.zoom(2, center=3)
        for delta, position in [(1, None), (-1, 20)]:
            view.pan(delta)
            for channel in channels.values():
                self.assert_svg_cursor_x(channel, position)
            self.assertEqual(view.cursor, 2)

        for start, stop, expected in [
            (43, 70, ["A,43,expired,,70,gap,,", "B,43,expired,,70,value,3.0,"]),
            (70, 43, ["A,70,gap,,43,expired,,", "B,70,value,3.0,43,expired,,"]),
        ]:
            with self.subTest(start=start, stop=stop):
                rows = view.measurement_csv(channels, start, stop, batches=iter(batches))
                self.assertEqual(rows.splitlines()[1:], expected)
                self.assertEqual(view.cursor, 2)

        b.push(1)
        self.assertEqual(view.cursor_readings([a, b]), (("gap", None), ("expired", None)))
        self.assertEqual(a.probe_selection_start(common_with=[b]), 3)
        self.assertEqual(view.cursor_csv(channels, batches=batches).splitlines()[1:],
                         ["71,A,value,4.0", "71,B,value,4.0"])

        def resume():
            stream = StringIO("index,A,B\n75,3,2\n76,5,1\n")
            return list(LivePlot.replay_table(channels, stream, check_history=True))

        with self.assertRaisesRegex(ValueError, "Contagens locais diferentes"):
            resume()
        self.assertEqual((a.count, b.count, view.cursor), (6, 7, 3))
        a.push(None)
        batches.extend(resume())
        self.assertEqual((a.count, b.count), (9, 9))
        self.assertEqual(view.cursor_readings([a, b]), (("expired", None),) * 2)
        view.select(7, 8)
        self.assertEqual(b.probe_selection_start(common_with=[a]), 7)
        self.assertEqual(view.cursor_csv(channels, batches=batches).splitlines()[1:],
                         ["75,A,value,3.0", "75,B,value,2.0"])
        view.select(5, 9)
        view.zoom(2, center=9)
        for delta, position in [(1, None), (-1, 20)]:
            view.pan(delta)
            for channel in channels.values():
                self.assert_svg_cursor_x(channel, position)
            rows = view.measurement_csv(channels, 75, 76, batches=iter(batches))
            self.assertEqual(rows.splitlines()[1:], [
                "A,75,value,3.0,76,value,5.0,2.0",
                "B,75,value,2.0,76,value,1.0,-1.0"])
            self.assertEqual(view.cursor, 7)

        self.assertIsNone(view.probe_original(74, batches))
        self.assertEqual(view.cursor, 7)
        rows = view.measurement_csv(channels, 73, 75, batches=batches)
        self.assertEqual(rows.splitlines()[1:], [
            "A,73,value,2.0,75,value,3.0,1.0",
            "B,73,value,1.0,75,value,2.0,1.0"])
        view.follow()
        batches.extend(LivePlot.replay_table(
            channels, StringIO("index,A,B\n77,1,4\n78,2,3\n"), check_history=True))
        self.assertIsNone(view.bounds)
        self.assertEqual(view.cursor, 7)
        rows = view.measurement_csv(channels, 73, 75, batches=batches)
        self.assertEqual(rows.splitlines()[1:], [
            "A,73,expired,,75,value,3.0,",
            "B,73,expired,,75,value,2.0,"])
        batches.extend(LivePlot.replay_table(
            channels, StringIO("index,A,B\n79,,5\n"), check_history=True))
        output = StringIO()
        LivePlot.write_replay_table(channels, output, iter(batches), 73, 80)
        self.assertEqual(output.getvalue().splitlines(), [
            "index,A,B", "76,5.0,1.0", "77,1.0,4.0", "78,2.0,3.0", "79,,5.0"])
        self.assertEqual(view.cursor_csv(channels, batches=batches).splitlines()[1:],
                         ["75,A,expired,", "75,B,expired,"])
        restored = LivePlot("A", "V", 0, 5, capacity=4)
        pair = {"A": restored, "B": LivePlot("B", "V", 0, 5, capacity=4, view=restored.view)}
        output.seek(0)
        runs = list(LivePlot.replay_table(pair, output, batch_size=2))
        restored.view.select(1, 3)
        for delta, expected in [(0, ["77,1.0,4.0", "78,2.0,3.0"]),
                                (1, ["78,2.0,3.0", "79,,5.0"])]:
            restored.view.pan(delta)
            visible = StringIO()
            LivePlot.write_replay_table(pair, visible, runs, 76, 80, visible_only=True)
            self.assertEqual(visible.getvalue().splitlines()[1:], expected)
        stats = LivePlot.replay_table_stats(
            pair, iter(runs), 76, 80, visible_only=True, include_indices=True)
        self.assertEqual(stats, {
            "A": dict(count=1, min=2, max=2, mean=2, min_index=78, max_index=78),
            "B": dict(count=2, min=3, max=5, mean=4, min_index=78, max_index=79),
        })
        self.assertEqual(restored.view.bounds, (2, 4))
        restored.view.zoom(2, center=3)
        self.assertEqual(restored.view.bounds, (3, 4))
        self.assertEqual(LivePlot.replay_table_stats(
            pair, iter(runs), 76, 80, visible_only=True, include_indices=True), {
            "A": dict(count=0, min=None, max=None, mean=None, min_index=None, max_index=None),
            "B": dict(count=1, min=5, max=5, mean=5, min_index=79, max_index=79),
        })
        restored.view.probe_original(79, runs)
        for shift, row in [(-1, "78,2.0,3.0"), (1, "79,,5.0")]:
            restored.view.pan(shift)
            visible = StringIO()
            LivePlot.write_replay_table(pair, visible, runs, 76, 80, visible_only=True)
            self.assertEqual(visible.getvalue().splitlines(), ["index,A,B", row])
            self.assertEqual(restored.view.cursor_csv(pair, batches=runs).splitlines()[1:],
                             ["79,A,gap,", "79,B,value,5.0"])

    def test_zoom_keeps_explicit_sample_visible(self):
        view = self.plot.view
        for start in (-4, 0, 2**54):
            for width in (2, 5, 8):
                for center in range(start, start + width):
                    for factor in (1.5, 2, 16):
                        with self.subTest(start=start, width=width, center=center, factor=factor):
                            view.select(start, start + width)
                            view.zoom(factor, center=center)
                            left, right = view.bounds
                            self.assertTrue(left <= center < right)
                            self.assertEqual(right - left, max(1, round(width / factor)))

    def test_recovered_gap_cursor_csv_cpu_svg(self):
        view = self.plot.view
        channels = {"A": self.plot, "B": self.other}
        view.select(0, 4)
        view.zoom(2, center=3)
        self.assertEqual(self.plot.probe_selection_start(common_with=[self.other]), 2)
        self.assertEqual(view.cursor_csv(channels).splitlines(),
                         ["index,channel,state,value", "2,A,gap,", "2,B,value,3.0"])
        for channel in channels.values():
            self.assert_svg_cursor_x(channel, 20)
            self.assertIn(">#2</text>", channel.svg())
        original = view.cursor_csv(channels)
        batches = [(10, 0, 2), (40, 2, 2)]
        self.assertEqual(view.cursor_csv(channels, batches=batches).splitlines()[1:],
                         ["40,A,gap,", "40,B,value,3.0"])
        rows = view.measurement_csv(channels, 11, 40, batches=iter(batches))
        self.assertEqual(rows.splitlines()[1:], [
            "A,11,value,1.0,40,gap,,",
            "B,11,value,2.0,40,value,3.0,1.0",
        ])
        self.assertEqual(view.cursor, 2)
        for delta, position in [(1, None), (-1, 20)]:
            view.pan(delta)
            for channel in channels.values():
                self.assert_svg_cursor_x(channel, position)
            self.assertEqual(view.cursor_csv(channels), original)
            reverse = view.measurement_csv(channels, 40, 11, batches=iter(batches))
            self.assertEqual(reverse.splitlines()[1:], [
                "A,40,gap,,11,value,1.0,",
                "B,40,value,3.0,11,value,2.0,-1.0",
            ])
            self.assertEqual(view.cursor, 2)

        view.pan(1)
        self.assertEqual(self.other.probe_selection_start(common_with=[self.plot]), 3)
        self.assertEqual(view.cursor_csv(channels).splitlines()[1:],
                         ["3,A,value,4.0", "3,B,value,4.0"])
        self.assertEqual(view.cursor_csv(channels, batches=iter(batches)).splitlines()[1:],
                         ["41,A,value,4.0", "41,B,value,4.0"])
        rows = view.measurement_csv(channels, 11, 41, batches=iter(batches))
        self.assertEqual(rows.splitlines()[1:], [
            "A,11,value,1.0,41,value,4.0,3.0",
            "B,11,value,2.0,41,value,4.0,2.0",
        ])
        self.assertEqual(view.cursor, 3)

    def test_probe_selection_start_gap_and_foreign_view(self):
        self.plot.view.select(2, 4)
        self.assertEqual(self.plot.probe_selection_start(common_with=[self.other]), 2)
        self.assertIn(">— V</text>", self.plot.svg())
        self.assert_svg_cursor_x(self.other, 20)
        self.plot.view.probe(3)
        with self.assertRaises(ValueError):
            self.plot.probe_selection_start(common_with=[self.other, LivePlot("X", "V", 0, 5)])
        self.assertEqual(self.plot.view.cursor, 3)

    def test_common_histogram_pan_over_gaps(self):
        a = LivePlot("A", "V", 0, 10, capacity=4)
        b = LivePlot("B", "V", 0, 10, capacity=8, view=a.view)
        pair = {"A": a, "B": b}
        source = StringIO("index,A,B\n0,1,9\n1,2,8\n2,,\n3,,\n")
        list(LivePlot.replay_table(pair, source, batch_size=2, allow_gaps=True))
        a.view.follow()
        a.view.select(0, 4)
        a.view.zoom(2, center=1)
        for delta, expected in [(0, ((2, 0), (0, 2))), (1, ((1, 0), (0, 1))),
                                (1, ((0, 0), (0, 0))),
                                (-2, ((2, 0), (0, 2)))]:
            a.view.pan(delta)
            for channel, counts in zip(pair.values(), expected):
                self.assertEqual(channel.selection_histogram(2, common_with=pair.values()), counts)
                output = StringIO()
                channel.write_selection_histogram_csv(
                    output, 2, common_with=pair.values(), header=False)
                rows = output.getvalue().splitlines()
                self.assertEqual([tuple(map(float, row.split(","))) for row in rows],
                                 [(0, 5, counts[0]), (5, 10, counts[1])])

    def test_missing_uses_common_retention_after_follow(self):
        a = LivePlot("A", "V", 0, 10, capacity=2)
        b = LivePlot("B", "V", 0, 10, capacity=4, view=a.view)
        pair = {"A": a, "B": b}
        source = StringIO("index,A,B\n60,1,\n61,2,\n70,,3\n71,,4\n")
        runs = list(LivePlot.replay_table(pair, source, batch_size=2, allow_gaps=True))

        def counts(channels):
            rows = LivePlot.replay_table_stats(
                channels, iter(runs), 60, 72, visible_only=True, include_missing=True)
            return {k: (v["count"], v["missing"]) for k, v in rows.items()}

        a.view.select(0, 2)
        self.assertEqual(counts(pair), {"A": (0, 0), "B": (0, 0)})
        self.assertEqual(counts({"B": b}), {"B": (0, 2)})
        a.view.follow()
        self.assertEqual(counts(pair), {"A": (0, 2), "B": (2, 0)})
        self.assertEqual(counts({"B": b}), {"B": (2, 2)})

    def test_tied_extrema_track_first_visible_source_index(self):
        a = LivePlot("A", "V", 0, 10)
        pair = {"A": a, "B": LivePlot("B", "V", 0, 10, view=a.view)}
        source = StringIO("index,A,B\n80,2,\n81,7,4\n90,2,4\n91,7,\n")
        runs = list(LivePlot.replay_table(pair, source, batch_size=1, allow_gaps=True))

        def check(low, high, constant):
            stats = LivePlot.replay_table_stats(
                pair, iter(runs), 80, 92, visible_only=True, include_indices=True)
            for name, expected in [("A", (low, high)), ("B", (constant, constant))]:
                channel = stats[name]
                self.assertEqual((channel["min_index"], channel["max_index"]), expected)

        check(80, 81, 81)
        a.view.select(0, 4)
        a.view.zoom(2, center=0)
        check(80, 81, 81)
        a.view.pan(2)
        check(90, 91, 90)
        a.view.follow()
        check(80, 81, 81)

    def test_tied_extrema_after_partial_batch_eviction(self):
        a = LivePlot("A", "V", 0, 10, capacity=4)
        pair = {"A": a, "B": LivePlot("B", "V", 0, 10, capacity=8, view=a.view)}
        source = StringIO("index,A,B\n80,2,4\n81,7,4\n82,5,4\n90,2,4\n91,7,4\n")
        runs = list(LivePlot.replay_table(pair, source, batch_size=3, allow_gaps=True))

        def check(start, expected):
            stats = LivePlot.replay_table_stats(
                pair, iter(runs), start, 92, visible_only=True, include_indices=True)
            self.assertEqual([(stats[k]["min_index"], stats[k]["max_index"])
                              for k in pair], expected)

        check(80, [(90, 81), (81, 81)])
        check(83, [(90, 91), (90, 90)])

        def visible_csv():
            output = StringIO()
            LivePlot.write_replay_table(pair, output, iter(runs), 80, 92, visible_only=True)
            return output.getvalue().splitlines()

        a.view.select(1, 5)
        a.view.zoom(2, center=1)
        check(80, [(82, 81), (81, 81)])
        self.assertEqual(visible_csv(), ["index,A,B", "81,7.0,4.0", "82,5.0,4.0"])
        a.view.pan(2)
        check(80, [(90, 91), (90, 90)])
        self.assertEqual(visible_csv(), ["index,A,B", "90,2.0,4.0", "91,7.0,4.0"])
        individual = pair["B"].replay_stats(iter(runs), 80, 92, include_indices=True)
        self.assertEqual((individual["min_index"], individual["max_index"]), (80, 80))
        a.view.follow()
        check(80, [(90, 81), (81, 81)])

        lines = visible_csv()
        self.assertEqual(lines, ["index,A,B", "81,7.0,4.0", "82,5.0,4.0",
                                 "90,2.0,4.0", "91,7.0,4.0"])
        left = LivePlot("A", "V", 0, 10, capacity=4)
        restored = {"A": left, "B": LivePlot("B", "V", 0, 10, capacity=4, view=left.view)}
        batches = list(LivePlot.replay_table(
            restored, StringIO("\n".join(lines)), batch_size=2, allow_gaps=True))
        stats = LivePlot.replay_table_stats(restored, iter(batches), 80, 92, include_indices=True)
        self.assertEqual([(stats[k]["min_index"], stats[k]["max_index"]) for k in restored],
                         [(90, 81), (81, 81)])

    def test_restored_replay_continues_with_ties(self):
        left = LivePlot("A", "V", 0, 10, capacity=4)
        pair = {"A": left, "B": LivePlot("B", "V", 0, 10, capacity=4, view=left.view)}
        runs = []

        def append(rows):
            runs.extend(LivePlot.replay_table(
                pair, StringIO("index,A,B\n" + rows), batch_size=2, allow_gaps=True))

        def check(indices, extrema):
            stats = LivePlot.replay_table_stats(
                pair, iter(runs), 81, 104, visible_only=True, include_indices=True)
            self.assertEqual([(s["min_index"], s["max_index"]) for s in stats.values()],
                             extrema)
            output = StringIO()
            LivePlot.write_replay_table(pair, output, iter(runs), 81, 104, visible_only=True)
            self.assertEqual([int(row.split(",")[0]) for row in output.getvalue().splitlines()[1:]],
                             indices)

        append("81,7,4\n82,5,4\n90,2,4\n91,7,4\n")
        append("92,7,4\n")
        check([82, 90, 91, 92], [(90, 91), (82, 82)])
        append("99,2,4\n100,7,4\n")
        check([91, 92, 99, 100], [(99, 91), (91, 91)])
        left.view.select(3, 7)
        left.view.zoom(2, center=3)
        check([91, 92], [(91, 91), (91, 91)])
        left.view.pan(2)
        check([99, 100], [(99, 100), (99, 99)])
        left.view.pan(-2)
        check([91, 92], [(91, 91), (91, 91)])
        left.view.follow()
        check([91, 92, 99, 100], [(99, 91), (91, 91)])
        for start, stop, expected in (
            (92, 99, "A,92,value,7.0,99,value,2.0,-5.0"),
            (99, 92, "A,99,value,2.0,92,value,7.0,5.0"),
        ):
            csv = left.view.measurement_csv(pair, start, stop, batches=iter(runs))
            self.assertEqual(csv.splitlines()[1:], [
                expected, f"B,{start},value,4.0,{stop},value,4.0,0.0"])

        left.view.select(3, 7)
        left.view.zoom(2, center=5)
        left.view.cursor = 5
        for rows, expected in (
            ("101,6,4\n", ["99,A,value,2.0", "99,B,value,4.0"]),
            ("102,5,4\n103,3,4\n", ["99,A,expired,", "99,B,expired,"]),
        ):
            append(rows)
            self.assertEqual(left.view.cursor, 5)
            self.assertEqual(left.view.cursor_csv(pair, batches=iter(runs)).splitlines()[1:],
                             expected)

        left.view.follow()
        check([100, 101, 102, 103], [(103, 100), (100, 100)])
        self.assertEqual(left.view.cursor, 5)
        left.view.select(8, 10)
        left.view.cursor = 9
        check([102, 103], [(103, 102), (102, 102)])
        self.assertEqual(left.selection_histogram(2, common_with=pair.values()), (1, 1))
        self.assertEqual(pair["B"].selection_histogram(2, common_with=pair.values()), (2, 0))
        for channel, counts in zip(pair.values(), [(1, 1), (2, 0)]):
            rows = channel.selection_histogram_csv(2, common_with=pair.values()).splitlines()
            self.assertEqual(rows[0], "low,high,count")
            self.assertEqual([tuple(map(float, row.split(","))) for row in rows[1:]],
                             [(0, 5, counts[0]), (5, 10, counts[1])])
        self.assertEqual(left.view.cursor_csv(pair, batches=iter(runs)).splitlines()[1:],
                         ["103,A,value,3.0", "103,B,value,4.0"])

    def test_unit_ranges_follow_new_batches(self):
        a = LivePlot("A", "V", 0, 10, capacity=2)
        pair = {"A": a, "B": LivePlot("B", "V", 0, 10, capacity=4, view=a.view)}
        source = StringIO("index,A,B\n70,,\n71,8,\n72,,6\n73,2,3\n")
        batches = LivePlot.replay_table(pair, source, batch_size=1, allow_gaps=True)
        runs = [next(batches), next(batches)]
        a.view.select(0, 2)
        a.view.zoom(2, center=0)
        a.view.follow()

        def check(index, expected):
            output = StringIO()
            LivePlot.write_replay_table(pair, output, iter(runs), index, index + 1,
                                        visible_only=True)
            self.assertEqual(output.getvalue().splitlines(), ["index,A,B"] + expected)
            stats = LivePlot.replay_table_stats(
                pair, iter(runs), index, index + 1, visible_only=True, include_missing=True)
            cells = expected[0].split(",")[1:] if expected else []
            for column, name in enumerate(pair):
                counts = (int(bool(cells[column])), int(not cells[column])) if cells else (0, 0)
                self.assertEqual((stats[name]["count"], stats[name]["missing"]), counts,
                                 (index, name))

        check(70, ["70,,"])
        a.view.cursor = 0
        self.assertEqual(a.view.cursor_csv(pair, batches=runs).splitlines()[1:],
                         ["70,A,gap,", "70,B,gap,"])
        runs.append(next(batches))
        self.assertEqual(a.view.cursor_csv(pair, batches=runs).splitlines()[1:],
                         ["70,A,expired,", "70,B,gap,"])
        check(70, [])
        check(71, ["71,8.0,"])
        check(72, ["72,,6.0"])
        runs.append(next(batches))
        check(71, [])
        check(72, ["72,,6.0"])
        check(73, ["73,2.0,3.0"])
        a.view.select(2, 4)
        a.view.zoom(2, center=2)
        check(72, ["72,,6.0"])
        check(73, [])
        a.view.pan(1)
        check(72, [])
        check(73, ["73,2.0,3.0"])
        a.view.follow()
        self.assertEqual(a.probe_retained(73, runs, common_with=[pair["B"]]), 3)
        self.assertEqual(a.view.cursor_csv(pair, batches=runs).splitlines()[1:],
                         ["73,A,value,2.0", "73,B,value,3.0"])
        snapshot = StringIO()
        LivePlot.write_replay_table(pair, snapshot, iter(runs), 70, 74, visible_only=True)
        self.assertEqual(snapshot.getvalue().splitlines(), ["index,A,B", "72,,6.0", "73,2.0,3.0"])
        snapshot.seek(0)
        first = LivePlot("A", "V", 0, 10)
        restored = {"A": first, "B": LivePlot("B", "V", 0, 10, view=first.view)}
        replay = list(LivePlot.replay_table(restored, snapshot, allow_gaps=True))
        for start, stop, expected in [
            (72, 73, ["A,72,gap,,73,value,2.0,", "B,72,value,6.0,73,value,3.0,-3.0"]),
            (73, 72, ["A,73,value,2.0,72,gap,,", "B,73,value,3.0,72,value,6.0,3.0"]),
        ]:
            rows = a.view.measurement_csv(pair, start, stop, batches=iter(runs))
            self.assertEqual(first.view.measurement_csv(restored, start, stop, batches=replay), rows)
            self.assertEqual(rows.splitlines()[1:], expected)
            self.assertEqual(a.view.cursor, 3)
        check(72, ["72,,6.0"])
        check(73, ["73,2.0,3.0"])
        self.assertEqual(first.probe_retained(73, replay, common_with=[restored["B"]]), 1)
        first.view.select(0, 2)
        first.view.zoom(2, center=0)
        a.view.select(2, 4)
        a.view.zoom(2, center=2)

        def visible_stats(channels, batches):
            return LivePlot.replay_table_stats(
                channels, iter(batches), 70, 74, visible_only=True,
                include_missing=True, include_indices=True)

        for index, line in [(72, "72,,6.0"), (73, "73,2.0,3.0")]:
            if index == 73:
                first.view.pan(1)
                a.view.pan(1)
            stats = visible_stats(restored, replay)
            self.assertEqual(stats, visible_stats(pair, runs))
            self.assertEqual(stats["A"]["missing"], int(index == 72))
            self.assertEqual(stats["B"]["count"], 1)
            output = StringIO()
            LivePlot.write_replay_table(restored, output, replay, 72, 74, visible_only=True)
            self.assertEqual(output.getvalue().splitlines(), ["index,A,B", line])
        first.view.follow()
        a.view.follow()
        totals = visible_stats(restored, replay)
        self.assertEqual(totals, visible_stats(pair, runs))
        self.assertEqual(totals["A"], dict(count=1, missing=1, min=2, max=2, mean=2,
                                           min_index=73, max_index=73))
        self.assertEqual(totals["B"], dict(count=2, missing=0, min=3, max=6, mean=4.5,
                                           min_index=73, max_index=72))
        self.assertEqual(first.view.cursor_csv(restored, batches=replay),
                         a.view.cursor_csv(pair, batches=runs))

    def test_visible_csv_keeps_empty_row_after_unequal_eviction(self):
        a = LivePlot("A", "V", 0, 10, capacity=2)
        pair = {"A": a, "B": LivePlot("B", "V", 0, 10, capacity=4, view=a.view)}
        source = StringIO("index,A,B\n60,1,2\n61,3,4\n70,,\n71,8,\n")
        runs = list(LivePlot.replay_table(pair, source, allow_gaps=True))
        a.view.select(0, 2)

        def export():
            output = StringIO()
            LivePlot.write_replay_table(pair, output, iter(runs), 60, 72, visible_only=True)
            return output.getvalue().splitlines()

        self.assertEqual(export(), ["index,A,B"])
        a.view.follow()
        lines = export()
        self.assertEqual(lines, ["index,A,B", "70,,", "71,8.0,"])
        a.view.select(2, 4)
        a.view.zoom(2, center=2)
        self.assertEqual(export(), ["index,A,B", "70,,"])
        a.view.pan(-1)
        self.assertEqual(export(), ["index,A,B"])
        a.view.pan(1)
        self.assertEqual(export(), ["index,A,B", "70,,"])
        a.view.pan(1)
        self.assertEqual(export(), ["index,A,B", "71,8.0,"])
        a.view.pan(1)
        self.assertEqual(export(), ["index,A,B"])
        a.view.pan(-1)
        self.assertEqual(export(), ["index,A,B", "71,8.0,"])
        a.view.zoom(0.5, center=4)
        self.assertEqual(export(), lines)
        a.view.follow()
        first = LivePlot("A", "V", 0, 10)
        restored = {"A": first, "B": LivePlot("B", "V", 0, 10, view=first.view)}
        replay = list(LivePlot.replay_table(restored, StringIO("\n".join(lines))))
        for stop, expected in [(71, [(0, 1), (0, 1)]), (72, [(1, 1), (0, 2)])]:
            rows = LivePlot.replay_table_stats(restored, replay, 70, stop, include_missing=True)
            self.assertEqual([(s["count"], s["missing"]) for s in rows.values()], expected)

        self.assertEqual(first.probe_retained(70, replay, common_with=[restored["B"]]), 0)
        self.assertEqual(first.view.cursor_csv(restored, batches=replay).splitlines()[1:],
                         ["70,A,gap,", "70,B,gap,"])
        for start, stop, expected in [
            (70, 71, ["A,70,gap,,71,value,8.0,", "B,70,gap,,71,gap,,"]),
            (71, 70, ["A,71,value,8.0,70,gap,,", "B,71,gap,,70,gap,,"]),
        ]:
            rows = first.view.measurement_csv(restored, start, stop, batches=iter(replay))
            self.assertEqual(rows.splitlines()[1:], expected)
            self.assertEqual(first.view.cursor, 0)
        a.view.cursor = 1
        self.assertEqual(a.view.cursor_csv(pair, batches=runs).splitlines()[1:],
                         ["61,A,expired,", "61,B,value,4.0"])
        self.assertIsNone(pair["B"].probe_retained(61, runs, common_with=[a]))
        self.assertEqual(a.view.cursor, 1)

    def test_svg_empty_replay_row_after_zoom_and_pan(self):
        from xml.etree import ElementTree

        def check_cursor(svg, x):
            root = ElementTree.fromstring(f"<svg>{svg}</svg>")
            line, = root.findall(".//line[@stroke-dasharray]")
            coords = tuple(float(line.get(k)) for k in ("x1", "y1", "x2", "y2"))
            self.assertEqual(coords, (x, 60, x, 196))

        a = LivePlot("A", "V", 0, 10)
        pair = {"A": a, "B": LivePlot("B", "V", 0, 10, view=a.view)}
        source = StringIO("index,A,B\n60,1,2\n61,3,4\n70,,\n71,8,\n")
        runs = list(LivePlot.replay_table(pair, source, allow_gaps=True))
        self.assertEqual(a.probe_retained(70, runs, common_with=[pair["B"]]), 2)
        a.view.select(0, 4)
        a.view.zoom(2, center=2)
        a.view.pan(1)
        for plot in pair.values():
            svg = plot.svg()
            check_cursor(svg, 20)
            self.assertIn(">#2<", svg)
            self.assertIn(">— V<", svg)

        before = [plot.svg() for plot in pair.values()]
        a.view.zoom(2, center=2)
        self.assertEqual(a.view.bounds, (2, 3))
        for plot in pair.values():
            svg = plot.svg()
            check_cursor(svg, 20)
            self.assertIn(">#2<", svg)
            self.assertIn(">— V<", svg)
        a.view.zoom(0.5, center=2)
        self.assertEqual([plot.svg() for plot in pair.values()], before)
        a.view.pan(-2)
        for plot in pair.values():
            self.assertNotIn("stroke-dasharray", plot.svg())
        a.view.pan(2)
        self.assertEqual([plot.svg() for plot in pair.values()], before)
        self.assertEqual(a.probe_retained(71, runs, common_with=[pair["B"]]), 3)
        for plot, reading in zip(pair.values(), ("8", "—")):
            svg = plot.svg()
            self.assertIn(">#3<", svg)
            self.assertIn(f">{reading} V<", svg)
            check_cursor(svg, 340)

        right = [plot.svg() for plot in pair.values()]
        a.view.zoom(2, center=3)
        self.assertEqual(a.view.bounds, (3, 4))
        for plot, reading in zip(pair.values(), ("8", "—")):
            svg = plot.svg()
            check_cursor(svg, 20)
            self.assertIn(">#3<", svg)
            self.assertIn(f">{reading} V<", svg)
        a.view.pan(-1)
        for plot in pair.values():
            self.assertNotIn("stroke-dasharray", plot.svg())
        a.view.pan(1)
        a.view.zoom(0.5, center=4)
        self.assertEqual([plot.svg() for plot in pair.values()], right)

    def test_visible_csv_roundtrip_preserves_missing_after_pan(self):
        a = LivePlot("A", "V", 0, 10)
        pair = {"A": a, "B": LivePlot("B", "V", 0, 10, view=a.view)}
        source = StringIO("index,A,B\n60,1,2\n61,,4\n70,6,\n71,8,9\n")
        runs = list(LivePlot.replay_table(pair, source, allow_gaps=True))
        a.view.select(0, 4)
        a.view.zoom(2, center=2)
        a.view.pan(-1)
        a.view.pan(1)
        output = StringIO()
        LivePlot.write_replay_table(pair, output, iter(runs), 60, 72, visible_only=True)
        output.seek(0)
        first = LivePlot("A", "V", 0, 10)
        restored = {"A": first, "B": LivePlot("B", "V", 0, 10, view=first.view)}
        replay = list(LivePlot.replay_table(restored, output, batch_size=1, allow_gaps=True))

        def stats(channels, batches):
            return LivePlot.replay_table_stats(
                channels, batches, 60, 72, visible_only=True,
                include_indices=True, include_missing=True)

        result = stats(restored, replay)
        self.assertEqual(result, stats(pair, runs))
        for key, index in (("A", 70), ("B", 61)):
            self.assertEqual(result[key]["missing"], 1)
            self.assertEqual(result[key]["min_index"], index)

    def test_visible_stats_missing_cell_vs_missing_index(self):
        a = LivePlot("A", "V", 0, 10)
        pair = {"A": a, "B": LivePlot("B", "V", 0, 10, view=a.view)}
        source = StringIO("index,A,B\n60,1,2\n61,,4\n70,6,\n71,8,9\n")
        runs = list(LivePlot.replay_table(pair, source, allow_gaps=True))
        a.view.select(0, 4)
        a.view.zoom(2, center=2)
        a.view.pan(-1)
        a.view.pan(1)
        self.assertEqual(a.view.bounds, (1, 3))

        def stats(start, stop):
            return LivePlot.replay_table_stats(
                pair, iter(runs), start, stop, visible_only=True, include_indices=True)

        empty = dict(count=0, min=None, max=None, mean=None, min_index=None, max_index=None)
        self.assertEqual(stats(62, 70), {"A": empty, "B": empty})
        both = stats(60, 72)
        self.assertEqual(both["A"], dict(count=1, min=6, max=6, mean=6, min_index=70, max_index=70))
        self.assertEqual(both["B"], dict(count=1, min=4, max=4, mean=4, min_index=61, max_index=61))
        self.assertEqual(stats(61, 70), {"A": empty, "B": both["B"]})
        self.assertEqual(stats(62, 71), {"A": both["A"], "B": empty})
        for start, stop, expected in [(60, 72, [1, 1]), (61, 70, [1, 0]),
                                      (62, 70, [0, 0]), (70, 70, [0, 0])]:
            rows = LivePlot.replay_table_stats(
                pair, iter(runs), start, stop, visible_only=True, include_missing=True)
            self.assertEqual([rows[key]["missing"] for key in pair], expected)

    def test_shared_svg_cursor_with_one_missing_reading(self):
        self.plot.view.select(1, 4)
        self.plot.view.cursor = 2
        for plot, reading in [(self.plot, "— V"), (self.other, "3 A")]:
            svg = plot.svg()
            self.assertIn(">#2</text>", svg)
            self.assertIn(f">{reading}</text>", svg)
        self.plot.view.pan(2)
        for plot, reading in [(self.plot, "4 V"), (self.other, "4 A")]:
            svg = plot.svg()
            self.assertNotIn(">#2</text>", svg)
            self.assertIn(f">{reading}</text>", svg)

    def test_reciprocal_zoom_gaps(self):

        self.plot.extend([None, 5, 0, None, None])
        self.plot.view.select(2, 4)
        self.plot.view.zoom(Fraction(1, 10**400))
        self.assert_cpu_svg_segments([[(20, 196), (60, 168.8)], [(140, 87.2)],
                                      [(220, 60), (260, 196)]])

    def test_pan_across_gaps(self):
        self.plot.extend([None, 5, 0, None, None, None])
        view = self.plot.view
        view.select(2, 5)
        self.assert_cpu_svg_segments([[(180, 87.2)]])
        view.pan(2)
        self.assert_cpu_svg_segments([[(180, 60), (340, 196)]])
        view.pan(3)
        self.assert_cpu_svg_segments([])
        view.pan(-5)
        self.assert_cpu_svg_segments([[(180, 87.2)]])

    def test_pan_from_expired_to_single_sample(self):
        self.plot = LivePlot("Ring", "V", 0, 5, capacity=4)
        self.plot.extend([0, 5, 5, None])
        view = self.plot.view
        view.select(0, 2)
        self.plot.extend([0, 5])
        self.assertIn("Sem amostras no intervalo", self.plot.svg())
        view.pan(1)
        self.assertEqual(self.plot.interval(), (2, 3))
        self.assert_cpu_svg_segments([[(20, 60)]])
        view.pan(-1)
        self.assertIn("Sem amostras no intervalo", self.plot.svg())
        self.assertIsNone(self.plot._curve_cache)

    def test_pan_after_ring_eviction(self):
        self.plot = LivePlot("Ring", "V", 0, 5, capacity=4)
        self.plot.extend([0, 5, None, 0])
        view = self.plot.view
        view.select(0, 3)
        self.assert_cpu_svg_segments([[(20, 196), (180, 60)]])
        self.plot.extend([5, None])
        self.assertEqual(self.plot.interval(), (2, 3))
        self.assert_cpu_svg_segments([])
        view.pan(2)
        self.assert_cpu_svg_segments([[(180, 196), (340, 60)]])

    def test_dense_gap_keeps_middle_sample(self):
        self.plot = LivePlot("Dense", "V", 0, 5, capacity=2048)
        self.plot.extend([5, None, 2.5, None, 0] + [None] * 1276)
        self.assert_cpu_svg_segments([[(20, 60)], [(20.5, 128)], [(21, 196)]])

    def test_dense_pan_zoom_block_edges(self):
        self.plot = LivePlot("Dense", "V", 0, 5, capacity=1024)
        self.plot.extend([None] * 7 + [5, 0, None, None, 2.5] + [None] * 700)
        view = self.plot.view
        view.select(0, 641)
        self.assert_cpu_svg_segments([[(23.5, 60), (24, 196)], [(25.5, 128)]])
        view.pan(8)
        self.assert_cpu_svg_segments([[(20, 196)], [(21.5, 128)]])
        view.zoom(2, center=8)
        self.assertEqual(self.plot.interval(), (8, 328))
        x = round(20 + 320 * 3 / 319, 6)
        self.assert_cpu_svg_segments([[(20, 196)], [(x, 128)]])
