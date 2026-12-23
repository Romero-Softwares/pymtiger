from io import StringIO
import unittest

from pymtiger import LivePlot, StartUnavailableError


class ReplayTests(unittest.TestCase):
    def test_reopen_recovered_view(self):
        a = LivePlot("A", "V", 0, 10, capacity=8)
        b = LivePlot("B", "V", 0, 10, capacity=16, view=a.view)
        a.extend([0] * 8 + [2, None, 4, 6])
        b.extend([0] * 8)
        a.view.select(0, 6)
        a.view.zoom(2, center=0)
        a.view.pan(8)
        self.assertIsNone(a.selection_bounds(common_with=[b]))
        b.extend([8, 9, 10, 7])
        files = a.selection_session_csv(iter([b]))
        self.assertEqual(files, LivePlot.session_csv([a, b], start=8, stop=11))
        x = LivePlot("A", "V", 0, 10)
        y = LivePlot("B", "V", 0, 10, view=x.view)
        runs = LivePlot.replay_session(zip([x, y], map(StringIO, files)), batch_size=2)
        self.assertEqual(list(runs), [(8, 0, 2), (10, 2, 1)])
        self.assertEqual(x.selection_session_csv([y], index_offset=8), files)

    def test_invalid_zoom_preserves_panned_interval(self):
        view = LivePlot("A", "V", 0, 4).view
        view.select(0, 8)
        view.pan(3)
        for factor, center in ((True, None), (2, False), (2, float("inf")),
                               (2, float("nan")), (None, 0), ("2", 0)):
            with self.subTest(factor=factor, center=center), self.assertRaises(ValueError):
                view.zoom(factor, center)
            self.assertEqual(view.bounds, (3, 11))

    def test_invalid_pan_preserves_zoom_and_csv(self):
        plot = LivePlot("A", "V", 0, 4)
        plot.extend([1, None, 3, 4])
        plot.view.select(0, 4)
        plot.view.zoom(2)
        before = plot.csv()
        for delta in (True, False, 0.5, None, "1"):
            with self.subTest(delta=delta), self.assertRaises(ValueError):
                plot.view.pan(delta)
            self.assertEqual(plot.view.bounds, (1, 3))
            self.assertEqual(plot.csv(), before)

    def test_restored_selection_table_indices(self):
        source = [LivePlot(name, "V", 0, 4) for name in "AB"]
        for plot in source:
            plot.extend([1, None, 3, 4] * 4)
        a = LivePlot("A", "V", 0, 4, capacity=16)
        b = LivePlot("B", "V", 0, 4, capacity=8, view=a.view)
        streams = map(StringIO, LivePlot.session_csv(source))
        list(LivePlot.replay_session(list(zip((a, b), streams)), batch_size=3))
        a.view.select(0, 16)
        a.view.zoom(2, center=0)
        a.view.pan(5)
        channels = {"A": a, "B": b}
        bounds = a.selection_bounds(common_with=[b])
        self.assertEqual(bounds, (8, 13))
        rows = LivePlot.table_csv(channels, shared_view=True).splitlines()[1:]
        self.assertEqual([int(row.split(",")[0]) for row in rows], list(range(*bounds)))
        self.assertEqual(rows[1], "9,,")
        for options, first in (({"zero_based": True}, 0), ({"index_offset": 100}, 108)):
            out = StringIO()
            self.assertEqual(LivePlot.write_table(channels, out, **options), bounds)
            expected = [f"{i},{row.partition(',')[2]}" for i, row in enumerate(rows, first)]
            self.assertEqual(out.getvalue().splitlines()[1:], expected)
            self.assertEqual(a.selection_bounds(common_with=[b]), bounds)
        b.extend([4] * 5)
        self.assertIsNone(a.selection_bounds(common_with=iter([b])))
        self.assertEqual(a.selection_bounds(), (5, 13))
        out = StringIO()
        self.assertEqual(LivePlot.write_table(channels, out), (13, 13))
        self.assertEqual(out.getvalue().splitlines(), ["index,A,B"])
        with self.assertRaises(StartUnavailableError):
            LivePlot.write_table(channels, out, start=8, require_start=True)
        self.assertEqual(out.getvalue().splitlines(), ["index,A,B"])

        a.view.pan(3)
        resume = dict(header=False, require_start=True, shared_view=True)
        self.assertEqual(a.selection_bounds(common_with=[b]), (13, 16))
        self.assertEqual(LivePlot.write_table(channels, out, start=13, **resume), (13, 16))
        self.assertEqual(out.getvalue().splitlines(),
                         ["index,A,B", "13,,", "14,3.0,3.0", "15,4.0,4.0"])

        before = out.getvalue()
        self.assertEqual(LivePlot.write_table(channels, out, start=16, **resume), (16, 16))
        self.assertEqual(out.getvalue(), before)
        a.extend([2, None, 1, 3, 4])
        a.view.pan(5)
        self.assertEqual(a.selection_bounds(common_with=[b]), (13, 21))
        self.assertEqual(LivePlot.write_table(channels, out, start=16, **resume), (16, 21))
        self.assertEqual(out.getvalue(), LivePlot.table_csv(channels))

    def test_wrapped_histogram_stream_respects_sample_override(self):
        class FilteredPlot(LivePlot):
            def sample(self, index):
                return None if index % 2 else super().sample(index)

        for cls, expected in ((LivePlot, (2, 2)), (FilteredPlot, (1, 1))):
            plot = cls("A", "V", 0, 4, capacity=4)
            plot.extend([0, 1, 1, 4, 4])
            out = StringIO()
            plot.write_selection_histogram_csv(out, 2, header=False)
            rows = out.getvalue().splitlines()
            self.assertEqual(tuple(int(row.split(",")[-1]) for row in rows), expected)
            self.assertEqual(plot.selection_histogram(2), expected)

    def test_histogram_ring_matches_samples(self):
        from pymtiger.widgets import Histogram
        plot = LivePlot("A", "V", 0, 4, capacity=8)
        plot.extend([1, 2, 3, None, 4, -1, 5, 0, 2, None, 3])
        reference = Histogram(plot.signal, bins=4)
        for start in range(3, 11):
            for stop in range(start + 1, 12):
                plot.view.select(start, stop)
                values = [plot.sample(i) for i in range(start, stop)]
                self.assertEqual(plot.selection_histogram(4), reference.counts(values=values))
                self.assertEqual(plot.selection_histogram_csv(4), reference.csv(values=values))

    def test_expired_common_histogram_stream(self):
        x = LivePlot("A", "V", 0, 4, capacity=8)
        y = LivePlot("B", "V", 0, 4, capacity=4, view=x.view)
        for plot in (x, y):
            plot.extend([1, 4, 0, None])
        x.view.select(0, 2)
        local = x.selection_histogram_csv(2)
        y.extend([2, 3])
        out = StringIO()
        x.write_selection_histogram_csv(out, 2, common_with=[y], header=False)
        self.assertEqual(out.getvalue().splitlines(), [
            row.rsplit(",", 1)[0] + ",0" for row in local.splitlines()[1:]])
        self.assertEqual(x.selection_histogram_csv(2), local)

    def test_pan_back_after_common_start_moves(self):
        x = LivePlot("A", "V", 0, 5e-324, capacity=8)
        y = LivePlot("B", "V", 0, 5e-324, capacity=4, view=x.view)
        x.extend([0, 0, 0, 5e-324, 0, 0])
        y.extend([0, 0, 0, None, 0, 0])
        x.view.select(0, 6)
        x.view.zoom(3, center=0)
        x.view.pan(2)
        self.assertEqual(sum(x.selection_histogram(80, common_with=[y])), 2)
        x.view.pan(-2)
        x.push(0)
        y.push(0)
        x.view.pan(2)
        self.assertEqual(x.view.bounds, (2, 4))
        counts = x.selection_histogram(80, common_with=[y])
        self.assertEqual((sum(counts), counts[-1]), (1, 1))
        self.assertEqual(sum(y.selection_histogram(80, common_with=[x])), 0)
        self.assertEqual(sum(x.selection_histogram(80)), 2)

    def test_subnormal_shared_histogram_after_replay_wrap(self):
        a, b = [LivePlot(name, "V", 0, 5e-324) for name in "AB"]
        a.extend([0, 0, 0, 0, 5e-324, 0])
        b.extend([0, 0, 0, None, 5e-324, 0])
        files = LivePlot.session_csv([a, b], index_offset=100)
        x = LivePlot("A", "V", 0, 5e-324, capacity=8)
        y = LivePlot("B", "V", 0, 5e-324, capacity=4, view=x.view)
        sources = [(plot, StringIO(data)) for plot, data in zip((x, y), files)]
        self.assertEqual(list(LivePlot.replay_session(sources, batch_size=2)),
                         [(100, 0, 2), (102, 2, 2), (104, 4, 2)])
        retained = LivePlot.session_csv([x, y], index_offset=100)
        self.assertEqual(retained, LivePlot.session_csv([a, b], start=2, index_offset=100))
        x.view.select(0, 6)
        x.view.zoom(2, center=0)
        x.view.pan(2)
        self.assertEqual(x.view.bounds, (2, 5))
        for channel, zeros in ((x, 2), (y, 1)):
            counts = channel.selection_histogram(80, common_with=[x, y])
            self.assertEqual((counts[40], counts[79], sum(counts)), (zeros, 1, zeros + 1))
        x.view.select(0, 6)
        x.view.zoom(3, center=0)
        x.view.pan(2)
        before = x.selection_histogram_csv(80, common_with=[y])
        x.view.pan(-2)
        self.assertEqual(x.view.bounds, (0, 2))
        self.assertEqual(sum(x.selection_histogram(80)), 2)
        self.assertEqual(sum(x.selection_histogram(80, common_with=[y])), 0)
        x.view.pan(2)
        self.assertEqual(x.selection_histogram_csv(80, common_with=[y]), before)

    def test_subnormal_histogram_session_after_zoom_pan(self):
        source, restored = [LivePlot("A", "V", 0, 5e-324) for _ in range(2)]
        source.extend([0, 0, 5e-324, 5e-324])
        data, = LivePlot.session_csv([source])
        list(LivePlot.replay_session([(restored, StringIO(data))], batch_size=1))
        self.assertEqual(LivePlot.session_csv([restored]), (data,))
        for plot in (source, restored):
            plot.view.select(0, 4)
            plot.view.zoom(2, center=0)
            plot.view.pan(1)
            self.assertEqual(plot.view.bounds, (1, 3))
            self.assertEqual(plot.selection_histogram(80),
                             tuple(int(i in (40, 79)) for i in range(80)))
        self.assertEqual(restored.selection_histogram_csv(80),
                         source.selection_histogram_csv(80))

    def test_retry_table_offset_with_one_missing_reading(self):
        channels = {name: LivePlot(name, "V", 0, 10, capacity=cap)
                    for name, cap in (("A", 8), ("B", 4))}
        channels["A"].extend(range(7))
        channels["B"].extend([0, 1, 2, 3, None, 5, 6])
        options = dict(stop=6, require_start=True, index_offset=100)
        retained = LivePlot.table_csv(channels, columns="A", start=1, **options)
        self.assertEqual(retained.splitlines(), [
            "index,A", "101,1.0", "102,2.0", "103,3.0", "104,4.0", "105,5.0"])
        with self.assertRaises(StartUnavailableError) as caught:
            LivePlot.table_csv(channels, start=1, **options)
        start = caught.exception.retry_start(6)
        self.assertEqual(start, 3)
        data = LivePlot.table_csv(channels, start=start, **options)
        self.assertEqual(data.splitlines(), [
            "index,A,B", "103,3.0,3.0", "104,4.0,", "105,5.0,5.0"])
        a = LivePlot("A", "V", 0, 10)
        b = LivePlot("B", "V", 0, 10, capacity=4, view=a.view)
        restored = {"A": a, "B": b}
        batches = list(LivePlot.replay_table(restored, StringIO(data), 1))
        a.view.select(0, 6)
        a.view.zoom(2)
        self.assertEqual(a.view.bounds, (2, 5))
        a.view.pan(-2)
        self.assertEqual(a.view.bounds, (0, 3))
        self.assertEqual(a.probe_retained(104, batches, common_with=[b]), 1)
        self.assertEqual(a.view.cursor_readings([a, b]), (("value", 4), ("gap", None)))
        self.assertEqual(b.probe_retained(105, batches, common_with=[a]), 2)
        self.assertEqual(a.view.cursor_readings([a, b]), (("value", 5), ("value", 5)))

        b.extend([6, 7])
        self.assertEqual(a.probe_retained(103, batches), 0)
        self.assertIsNone(a.probe_retained(103, batches, common_with=[b]))
        output = StringIO()
        LivePlot.write_replay_table(restored, output, batches, 103, 106)
        self.assertEqual(output.getvalue().splitlines(), [
            "index,A,B", "104,4.0,", "105,5.0,5.0"])

    def test_shared_cursor_on_reimported_pair(self):
        for size in (1, 2):
            with self.subTest(batch_size=size):
                a = LivePlot("A", "V", 0, 10)
                b = LivePlot("B", "V", 0, 10, view=a.view)
                source = StringIO("index,A,B\n104,4,\n105,5,5\n")
                batches = list(LivePlot.replay_table({"A": a, "B": b}, source, size))
                a.view.select(0, 4)
                b.view.zoom(2)
                self.assertEqual(a.view.bounds, (1, 3))
                self.assertEqual(b.probe_retained(105, batches, common_with=[a]), 1)
                a.view.pan(-1)
                self.assertEqual(b.view.bounds, (0, 2))
                self.assertEqual(a.view.cursor_readings([a, b]), (("value", 5), ("value", 5)))
                self.assertEqual(a.probe_retained(104, batches, common_with=[b]), 0)
                self.assertEqual(b.view.cursor_readings([a, b]), (("value", 4), ("gap", None)))

    def test_reimport_common_stats_after_eviction(self):
        a = LivePlot("A", "V", 0, 10, capacity=8)
        b = LivePlot("B", "V", 0, 10, capacity=4, view=a.view)
        channels = {"A": a, "B": b}
        source = StringIO("index,A,B\n103,3,3\n104,4,\n105,5,5\n")
        batches = list(LivePlot.replay_table(channels, source, 1))
        b.extend([6, 7])
        for stop in (105, 106):
            with self.subTest(stop=stop):
                output = StringIO()
                LivePlot.write_replay_table(channels, output, batches, 103, stop)
                output.seek(0)
                copies = {name: LivePlot(name, "V", 0, 10) for name in channels}
                restored = list(LivePlot.replay_table(copies, output, 2))
                for name, other in (("A", b), ("B", a)):
                    expected = channels[name].replay_stats(
                        batches, 103, stop, common_with=[other], include_indices=True)
                    self.assertEqual(copies[name].replay_stats(
                        restored, 103, stop, include_indices=True), expected)

    def test_common_stats_after_eviction(self):
        a = LivePlot("A", "V", 0, 10, capacity=8)
        b = LivePlot("B", "V", 0, 10, capacity=4, view=a.view)
        source = StringIO("index,A,B\n103,3,3\n104,4,\n105,5,5\n")
        batches = list(LivePlot.replay_table({"A": a, "B": b}, source, 1))

        def common(plot, other):
            return plot.replay_stats(batches, 103, 106, common_with=[other],
                                     include_indices=True)

        b.extend([6, 7])
        self.assertEqual(common(a, b), dict(count=2, min=4, max=5, mean=4.5,
                                            min_index=104, max_index=105))
        self.assertEqual(common(b, a), dict(count=1, min=5, max=5, mean=5,
                                            min_index=105, max_index=105))
        # A lacuna em 104 mantém a posição comum sem fornecer valor para B.
        self.assertEqual(a.replay_stats(batches, 103, 105, common_with=[b],
                                        include_indices=True),
                         dict(count=1, min=4, max=4, mean=4, min_index=104, max_index=104))
        self.assertEqual(b.replay_stats(batches, 103, 105, common_with=[a],
                                        include_indices=True),
                         dict(count=0, min=None, max=None, mean=None,
                              min_index=None, max_index=None))
        b.extend([8, 9])
        for stats in (common(a, b), common(b, a)):
            self.assertEqual(stats, dict(count=0, min=None, max=None, mean=None,
                                         min_index=None, max_index=None))
        self.assertEqual(a.replay_stats(batches, 103, 106)["count"], 3)

    def test_append_replay_intervals_after_eviction(self):
        a = LivePlot("A", "V", 0, 10, capacity=8)
        b = LivePlot("B", "V", 0, 10, capacity=4, view=a.view)
        channels = {"A": a, "B": b}
        source = StringIO("index,A,B\n103,3,3\n104,4,\n105,5,5\n")
        batches = list(LivePlot.replay_table(channels, source, 1))
        b.extend([6, 7])
        output = StringIO()
        for start in range(103, 106):
            LivePlot.write_replay_table(channels, output, batches, start, start + 1,
                                        header=start == 103)
        self.assertEqual(output.getvalue().splitlines(), [
            "index,A,B", "104,4.0,", "105,5.0,5.0"])
        previous = output.getvalue()
        b.extend([8, 9])
        LivePlot.write_replay_table(channels, output, batches, 103, 106, header=False)
        self.assertEqual(output.getvalue(), previous)

    def test_retry_expires_before_second_write(self):
        a = LivePlot("A", "V", 0, 10, capacity=8)
        b = LivePlot("B", "V", 0, 10, capacity=4)
        first, second = StringIO(), StringIO()
        for stream in (first, second):
            stream.write("anterior\n")
        start = 1
        for batch, expected in ((range(7), 3), (range(7, 10), None)):
            for plot in (a, b):
                plot.extend(batch)
            for write, args in ((b.write_csv, (second,)),
                                (a.write_session, ([(a, first), (b, second)],)),
                                (a.write_table, ({"A": a, "B": b}, first))):
                with self.subTest(writer=write.__name__, start=start):
                    with self.assertRaises(StartUnavailableError) as caught:
                        write(*args, start=start, stop=5, require_start=True)
                    self.assertEqual(caught.exception.retry_start(5), expected)
                    for stream in (first, second):
                        self.assertEqual(stream.getvalue(), "anterior\n")
            start = expected

    def test_csv_retry_fixed_stop(self):
        a = LivePlot("A", "V", 0, 10, capacity=8)
        b = LivePlot("B", "V", 0, 10, capacity=4)
        for plot in (a, b):
            plot.extend(range(9))
        for export, args in ((b.csv, ()), (a.session_csv, ([a, b],)),
                             (a.table_csv, ({"A": a, "B": b},))):
            for stop in (4, 5, 6, None):
                with self.subTest(export=export.__name__, stop=stop):
                    with self.assertRaises(StartUnavailableError) as caught:
                        export(*args, start=1, stop=stop, require_start=True)
                    error = caught.exception
                    self.assertEqual(error.available, 5)
                    self.assertEqual(error.retry_start(stop), None if stop in (4, 5) else 5)
                    if stop == 6:
                        data = export(*args, start=error.retry_start(stop), stop=stop,
                                      require_start=True, zero_based=True)
                        if export == a.table_csv:
                            self.assertEqual(data.splitlines(), ["index,A,B", "0,5.0,5.0"])
                        else:
                            files = data if export == a.session_csv else [data]
                            self.assertEqual(len(files), len(args[0]) if args else 1)
                            for content in files:
                                self.assertEqual(list(b.read_csv(StringIO(content))), [(0, 5)])

    def test_retry_invalid_stop(self):
        error = StartUnavailableError(2, 5)
        for stop in (1, True, 6.0, "6"):
            with self.assertRaises(ValueError):
                error.retry_start(stop)

    def test_table_after_session_start_eviction(self):
        channels = {key: LivePlot(key, "V", 0, 10, capacity=size)
                    for key, size in (("A", 8), ("B", 4))}
        sources = [(plot, StringIO("index,value\n1,0\n8,1\n9,2\n10,3\n11,4\n12,5"))
                   for plot in channels.values()]
        batches = list(LivePlot.replay_session(sources, allow_gaps=True))
        origin, start, size = batches[-1]
        options = dict(start=start, stop=start + size, index_offset=origin - start)
        retained = StringIO()
        self.assertEqual(LivePlot.write_table(
            channels, retained, columns="A", require_start=True, **options), (1, 6))
        self.assertEqual(retained.getvalue().splitlines(),
                         ["index,A", "8,1.0", "9,2.0", "10,3.0", "11,4.0", "12,5.0"])
        self.assertEqual(LivePlot.table_csv(channels, columns="A", require_start=True,
                                            **options), retained.getvalue())
        with self.assertRaises(StartUnavailableError):
            LivePlot.table_csv(channels, require_start=True, **options)
        out = StringIO()
        with self.assertRaises(StartUnavailableError):
            LivePlot.write_table(channels, out, require_start=True, **options)
        self.assertEqual(out.getvalue(), "")
        self.assertEqual(LivePlot.write_table(channels, out, **options), (2, 6))
        self.assertEqual(out.getvalue().splitlines(),
                         ["index,A,B", "9,2.0,2.0", "10,3.0,3.0", "11,4.0,4.0", "12,5.0,5.0"])

    def test_session_gap_evicted_start(self):
        a = LivePlot("A", "V", 0, 10, capacity=8)
        b = LivePlot("B", "V", 0, 10, capacity=4)
        data = "index,value\n1,0\n8,1\n9,2\n10,3\n11,4\n12,5"
        sources = [(plot, StringIO(data)) for plot in (a, b)]
        self.assertEqual(list(a.replay_session(sources, allow_gaps=True)),
                         [(1, 0, 1), (8, 1, 5)])
        outputs = [(a, StringIO()), (b, StringIO())]
        with self.assertRaises(StartUnavailableError):
            a.write_session(outputs, start=1, index_offset=7, require_start=True)
        self.assertEqual([stream.getvalue() for _, stream in outputs], ["", ""])
        self.assertEqual(a.write_session(outputs, start=1, index_offset=7), (2, 6))
        with self.assertRaises(StartUnavailableError):
            a.session_csv([a, b], start=1, index_offset=7, require_start=True)
        expected = tuple(stream.getvalue() for _, stream in outputs)
        self.assertEqual(a.session_csv([a, b], start=1, index_offset=7), expected)
        self.assertEqual(a.session_csv([a, b], start=2, index_offset=7,
                                       require_start=True), expected)
        for _, stream in outputs:
            stream.seek(0)
            self.assertEqual(list(a.read_csv(stream)), [(9, 2), (10, 3), (11, 4), (12, 5)])

    def test_csv_retry_after_second_rotation(self):
        for kind in ("csv", "session_csv", "table_csv"):
            with self.subTest(kind=kind):
                a = LivePlot("A", "V", 0, 10, capacity=8)
                b = LivePlot("B", "V", 0, 10, capacity=4)
                export, args = {
                    "csv": (b.csv, ()),
                    "session_csv": (a.session_csv, ([a, b],)),
                    "table_csv": (a.table_csv, ({"A": a, "B": b},)),
                }[kind]
                start = 1
                for batch, available in ((range(7), 3), (range(7, 9), 5)):
                    a.extend(batch)
                    b.extend([10 - value for value in batch])
                    with self.assertRaises(StartUnavailableError) as error:
                        export(*args, start=start, index_offset=20, require_start=True)
                    self.assertEqual(error.exception.requested, start)
                    start = error.exception.available
                    self.assertEqual(start, available)
                data = export(*args, start=start, index_offset=20, require_start=True)
                if kind == "table_csv":
                    self.assertEqual(data.splitlines(), [
                        "index,A,B", "25,5.0,5.0", "26,6.0,4.0", "27,7.0,3.0", "28,8.0,2.0"])
                else:
                    if kind == "session_csv":
                        first, data = data
                        self.assertEqual(list(a.read_csv(StringIO(first))),
                                         [(25, 5), (26, 6), (27, 7), (28, 8)])
                    self.assertEqual(list(b.read_csv(StringIO(data))),
                                     [(25, 5), (26, 4), (27, 3), (28, 2)])

    def test_csv_error_coordinates(self):
        a = LivePlot("A", "V", 0, 10, capacity=8)
        b = LivePlot("B", "V", 0, 10, capacity=4)
        for plot in (a, b):
            plot.extend(range(7))
        for export, args in [(b.csv, ()), (a.session_csv, ([a, b],)),
                             (a.table_csv, ({"A": a, "B": b},))]:
            for origin in (dict(index_offset=20), dict(zero_based=True)):
                with self.subTest(export=export.__name__, origin=origin):
                    with self.assertRaises(StartUnavailableError) as error:
                        export(*args, start=1, require_start=True, **origin)
                    self.assertEqual((error.exception.requested, error.exception.available),
                                     (1, 3))

    def test_csv_require_start_after_rotation(self):
        plot = LivePlot("A", "V", 0, 10, capacity=4)
        plot.extend([1, 2, 3, 4, 5, 6])
        with self.assertRaises(StartUnavailableError):
            plot.csv(start=1, zero_based=True, require_start=True)
        data = plot.csv(start=2, stop=4, zero_based=True, require_start=True)
        self.assertEqual(list(plot.read_csv(StringIO(data))), [(0, 3), (1, 4)])
        self.assertEqual(plot.csv(start=1, stop=4, zero_based=True), data)

    def test_session_gap_export(self):
        a = LivePlot("A", "V", 0, 10, capacity=4)
        b = LivePlot("B", "V", 0, 10, capacity=4)
        sources = [(a, StringIO("index,value\n2,0\n5,1\n8,2\n9,3\n15,4\n16,5")),
                   (b, StringIO("index,value\n2,0\n5,4\n8,\n9,6\n15,7\n16,8"))]
        outputs = [(a, StringIO()), (b, StringIO())]
        for plot, _ in outputs:
            plot.extend([0, 0, 0])
        for origin, local, size in a.replay_session(
                sources, start=5, stop=16, allow_gaps=True):
            self.assertEqual(a.write_session(
                outputs, start=local, stop=local + size, index_offset=origin - local,
                header=not outputs[0][1].tell(), require_start=True), (local, local + size))
        for (_, stream), expected in zip(outputs, ([1, 2, 3, 4], [4, None, 6, 7])):
            stream.seek(0)
            self.assertEqual(list(a.read_csv(stream, allow_gaps=True)),
                             list(zip([5, 8, 9, 15], expected)))

    def test_session_gap_rejection(self):
        for allow, end in [(False, 8), (True, 9), (True, 5), (True, 4), (True, None)]:
            with self.subTest(allow=allow, end=end):
                a = LivePlot("A", "V", 0, 10)
                b = LivePlot("B", "V", 0, 10)
                tail = "" if end is None else f"{end},3"
                channels = [(a, StringIO("index,value\n5,1\n8,2")),
                            (b, StringIO("index,value\n5,4\n" + tail))]
                replay = a.replay_session(channels, 1, allow_gaps=allow)
                self.assertEqual(next(replay), (5, 0, 1))
                with self.assertRaises(ValueError):
                    next(replay)
                self.assertEqual((a.count, b.count), (1, 1))
                self.assertEqual((a.sample(0), b.sample(0)), (1, 4))

    def test_session_common_gap(self):
        a = LivePlot("A", "V", 0, 10)
        b = LivePlot("B", "V", 0, 10, view=a.view)
        channels = [(a, StringIO("index,value\n5,1\n8,2\n9,3")),
                    (b, StringIO("index,value\n5,4\n8,\n9,6"))]
        self.assertEqual(list(a.replay_session(channels, allow_gaps=True)),
                         [(5, 0, 1), (8, 1, 2)])
        self.assertEqual([(a.sample(i), b.sample(i)) for i in range(3)],
                         [(1, 4), (2, None), (3, 6)])

    def _three_channel_replay(self):
        a = LivePlot("A", "V", 0, 10, capacity=8)
        b = LivePlot("B", "V", 0, 10, capacity=4, view=a.view)
        c = LivePlot("C", "V", 0, 10, capacity=4, view=a.view)
        channels = {"A": a, "B": b, "C": c}
        source = StringIO("index,A,B,C\n50,1,2,3\n51,4,,6\n52,7,8,9\n")
        batches = list(LivePlot.replay_table(channels, source, allow_gaps=True))
        return a, b, c, batches

    def _partial_replays(self):
        a, b, c, batches = self._three_channel_replay()
        channels = {"A": a, "B": b, "C": c}
        source = StringIO("index,A,B,C\n80,1,2,3\n81,,5,6\n")
        batches.extend(LivePlot.replay_table(channels, source))
        return channels, batches

    def _restore_partial(self, size, capacities=(4, 4, 4)):
        channels, batches = self._partial_replays()
        out = StringIO()
        LivePlot.write_replay_table(channels, out, batches, 50, 82)
        a = LivePlot("A", "V", 0, 10, capacity=capacities[0])
        restored = {"A": a}
        for name, capacity in zip("BC", capacities[1:]):
            restored[name] = LivePlot(name, "V", 0, 10, capacity=capacity, view=a.view)
        out.seek(0)
        replay = list(LivePlot.replay_table(restored, out, size, allow_gaps=True))
        return restored, replay, out.getvalue()

    def _resume_partial(self, capacities=(4, 4, 4)):
        channels, batches, _ = self._restore_partial(3, capacities)
        source = StringIO("index,A,B,C\n82,9,1,2\n83,3,4,5\n")
        batches.extend(LivePlot.replay_table(channels, source))
        return channels, batches

    def test_resume_common_export(self):
        for capacities in ((4, 8, 16), (16, 4, 8), (8, 16, 4)):
            with self.subTest(capacities=capacities):
                channels, batches = self._resume_partial(capacities)
                out = StringIO()
                LivePlot.write_replay_table(channels, out, batches, 50, 83)
                self.assertEqual(out.getvalue().splitlines(), [
                    "index,A,B,C", "80,1.0,2.0,3.0", "81,,5.0,6.0", "82,9.0,1.0,2.0"])

    def test_resume_common_cursor(self):
        channels, batches = self._resume_partial((8, 16, 4))
        a, b, c = channels.values()
        self.assertEqual(a.probe_retained(52, batches), 1)
        self.assertEqual(b.probe_retained(80, batches, common_with=[a, c]), 2)
        self.assertIsNone(a.probe_retained(52, batches, common_with=[b, c]))
        self.assertEqual(c.view.cursor, 2)
        self.assertEqual(c.probe_retained(81, batches, common_with=[a, b]), 3)
        self.assertIsNone(a.sample(a.view.cursor))

    def test_resume_common_stats(self):
        channels, batches = self._resume_partial((8, 16, 4))
        a, b, c = channels.values()
        for peers, expected in (([], (5, 82, 52)), ([a, c], (4, 82, 81))):
            stats = b.replay_stats(batches, 50, 84, include_indices=True, common_with=peers)
            self.assertEqual((stats["count"], stats["min_index"], stats["max_index"]), expected)

    def _reimport_common(self):
        channels, batches = self._resume_partial((8, 16, 4))
        out = StringIO()
        LivePlot.write_replay_table(channels, out, batches, 50, 84)
        out.seek(0)
        a = LivePlot("A", "V", 0, 10, capacity=2)
        b = LivePlot("B", "V", 0, 10, capacity=4, view=a.view)
        c = LivePlot("C", "V", 0, 10, capacity=8, view=a.view)
        restored = {"A": a, "B": b, "C": c}
        replay = list(LivePlot.replay_table(restored, out, 3))
        return restored, replay

    def test_reimport_reciprocal_zoom(self):
        from fractions import Fraction

        restored, _ = self._reimport_common()
        view = restored["A"].view
        view.select(1, 3)
        before = [plot.svg() for plot in restored.values()]
        scale = 10**400
        view.zoom(Fraction(1, scale))
        self.assertEqual(view.bounds, (2 - scale, 2 + scale))
        self.assertEqual([p.interval() for p in restored.values()],
                         [(2, 4), (0, 4), (0, 4)])
        view.zoom(scale)
        self.assertEqual(view.bounds, (1, 3))
        self.assertEqual([plot.svg() for plot in restored.values()], before)

    def test_reimport_zoom_pan_envelopes(self):
        restored, _ = self._reimport_common()
        a, b, c = restored.values()
        a.view.select(0, 4)
        a.view.zoom(2)
        self.assertEqual(list(a.envelope(100)), [(2, 9)])
        self.assertEqual(list(b.envelope(100)), [(1, 5), (2, 1)])
        c.view.pan(-1)
        self.assertEqual(list(a.envelope(100)), [])
        self.assertEqual(list(c.envelope(100)), [(0, 3), (1, 6)])
        b.view.pan(2)
        self.assertEqual(list(a.envelope(100)), [(2, 9), (3, 3)])

    def _svg_curves(self, plot):
        from xml.etree import ElementTree
        from pymtiger.core import DARK

        root = ElementTree.fromstring("<svg>" + plot.svg() + "</svg>")
        return [line.get("points") for line in root.iter("polyline")
                if line.get("stroke") == DARK.secondary]

    def test_reimport_svg_pan(self):
        restored, _ = self._reimport_common()
        a, b, c = restored.values()
        a.view.select(0, 4)
        a.view.zoom(2)
        for plot in restored.values():
            plot.svg()
        c.view.pan(-1)
        self.assertIn("Sem amostras no intervalo", a.svg())
        self.assertEqual(self._svg_curves(a), [])
        self.assertEqual(self._svg_curves(b), ["20,168.8 340,128"])
        self.assertEqual(self._svg_curves(c), ["20,155.2 340,114.4"])

    def test_reimport_svg_cursor_return(self):
        restored, replay = self._reimport_common()
        a, b, c = restored.values()
        a.view.select(0, 2)
        self.assertEqual(c.probe_retained(82, replay, common_with=[a, b]), 2)
        for plot in restored.values():
            self.assertNotIn("stroke-dasharray", plot.svg())
        b.view.pan(2)
        curves = ["20,73.6 340,155.2", "20,182.4 340,141.6", "20,168.8 340,128"]
        for plot, curve, value in zip(restored.values(), curves, (9, 1, 2)):
            with self.subTest(channel=plot.signal.name):
                self.assertEqual(self._svg_curves(plot), [curve])
                svg = plot.svg()
                self.assertEqual(svg.count("stroke-dasharray"), 1)
                self.assertIn(">#2<", svg)
                self.assertIn(f">{value} V<", svg)

    def test_reimport_cpu_frames(self):
        from pymtiger import Dashboard
        from pymtiger.qt import Window

        def panel(channels):
            return Window(Dashboard("Replay", *channels.values(), columns=3))

        restored, _ = self._reimport_common()
        window = panel(restored)
        view = restored["A"].view
        view.select(0, 4)
        window.invalidate()
        view.zoom(2)
        for start in (1, 0, 2, 1):
            with self.subTest(start=start):
                if view.bounds[0] != start:
                    view.pan(start - view.bounds[0])
                window.invalidate()
                fresh, _ = self._reimport_common()
                fresh["A"].view.select(start, start + 2)
                reference = panel(fresh)
                reference.invalidate()
                self.assertCountEqual(window.frame.commands, reference.frame.commands)

    def test_reimport_follow_after_eviction(self):
        restored, replay = self._reimport_common()
        a, b, c = restored.values()
        a.view.select(2, 4)
        self.assertEqual(self._svg_curves(a), ["20,73.6 340,155.2"])
        source = StringIO("index,A,B,C\n84,6,7,8\n85,2,3,4\n")
        replay.extend(LivePlot.replay_table(restored, source))
        self.assertEqual(list(a.envelope(100)), [])
        self.assertEqual(self._svg_curves(a), [])
        self.assertEqual(list(b.envelope(100)), [(2, 1), (3, 4)])
        c.view.follow()
        self.assertEqual(list(a.envelope(100)), [(4, 6), (5, 2)])
        self.assertEqual(self._svg_curves(a), ["20,114.4 340,168.8"])
        self.assertEqual(b.interval(), (2, 6))
        self.assertEqual(c.interval(), (0, 6))
        self.assertIsNone(c.probe_retained(83, replay, common_with=[a, b]))
        self.assertEqual(c.probe_retained(84, replay, common_with=[a, b]), 4)

    def test_resume_common_reimport_small_buffer(self):
        restored, replay = self._reimport_common()
        a, b, c = restored.values()
        self.assertEqual(b.probe_retained(81, replay), 1)
        self.assertIsNone(b.probe_retained(81, replay, common_with=[a, c]))
        trimmed = StringIO()
        LivePlot.write_replay_table(restored, trimmed, replay, 50, 84)
        self.assertEqual(trimmed.getvalue().splitlines(), [
            "index,A,B,C", "82,9.0,1.0,2.0", "83,3.0,4.0,5.0"])

    def test_resume_after_partial_import(self):
        channels, batches = self._resume_partial()
        out = StringIO()
        LivePlot.write_replay_table(channels, out, batches, 50, 84, header=False)
        self.assertEqual(out.getvalue().splitlines(), [
            "80,1.0,2.0,3.0", "81,,5.0,6.0", "82,9.0,1.0,2.0", "83,3.0,4.0,5.0"])
        a, b, c = channels.values()
        for index, local in [(52, None), (80, 2), (83, 5)]:
            self.assertEqual(a.probe_retained(index, batches, common_with=[b, c]), local)

    def test_resumed_extrema_ignore_evicted_samples(self):
        channels, batches = self._resume_partial()
        for name, expected in {"A": (3, 80, 82), "B": (4, 82, 81), "C": (4, 82, 81)}.items():
            with self.subTest(channel=name):
                stats = channels[name].replay_stats(batches, 50, 84, include_indices=True)
                self.assertEqual((stats["count"], stats["min_index"], stats["max_index"]), expected)

    def test_resumed_full_rotation(self):
        channels, batches = self._resume_partial()
        source = "index,A,B,C\n90,1,2,3\n91,4,,6\n92,7,8,9\n93,2,3,4\n"
        batches.extend(LivePlot.replay_table(channels, StringIO(source), 3, allow_gaps=True))
        out = StringIO()
        LivePlot.write_replay_table(channels, out, batches, 50, 94)
        self.assertEqual(out.getvalue().splitlines(), [
            "index,A,B,C", "90,1.0,2.0,3.0", "91,4.0,,6.0", "92,7.0,8.0,9.0", "93,2.0,3.0,4.0"])

    def test_partial_roundtrip_extrema(self):
        for size in (1, 3, 256):
            channels, batches, _ = self._restore_partial(size)
            for name, expected in zip("ABC", [(1, 80, 7, 52), (2, 80, 8, 52), (3, 80, 9, 52)]):
                with self.subTest(size=size, channel=name):
                    stats = channels[name].replay_stats(batches, 50, 82, include_indices=True)
                    self.assertEqual(tuple(stats[k] for k in ("min", "min_index", "max", "max_index")), expected)

    def test_partial_roundtrip_export_and_cursor(self):
        channels, batches, original = self._restore_partial(3)
        out = StringIO()
        LivePlot.write_replay_table(channels, out, batches, 50, 82)
        self.assertEqual(out.getvalue(), original)
        a, b, c = channels.values()
        for index, local, cursor in [(52, 1, 1), (79, None, 1), (80, 2, 2)]:
            self.assertEqual(a.probe_retained(index, batches, common_with=[b, c]), local)
            self.assertEqual(a.view.cursor, cursor)

    def test_partial_roundtrip_slice_from_gap(self):
        channels, batches, _ = self._restore_partial(3)
        out = StringIO()
        LivePlot.write_replay_table(channels, out, batches, 53, 81, header=False)
        self.assertEqual(out.getvalue().splitlines(), ["80,1.0,2.0,3.0"])
        for value, plot in enumerate(channels.values(), 1):
            stats = plot.replay_stats(batches, 53, 81, include_indices=True)
            self.assertEqual(stats, dict(count=1, min=value, max=value, mean=value,
                                         min_index=80, max_index=80))

    def test_partial_replays_csv_and_stats(self):
        channels, batches = self._partial_replays()
        out = StringIO()
        LivePlot.write_replay_table(channels, out, iter(batches), 50, 82, header=False)
        self.assertEqual(out.getvalue().splitlines(), [
            "51,4.0,,6.0", "52,7.0,8.0,9.0", "80,1.0,2.0,3.0", "81,,5.0,6.0"])
        a, b, c = channels.values()
        stats = a.replay_stats(iter(batches), 50, 82, common_with=[b, c], include_indices=True)
        self.assertEqual(stats, dict(count=3, min=1, max=7, mean=4, min_index=80, max_index=52))


    def test_partial_replays_cursor_across_gap_after_zoom_pan(self):
        channels, batches = self._partial_replays()
        a, b, c = channels.values()
        a.view.select(0, 8)
        a.view.zoom(2)
        a.view.pan(-1)
        events = []
        a.view.connect(lambda view: events.append((view.bounds, view.cursor)))
        for index, local in [(51, 1), (50, None), (79, None), (80, 3), (81, 4)]:
            self.assertEqual(a.probe_retained(index, iter(batches), common_with=[b, c]), local)
        self.assertEqual(events, [((1, 5), i) for i in (1, 3, 4)])
        self.assertIsNone(a.sample(a.view.cursor))


    def test_cursor_resumes_after_replay_replaces_history(self):
        a, b, c, batches = self._three_channel_replay()
        a.probe_retained(51, batches, common_with=[b, c])
        events = []
        a.view.connect(lambda view: events.append(view.cursor))
        source = StringIO("index,A,B,C\n80,1,2,3\n81,4,5,6\n82,,7,8\n83,9,8,7\n")
        batches.extend(LivePlot.replay_table({"A": a, "B": b, "C": c}, source))
        for index in (51, 52, 79):
            self.assertIsNone(a.probe_retained(index, batches, common_with=[b, c]))
        self.assertEqual(b.probe_retained(82, batches, common_with=[a, c]), 5)
        self.assertEqual(events, [5])
        self.assertEqual(a.view.cursor_readings([a, b, c]),
                         (("gap", None), ("value", 7), ("value", 8)))

    def test_expired_replay_preserves_zoom_pan_and_cursor(self):
        a, b, c, batches = self._three_channel_replay()
        view = a.view
        view.select(0, 8)
        view.zoom(2)
        view.pan(-1)
        a.probe_retained(52, batches, common_with=[b, c])
        events = []
        view.connect(events.append)
        c.extend([7, 6, 5, 4])
        for index in range(50, 53):
            self.assertIsNone(a.probe_retained(index, iter(batches), common_with=[c, b]))
        self.assertEqual((view.bounds, view.cursor, events), ((1, 5), 2, []))
        output = StringIO()
        LivePlot.write_replay_table({"A": a, "B": b, "C": c}, output, batches, 50, 53)
        self.assertEqual(output.getvalue().splitlines(), ["index,A,B,C"])

    def test_common_exports_after_single_channel_write(self):
        a, b, c, batches = self._three_channel_replay()
        c.extend([10, 9])
        output = StringIO()
        LivePlot.write_replay_table({"C": c, "A": a, "B": b}, output, iter(batches), 50, 55)
        self.assertEqual(output.getvalue().splitlines(), [
            "index,C,A,B", "51,6.0,4.0,", "52,9.0,7.0,8.0"])
        self.assertEqual(b.replay_stats(iter(batches), 50, 55, common_with=[c, a],
                                        include_indices=True),
                         dict(count=1, min=8, max=8, mean=8, min_index=52, max_index=52))

    def test_probe_retained_notifications_after_single_channel_write(self):
        a, b, c, batches = self._three_channel_replay()
        events = []
        disconnect = a.view.connect(lambda view: events.append(
            (view.cursor, view.cursor_readings([a, b, c]))))
        self.assertEqual(a.probe_retained(50, batches, common_with=[b, c]), 0)
        c.extend([10, 9])
        self.assertIsNone(b.probe_retained(50, batches, common_with=[a, c]))
        self.assertEqual(a.view.cursor, 0)
        self.assertEqual(c.probe_retained(51, batches, common_with=[a, b]), 1)
        disconnect()
        self.assertEqual(a.probe_retained(52, batches, common_with=[b, c]), 2)
        self.assertEqual(events, [
            (0, (("value", 1), ("value", 2), ("value", 3))),
            (1, (("value", 4), ("gap", None), ("value", 6))),
        ])

    def test_probe_retained_validates_before_moving(self):
        a = LivePlot("A", "V", 0, 10, capacity=4)
        other = LivePlot("B", "V", 0, 10, capacity=4)
        batches = list(a.replay_csv(StringIO("index,value\n80,1\n81,2\n")))
        self.assertEqual(a.probe_retained(80, batches), 0)
        for index, spans, channels in [
            (81, batches + [(81, 1, 1)], []),
            (81, batches, [other]),
            (True, batches, []),
            (-1, batches, []),
        ]:
            with self.assertRaises(ValueError):
                a.probe_retained(index, iter(spans), common_with=channels)
            self.assertEqual(a.view.cursor, 0)

    def test_probe_retained_after_expired_batch(self):
        a = LivePlot("A", "V", 0, 10, capacity=8)
        b = LivePlot("B", "A", 0, 10, capacity=4, view=a.view)
        source = StringIO("index,A,B\n100,0,2\n101,9,3\n110,1,4\n111,6,\n112,,6\n113,4,7\n114,8,8\n")
        batches = list(LivePlot.replay_table({"A": a, "B": b}, source, allow_gaps=True))
        self.assertEqual(a.probe_retained(111, iter(batches), common_with=[b]), 3)
        for index in (100, 101, 109, 110, 115):
            self.assertIsNone(a.probe_retained(index, iter(batches), common_with=[b]))
            self.assertEqual(a.view.cursor, 3)
        self.assertEqual(a.view.cursor_readings([a, b]), (("value", 6), ("gap", None)))
        self.assertEqual(b.probe_retained(112, batches, common_with=[a]), 4)
        self.assertEqual(a.view.cursor_readings([a, b]), (("gap", None), ("value", 6)))

    def test_stats_and_csv_share_cut_after_expired_batch(self):
        a = LivePlot("A", "V", 0, 10, capacity=8)
        b = LivePlot("B", "A", 0, 10, capacity=4, view=a.view)
        source = StringIO("index,A,B\n100,0,2\n101,9,3\n110,1,4\n111,6,\n112,,6\n113,4,7\n114,8,8\n")
        batches = list(LivePlot.replay_table({"A": a, "B": b}, source, allow_gaps=True))
        output = StringIO()
        a.write_replay_csv(output, iter(batches), 100, 114, common_with=[b], header=False)
        self.assertEqual(output.getvalue().splitlines(), ["111,6.0", "112,", "113,4.0"])
        stats = a.replay_stats(iter(batches), 100, 114, common_with=[b], include_indices=True)
        self.assertEqual(stats, dict(count=2, min=4, max=6, mean=5, min_index=113, max_index=111))

    def test_table_expired_batch_uses_shortest_history_in_either_order(self):
        a = LivePlot("A", "V", 0, 10, capacity=8)
        b = LivePlot("B", "A", 0, 10, capacity=4, view=a.view)
        source = StringIO("index,A,B\n100,1,2\n101,2,3\n110,3,4\n111,4,\n112,,6\n113,6,7\n114,7,8\n")
        batches = list(LivePlot.replay_table({"A": a, "B": b}, source, allow_gaps=True))
        for channels, expected in [
            ({"A": a, "B": b}, ["111,4.0,", "112,,6.0", "113,6.0,7.0"]),
            ({"B": b, "A": a}, ["111,,4.0", "112,6.0,", "113,7.0,6.0"]),
        ]:
            output = StringIO()
            LivePlot.write_replay_table(channels, output, iter(batches), 100, 114, header=False)
            self.assertEqual(output.getvalue().splitlines(), expected)

    def test_csv_skips_expired_batch_and_clips_next(self):
        plot = LivePlot("A", "V", 0, 10, capacity=4)
        source = "index,A\n100,1\n101,2\n110,3\n111,4\n112,\n113,6\n114,7\n"
        batches = list(LivePlot.replay_table(
            {"A": plot}, StringIO(source), allow_gaps=True))
        self.assertEqual(batches, [(100, 0, 2), (110, 2, 5)])
        output = StringIO()
        plot.write_replay_csv(output, iter(batches), 100, 115)
        self.assertEqual(output.getvalue().splitlines(), [
            "index,value", "111,4.0", "112,", "113,6.0", "114,7.0"])

    def test_resume_table_common_history_round_trip(self):
        a = LivePlot("A", "V", 0, 10, capacity=8)
        b = LivePlot("B", "A", 0, 10, capacity=4, view=a.view)
        channels = {"A": a, "B": b}
        source = "index,A,B\n100,1,6\n101,2,7\n102,,8\n110,3,\n111,4,9\n"
        batches = []
        for start, stop in ((100, 105), (105, 112)):
            batches.extend(LivePlot.replay_table(
                channels, StringIO(source), start=start, stop=stop, allow_gaps=True))
        output = StringIO()
        LivePlot.write_replay_table(channels, output, iter(batches), 100, 112)
        output.seek(0)
        restored = {key: LivePlot(key, unit, 0, 10) for key, unit in (("B", "A"), ("A", "V"))}
        runs = list(LivePlot.replay_table(restored, output, allow_gaps=True))
        self.assertEqual(runs, [(101, 0, 2), (110, 2, 2)])
        self.assertEqual([restored["A"].sample(i) for i in range(4)], [2, None, 3, 4])
        self.assertEqual([restored["B"].sample(i) for i in range(4)], [7, 8, None, 9])

    def test_resume_csv_after_partial_wrap(self):
        plot = LivePlot("A", "V", 0, 10, capacity=4)
        batches = []
        for start, stop in ((100, 105), (105, 112)):
            parts = [("first", StringIO("index,A\n100,1\n101,2\n102,\n")),
                     ("second", StringIO("index,A\n110,3\n111,4\n"))]
            batches.extend(LivePlot.replay_table_parts(
                {"A": plot}, parts, start=start, stop=stop, allow_gaps=True))
        output = StringIO()
        plot.write_replay_csv(output, iter(batches), 100, 112)
        output.seek(0)
        self.assertEqual(output.readline().strip(), "index,value")
        self.assertEqual(output.read().splitlines(), ["101,2.0", "102,", "110,3.0", "111,4.0"])

    def test_csv_stops_on_second_sample_error(self):
        error = OSError("disco cheio")

        class Sink(StringIO):
            calls = 0

            def write(self, line):
                self.calls += 1
                if self.calls == 3:
                    raise error
                return super().write(line)

        plot = LivePlot("A", "V", 0, 10)
        for value in (1, 2, 3):
            plot.push(value)
        channels = {"A": plot}
        for name, export in {
            "csv": plot.write_csv,
            "table": lambda out: LivePlot.write_table(channels, out),
            "replay": lambda out: plot.write_replay_csv(out, [(0, 0, 3)], 0, 3),
            "replay_table": lambda out: LivePlot.write_replay_table(channels, out, [(0, 0, 3)], 0, 3),
        }.items():
            with self.subTest(export=name):
                sink = Sink()
                with self.assertRaises(OSError) as caught:
                    export(sink)
                self.assertIs(caught.exception, error)
                self.assertEqual(sink.calls, 3)
                self.assertEqual(len(sink.getvalue().splitlines()), 2)

    def test_csv_accepts_write_without_count(self):
        class Sink(StringIO):
            def write(self, line):
                super().write(line)

        plot = LivePlot("A", "V", 0, 10)
        plot.push(3)
        channels = {"A": plot}
        for header in (True, False):
            for export in (
                lambda out: plot.write_csv(out, header=header),
                lambda out: LivePlot.write_table(channels, out, header=header),
                lambda out: plot.write_replay_csv(out, [(0, 0, 1)], 0, 1, header=header),
                lambda out: LivePlot.write_replay_table(channels, out, [(0, 0, 1)], 0, 1, header=header),
                lambda out: LivePlot.write_table_gaps(
                    out, [("a", StringIO("index,A\n2,1"))], ["A"], expected_start=0),
            ):
                expected, actual = StringIO(), Sink()
                self.assertEqual(export(expected), export(actual))
                self.assertTrue(expected.getvalue())
                self.assertEqual(expected.getvalue(), actual.getvalue())

    def test_csv_short_write(self):
        class ShortOutput:
            def write(self, line):
                return len(line) - 1

        plot = LivePlot("A", "V", 0, 10)
        plot.push(3)
        for header in (True, False):
            with self.subTest(header=header):
                args = (ShortOutput(), [(0, 0, 1)], 0, 1)
                with self.assertRaisesRegex(OSError, "Escrita incompleta"):
                    LivePlot.write_replay_table({"A": plot}, *args, header=header)
                with self.assertRaisesRegex(OSError, "Escrita incompleta"):
                    plot.write_replay_csv(*args, header=header)
                with self.assertRaisesRegex(OSError, "Escrita incompleta"):
                    plot.write_csv(ShortOutput(), header=header)
                with self.assertRaisesRegex(OSError, "Escrita incompleta"):
                    LivePlot.write_table({"A": plot}, ShortOutput(), header=header)

    def test_large_sparse_common_export(self):
        base = 2**53 + 1
        a = LivePlot("A", "V", 0, 10, capacity=8)
        b = LivePlot("B", "V", 0, 10, capacity=4, view=a.view)
        channels = {"A": a, "B": b}
        data = "index,A,B\n" + "".join(
            f"{base+i},{i},{9-i}\n" for i in (0, 1, 2, 3, 7, 8))
        batches = list(LivePlot.replay_table_parts(
            channels, [("ab", StringIO(data))], start=base,
            stop=base+9, allow_gaps=True))
        out = StringIO()
        LivePlot.write_replay_table(channels, out, batches, base, base+8)
        self.assertEqual(out.getvalue().splitlines(), [
            "index,A,B", f"{base+2},2.0,7.0", f"{base+3},3.0,6.0",
            f"{base+7},7.0,2.0"])
        for plot, other, low, high, average in (
                (a, b, 2, 7, 4), (b, a, 7, 2, 5)):
            with self.subTest(average=average):
                stats = plot.replay_stats(iter(batches), base, base+8,
                                          common_with=(other,), include_indices=True)
                self.assertEqual(stats["count"], 3)
                self.assertEqual(stats["mean"], average)
                self.assertEqual(stats["min_index"], base+low)
                self.assertEqual(stats["max_index"], base+high)

    def test_large_sparse_history_cut(self):
        base = 2**53 + 1
        plot = LivePlot("A", "V", 0, 10, capacity=4)
        offsets = (0, 1, 2, 3, 7, 8)
        data = "index,A\n" + "".join(f"{base+i},{i}\n" for i in offsets)
        batches = list(LivePlot.replay_table_parts(
            {"A": plot}, [("a", StringIO(data))], start=base,
            stop=base+9, allow_gaps=True))
        retained = list(plot.retained_batches(batches))
        self.assertEqual(retained, [(base+2, 2, 2), (base+7, 4, 2)])
        self.assertIsNone(plot.view.probe_original(base+1, retained))
        self.assertEqual(plot.view.probe_original(base+2, retained), 2)
        self.assertEqual(plot.sample(2), 2)

    def test_external_zoom_center_notifies_once_per_change(self):
        view = LivePlot("A", "V", 0, 10).view
        events = []
        view.select(4, 12)
        disconnect = view.connect(lambda current: events.append(current.bounds))
        view.zoom(2, center=-4)
        view.pan(-2)
        view.zoom(2, center=10)
        disconnect()
        view.follow()
        self.assertEqual(events, [(0, 4), (-2, 2), (4, 6)])

    def test_integer_zoom_keeps_last_sample_after_pan(self):
        view = LivePlot("A", "V", 0, 10).view
        for end in (-2**54, 0, 2**54):
            view.select(end - 2, end + 3)
            view.pan(-3)
            view.zoom(2, center=end - 1)
            self.assertEqual(view.bounds, (end - 2, end))

    def test_midpoint_integer_zoom_matches_rational_scale(self):
        from fractions import Fraction

        view = LivePlot("A", "V", 0, 10).view
        for a in (-2**54 - 1, -3, 0, 1, 2**54 + 1):
            for span in range(1, 18):
                for scale in (1, 2, 3, 4, 20):
                    view.select(a, a + span)
                    view.zoom(Fraction(scale))
                    expected = view.bounds
                    view.select(a, a + span)
                    view.zoom(scale)
                    self.assertEqual(view.bounds, expected, (a, span, scale))

    def test_rational_zoom_after_negative_pan(self):
        from fractions import Fraction

        view = LivePlot("A", "V", 0, 10).view
        for base in (0, 2**54, -(2**54)):
            with self.subTest(base=base):
                view.select(base + 3, base + 15)
                view.pan(-5)
                view.zoom(Fraction(3, 2), center=base + Fraction(5, 2))
                # Left edge is base - 1/2, rounded to even.
                self.assertEqual(view.bounds, (base, base + 8))

    def test_zoom_half_indices_round_to_even(self):
        view = LivePlot("A", "V", 0, 10).view
        for base in (0, 2**53, -(2**53)):
            for offset in (0, 1):
                with self.subTest(base=base, offset=offset):
                    start = base + offset
                    view.select(start, start + 5)
                    view.zoom(2, center=start + 1)
                    left = base + 2 * offset
                    self.assertEqual(view.bounds, (left, left + 2))

    def test_large_view_zoom_pan(self):
        view = LivePlot("A", "V", 0, 10).view
        base = 2**53 + 1
        view.select(base, base + 8)
        view.zoom(2.0)
        self.assertEqual(view.bounds, (base + 2, base + 6))
        view.pan(-2)
        view.zoom(0.5, center=base)
        self.assertEqual(view.bounds, (base, base + 8))

    def test_large_sparse_replay_indices(self):
        base = 2**53 + 1
        plot = LivePlot("A", "V", 0, 10)
        parts = [("a", StringIO(f"index,A\n{base},1\n{base+1},2\n{base+4},3"))]
        batches = list(LivePlot.replay_table_parts(
            {"A": plot}, parts, start=base, stop=base+5, allow_gaps=True))
        self.assertEqual(batches, [(base, 0, 2), (base+4, 2, 1)])
        self.assertEqual(plot.view.probe_original(base+4, batches), 2)
        self.assertIsNone(plot.view.probe_original(base+3, batches))
        self.assertEqual(plot.view.cursor, 2)
        out = StringIO()
        LivePlot.write_replay_table({"A": plot}, out, batches, base+1, base+5)
        self.assertEqual(out.getvalue().splitlines(),
                         ["index,A", f"{base+1},2.0", f"{base+4},3.0"])

    def test_gap_csv_large_indices(self):
        import csv

        base = 2**53 + 1
        out = StringIO()
        parts = [("a", StringIO(f"index,A\n{base + 2},1\n"))]
        lost = LivePlot.write_table_gaps(out, parts, ["A"], expected_start=base,
                                         expected_stop=base + 6)
        out.seek(0)
        rows = [tuple(map(int, row.values())) for row in csv.DictReader(out)]
        self.assertEqual(rows, [(base, base + 2, 2), (base + 3, base + 6, 3)])
        self.assertEqual(lost, 5)

    def test_gap_csv_short_write(self):
        for failed_line in (1, 2):
            class Sink(StringIO):
                writes = 0

                def write(self, line):
                    self.writes += 1
                    return super().write(line[:-1] if self.writes == failed_line else line)

            def parts():
                self.assertEqual(failed_line, 2)
                yield "a", StringIO("index,A\n2,1")
                self.fail("parte seguinte solicitada")

            with self.subTest(line=failed_line), self.assertRaisesRegex(OSError, "incompleta"):
                LivePlot.write_table_gaps(Sink(), parts(), ["A"], expected_start=0)

    def test_gap_csv_stops_on_write_error(self):
        error = OSError("disco cheio")

        class Sink(StringIO):
            def write(self, line):
                if line == "3,5,2\n":
                    raise error
                return super().write(line)

        def lines():
            yield from ("index,A\n", "2,1\n", "5,2\n")
            self.fail("leitura após falha de escrita")

        out = Sink()
        with self.assertRaises(OSError) as caught:
            LivePlot.write_table_gaps(out, [("a", lines())], ["A"],
                                      expected_start=0, allow_gaps=True)
        self.assertIs(caught.exception, error)
        self.assertEqual(out.getvalue(), "start,stop,count\n0,2,2\n")

    def test_gap_csv_before_late_overlap(self):
        out = StringIO()
        prefix = "start,stop,count\n0,2,2\n"

        def parts():
            yield "a", StringIO("index,A\n2,1")
            self.assertEqual(out.getvalue(), prefix)
            yield "b", StringIO("index,A\n2,3")

        with self.assertRaisesRegex(ValueError, "Parte b .*sobreposta"):
            LivePlot.write_table_gaps(out, parts(), ["A"], expected_start=0)
        self.assertEqual(out.getvalue(), prefix)

    def test_gap_csv_without_loss(self):
        out = StringIO()
        parts = [("a", StringIO("index,A\n0,1\n1,2"))]
        self.assertEqual(LivePlot.write_table_gaps(out, parts, ["A"]), 0)
        self.assertEqual(out.getvalue(), "start,stop,count\n")

    def test_write_table_gaps(self):
        out = StringIO()
        parts = [("a", StringIO("index,A\n2,1\n6,2"))]
        lost = LivePlot.write_table_gaps(out, parts, ["A"], expected_start=0,
                                        expected_stop=8, allow_gaps=True)
        self.assertEqual(lost, 6)
        self.assertEqual(out.getvalue(), "start,stop,count\n0,2,2\n3,6,3\n7,8,1\n")

    def test_many_gaps_bounded_memory(self):
        import tracemalloc

        def lines(count):
            yield "index,A\n"
            for index in range(0, count * 2, 2):
                yield f"{index},1\n"

        if tracemalloc.is_tracing():
            self.skipTest("Medição externa de memória ativa")
        count = 20000
        tracemalloc.start()
        try:
            gaps = LivePlot.iter_table_gaps([("a", lines(count))], ["A"],
                                            expected_stop=count * 2, allow_gaps=True)
            lost = sum(end - start for start, end in gaps)
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        self.assertEqual(lost, count)
        self.assertLess(peak, 1024 * 1024)

        class CountingSink:
            rows = 0

            def write(self, line):
                self.rows += 1
                return len(line)

        sink = CountingSink()
        tracemalloc.start()
        try:
            lost = LivePlot.write_table_gaps(sink, [("a", lines(count))], ["A"],
                                             expected_stop=count * 2, allow_gaps=True)
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        self.assertEqual((lost, sink.rows), (count, count + 1))
        self.assertLess(peak, 1024 * 1024)

    def test_incremental_gaps_defer_later_errors(self):
        opened = []

        def parts():
            yield "a", StringIO("index,A\n2,1\n6,2")
            opened.append("b")
            yield "b", StringIO("index,A\n6,3")

        gaps = LivePlot.iter_table_gaps(parts(), ["A"], expected_start=0, allow_gaps=True)
        self.assertEqual(next(gaps), (0, 2))
        self.assertEqual(next(gaps), (3, 6))
        self.assertEqual(opened, [])
        with self.assertRaisesRegex(ValueError, "Parte b .*sobreposta"):
            next(gaps)

    def test_sparse_subset_overlap_before_start(self):
        for first in (14, 15):
            with self.subTest(first=first):
                plot = LivePlot("B", "V", 0, 10)
                parts = [("a", StringIO("index,A,B\n10,0,1\n15,0,2")),
                         ("b", StringIO(f"index,B,A\n{first},3,0\n21,4,0"))]
                with self.assertRaisesRegex(ValueError, "Parte b: .*sobreposta"):
                    list(LivePlot.replay_table_parts({"B": plot}, parts, subset=True,
                                                     start=20, stop=22, allow_gaps=True))
                self.assertEqual(plot.count, 0)

    def test_sparse_subset_stop_inside_gap(self):
        stream = StringIO("index,B,A\n17,3,0\n25,4,0\ninvalid")

        def parts():
            yield "a", StringIO("index,A,B\n10,0,1\n15,0,2")
            yield "b", stream
            self.fail("Abriu outra parte")

        plot = LivePlot("B", "V", 0, 10)
        batches = LivePlot.replay_table_parts({"B": plot}, parts(), subset=True,
                                              start=12, stop=20, allow_gaps=True)
        self.assertEqual(list(batches), [(15, 0, 1), (17, 1, 1)])
        self.assertEqual(stream.read(), "invalid")
        self.assertEqual(LivePlot.table_csv({"B": plot}).splitlines(),
                         ["index,B", "0,2.0", "1,3.0"])

    def test_parts_split_at_gaps_and_file_boundaries(self):
        plot = LivePlot("A", "V", 0, 10)
        parts = [("a", StringIO("index,A\n10,1\n15,2")),
                 ("b", StringIO("index,A\n16,3\n17,4\n22,5"))]
        batches = LivePlot.replay_table_parts({"A": plot}, parts, allow_gaps=True)
        self.assertEqual(list(batches), [(10, 0, 1), (15, 1, 1), (16, 2, 2), (22, 4, 1)])

    def test_validate_internal_and_external_losses(self):
        data = "index,A\n10,1\n15,2"
        with self.assertRaisesRegex(ValueError, "Parte a: .*linha 3"):
            LivePlot.validate_table_parts([("a", StringIO(data))], ["A"])
        parts = [("a", StringIO(data)), ("b", StringIO("index,A\n20,3"))]
        gaps = LivePlot.validate_table_parts(parts, ["A"], expected_start=8,
                                             expected_stop=23, allow_gaps=True)
        self.assertEqual(gaps, [(8, 10), (11, 15), (16, 20), (21, 23)])

    def test_gap_replay_clips_original_indices(self):
        for start, stop, expected in (
            (11, 21, [(11, 0, 1), (20, 1, 1)]),
            (12, 20, []),
            (15, 22, [(20, 0, 2)]),
            (10, 16, [(10, 0, 2)]),
        ):
            with self.subTest(start=start, stop=stop):
                plot = LivePlot("A", "V", 0, 10)
                stream = StringIO("index,A\n10,1\n11,2\n20,3\n21,4")
                batches = LivePlot.replay_table({"A": plot}, stream, allow_gaps=True,
                                                start=start, stop=stop)
                self.assertEqual(list(batches), expected)
                self.assertEqual(plot.count, sum(size for _, _, size in expected))

    def test_gap_replay_requires_increasing_indices(self):
        for invalid in (20, 19, 10):
            with self.subTest(index=invalid):
                plot = LivePlot("A", "V", 0, 10)
                stream = StringIO(f"index,A\n10,1\n20,2\n{invalid},3")
                batches = LivePlot.replay_table({"A": plot}, stream, 1, allow_gaps=True)
                self.assertEqual(next(batches), (10, 0, 1))
                self.assertEqual(next(batches), (20, 1, 1))
                with self.assertRaisesRegex(ValueError, "Índice inválido na linha 4"):
                    next(batches)
                self.assertEqual(plot.count, 2)

    def test_replay_table_round_trip_across_parts(self):
        a = LivePlot("A", "V", 0, 10)
        b = LivePlot("B", "V", 0, 10, view=a.view)
        parts = [("one", StringIO("index,A,B\n10,1,2\n11,3,")),
                 ("two", StringIO("index,A,B\n20,,5\n21,6,7"))]
        batches = list(LivePlot.replay_table_parts({"A": a, "B": b}, parts, 2))
        out = StringIO()
        LivePlot.write_replay_table({"B": b, "A": a}, out, batches, 11, 21)
        self.assertEqual(out.getvalue().splitlines(), ["index,B,A", "11,,3.0", "20,5.0,"])
        out.seek(0)
        copy = LivePlot("B", "V", 0, 10)
        restored = list(LivePlot.replay_table({"B": copy}, out, subset=True, allow_gaps=True))
        self.assertEqual(restored, [(11, 0, 1), (20, 1, 1)])
        self.assertEqual(copy.replay_stats(restored, 11, 21, include_indices=True),
                         dict(count=1, min=5, max=5, mean=5, min_index=20, max_index=20))

    def test_replay_table_append_and_prevalidation(self):
        a = LivePlot("A", "V", 0, 10)
        channels = {"A": a}
        batches = list(a.replay_csv(StringIO("index,value\n30,3\n31,4"), 1))
        out = StringIO()
        LivePlot.write_replay_table(channels, out, batches, 30, 31)
        LivePlot.write_replay_table(channels, out, batches, 31, 32, header=False)
        expected = out.getvalue()
        self.assertEqual(expected.splitlines(), ["index,A", "30,3.0", "31,4.0"])
        with self.assertRaisesRegex(ValueError, "sobrepostos"):
            LivePlot.write_replay_table(channels, out, batches + batches, 30, 32)
        with self.assertRaisesRegex(ValueError, "vista"):
            LivePlot.write_replay_table(
                {"A": a, "B": LivePlot("B", "V", 0, 10)}, out, batches, 30, 32)
        self.assertEqual(out.getvalue(), expected)

    def test_write_replay_table_common_range(self):
        a = LivePlot("A", "V", 0, 10, capacity=8)
        b = LivePlot("B", "V", 0, 10, capacity=4, view=a.view)
        channels = {"A": a, "B": b}
        rows = StringIO("index,A,B\n10,1,2\n11,2,\n12,,4\n13,4,5\n14,5,6")
        batches = list(LivePlot.replay_table(channels, rows, 2))
        out = StringIO()
        LivePlot.write_replay_table(channels, out, iter(batches), 10, 13)
        self.assertEqual(out.getvalue().splitlines(), ["index,A,B", "11,2.0,", "12,,4.0"])

    def test_write_replay_common_without_header(self):
        a = LivePlot("A", "V", 0, 10, capacity=8)
        b = LivePlot("B", "V", 0, 10, capacity=4, view=a.view)
        rows = StringIO("index,A,B\n10,1,2\n11,2,\n12,,4\n13,4,5\n14,5,6")
        batches = LivePlot.replay_table({"A": a, "B": b}, rows, 2)
        out = StringIO()
        a.write_replay_csv(out, list(batches), 10, 13, common_with=[b], header=False)
        self.assertEqual(out.getvalue().splitlines(), ["11,2.0", "12,"])

    def test_replay_stats_rejects_overlapping_batches(self):
        plot = LivePlot("A", "V", 0, 10)
        batches = list(plot.replay_csv(StringIO("index,value\n30,3\n31,4\n32,5"), 2))
        for second in (batches[0], (31, 2, 1), (32, 1, 1)):
            with self.subTest(second=second), self.assertRaisesRegex(ValueError, "sobrepostos"):
                plot.replay_stats([batches[0], second], 30, 33)
            out = StringIO()
            with self.assertRaisesRegex(ValueError, "sobrepostos"):
                plot.write_replay_csv(out, [batches[0], second], 30, 33)
            self.assertEqual(out.getvalue(), "")

    def test_replay_stats_first_tie_and_empty_range(self):
        plot = LivePlot("A", "V", 0, 10)
        batches = list(plot.replay_csv(StringIO("index,value\n30,3\n31,3"), 1))
        self.assertEqual(plot.replay_stats(batches, 30, 32, include_indices=True),
                         dict(count=2, min=3, max=3, mean=3, min_index=30, max_index=30))
        self.assertEqual(plot.replay_stats(batches, 31, 31, include_indices=True),
                         dict(count=0, min=None, max=None, mean=None, min_index=None, max_index=None))

    def test_replay_stats_across_loss(self):
        plot = LivePlot("A", "V", 0, 10, capacity=4)
        parts = [("one", StringIO("index,A\n10,9\n11,2\n12,")),
                 ("two", StringIO("index,A\n20,6\n21,8"))]
        batches = list(LivePlot.replay_table_parts({"A": plot}, parts, 2))
        self.assertEqual(plot.replay_stats(iter(batches), 10, 21, include_indices=True),
                         dict(count=2, min=2, max=6, mean=4, min_index=11, max_index=20))
        self.assertEqual(plot.replay_stats(batches, 12, 20)["count"], 0)
        out = StringIO()
        plot.write_replay_csv(out, iter(batches), 10, 21)
        self.assertEqual(out.getvalue().splitlines(), ["index,value", "11,2.0", "12,", "20,6.0"])
        with self.assertRaises(ValueError):
            plot.replay_stats(batches, 21, 10)

    def test_shared_cursor_with_different_retention(self):
        a = LivePlot("A", "V", 0, 10, capacity=8)
        b = LivePlot("B", "V", 0, 10, capacity=4, view=a.view)
        parts = [("one", StringIO("index,A,B\n10,1,2\n11,2,3\n12,3,4\n13,4,5")),
                 ("two", StringIO("index,B,A\n20,,5\n21,7,6\n22,8,7\n23,9,8"))]
        batches = list(LivePlot.replay_table_parts({"A": a, "B": b}, parts, 3))
        self.assertEqual(a.view.probe_original(13, a.retained_batches(batches)), 3)
        self.assertEqual(a.view.cursor_readings([a, b]), (("value", 4), ("expired", None)))
        common = list(b.retained_batches(a.retained_batches(batches)))
        self.assertEqual(common, [(20, 4, 3), (23, 7, 1)])
        self.assertIsNone(a.view.probe_original(13, common))
        self.assertEqual(a.view.cursor, 3)
        self.assertEqual(a.view.probe_original(20, common), 4)
        self.assertEqual(a.view.cursor_readings([a, b]), (("value", 5), ("gap", None)))
        self.assertEqual(a.replay_stats(batches, 10, 22, common_with=[b], include_indices=True),
                         dict(count=2, min=5, max=6, mean=5.5, min_index=20, max_index=21))
        self.assertEqual(b.replay_stats(batches, 10, 22, common_with=[a])["count"], 1)
        self.assertEqual(a.view.cursor, 4)

    def test_replay_stats_requires_shared_view(self):
        a, b = (LivePlot(name, "V", 0, 10) for name in "AB")
        with self.assertRaises(ValueError):
            a.replay_stats([], 0, 1, common_with=[b])

    def test_retained_batches_after_resume(self):
        plot = LivePlot("A", "V", 0, 10, capacity=4)
        batches = list(plot.replay_csv(StringIO("index,value\n20,1\n21,2\n22,3\n23,4\n24,\n25,6")))
        batches.extend(plot.replay_csv(StringIO("index,value\n30,7\n31,8")))
        kept = list(plot.retained_batches(batches))
        self.assertEqual(kept, [(24, 4, 2), (30, 6, 2)])
        self.assertEqual(plot.view.probe_original(24, kept), 4)
        self.assertEqual(plot.view.cursor_readings([plot]), (("gap", None),))
        for missing in (23, 26, 29, 32):
            self.assertIsNone(plot.view.probe_original(missing, kept))
            self.assertEqual(plot.view.cursor, 4)
        self.assertEqual(plot.view.probe_original(31, kept), 7)

    def test_retained_batches_bounds(self):
        plot = LivePlot("A", "V", 0, 10, capacity=4)
        self.assertEqual(list(plot.retained_batches([(8, 0, 9)])), [])
        plot.extend(range(6))
        self.assertEqual(list(plot.retained_batches([(8, 0, 2), (10, 2, 7)])), [(10, 2, 4)])
        for batch in [(True, 0, 1), (1, -1, 2), (1, 0, 0)]:
            with self.assertRaises(ValueError):
                list(plot.retained_batches([batch]))

    def test_table_resume_after_oversized_batch(self):
        channels = {name: LivePlot(name, "V", 0, 10, capacity=4) for name in "AB"}
        data = "index,B,A\n20,0,1\n21,1,2\n22,2,3\n23,3,4\n24,,5\n25,5,\n26,6,7\n27,7,8\n"

        def replay(start, stop):
            return list(LivePlot.replay_table(
                channels, StringIO(data), 6, start=start, stop=stop, check_history=True))

        self.assertEqual(replay(20, 26), [(20, 0, 6)])
        self.assertEqual(LivePlot.table_csv(channels, index_offset=20).splitlines(),
                         ["index,A,B", "22,3.0,2.0", "23,4.0,3.0", "24,5.0,", "25,,5.0"])
        self.assertEqual(replay(26, 28), [(26, 6, 2)])
        self.assertEqual(LivePlot.table_csv(channels, index_offset=20).splitlines(),
                         ["index,A,B", "24,5.0,", "25,,5.0", "26,7.0,6.0", "27,8.0,7.0"])

    def test_table_resume_at_first_row(self):
        header = "index,B,A\n"
        rows = ["9,5,\n", "10,,6\n"]
        for split in (False, True):
            with self.subTest(split=split):
                channels = {name: LivePlot(name, "V", 0, 10) for name in "AB"}
                for plot in channels.values():
                    plot.extend([1])

                def replay(start, stop):
                    options = dict(start=start, stop=stop, check_history=True)
                    if split:
                        parts = [(str(i), StringIO(header + row)) for i, row in enumerate(rows)]
                        return list(LivePlot.replay_table_parts(channels, parts, **options))
                    stream = StringIO(header + "".join(rows))
                    return list(LivePlot.replay_table(channels, stream, **options))

                before = LivePlot.table_csv(channels)
                for stop in (8, 9):
                    self.assertEqual(replay(6, stop), [])
                    self.assertEqual(LivePlot.table_csv(channels), before)
                self.assertEqual(replay(9, 10), [(9, 1, 1)])
                self.assertEqual(replay(10, 11), [(10, 2, 1)])
                self.assertEqual(LivePlot.table_csv(channels, index_offset=8).splitlines(),
                                 ["index,A,B", "8,1.0,1.0", "9,,5.0", "10,6.0,"])

    def test_session_stop_before_or_at_first_row(self):
        plots = [LivePlot(name, "V", 0, 10) for name in "AB"]
        for i, plot in enumerate(plots):
            plot.extend([i, None, i + 1])
        before = LivePlot.session_csv(plots)
        for stop in (8, 9):
            with self.subTest(stop=stop):
                sources = [(p, StringIO("index,value\n9,5\n10,6\n")) for p in plots]
                self.assertEqual(list(LivePlot.replay_session(
                    sources, start=6, stop=stop, batch_size=1, check_history=True)), [])
                self.assertEqual(LivePlot.session_csv(plots), before)

    def test_session_origin_before_available_history(self):
        files = [f"index,value\n9,\n10,\n11,\n12,{v}\n" for v in (3.0, 4.0)]
        for size in (1, 2, 3, 8):
            with self.subTest(batch_size=size):
                plots = [LivePlot(name, "V", 0, 10) for name in "AB"]
                sources = list(zip(plots, map(StringIO, files)))
                batches = list(LivePlot.replay_session(
                    sources, start=6, stop=13, batch_size=size))
                self.assertEqual(batches, [(9 + i, i, min(size, 4 - i))
                                           for i in range(0, 4, size)])
                exported = LivePlot.session_csv(plots, index_offset=batches[0][0])
                self.assertEqual([s.splitlines() for s in exported],
                                 [s.splitlines() for s in files])

    def test_export_origin_from_first_available_batch(self):
        csv = "index,A,B\n9,,\n10,,\n11,,\n12,3.0,4.0\n"
        channels = {name: LivePlot(name, "V", 0, 10) for name in "AB"}
        batches = LivePlot.replay_table(channels, StringIO(csv), start=6,
                                        stop=13, batch_size=3)
        origin, local, count = next(batches)
        self.assertEqual((origin, local, count), (9, 0, 3))
        self.assertEqual(list(batches), [(12, 3, 1)])
        self.assertEqual(LivePlot.table_csv(channels, index_offset=origin).splitlines(),
                         csv.splitlines())

    def test_session_resume_between_files(self):
        a, b = (LivePlot(name, "V", 0, 10) for name in "AB")

        def segment(origin, start, stop):
            sources = [(plot, StringIO(f"index,value\n{origin},{value}\n"))
                       for plot, value in ((a, 1), (b, 2))]
            return list(LivePlot.replay_session(
                sources, start=start, stop=stop, check_history=True))

        self.assertEqual(segment(6, 0, 9), [(6, 0, 1)])
        self.assertEqual(segment(12, 0, 9), [])
        self.assertEqual(segment(6, 9, 13), [])
        self.assertEqual(segment(12, 9, 13), [(12, 1, 1)])
        self.assertEqual((a.sample(1), b.sample(1)), (1, 2))

    def test_session_resume_inside_gap(self):
        a = LivePlot("A", "V", 0, 10, capacity=4)
        b = LivePlot("B", "V", 0, 10, capacity=8)

        def replay(start, stop):
            gap = "".join(f"{i},\n" for i in range(7, 12))
            sources = [(a, StringIO(f"index,value\n6,1\n{gap}12,3\n")),
                       (b, StringIO(f"index,value\n6,2\n{gap}12,4\n"))]
            return list(LivePlot.replay_session(
                sources, start=start, stop=stop, check_history=True))

        self.assertEqual(replay(0, 9), [(6, 0, 3)])
        self.assertEqual(replay(9, 12), [(9, 3, 3)])
        self.assertEqual((a.interval(), b.interval()), ((2, 6), (0, 6)))
        self.assertEqual(replay(12, 13), [(12, 6, 1)])
        self.assertEqual((a.interval(), b.interval()), ((3, 7), (0, 7)))
        self.assertEqual([a.sample(i) for i in range(3, 6)], [None] * 3)
        self.assertEqual([b.sample(i) for i in range(1, 6)], [None] * 5)
        self.assertEqual((a.sample(6), b.sample(6)), (3, 4))
        table = LivePlot.table_csv({"A": a, "B": b}, index_offset=6)
        self.assertEqual(table.splitlines(), [
            "index,A,B", "9,,", "10,,", "11,,", "12,3.0,4.0"])
        for csv, value in zip(LivePlot.session_csv([a, b], index_offset=6),
                              (3.0, 4.0), strict=True):
            self.assertEqual(csv.splitlines(), [
                "index,value", "9,", "10,", "11,", f"12,{value}"])

        restored = {name: LivePlot(name, "V", 0, 10) for name in "BA"}
        batches = LivePlot.replay_table(restored, StringIO(table), start=10,
                                        stop=13, batch_size=2)
        self.assertEqual(list(batches), [(10, 0, 2), (12, 2, 1)])
        self.assertEqual(LivePlot.table_csv(restored, columns=["A", "B"],
                                            index_offset=10).splitlines(),
                         ["index,A,B", "10,,", "11,,", "12,3.0,4.0"])

    def test_measurement_extreme_replay_gap(self):
        a = LivePlot("A", "V", -1, 1)
        channels = {"A": a, "B": LivePlot("B", "V", -1, 1, view=a.view)}
        limit = float.fromhex("0x1.fffffffffffffp1023")
        parts = [("first", StringIO(f"index,A,B\n6,{-limit},1\n")),
                 ("last", StringIO(f"index,A,B\n12,{limit},\n"))]
        batches = LivePlot.replay_table_parts(channels, parts)
        rows = a.view.measurement_csv(channels, 6, 12, batches=batches)
        self.assertEqual(rows.splitlines()[1:], [
            f"A,6,value,{-limit},12,value,{limit},{2 * int(limit)}",
            "B,6,value,1.0,12,gap,,"])

    def test_measurement_extreme_delta(self):
        plot = LivePlot("A", "V", -1, 1)
        plot.extend([-1e308, 1e308])
        for start, end in ((0, 1), (1, 0)):
            rows = plot.view.measurement_csv({"A": plot}, start, end)
            self.assertEqual(rows.strip().split(",")[-1], str((end - start) * 2 * int(1e308)))

    def test_measurement_invalid_view_preserves_replay(self):
        a, b = (LivePlot(n, "V", 0, 10) for n in "AB")
        channels = {"A": a, "B": b}
        batches = LivePlot.replay_table(channels, StringIO("index,A,B\n6,1,2\n"))
        with self.assertRaisesRegex(ValueError, "compartilhar o cursor"):
            a.view.measurement_csv(channels, 6, 6, batches=batches)
        self.assertEqual((a.count, b.count), (0, 0))
        rows = a.view.measurement_csv({"A": a}, 6, 6, batches=batches)
        self.assertEqual(rows.splitlines()[1:], ["A,6,value,1.0,6,value,1.0,0.0"])
        self.assertEqual((a.count, b.count), (1, 1))
        self.assertEqual(b.sample(0), 2)

    def test_numeric_measurement_discontinuous_parts(self):
        plot = LivePlot("A", "V", 0, 10)
        channels = {"A": plot}
        parts = [("one", StringIO("index,A\n100,2\n101,5\n")),
                 ("two", StringIO("index,A\n110,\n111,9\n"))]
        batches = list(LivePlot.replay_table_parts(channels, parts))
        measure = plot.view.measurement_readings
        for index, reading, delta in [
            (101, ("value", 5.0), 4.0),
            (102, ("unavailable", None), None),
            (109, ("unavailable", None), None),
            (110, ("gap", None), None),
        ]:
            with self.subTest(index=index):
                self.assertEqual(measure(channels, index, 111, batches=batches),
                                 {"A": (reading, ("value", 9.0), delta)})

    def test_measurement_reordered_subset_parts(self):
        c = LivePlot("C,V", "V", 0, 10)
        channels = {"C,V": c, "A": LivePlot("A", "V", 0, 10, view=c.view)}
        parts = [("one", StringIO('index,A,B,"C,V"\n6,1,9,8\n')),
                 ("two", StringIO('index,"C,V",A,B\n12,3,4,7\n'))]
        batches = LivePlot.replay_table_parts(channels, parts, subset=True)
        view = channels["A"].view
        rows = view.measurement_csv(channels, 6, 12, batches=batches)
        self.assertEqual(rows.splitlines()[1:], [
            '"C,V",6,value,8.0,12,value,3.0,-5.0',
            'A,6,value,1.0,12,value,4.0,3.0',
        ])

    def test_restart_parts_in_gap_with_reordered_columns(self):
        a, b = (LivePlot(name, "V", 0, 10) for name in "AB")
        channels = {"A": a, "B": b}

        def replay(start):
            parts = [("one", StringIO("index,A,B\n6,1,2\n")),
                     ("two", StringIO("index,B,A\n12,4,3\n"))]
            return LivePlot.replay_table_parts(channels, parts, start=start, check_history=True)

        batches = replay(0)
        self.assertEqual(next(batches), (6, 0, 1))
        a.extend([9])
        with self.assertRaisesRegex(ValueError, "Parte two: Contagens locais"):
            next(batches)
        b.extend([None])
        self.assertEqual(list(replay(7)), [(12, 2, 1)])
        self.assertEqual([a.sample(i) for i in range(a.count)], [1, 9, 3])
        self.assertEqual([b.sample(i) for i in range(b.count)], [2, None, 4])

    def test_restart_after_consumed_batch_uses_source_index(self):
        a, b = (LivePlot(name, "V", 0, 10) for name in "AB")
        channels = {"A": a, "B": b}
        data = "index,A,B\n5,1,2\n6,3,4\n7,5,6\n8,7,8\n"
        stream = StringIO(data)
        replay = LivePlot.replay_table(channels, stream, batch_size=2, check_history=True)
        self.assertEqual(next(replay), (5, 0, 2))
        b.extend([9])
        with self.assertRaisesRegex(ValueError, "Contagens locais"):
            next(replay)
        self.assertEqual(stream.read(), "")
        a.extend([None])
        resumed = LivePlot.replay_table(channels, StringIO(data), start=7, check_history=True)
        self.assertEqual(list(resumed), [(7, 3, 2)])
        self.assertEqual([a.sample(i) for i in range(a.count)], [1, 3, None, 5, 7])
        self.assertEqual([b.sample(i) for i in range(b.count)], [2, 4, 9, 6, 8])

    def test_history_drift_rejects_entire_next_batch(self):
        for mode in ("table", "parts", "session"):
            for check in (False, True):
                with self.subTest(mode=mode, check_history=check):
                    a, b = (LivePlot(name, "V", 0, 10, capacity=4) for name in "AB")
                    channels = {"A": a, "B": b}
                    options = dict(batch_size=2, check_history=check)
                    first = "index,A,B\n5,1,2\n6,3,4\n"
                    tail = "7,5,6\n8,7,8\n"
                    if mode == "parts":
                        parts = [("one", StringIO(first)), ("two", StringIO("index,A,B\n" + tail))]
                        replay = LivePlot.replay_table_parts(channels, parts, **options)
                    elif mode == "table":
                        replay = LivePlot.replay_table(channels, StringIO(first + tail), **options)
                    else:
                        sources = [(a, StringIO("index,value\n5,1\n6,3\n7,5\n8,7\n")),
                                   (b, StringIO("index,value\n5,2\n6,4\n7,6\n8,8\n"))]
                        replay = LivePlot.replay_session(sources, **options)
                    self.assertEqual(next(replay), (5, 0, 2))
                    b.extend([9])
                    with self.assertRaisesRegex(ValueError, "Contagens locais"):
                        next(replay)
                    self.assertEqual((a.count, b.count), (2, 3))
                    self.assertEqual([a.sample(i) for i in range(2)], [1, 3])
                    self.assertEqual([b.sample(i) for i in range(3)], [2, 4, 9])

    def test_retry_session_after_aligning_history(self):
        a = LivePlot("A", "V", 0, 10)
        b = LivePlot("B", "V", 0, 10)
        a.extend([1])
        sources = [(a, StringIO("index,value\n5,2\n")),
                   (b, StringIO("index,value\n5,3\n"))]
        with self.assertRaisesRegex(ValueError, "Contagens locais"):
            next(LivePlot.replay_session(sources, check_history=True))
        self.assertEqual([s.tell() for _, s in sources], [0, 0])
        b.extend([None])
        self.assertEqual(list(LivePlot.replay_session(sources)), [(5, 1, 1)])
        self.assertEqual((a.sample(1), b.sample(1)), (2, 3))

    def test_unaligned_tables_leave_inputs_unread(self):
        a = LivePlot("A", "V", 0, 10)
        b = LivePlot("B", "V", 0, 10)
        a.extend([1])
        channels = {"A": a, "B": b}
        stream = StringIO("index,A,B\n0,2,3\n")
        parts = iter([("first", stream)])
        empty = StringIO("index,A,B\n")
        self.assertEqual(list(LivePlot.replay_table(channels, empty)), [])
        self.assertEqual(list(LivePlot.replay_table_parts(channels, [])), [])
        for replay in (LivePlot.replay_table(channels, stream, check_history=True),
                       LivePlot.replay_table_parts(channels, parts, check_history=True)):
            with self.assertRaisesRegex(ValueError, "Contagens locais"):
                next(replay)
            self.assertEqual(stream.tell(), 0)
            self.assertEqual((a.count, b.count), (1, 0))
        self.assertEqual(next(parts), ("first", stream))

    def test_parts_append_with_different_capacities(self):
        a = LivePlot("A", "V", 0, 10, capacity=4)
        b = LivePlot("B", "V", 0, 10, capacity=8, view=a.view)
        for plot in (a, b):
            plot.extend([7, 8, 9])
        parts = [("one", StringIO("index,A,B\n2,2,5\n3,,6\n")),
                 ("two", StringIO("index,B,A\n4,,4\n"))]
        batches = LivePlot.replay_table_parts({"A": a, "B": b}, parts)
        self.assertEqual(list(batches), [(2, 3, 2), (4, 5, 1)])
        self.assertEqual([a.sample(i) for i in range(2, 6)], [9, 2, None, 4])
        self.assertEqual([b.sample(i) for i in range(6)], [7, 8, 9, 5, 6, None])
        a.view.select(0, 6)
        exported = LivePlot.table_csv({"A": a, "B": b}, shared_view=True)
        self.assertEqual(exported.splitlines(), [
            "index,A,B", "2,9.0,9.0", "3,2.0,5.0", "4,,6.0", "5,4.0,"])

    def test_selection_replay_wraps_existing_history(self):
        source = LivePlot("A", "V", 0, 10)
        source.extend([0, 1, 2, None, 4, 5])
        source.view.select(2, 5)
        csv = LivePlot.table_csv({"A": source}, shared_view=True)
        target = LivePlot("A", "V", 0, 10, capacity=4)
        target.extend([7, 8, 9])
        batches = LivePlot.replay_table({"A": target}, StringIO(csv), 2)
        self.assertEqual(list(batches), [(2, 3, 2), (4, 5, 1)])
        self.assertEqual(target.count, 6)
        self.assertEqual([target.sample(i) for i in range(2, 6)], [9, 2, None, 4])

    def test_duplicate_targets_leave_inputs_unread(self):
        plot = LivePlot("A", "V", 0, 10)
        channels = {"A": plot, "B": plot}
        stream = StringIO("index,A,B\n0,1,2\n")
        parts = iter([("first", stream)])
        for replay in (LivePlot.replay_table(channels, stream),
                       LivePlot.replay_table_parts(channels, parts)):
            with self.assertRaisesRegex(ValueError, "distintos"):
                next(replay)
            self.assertEqual(stream.tell(), 0)
            self.assertEqual(plot.count, 0)
        self.assertEqual(next(parts), ("first", stream))

    def test_shared_table_stream(self):
        a = LivePlot("A", "V", 0, 10, capacity=8)
        b = LivePlot("B", "V", 0, 10, capacity=4, view=a.view)
        a.extend([0, 1, None, 3, 4, 5])
        b.extend([0, 1, 2, None, 4, 5])
        a.view.select(1, 5)
        channels = {"A": a, "B": b, "C": LivePlot("C", "V", 0, 10)}
        out = StringIO()
        with self.assertRaisesRegex(ValueError, "vista"):
            LivePlot.write_table(channels, out, shared_view=True)
        self.assertEqual(out.getvalue(), "")
        bounds = LivePlot.write_table(channels, out, columns=["B", "A"], shared_view=True)
        self.assertEqual(bounds, (2, 5))
        with self.assertRaisesRegex(ValueError, "vista"):
            LivePlot.table_csv(channels, shared_view=True)
        self.assertEqual(LivePlot.table_csv(channels, columns=["B", "A"], shared_view=True),
                         out.getvalue())
        self.assertEqual(out.getvalue().splitlines(), ["index,B,A", "2,2.0,", "3,,3.0", "4,4.0,4.0"])
        x = LivePlot("X", "V", 0, 10)
        y = LivePlot("Y", "V", 0, 10, view=x.view)
        out.seek(0)
        batches = LivePlot.replay_table({"A": x, "B": y}, out, 2)
        self.assertEqual(list(batches), [(2, 0, 2), (4, 2, 1)])
        self.assertEqual([(x.sample(i), y.sample(i)) for i in range(3)],
                         [(None, 2), (3, None), (4, 4)])

    def test_replay_selected_channels_with_independent_gaps(self):
        a = LivePlot("A", "V", 0, 10, capacity=8)
        b = LivePlot("B", "V", 0, 10, capacity=4, view=a.view)
        a.extend([0, 1, None, 3, 4, 5])
        b.extend([0, 1, 2, None, 4, 5])
        a.view.select(1, 5)
        x = LivePlot("X", "V", 0, 10)
        y = LivePlot("Y", "V", 0, 10, view=x.view)
        channels = [(x, StringIO(a.selection_csv(common_with=[b]))),
                    (y, StringIO(b.selection_csv(common_with=[a])))]
        batches = list(LivePlot.replay_session(channels, batch_size=2))
        self.assertEqual(batches, [(2, 0, 2), (4, 2, 1)])
        for i, expected in enumerate([(None, 2), (3, None), (4, 4)]):
            self.assertEqual((x.sample(i), y.sample(i)), expected)

    def test_selection_csv_common_gaps(self):
        a = LivePlot("A", "V", 0, 10, capacity=8)
        b = LivePlot("B", "V", 0, 10, capacity=4, view=a.view)
        a.extend([0, 1, None, 3, 4, 5])
        b.extend([0, 1, 2, None, 4, 5])
        a.view.select(1, 5)
        self.assertEqual(list(a.read_csv(StringIO(a.selection_csv(common_with=[b])))),
                         [(2, None), (3, 3), (4, 4)])
        self.assertEqual(list(b.read_csv(StringIO(b.selection_csv(common_with=[a])))),
                         [(2, 2), (3, None), (4, 4)])
        a.view.select(0, 2)
        self.assertEqual(a.selection_csv(common_with=[b]), "index,value\r\n")
        with self.assertRaises(ValueError):
            a.selection_csv(common_with=[LivePlot("C", "V", 0, 10)])

    def test_common_selection_after_only_short_ring_wraps(self):
        a = LivePlot("A", "V", 0, 10, capacity=16)
        b = LivePlot("B", "V", 0, 10, capacity=4, view=a.view)
        a.extend(range(8))
        b.extend(range(4))
        a.view.select(0, 8)
        a.view.zoom(2)
        b.view.pan(1)
        for end in range(4, 12):
            with self.subTest(end=end):
                indices = range(max(3, end - 4), min(7, end))
                expected = "".join(f"{i},{i}.0\r\n" for i in indices)
                self.assertEqual(a.selection_csv(common_with=[b]),
                                 "index,value\r\n" + expected)
                self.assertEqual(a.selection_histogram(2, common_with=[b]),
                                 (sum(i < 5 for i in indices), sum(i >= 5 for i in indices)))
            b.extend([end])
        b.view.pan(5)
        self.assertEqual(b.selection_csv(common_with=[a]), "index,value\r\n")
        a.extend([2, None, 4])
        self.assertEqual(a.selection_csv(common_with=[b]),
                         "index,value\r\n8,2.0\r\n9,\r\n10,4.0\r\n")
        self.assertEqual(b.selection_csv(common_with=[a]),
                         "index,value\r\n8,8.0\r\n9,9.0\r\n10,10.0\r\n")
        self.assertEqual(a.selection_stats(common_with=[b], include_indices=True),
                         dict(count=2, min=2, max=4, mean=3, min_index=8, max_index=10))
        self.assertEqual(b.selection_stats(common_with=[a], include_indices=True),
                         dict(count=3, min=8, max=10, mean=9, min_index=8, max_index=10))

    def test_common_histogram_tracks_pan_and_zoom(self):
        a = LivePlot("A", "V", 0, 10, capacity=16)
        b = LivePlot("B", "V", 0, 10, capacity=4, view=a.view)
        c = LivePlot("C", "V", 0, 10, capacity=8, view=a.view)
        a.extend(range(10))
        b.extend(range(8))
        c.extend(range(7))
        a.view.select(0, 8)
        self.assertEqual(a.selection_histogram(2, common_with=[b, c]), (1, 2))
        b.view.zoom(2)
        self.assertEqual(a.selection_histogram(2, common_with=[c, b]), (1, 1))
        c.view.pan(3)
        output = StringIO()
        a.write_selection_csv(output, common_with=iter([b, c]), header=False)
        self.assertEqual(output.getvalue(), "5,5.0\r\n6,6.0\r\n")
        self.assertEqual(a.selection_csv(common_with=[c, b]),
                         "index,value\r\n" + output.getvalue())
        self.assertEqual(a.selection_histogram(2, common_with=[b, c]), (0, 2))
        self.assertEqual(a.selection_stats(common_with=[b, c], include_indices=True),
                         dict(count=2, min=5, max=6, mean=5.5, min_index=5, max_index=6))

    def test_common_stats_skip_local_gaps_and_keep_first_extrema(self):
        a = LivePlot("A", "V", 0, 10, capacity=8)
        b = LivePlot("B", "V", 0, 10, capacity=4, view=a.view)
        a.extend([0, 10, 4, None, 4, 6])
        b.extend([1, 2, None, 4, 5, 6])
        self.assertEqual(a.selection_stats(common_with=[b], include_indices=True),
                         dict(count=3, min=4, max=6, mean=14/3, min_index=2, max_index=5))
        with self.assertRaises(ValueError):
            a.selection_stats(common_with=[LivePlot("C", "V", 0, 10)])
        a.view.select(0, 2)
        self.assertEqual(a.selection_stats(common_with=[b], include_indices=True),
                         dict(count=0, min=None, max=None, mean=None,
                              min_index=None, max_index=None))
        self.assertEqual(a.view.bounds, (0, 2))

    def test_selection_bounds_preserve_gap_indices(self):
        a = LivePlot("A", "V", 0, 10, capacity=8)
        b = LivePlot("B", "V", 0, 10, capacity=8, view=a.view)
        a.extend([None] * 12)
        b.extend([None] * 10)
        a.view.select(3, 11)
        a.view.probe(7)
        self.assertEqual(a.selection_bounds(common_with=[b]), (4, 10))
        self.assertEqual(a.selection_histogram(2, common_with=[b]), (0, 0))
        b.extend([None] * 9)
        self.assertIsNone(a.selection_bounds(common_with=[b]))
        with self.assertRaises(ValueError):
            a.selection_bounds(common_with=[b, LivePlot("C", "V", 0, 10)])
        self.assertEqual(a.view.bounds, (3, 11))

    def test_pan_switches_limiting_channel(self):
        a = LivePlot("A", "V", 0, 10, capacity=32)
        b = LivePlot("B", "V", 0, 10, capacity=16, view=a.view)
        c = LivePlot("C", "V", 0, 10, capacity=8, view=a.view)
        a.extend([0] * 32)
        b.extend([10] * 34)
        c.extend([0, 10] * 18)
        a.view.select(26, 34)
        peers = [a, b]
        self.assertEqual(c.selection_bounds(common_with=peers), (28, 32))
        self.assertEqual(c.selection_histogram(2, common_with=peers), (2, 2))
        a.extend([0] * 8)
        a.view.pan(4)
        # B now ends first at 34. Advancing B makes it set the start.
        self.assertEqual(c.selection_bounds(common_with=peers), (30, 34))
        self.assertEqual(c.selection_histogram(2, common_with=peers), (2, 2))
        b.extend([10] * 15)
        self.assertEqual(c.selection_bounds(common_with=peers), (33, 36))
        self.assertEqual(c.selection_histogram(2, common_with=peers), (1, 2))
        a.view.pan(-4)
        self.assertEqual(c.selection_histogram(2, common_with=peers), (0, 1))
        self.assertEqual(c.selection_histogram(2), (3, 3))
        self.assertEqual(c.selection_bounds(common_with=peers), (33, 34))
        a.view.pan(-1)
        self.assertIsNone(c.selection_bounds(common_with=peers))
        self.assertEqual(c.selection_bounds(), (28, 33))

    def test_three_channel_histogram_stream(self):
        from io import StringIO

        a = LivePlot("A", "V", 0, 10, capacity=32)
        b = LivePlot("B", "V", 0, 10, capacity=16, view=a.view)
        c = LivePlot("C", "V", 0, 10, capacity=8, view=a.view)
        a.extend([0, None] * 30)
        b.extend([5] * 66)
        c.extend([10, 0, 10, None] * 16)
        a.view.select(48, 66)
        # C sets the start at 56 and A sets the exclusive end at 60.
        for channel, peers, expected in (
            (a, [b, c], (2, 0)), (b, [c, a], (0, 4)), (c, [a, b], (1, 2))
        ):
            with self.subTest(channel=channel):
                stream = StringIO(newline="")
                channel.write_selection_histogram_csv(stream, 2, common_with=peers)
                self.assertEqual(channel.selection_histogram(2, common_with=peers), expected)
                a.view.select(56, 60)
                self.assertEqual(stream.getvalue(), channel.selection_histogram_csv(2))
                a.view.select(48, 66)

    def test_histogram_stream_across_loss_of_overlap(self):
        from io import StringIO

        a = LivePlot("A", "V", 0, 10, capacity=32)
        b = LivePlot("B", "V", 0, 10, capacity=16, view=a.view)
        c = LivePlot("C", "V", 0, 10, capacity=8, view=a.view)
        for channel in (a, b, c):
            channel.extend([0, 10] * 16)
        a.view.select(24, 40)
        stream = StringIO(newline="")
        a.write_selection_histogram_csv(stream, 2, common_with=[b, c])
        expected = a.selection_histogram_csv(2)
        c.extend([10] * 8)
        for channel, peers in ((b, [a, c]), (c, [a, b])):
            channel.write_selection_histogram_csv(stream, 2, common_with=peers, header=False)
            self.assertEqual(channel.selection_histogram(2, common_with=peers), (0, 0))
        empty = LivePlot("empty", "V", 0, 10)
        rows = empty.selection_histogram_csv(2).splitlines(keepends=True)[1:]
        self.assertEqual(stream.getvalue(), expected + "".join(rows) * 2)
        a.extend([0] * 6)
        b.extend([None] * 3)
        peers = [a, b]
        for count in (3, 6):
            if count == 6:
                b.extend([0] * 5)
            c.write_selection_histogram_csv(stream, 2, common_with=peers, header=False)
            self.assertEqual(c.selection_histogram(2, common_with=peers), (0, count))
            self.assertEqual(int(stream.getvalue().splitlines()[-1].split(",")[-1]), count)
        self.assertEqual(len(stream.getvalue().splitlines()), 11)
        self.assertEqual(a.view.bounds, (24, 40))

    def test_shared_histograms_many_wraps(self):
        a = LivePlot("A", "V", 0, 10, capacity=4096)
        b = LivePlot("B", "V", 0, 10, capacity=1024, view=a.view)
        a.extend([0, None, 5, 10] * 10000)
        b.extend([10, 1, None, 2] * 10000)
        a.view.select(38000, 39900)
        self.assertEqual(a.selection_histogram(2), (475, 950))
        self.assertEqual(a.selection_histogram(2, common_with=[b]), (231, 462))
        self.assertEqual(b.selection_histogram(2, common_with=[a]), (462, 231))
        local = a.selection_histogram_csv(2)
        b.extend([10] * 512)
        shared = a.selection_histogram_csv(2, common_with=[b])
        self.assertEqual(a.selection_histogram_csv(2), local)
        self.assertEqual(a.view.bounds, (38000, 39900))
        a.view.select(39488, 39900)
        self.assertEqual(a.selection_histogram(2), (103, 206))
        self.assertEqual(shared, a.selection_histogram_csv(2))
        a.view.select(39488, 40512)
        self.assertEqual(b.selection_histogram(2), (256, 640))
        self.assertEqual(b.selection_histogram(2, common_with=[a]), (256, 128))
        a.view.zoom(2, center=39488)
        a.view.pan(512)
        self.assertEqual(a.view.bounds, (40000, 40512))
        self.assertEqual(b.selection_histogram(2), (0, 512))
        self.assertEqual(b.selection_histogram(2, common_with=[a]), (0, 0))
        for size in (256, 512):
            a.extend([0, None] * 128)
            self.assertEqual(a.view.bounds, (40000, 40512))
            self.assertEqual(b.selection_histogram(2, common_with=[a]), (0, size))
            self.assertEqual(a.selection_histogram(2, common_with=[b]), (size // 2, 0))
        self.assertEqual(b.selection_histogram_csv(2, common_with=[a]),
                         b.selection_histogram_csv(2))

    def test_shared_histograms_clip_each_ring(self):
        a = LivePlot("A", "V", 0, 10, capacity=8)
        b = LivePlot("B", "V", 0, 10, capacity=4, view=a.view)
        for plot in (a, b):
            plot.extend([0, 1, 2, None, 5, 10, 3, None, 8, 4])
        a.view.select(2, 9)
        self.assertEqual(a.selection_histogram(2), (2, 3))
        self.assertEqual(b.selection_histogram(2), (1, 1))
        self.assertEqual(a.selection_histogram(2, common_with=[b]), (1, 1))
        self.assertEqual(a.view.bounds, (2, 9))
        with self.assertRaises(ValueError):
            a.selection_histogram(2, common_with=[LivePlot("C", "V", 0, 10)])
        b.view.select(2, 6)
        self.assertEqual(a.selection_histogram(2, common_with=[b]), (0, 0))
        self.assertEqual(a.selection_histogram(2), (1, 2))
        self.assertEqual(b.selection_histogram(2), (0, 0))

    def test_selection_histogram_after_wrap(self):
        plot = LivePlot("A", "V", 0, 10, capacity=8)
        plot.extend([1, 2, 0, None, 5, 10, -1, 11, 4, 7])
        self.assertEqual(plot.selection_histogram(2), (2, 3))
        plot.view.select(3, 8)
        self.assertEqual(plot.selection_histogram(2), (0, 2))
        for bins in (True, 0, 81):
            with self.assertRaises(ValueError):
                plot.selection_histogram(bins)

    def test_partial_replay_lookup_waits_for_next_batch(self):
        plot = LivePlot("A", "V", 0, 9)
        replay = plot.replay_csv(StringIO("index,value\n80,3\n81,4\n82,\n"), 2)
        batches = [next(replay)]
        self.assertEqual(plot.view.probe_original(81, batches), 1)
        self.assertIsNone(plot.view.probe_original(82, batches))
        self.assertEqual((plot.count, plot.view.cursor), (2, 1))
        batches.append(next(replay))
        self.assertEqual(plot.view.probe_original(82, batches), 2)
        self.assertEqual(plot.view.cursor_readings([plot]), (("gap", None),))

    def test_original_cursor_notifications(self):
        view = LivePlot("A", "V", 0, 9).view
        events = []
        view.connect(events.append)
        for index in (-1, True, 2.5):
            with self.assertRaises(ValueError):
                view.probe_original(index, [])
        with self.assertRaises(ValueError):
            view.probe_original(4, [(4, 0, 0)])
        self.assertIsNone(view.probe_original(5, [(4, 0, 1)]))
        self.assertEqual(events, [])
        self.assertEqual(view.probe_original(4, [(4, 0, 1)]), 0)
        self.assertEqual(len(events), 1)

    def test_original_cursor_after_part_loss_and_wrap(self):
        a = LivePlot("A", "V", 0, 9, capacity=2)
        b = LivePlot("B", "V", 0, 9, capacity=4, view=a.view)
        parts = [(1, StringIO("index,A,B\n1,1,2\n2,2,3")),
                 (3, StringIO("index,B,A\n6,7,\n7,8,9"))]
        batches = list(LivePlot.replay_table_parts({"A": a, "B": b}, parts))
        view = a.view
        self.assertEqual(view.probe_original(2, batches), 1)
        self.assertEqual(view.cursor_readings([a, b]), (("expired", None), ("value", 3)))
        for missing in (0, 3, 5, 8):
            self.assertIsNone(view.probe_original(missing, batches))
            self.assertEqual(view.cursor, 1)
        self.assertEqual(view.probe_original(6, batches), 2)
        self.assertEqual(view.cursor_readings([a, b]), (("gap", None), ("value", 7)))

    def test_parts_stop_before_next_file(self):
        def parts():
            yield 1, StringIO("index,A\n4,1\n5,2")
            self.fail("Abriu outra parte")

        channels = {"A": LivePlot("A", "V", 0, 9, capacity=8)}
        for stop in (4, 5):
            self.assertEqual(list(LivePlot.replay_table_parts(channels, parts(), stop=stop)),
                             [] if stop == 4 else [(4, 0, 1)])

    def test_parts_reject_overlap_before_append(self):
        a = LivePlot("A", "V", 0, 9, capacity=8)
        parts = [(i, StringIO("index,A\n4,1")) for i in (1, 2)]
        with self.assertRaisesRegex(ValueError, "Parte 2.*sobreposta"):
            list(LivePlot.replay_table_parts({"A": a}, parts))
        self.assertEqual(a.count, 1)

    def test_parts_keep_original_offsets(self):
        a = LivePlot("A", "V", 0, 9, capacity=8)
        parts = [(1, StringIO("index,A\n1,1\n2,2")), (3, StringIO("index,A\n6,6\n7,7"))]
        batches = list(LivePlot.replay_table_parts({"A": a}, parts, start=2, stop=7))
        self.assertEqual(batches, [(2, 0, 1), (6, 1, 1)])
        self.assertFalse(any(stream.closed for _, stream in parts))
        for _, stream in parts:
            stream.seek(0)
        again = list(LivePlot.replay_table_parts({"A": a}, parts, start=2, stop=7))
        self.assertEqual(again, [(2, 2, 1), (6, 3, 1)])
        self.assertEqual(a.view.probe_original(6, again), 3)
        self.assertEqual(a.sample(a.view.cursor), 6)
        self.assertIsNone(a.view.probe_original(7, again))
        self.assertEqual(a.view.cursor, 3)

    def test_one_sided_capture_bounds(self):
        def check(**bounds):
            parts = [("p", StringIO("index,A\n3,1\n4,2"))]
            return LivePlot.validate_table_parts(parts, "A", **bounds)

        self.assertEqual(check(expected_start=0), [(0, 3)])
        self.assertEqual(check(expected_stop=7), [(5, 7)])
        self.assertEqual(check(expected_start=3, expected_stop=5), [])
        for bounds in (dict(expected_start=4), dict(expected_stop=4)):
            with self.assertRaisesRegex(ValueError, "Parte p fora do intervalo"):
                check(**bounds)

    def test_invalid_bounds_before_reading(self):
        def parts():
            self.fail("Não deve consumir partes")
            yield

        for start, stop in ((3, 2), (-1, None), (None, False), (1.5, 3), (0, "3")):
            with self.subTest(start=start, stop=stop), self.assertRaises(ValueError):
                LivePlot.validate_table_parts(parts(), "A", expected_start=start,
                                              expected_stop=stop)

    def test_expected_capture_bounds(self):
        validate = LivePlot.validate_table_parts
        parts = [(1, StringIO("index,A\n3,1")), (2, StringIO("index,A\n6,2"))]
        self.assertEqual(validate(parts, "A", expected_start=1, expected_stop=9),
                         [(1, 3), (4, 6), (7, 9)])
        self.assertEqual(validate([], "A", expected_start=1, expected_stop=9), [(1, 9)])
        self.assertEqual(validate([], "A", expected_start=0, expected_stop=0), [])

    def test_invalid_part_context(self):
        for data in ("index,B\n", "index,A\n0,erro\n"):
            with self.assertRaisesRegex(ValueError, "^Parte arquivo.csv: ") as error:
                LivePlot.validate_table_parts([("arquivo.csv", StringIO(data))], "A")
            self.assertIsInstance(error.exception.__cause__, ValueError)

    def test_validation_stops_at_overlap(self):
        overlap = StringIO("index,A\n7,3\n8,4\n")

        def parts():
            yield 1, StringIO("index,A\n6,1\n7,2\n")
            yield 2, overlap
            self.fail("A terceira parte não deve ser solicitada")

        with self.assertRaisesRegex(ValueError, "Parte 2 fora"):
            LivePlot.validate_table_parts(parts(), "A")
        self.assertEqual(overlap.readline(), "8,4\n")

    def test_validate_part_columns(self):
        def parts():
            yield "a", StringIO("index,A,B\n1,1,2\n")
            yield "b", StringIO("index,B,A\n4,3,4\n")

        validate = LivePlot.validate_table_parts
        with self.assertRaises(ValueError):
            validate(parts(), "AB")
        self.assertEqual(validate(parts(), "AB", by_name=True), [(2, 4)])
        self.assertEqual(validate(parts(), "A", subset=True), [(2, 4)])
        with self.assertRaisesRegex(ValueError, "Valor não finito"):
            validate([(1, StringIO("index,B,A\n4,nan,4\n"))], "A", subset=True)

    def test_validate_table_parts(self):
        streams = [StringIO("index,A,B\n" + data) for data in
                   ("5,1,2\n", "", "8,,4\n", "9,2,3\n")]
        self.assertEqual(LivePlot.validate_table_parts(enumerate(streams), iter("AB")),
                         [(6, 8)])
        for stream in streams:
            self.assertFalse(stream.closed)
            stream.seek(0)
        with self.assertRaisesRegex(ValueError, "Parte 1 fora"):
            LivePlot.validate_table_parts(enumerate(reversed(streams)), "AB")

    def test_require_start_selected_view(self):
        channels = {n: LivePlot(n, "V", 0, 9, capacity=8) for n in "AB"}
        for plot in channels.values():
            plot.extend(range(8))
        channels["B"].view.select(3, 7)
        stream = StringIO()
        with self.assertRaises(ValueError):
            LivePlot.write_table(channels, stream, start=2, require_start=True)
        self.assertEqual(LivePlot.write_table(channels, stream, start=2, columns="A",
                                              require_start=True), (2, 8))
        self.assertEqual(stream.getvalue(), LivePlot.table_csv({"A": channels["A"]}, start=2))
        self.assertEqual(channels["B"].interval(), (3, 7))

    def test_restart_table_after_overrun(self):
        a, b = [LivePlot(n, "V", 0, 9, capacity=4) for n in "AB"]
        channels = {"A": a, "B": b}
        a.extend([0, 1])
        b.extend([0, -1])
        old = StringIO()
        _, cursor = LivePlot.write_table(channels, old)
        saved = old.getvalue()
        a.extend(range(2, 8))
        b.extend([-2, -3, -4, -5])
        with self.assertRaises(ValueError):
            LivePlot.write_table(channels, old, start=cursor, header=False, require_start=True)
        self.assertEqual(old.getvalue(), saved)
        segment = StringIO()
        self.assertEqual(LivePlot.write_table(channels, segment), (4, 6))
        b.extend([-6, -7])
        self.assertEqual(LivePlot.write_table(channels, segment, start=6, header=False,
                                              require_start=True), (6, 8))
        segment.seek(0)
        copies = {n: LivePlot(n, "V", 0, 9) for n in channels}
        self.assertEqual(list(LivePlot.replay_table(copies, segment)), [(4, 0, 4)])
        self.assertEqual(LivePlot.table_csv(copies, index_offset=4), segment.getvalue())

    def test_require_start_before_writing(self):
        a, b = [LivePlot(n, "V", 0, 9, capacity=c) for n, c in zip("AB", (8, 4))]
        for plot in (a, b):
            plot.extend(range(6))
        left, right = StringIO(), StringIO()
        for write in (lambda **kw: b.write_csv(right, **kw),
                      lambda **kw: LivePlot.write_table({"A": a, "B": b}, left, **kw),
                      lambda **kw: LivePlot.write_session([(a, left), (b, right)], **kw)):
            with self.assertRaisesRegex(StartUnavailableError, "Início 1") as caught:
                write(start=1, require_start=True)
            self.assertEqual((caught.exception.requested, caught.exception.available), (1, 2))
            self.assertEqual((left.getvalue(), right.getvalue()), ("", ""))
        b.write_csv(right, start=2, require_start=True)
        self.assertEqual(right.getvalue(), b.csv(start=1))

    def test_live_session_wrap(self):
        plots = [LivePlot(n, "V", 0, 9, capacity=4) for n in "AB"]
        streams = [StringIO(), StringIO()]
        cursor = 0
        for i in range(0, 18, 3):
            plots[0].extend(range(i, i + 3))
            plots[1].extend(None if j % 4 == 0 else -j for j in range(i, i + 3))
            start, cursor = LivePlot.write_session(
                zip(plots, streams), start=cursor, header=i == 0, index_offset=7)
            self.assertEqual((start, cursor), (i, i + 3))
        copies = [LivePlot(n, "V", 0, 9, capacity=32) for n in "AB"]
        for stream in streams:
            stream.seek(0)
        self.assertEqual(list(LivePlot.replay_session(zip(copies, streams), 5)),
                         [(7, 0, 5), (12, 5, 5), (17, 10, 5), (22, 15, 3)])
        self.assertEqual(list(copies[0].read_csv(StringIO(copies[0].csv()))),
                         [(j, j) for j in range(18)])
        self.assertEqual(list(copies[1].read_csv(StringIO(copies[1].csv()))),
                         [(j, None if j % 4 == 0 else -j) for j in range(18)])

    def test_append_channels(self):
        a, b = [LivePlot(n, "V", 0, 9) for n in "AB"]
        a.extend([0, None, 2, 3])
        b.extend([1, 2, 3])
        channels = {"B": b, "A": a}
        table, left, right = StringIO(), StringIO(), StringIO()
        for start, stop in [(0, 1), (1, 1), (1, 4)]:
            window = dict(start=start, stop=stop, header=start == 0, index_offset=9)
            LivePlot.write_table(channels, table, **window)
            LivePlot.write_session([(a, left), (b, right)], **window)
        self.assertEqual(table.getvalue(), LivePlot.table_csv(channels, index_offset=9))
        self.assertEqual((left.getvalue(), right.getvalue()),
                         LivePlot.session_csv([a, b], index_offset=9))

    def test_append_csv(self):
        a = LivePlot("A", "V", 0, 9)
        a.extend([1, None, 3])
        stream = StringIO()
        a.write_csv(stream, stop=1)
        a.write_csv(stream, start=1, header=False)
        self.assertEqual(stream.getvalue(), a.csv())

    def test_long_export_windows(self):
        a, b = [LivePlot(n, "V", 0, 9, capacity=8192) for n in "AB"]
        a.extend(range(12000))
        b.extend(None if i % 97 == 0 else -i for i in range(11999))
        def export(**window):
            return (a.csv(**window), LivePlot.table_csv({"A": a, "B": b}, **window),
                    *LivePlot.session_csv([a, b], **window))

        whole = export(index_offset=7)
        self.assertEqual([len(s.splitlines()) for s in whole], [8193, 8192, 8192, 8192])
        parts = [export(start=i, stop=i + 997, index_offset=7) for i in range(0, 12000, 997)]
        for expected, chunks in zip(whole, zip(*parts)):
            self.assertEqual(chunks[0] + "".join(s.partition("\n")[2] for s in chunks[1:]),
                             expected)

    def test_session_export_window(self):
        a, b = [LivePlot(n, "V", 0, 9, capacity=4) for n in "AB"]
        a.extend(range(6))
        b.extend([1, 2, 3, None, 5])
        left, right = LivePlot.session_csv([a, b], start=3, stop=7, index_offset=-3)
        self.assertEqual(left, a.csv(start=3, stop=5, zero_based=True))
        self.assertEqual(left.splitlines(), ["index,value", "0,3.0", "1,4.0"])
        self.assertEqual(right.splitlines(), ["index,value", "0,", "1,5.0"])
        self.assertEqual(a.csv(start=6).splitlines(), ["index,value"])

    def test_export_window(self):
        plot = LivePlot("A", "V", 0, 9, capacity=8)
        plot.extend(range(8))
        plot.view.select(2, 7)
        channels = {"A": plot}
        data = LivePlot.table_csv(channels, start=4, stop=6, zero_based=True)
        self.assertEqual(data.splitlines(), ["index,A", "0,4.0", "1,5.0"])
        self.assertEqual(plot.interval(), (2, 7))
        stream = StringIO()
        for start, stop in [(True, 4), (3, 2), (-1, None), (0, 2.5)]:
            with self.assertRaises(ValueError):
                LivePlot.write_table(channels, stream, start=start, stop=stop)
        self.assertEqual(stream.getvalue(), "")

    def test_selected_zero_based_roundtrip(self):
        src = {n: LivePlot(n, "V", 0, 9, capacity=4) for n in "ABC"}
        src["A"].extend(range(6))
        src["C"].extend([9, 8, 7, None, 5, 4, 3])
        table = LivePlot.table_csv(src, columns=["C", "A"], zero_based=True)
        dst = {n: LivePlot(n, "V", 0, 9) for n in "AC"}
        self.assertEqual(list(LivePlot.replay_table(dst, StringIO(table), 2)),
                         [(0, 0, 2), (2, 2, 1)])
        self.assertEqual(LivePlot.table_csv(dst).splitlines(),
                         ["index,A,C", "0,3.0,", "1,4.0,5.0", "2,5.0,4.0"])

    def test_export_columns(self):
        channels = {n: LivePlot(n, "V", 0, 9, capacity=4) for n in ("A", "B", "C,V")}
        channels["A"].extend([1, 2])
        channels["C,V"].extend([3, None])
        table = LivePlot.table_csv(channels, columns=["C,V", "A"], index_offset=5)
        self.assertEqual(table.splitlines(), ['index,"C,V",A', '5,3.0,1.0', '6,,2.0'])
        stream = StringIO()
        for bad in ([], ["A", "A"], ["A", "X"]):
            with self.assertRaises(ValueError):
                LivePlot.write_table(channels, stream, columns=bad)
        self.assertEqual(stream.getvalue(), "")
        self.assertEqual(LivePlot.write_table(channels, stream, columns="C,V"), (0, 2))
        self.assertEqual(stream.getvalue().splitlines(), ['index,"C,V"', '0,3.0', '1,'])

    def test_subset_window_after_history(self):
        src = {n: LivePlot(n, "V", 0, 10, capacity=8) for n in "AB"}
        src["A"].extend(range(6))
        src["B"].extend([9, 8, None, 6, 5, 4])
        plot = LivePlot("B", "V", 0, 10, capacity=4)
        plot.extend([1, 2, 3])
        stream = StringIO(LivePlot.table_csv(src, index_offset=20))
        batches = LivePlot.replay_table({"B": plot}, stream, 2, subset=True,
                                        start=22, stop=25)
        self.assertEqual(list(batches), [(22, 3, 2), (24, 5, 1)])
        self.assertEqual(plot.count, 6)
        self.assertEqual([plot.sample(i) for i in range(2, 6)], [3, None, 6, 5])

    def test_table_csv_reordered_subset(self):
        source = {n: LivePlot(n, "V", 0, 9, capacity=4) for n in ("A", "B", "C,V")}
        for plot, values in zip(source.values(), ([1, 2, 3], [4, 5, 6], [7, None, 9])):
            plot.extend(values)
        target = {n: LivePlot(n, "V", 0, 9, capacity=4) for n in ("C,V", "A")}
        table = LivePlot.table_csv(source, index_offset=10)
        batches = LivePlot.replay_table(target, StringIO(table), 2, subset=True)
        self.assertEqual(list(batches), [(10, 0, 2), (12, 2, 1)])
        self.assertEqual(LivePlot.table_csv(target).splitlines(),
                         ['index,"C,V",A', '0,7.0,1.0', '1,,2.0', '2,9.0,3.0'])

    def test_negative_offset_after_history(self):
        plot = LivePlot("A", "V", 0, 5, capacity=4)
        plot.extend([5] * 8)
        source = StringIO("index,value\n0,1\n1,\n2,3\n")
        origin, local, size = next(plot.replay_csv(source))
        offset = origin - local
        self.assertEqual(offset, -8)
        with self.assertRaises(ValueError):
            plot.csv(index_offset=offset)
        plot.view.select(local, local + size)
        rows = list(plot.read_csv(StringIO(plot.csv(index_offset=offset))))
        self.assertEqual(rows, [(0, 1), (1, None), (2, 3)])

    def test_single_csv_origin(self):
        plot = LivePlot("A", "V", 0, 5, capacity=4)
        plot.extend([0, 1, 2, None, 4])
        plot.view.select(2, 4)
        for options, first in (({}, 2), (dict(index_offset=90), 92),
                               (dict(zero_based=True), 0)):
            rows = list(plot.read_csv(StringIO(plot.csv(**options))))
            self.assertEqual(rows, [(first, 2), (first + 1, None)])
        out = StringIO()
        for options in (dict(index_offset=-3), dict(index_offset=1, zero_based=True)):
            with self.assertRaises(ValueError):
                plot.write_csv(out, **options)
        self.assertEqual(out.getvalue(), "")

    def test_table_csv_disjoint(self):
        channels = {n: LivePlot(n, "V", 0, 10, capacity=8) for n in "AB"}
        for plot in channels.values():
            plot.extend(range(8))
        channels["A"].view.select(0, 3)
        channels["B"].view.select(4, 8)
        table = LivePlot.table_csv(channels, zero_based=True)
        self.assertEqual(table.splitlines(), ["index,A,B"])
        self.assertEqual(list(LivePlot.replay_table(channels, StringIO(table))), [])
        self.assertEqual([p.interval() for p in channels.values()], [(0, 3), (4, 8)])

    def test_table_csv_origins(self):
        channels = {n: LivePlot(n, "V", 0, 10, capacity=4) for n in ("X,Y", "B")}
        for plot in channels.values():
            plot.extend(range(6))
        for options, first in (({}, 2), ({"zero_based": True}, 0), ({"index_offset": 8}, 10)):
            table = LivePlot.table_csv(channels, **options)
            self.assertEqual(table.splitlines()[0], 'index,"X,Y",B')
            self.assertEqual([int(row.split(",")[0]) for row in table.splitlines()[1:]],
                             list(range(first, first + 4)))
        with self.assertRaises(ValueError):
            LivePlot.table_csv(channels, index_offset=1, zero_based=True)

    def test_partial_table_after_wrap(self):
        channels = {n: LivePlot(n, "V", 0, 20, capacity=c)
                    for n, c in (("A", 4), ("B", 8))}
        source = StringIO("index,B,A\n10,1,0\n11,2,1\n12,3,2\n13,,3\n14,5,4\n15,6,5\n")
        batches = list(LivePlot.replay_table(channels, source, 3))
        origin, local, _ = batches[-1]
        channels["B"].view.select(1, 5)
        out = StringIO()
        self.assertEqual(LivePlot.write_table(channels, out, index_offset=origin-local),
                         (2, 5))
        copies = {n: LivePlot(n, "V", 0, 20, capacity=4) for n in "AB"}
        out.seek(0)
        self.assertEqual(list(LivePlot.replay_table(copies, out)), [(12, 0, 3)])
        self.assertEqual([(copies["A"].sample(i), copies["B"].sample(i))
                          for i in range(3)], [(2, 3), (3, None), (4, 5)])

    def test_reexport_range_after_wrap(self):
        plot = LivePlot("A", "V", 0, 10, capacity=4)
        plot.push(0)
        source = StringIO("index,A\n90,0\n91,1\n92,2\n93,3\n94,\n95,5\n96,6\n97,7\n")
        channels = {"A": plot}
        batches = list(LivePlot.replay_table(channels, source, 4, start=91, stop=97))
        origin, local, _ = batches[-1]
        out = StringIO()
        self.assertEqual(LivePlot.write_table(channels, out, index_offset=origin-local),
                         (3, 7))
        copy = LivePlot("A", "V", 0, 10, capacity=4)
        out.seek(0)
        self.assertEqual(list(LivePlot.replay_table({"A": copy}, out)), [(93, 0, 4)])
        self.assertEqual([copy.sample(i) for i in range(4)], [3, None, 5, 6])

    def test_replay_table_by_name(self):
        channels = {n: LivePlot(n, "V", 0, 5, capacity=8) for n in "AB"}
        a, b = channels.values()
        for header in ("A,A", "B,C", "B,A,A", "B"):
            with self.assertRaises(ValueError):
                list(LivePlot.replay_table(channels, StringIO("index," + header)))
        source = StringIO("index,B,A\n7,2,1\n8,,3")
        self.assertEqual(list(LivePlot.replay_table(channels, source, 1)),
                         [(7, 0, 1), (8, 1, 1)])
        self.assertEqual((a.sample(0), b.sample(0)), (1, 2))
        self.assertEqual((a.sample(1), b.sample(1)), (3, None))

    def test_replay_table(self):
        channels = {n: LivePlot(n, "V", 0, 5, capacity=8) for n in "AB"}
        a, b = channels.values()
        a.extend([1, None, 3])
        b.extend([4, 5, 2])
        out = StringIO()
        LivePlot.write_table(channels, out, index_offset=7)
        out.seek(0)
        self.assertEqual(list(LivePlot.replay_table(channels, out, 2)),
                         [(7, 3, 2), (9, 5, 1)])
        self.assertEqual((a.sample(4), b.sample(4)), (None, 5))
        with self.assertRaises(ValueError):
            list(LivePlot.replay_table(channels, StringIO("index,A,B\n0,1,2\n1,3,x")))
        self.assertEqual((a.count, b.count), (6, 6))

    def test_range_cursor_after_wrap(self):
        plot = LivePlot("B", "V", 0, 20, capacity=8)
        source = StringIO("index,B\n" + "".join(f"{100+i},{i}\n" for i in range(16)))
        batches = list(LivePlot.replay_table({"B": plot}, source, 4, start=102, stop=115))
        view = plot.view
        self.assertTrue(view.probe_replay(batches[0], 102))
        self.assertEqual(view.cursor_readings([plot]), (("expired", None),))
        self.assertTrue(view.probe_replay(batches[-1], 114))
        self.assertFalse(view.probe_replay(batches[-1], 115))
        self.assertEqual(view.cursor_readings([plot]), (("value", 14),))

    def test_session_range(self):
        a, b = [LivePlot(name, "V", 0, 5, capacity=8) for name in "AB"]
        data = "index,value\n90,1\n91,2\n92,3\n"
        def session(other):
            return list(LivePlot.replay_session(
                [(a, StringIO(data)), (b, StringIO(other))], start=91, stop=93))
        with self.assertRaises(ValueError):
            session("index,value\n91,2\n92,3\n")
        self.assertEqual(session(data), [(91, 0, 2)])
        self.assertEqual((a.sample(0), b.sample(1)), (2, 3))
        self.assertEqual(list(a.replay_csv(StringIO(data), start=92)), [(92, 2, 1)])

    def test_csv_range_bounds(self):
        plot = LivePlot("A", "V", 0, 5, capacity=8)
        for start, stop in [(-1, None), (True, 2), (3, 2), (0, 1.5)]:
            with self.assertRaises(ValueError):
                list(plot.replay_csv([], start=start, stop=stop))
        self.assertEqual(list(plot.replay_csv([], start=2, stop=2)), [])

    def test_table_range(self):
        plot = LivePlot("B", "V", 0, 5, capacity=8)
        source = StringIO("index,A,B\n4,1,2\n5,2,3\n6,3,4\n7,4,5\n8,nan,0")
        batches = LivePlot.replay_table({"B": plot}, source, 2, subset=True, start=5, stop=8)
        self.assertEqual(list(batches), [(5, 0, 2), (7, 2, 1)])
        self.assertEqual(plot.sample(0), 3)
        self.assertEqual(source.readline(), "8,nan,0")

    def test_replay_subset(self):
        plot = LivePlot("B", "V", 0, 5, capacity=8)
        def replay(csv):
            return list(LivePlot.replay_table({"B": plot}, StringIO(csv), subset=True))

        for bad in ("index,A,A,B", "index,A,C", "index,A,B\n0,nan,1"):
            with self.assertRaises(ValueError):
                replay(bad)
        self.assertEqual(replay("index,A,B\n4,1,2"), [(4, 0, 1)])
        self.assertEqual(plot.sample(0), 2)

    def test_multiline_parts_by_name(self):
        name = 'Sensor, "A"\r\n(V)'
        header = '"Sensor, ""A""\r\n(V)"'
        parts = [("one", StringIO(f"index,{header},B\r\n5,3,7\r\n", newline="")),
                 ("two", StringIO(f"index,B,{header}\r\n6,8,4\r\n", newline=""))]
        a = LivePlot(name, "V", 0, 10)
        b = LivePlot("B", "V", 0, 10, view=a.view)
        batches = LivePlot.replay_table_parts({name: a, "B": b}, parts)
        self.assertEqual(list(batches), [(5, 0, 1), (6, 1, 1)])
        self.assertEqual([(a.sample(i), b.sample(i)) for i in range(2)], [(3, 7), (4, 8)])


    def test_multiline_parts_validation(self):
        name = 'Sensor, "A"\r\n(V)'
        header = '"Sensor, ""A""\r\n(V)"'

        def parts():
            yield "one", StringIO(f"index,{header},B\r\n5,3,7\r\n", newline="")
            yield "two", StringIO(f"index,B,{header}\r\n9,8,4\r\n", newline="")

        names = [name, "B"]
        self.assertEqual(LivePlot.validate_table_parts(parts(), names, by_name=True), [(6, 9)])
        with self.assertRaises(ValueError):
            LivePlot.validate_table_parts(parts(), names)


    def test_multiline_header_physical_line(self):
        for row, error in [("6,x", "Amostra inválida"), ("5,2", "Índice inválido"),
                           ("6,nan", "Valor não finito"), ('6,"', "CSV inválido")]:
            with self.subTest(row=row):
                source = StringIO('index,"A\r\nV"\r\n5,1\r\n' + row, newline="")
                rows = LivePlot.read_table(source, ["A\r\nV"])
                self.assertEqual(next(rows), (5, (1,)))
                with self.assertRaisesRegex(ValueError, f"^{error} na linha 4$"):
                    next(rows)


    def test_multiline_error_in_second_part(self):
        name = "A\r\nV"
        for replay in (False, True):
            with self.subTest(replay=replay):
                parts = [(label, StringIO('index,"A\r\nV"\r\n' + row, newline=""))
                         for label, row in [("one", "5,1"), ("two", "6,x")]]
                plot = LivePlot(name, "V", 0, 10)
                with self.assertRaisesRegex(ValueError, "^Parte two: Amostra inválida na linha 3$"):
                    if replay:
                        list(LivePlot.replay_table_parts({name: plot}, parts))
                    else:
                        LivePlot.validate_table_parts(parts, [name])
                self.assertEqual(plot.count, int(replay))
                self.assertTrue(all(not stream.closed for _, stream in parts))


    def test_resume_corrected_multiline_part_after_wrap(self):
        name = "A\r\nV"
        plot = LivePlot(name, "V", 0, 10, capacity=4)
        channels = {name: plot}

        def part(label, rows):
            return label, StringIO('index,"A\r\nV"\r\n' + rows, newline="")

        parts = [part("one", "5,1"), part("two", "6,x")]
        replay = LivePlot.replay_table_parts(channels, parts)
        first = next(replay)
        self.assertEqual(first, (5, 0, 1))
        with self.assertRaisesRegex(ValueError, "Parte two"):
            next(replay)
        fixed = part("two", "6,2\n7,3\n8,4\n9,5")
        batches = list(LivePlot.replay_table_parts(
            channels, [fixed], start=6, batch_size=2, check_history=True))
        self.assertEqual(batches, [(6, 1, 2), (8, 3, 2)])
        self.assertEqual(plot.count, 5)
        self.assertEqual(list(plot.retained_batches([first] + batches)), batches)
        self.assertEqual([plot.sample(i) for i in range(1, 5)], [2, 3, 4, 5])

    def test_resume_after_partial_batch_in_second_part(self):
        a = LivePlot("A", "V", 0, 10, capacity=4)
        b = LivePlot("B", "V", 0, 10, capacity=4, view=a.view)
        channels = {"A": a, "B": b}
        prefix = "index,B,A\n6,8,2\n7,7,3\n8,6,4\n"
        parts = [("one", StringIO("index,A,B\n5,1,9")),
                 ("two", StringIO(prefix + "9,x,5"))]
        replay = LivePlot.replay_table_parts(channels, parts, batch_size=2)
        self.assertEqual(next(replay), (5, 0, 1))
        original, local, size = next(replay)
        self.assertEqual((original, local, size), (6, 1, 2))
        with self.assertRaisesRegex(ValueError, "Parte two"):
            next(replay)
        self.assertEqual((a.count, b.count), (3, 3))
        fixed = [("two", StringIO(prefix + "9,5,5"))]
        resumed = LivePlot.replay_table_parts(
            channels, fixed, start=original + size, check_history=True)
        self.assertEqual(list(resumed), [(8, 3, 2)])
        self.assertEqual([(a.sample(i), b.sample(i)) for i in range(1, 5)],
                         [(2, 8), (3, 7), (4, 6), (5, 5)])

    def test_resume_checkpoint_before_gap(self):
        plot = LivePlot("A", "V", 0, 10, capacity=4)
        channels = {"A": plot}
        prefix = "index,A\n100,1\n101,2\n110,3\n"
        parts = [("data", StringIO(prefix + "111,x"))]
        replay = LivePlot.replay_table_parts(channels, parts, allow_gaps=True)
        first = next(replay)
        with self.assertRaisesRegex(ValueError, "Parte data"):
            next(replay)
        fixed = [("data", StringIO(prefix + "111,4"))]
        batches = [first] + list(LivePlot.replay_table_parts(
            channels, fixed, start=first[0] + first[2], allow_gaps=True))
        self.assertEqual(batches, [(100, 0, 2), (110, 2, 2)])
        self.assertIsNone(plot.view.probe_original(102, batches))
        self.assertEqual(plot.view.probe_original(110, batches), 2)
        rows = plot.view.measurement_csv(channels, 101, 111, batches=batches)
        self.assertEqual(rows.splitlines()[1], "A,101,value,2.0,111,value,4.0,2.0")
        self.assertEqual(plot.view.cursor, 2)

    def test_resume_stop_inside_gap_keeps_next_part_lazy(self):
        plot = LivePlot("A", "V", 0, 10, capacity=4)
        plot.push(1)

        def parts():
            yield "first", StringIO("index,A\n100,1\n101,2\n110,3\n")
            self.fail("Parte posterior ao limite solicitada")

        batches = LivePlot.replay_table_parts(
            {"A": plot}, parts(), start=101, stop=105, allow_gaps=True)
        self.assertEqual(list(batches), [(101, 1, 1)])
        self.assertEqual(plot.count, 2)
        self.assertEqual(plot.sample(1), 2)

    def test_resume_stop_in_gap_between_parts(self):
        plot = LivePlot("A", "V", 0, 10, capacity=4)
        plot.push(1)

        def parts():
            yield "first", StringIO("index,A\n100,1\n101,2\n")
            yield "second", StringIO("index,A\n110,3\ninvalid\n")
            self.fail("Parte posterior ao limite solicitada")

        batches = LivePlot.replay_table_parts(
            {"A": plot}, parts(), start=101, stop=105, allow_gaps=True)
        self.assertEqual(list(batches), [(101, 1, 1)])
        self.assertEqual(plot.count, 2)
        self.assertEqual([plot.sample(i) for i in range(2)], [1, 2])

    def test_resume_adjacent_windows_across_parts(self):
        plot = LivePlot("A", "V", 0, 10, capacity=4)
        batches = []
        for start, stop in ((100, 105), (105, 111)):
            parts = [("first", StringIO("index,A\n100,1\n101,2\n")),
                     ("second", StringIO("index,A\n110,3\n111,4\n"))]
            batches.extend(LivePlot.replay_table_parts(
                {"A": plot}, parts, start=start, stop=stop, allow_gaps=True))
        self.assertEqual(batches, [(100, 0, 2), (110, 2, 1)])
        self.assertEqual([plot.sample(i) for i in range(plot.count)], [1, 2, 3])
        self.assertIsNone(plot.view.probe_original(105, batches))
        self.assertEqual(plot.view.probe_original(110, batches), 2)

    def test_multiline_channel_round_trip(self):
        name = 'Sensor, "A"\r\n(V)'
        first = LivePlot(name, "V", 0, 10)
        channels = {name: first, "B": LivePlot("B", "V", 0, 10, view=first.view)}
        channels[name].push(3)
        channels["B"].push(7)
        for replay in (False, True):
            with self.subTest(replay=replay):
                out = StringIO(newline="")
                if replay:
                    LivePlot.write_replay_table(channels, out, [(0, 0, 1)], 0, 1)
                else:
                    LivePlot.write_table(channels, out)
                out.seek(0)
                rows = LivePlot.read_table(out, ["B", name], by_name=True)
                self.assertEqual(list(rows), [(0, (7, 3))])

    def test_table_bom(self):
        source = iter(['\ufeff"index","B,V",A\n', '9,2,3\n'])
        rows = LivePlot.read_table(source, ["A", "B,V"], by_name=True)
        self.assertEqual(list(rows), [(9, (3, 2))])
        with self.assertRaises(ValueError):
            list(LivePlot.read_table(StringIO("index,\ufeffA\n"), ["A"]))

    def test_read_table(self):
        for bad in ("5,1,2", "4,1", "4,1,nan", "4,1,2,3"):
            rows = LivePlot.read_table(StringIO("index,A,B\n3,,2\n" + bad), ["A", "B"])
            self.assertEqual(next(rows), (3, (None, 2)))
            with self.assertRaises(ValueError):
                next(rows)
        for names in (["B", "A"], ["A", "A"]):
            with self.assertRaises(ValueError):
                list(LivePlot.read_table(StringIO("index,A,B\n"), names))

    def test_write_table(self):
        a, b = [LivePlot(name, "V", 0, 5, capacity=2) for name in "AB"]
        a.extend([1, None, 3])
        b.extend([4, 5, 2])
        out = StringIO()
        self.assertEqual(LivePlot.write_table({"A,V": a, "B": b}, out, zero_based=True), (1, 3))
        import csv
        self.assertEqual(list(csv.reader(StringIO(out.getvalue()))),
                         [["index", "A,V", "B"], ["0", "", str(b.sample(1))],
                          ["1", str(a.sample(2)), str(b.sample(2))]])
        for invalid in ({}, {"index": a}, {" ": b}):
            with self.assertRaises(ValueError):
                LivePlot.write_table(invalid, out)

    def test_zero_based_replay_after_existing_samples(self):
        a, b = [LivePlot(name, "V", 0, 5, capacity=2) for name in "AB"]
        a.extend([1, 2, None, 4])
        b.extend([1, 2, 3, 5])
        data = LivePlot.session_csv([a, b], zero_based=True)
        x = LivePlot("X", "V", 0, 5, capacity=4)
        y = LivePlot("Y", "V", 0, 5, capacity=4, view=x.view)
        for plot in (x, y):
            plot.extend([1, 2, 3])
        channels = [(x, StringIO(data[0])), (y, StringIO(data[1]))]
        batches = list(LivePlot.replay_session(channels, batch_size=1))
        self.assertEqual(batches, [(0, 3, 1), (1, 4, 1)])
        self.assertTrue(x.view.probe_replay(batches[0], 0))
        self.assertEqual(x.view.cursor_readings([x, y]), (("gap", None), ("value", 3)))
        self.assertTrue(x.view.probe_replay(batches[1], 1))
        self.assertEqual(x.view.cursor_readings([x, y]), (("value", 4), ("value", 5)))

    def test_single_common_sample_at_zero(self):
        a, b = [LivePlot(name, "V", 0, 5, capacity=8) for name in "AB"]
        a.extend([1, 2, None, 4, 5])
        b.extend([5, 4, 3, 2, 1])
        a.view.select(0, 3)
        b.view.select(2, 5)
        data = LivePlot.session_csv([a, b], index_offset=-2)
        self.assertEqual(data, LivePlot.session_csv([a, b], zero_based=True))
        self.assertEqual([list(LivePlot.read_csv(StringIO(s))) for s in data],
                         [[(0, None)], [(0, 3)]])
        self.assertEqual((a.interval(), b.interval()), ((0, 3), (2, 5)))

    def test_zero_based_session(self):
        a = LivePlot("A", "V", 0, 5, capacity=2)
        a.extend([1, 2, None, 4])
        out = StringIO()
        for options in (dict(zero_based=1), dict(zero_based=True, index_offset=1)):
            with self.assertRaises(ValueError):
                LivePlot.write_session([(a, out)], **options)
            self.assertEqual(out.getvalue(), "")
        self.assertEqual(LivePlot.write_session([(a, out)], zero_based=True), (2, 4))
        out.seek(0)
        self.assertEqual(list(a.read_csv(out)), [(0, None), (1, 4)])

    def test_reimport_evicted_selection(self):
        source = LivePlot("Source", "V", 0, 5, capacity=4)
        source.extend([0, 1, 1, 2, None, 4, 5])
        source.view.select(1, 7)
        data = source.csv()
        a = LivePlot("A", "V", 0, 5, capacity=2)
        b = LivePlot("B", "V", 0, 5, capacity=4, view=a.view)
        channels = [(plot, StringIO(data)) for plot in (a, b)]
        batches = list(LivePlot.replay_session(channels, batch_size=3))
        self.assertEqual(batches, [(3, 0, 3), (6, 3, 1)])
        self.assertTrue(a.view.probe_replay(batches[0], 4))
        self.assertEqual(a.view.cursor_readings([a, b]),
                         (("expired", None), ("gap", None)))
        self.assertTrue(a.view.probe_replay(batches[1], 6))
        self.assertEqual(a.view.cursor_readings([a, b]),
                         (("value", 5), ("value", 5)))

    def test_partial_replay_export_after_eviction(self):
        plot = LivePlot("A", "V", 0, 5, capacity=4)
        plot.extend([0, 1])
        stream = StringIO("index,value\n90,1\n91,2\n92,\n93,4\n94,5\n")
        hits = [plot.view.probe_replay(batch, 94)
                for batch in plot.replay_csv(stream, 2)]
        self.assertEqual(hits, [False, False, True])
        self.assertEqual(plot.view.cursor, 6)
        plot.view.select(1, plot.view.cursor + 1)
        self.assertEqual(list(plot.read_csv(StringIO(plot.csv()))),
                         [(3, 2), (4, None), (5, 4), (6, 5)])

    def test_disjoint_session_roundtrip(self):
        a = LivePlot("A", "V", 0, 5, capacity=2)
        b = LivePlot("B", "V", 0, 5)
        a.extend([1, 2, 3, 4])
        b.extend([1, 2])
        data = LivePlot.session_csv([a, b])
        self.assertEqual([s.splitlines() for s in data], [["index,value"]] * 2)
        channels = [(a, StringIO(data[0])), (b, StringIO(data[1]))]
        self.assertEqual(list(LivePlot.replay_session(channels)), [])
        self.assertEqual((a.count, b.count), (4, 2))

    def test_session_csv_common_range(self):
        a = LivePlot("A", "V", 0, 5, capacity=2)
        b = LivePlot("B", "V", 0, 5, capacity=4, view=a.view)
        a.extend([2, None, 4, 5])
        b.extend([2, None, None, 1])
        data = LivePlot.session_csv(iter([a, b]), index_offset=3)
        self.assertEqual([list(LivePlot.read_csv(StringIO(s))) for s in data],
                         [[(5, 4), (6, 5)], [(5, None), (6, 1)]])

    def test_probe_replay_boundaries(self):
        view = LivePlot("A", "V", 0, 5).view
        view.probe(1)
        events = []
        view.connect(lambda current: events.append(current.cursor))
        batch = (70, 4, 2)
        for target in (69, 72):
            self.assertFalse(view.probe_replay(batch, target))
        for invalid in (True, 70.5, -1):
            with self.assertRaises(ValueError):
                view.probe_replay(batch, invalid)
        self.assertEqual(view.cursor, 1)
        self.assertEqual(events, [])
        self.assertTrue(view.probe_replay(batch, 70))
        self.assertTrue(view.probe_replay(batch, 71))
        self.assertEqual(events, [4, 5])

    def test_prefilled_session_cursor(self):
        a = LivePlot("A", "V", 0, 5, capacity=2)
        b = LivePlot("B", "V", 0, 5, capacity=8, view=a.view)
        for plot in (a, b):
            plot.extend([0, 1, 2, 3])
        rows = "index,value\n70,1\n71,{}\n72,4\n"
        channels = [(a, StringIO(rows.format(""))), (b, StringIO(rows.format(5)))]
        batches = LivePlot.replay_session(channels, batch_size=2)
        origin, local, size = next(batches)
        self.assertEqual((origin, local, size), (70, 4, 2))
        self.assertTrue(a.view.probe_replay((origin, local, size), 71))
        self.assertEqual(list(batches), [(72, 6, 1)])
        self.assertEqual(a.view.cursor_readings([a, b]), (("gap", None), ("value", 5)))

    def test_cursor_readings_during_session_replay(self):
        a = LivePlot("A", "V", 0, 5, capacity=2)
        b = LivePlot("B", "V", 0, 5, capacity=4, view=a.view)
        a.view.probe(2)
        rows = "index,value\n40,1\n41,2\n42,{}\n43,4\n44,5\n"
        channels = [(a, StringIO(rows.format(3))), (b, StringIO(rows.format("")))]
        snapshots = [(batch, a.view.cursor_readings([a, b]))
                     for batch in LivePlot.replay_session(channels, batch_size=2)]
        self.assertEqual(snapshots, [
            ((40, 0, 2), (("unavailable", None), ("unavailable", None))),
            ((42, 2, 2), (("value", 3), ("gap", None))),
            ((44, 4, 1), (("expired", None), ("gap", None))),
        ])

    def test_cursor_readings_distinguish_missing_samples(self):
        a = LivePlot("A", "V", 0, 5, capacity=2)
        b = LivePlot("B", "V", 0, 5, capacity=4, view=a.view)
        a.extend([1, 0, 3])
        b.extend([None, 4])
        read = a.view.cursor_readings
        self.assertEqual(read([a]), (("unset", None),))
        a.view.probe(0)
        self.assertEqual(read([a, b]), (("expired", None), ("gap", None)))
        a.view.probe(1)
        self.assertEqual(read(iter([b, a])), (("value", 4), ("value", 0)))
        a.view.probe(2)
        seen = []
        a.view.connect(seen.append)
        self.assertEqual(read([a, b]), (("value", 3), ("unavailable", None)))
        with self.assertRaises(ValueError):
            read([a, LivePlot("C", "V", 0, 5)])
        self.assertEqual(seen, [])
        self.assertEqual(a.view.cursor, 2)

    def test_shared_cursor_after_incremental_eviction(self):
        short = LivePlot("A", "V", 0, 20, capacity=4)
        long = LivePlot("B", "V", 0, 20, capacity=8, view=short.view)
        short.view.select(1, 7)
        for i in range(12):
            short.push(i)
            long.push(20 - i)
            if i == 0:
                continue
            with self.subTest(i=i):
                first = max(1, i - 7)
                self.assertEqual(long.probe_extreme("max"), first)
                self.assertEqual(short.view.cursor, first)
                if first < i - 3:
                    with self.assertRaises(IndexError):
                        short.sample(first)
                expected = max(1, i - 3) if i < 10 else None
                self.assertEqual(short.probe_extreme("min"), expected)
                self.assertEqual(long.view.cursor, expected or first)
                self.assertEqual(long.sample(long.view.cursor), 20 - long.view.cursor)

    def test_extreme_cursor_matches_stats_for_every_selection(self):
        plot = LivePlot("A", "V", -5, 5)
        samples = [None, -2, 3, None, None, 3, -2, 0]
        plot.extend(samples)
        for start in range(len(samples)):
            for stop in range(start + 1, len(samples) + 1):
                with self.subTest(start=start, stop=stop):
                    plot.view.select(start, stop)
                    stats = plot.selection_stats(include_indices=True)
                    for kind in ("min", "max"):
                        previous = plot.view.cursor
                        expected = stats[kind + "_index"]
                        self.assertEqual(plot.probe_extreme(kind), expected)
                        self.assertEqual(plot.view.cursor,
                                         previous if expected is None else expected)

    def test_descending_extreme_ties_with_gaps(self):
        plot = LivePlot("A", "V", -5, 5, capacity=8)
        plot.extend([9, None, 5, 5, None, 0, -4, None, -4])
        self.assertEqual(plot.probe_extreme("max"), 2)
        self.assertEqual(plot.probe_extreme("min"), 6)
        plot.view.select(3, 8)
        self.assertEqual(plot.probe_extreme("max"), 3)
        self.assertEqual(plot.probe_extreme("min"), 6)

    def test_shared_extreme_cursor(self):
        a = LivePlot("A", "V", 0, 5)
        b = LivePlot("B", "V", 0, 5, view=a.view)
        a.extend([4, None, 1, 4])
        seen = []
        b.view.connect(lambda view: seen.append(view.cursor))
        self.assertEqual(a.probe_extreme("max"), 0)
        self.assertEqual(a.probe_extreme("min"), 2)
        self.assertIsNone(b.probe_extreme("min"))
        with self.assertRaises(ValueError):
            a.probe_extreme("mean")
        self.assertEqual(b.view.cursor, 2)
        self.assertEqual(seen, [0, 2])
        a.view.select(1, 4)
        self.assertEqual(a.probe_extreme("max"), 3)
        self.assertEqual(b.view.cursor, 3)

    def test_first_absolute_extrema(self):
        a = LivePlot("A", "V", 0, 5, capacity=8)
        a.extend([-99, None, 5, 1, 1, 5, 99, 99, 99])
        a.view.select(0, 6)
        self.assertEqual(a.selection_stats(include_indices=True),
                         dict(count=4, min=1, max=5, mean=3, min_index=3, max_index=2))
        a.view.select(1, 2)
        empty = a.selection_stats(include_indices=True)
        self.assertIsNone(empty["min_index"])
        self.assertIsNone(empty["max_index"])

    def test_selection_stats_extremes(self):
        a = LivePlot("A", "V", 0, 5)
        self.assertIsNone(a.selection_stats()["mean"])
        a.extend([1e308, 1e308, None])
        self.assertEqual(a.selection_stats()["mean"], 1e308)
        a.extend([-1e308, -1e308, 5])
        self.assertEqual(a.selection_stats()["mean"], 1)
        a.view.select(8, 10)
        self.assertEqual(a.selection_stats()["count"], 0)

    def test_selection_stats(self):
        a = LivePlot("A", "V", 0, 5, capacity=4)
        b = LivePlot("B", "V", 0, 5, view=a.view)
        a.extend([99, -2, None, 4, 10])
        b.extend([None, None, None, None, 8])
        a.view.select(0, 4)
        self.assertEqual(a.selection_stats(), dict(count=2, min=-2, max=4, mean=1))
        self.assertEqual(b.selection_stats(), dict(count=0, min=None, max=None, mean=None))

    def test_session_malformed_quotes(self):
        with self.assertRaisesRegex(ValueError, "linha 1"):
            list(LivePlot.read_csv(StringIO('index,"value')))
        a = LivePlot("A", "V", 0, 5)
        b = LivePlot("B", "V", 0, 5)
        replay = a.replay_session([
            (a, StringIO("index,value\n0,1\n1,2")),
            (b, StringIO('index,value\n0,3\n1,"4'))], 1)
        self.assertEqual(next(replay), (0, 0, 1))
        with self.assertRaisesRegex(ValueError, "linha 3"):
            next(replay)
        self.assertEqual((a.count, b.count), (1, 1))

    def test_session_negative_offset(self):
        a = LivePlot("A", "V", 0, 5)
        a.extend([5, 4])
        origin, local, _ = next(a.replay_csv(StringIO("index,value\n0,3\n1,")))
        a.view.select(local, a.count)
        out = StringIO()
        a.write_session([(a, out)], index_offset=origin-local)
        out.seek(0)
        self.assertEqual(list(a.read_csv(out)), [(0, 3), (1, None)])

    def test_session_invalid_offset_before_write(self):
        a = LivePlot("A", "V", 0, 5)
        b = LivePlot("B", "V", 0, 5)
        a.push(1)
        b.push(2)
        for offset in (-1, True, 0.5, None):
            x, y = StringIO(), StringIO()
            with self.assertRaises(ValueError):
                a.write_session([(a, x), (b, y)], index_offset=offset)
            self.assertEqual((x.getvalue(), y.getvalue()), ("", ""))

    def test_session_external_indices(self):
        a = LivePlot("A", "V", 0, 5, capacity=4)
        b = LivePlot("B", "V", 0, 5)
        origin, local, _ = list(a.replay_session([
            (a, StringIO("index,value\n80,1\n81,2\n82,3\n83,4\n84,")),
            (b, StringIO("index,value\n80,5\n81,4\n82,3\n83,2\n84,1"))], 2))[-1]
        x, y = StringIO(), StringIO()
        self.assertEqual(a.write_session([(a, x), (b, y)], index_offset=origin-local), (1, 5))
        self.assertEqual(x.getvalue().splitlines(), ["index,value", "81,2.0", "82,3.0", "83,4.0", "84,"])
        self.assertEqual(y.getvalue().splitlines()[-1], "84,1.0")

    def test_session_roundtrip(self):
        a = LivePlot("A", "V", 0, 5, capacity=4)
        b = LivePlot("B", "V", 0, 5, capacity=8)
        a.extend([1, 2, None, 4, 5])
        b.extend([5, 4, 3, 2, 1])
        b.view.select(0, 4)
        x, y = StringIO(), StringIO()
        self.assertEqual(a.write_session([(a, x), (b, y)]), (1, 4))
        x.seek(0)
        y.seek(0)
        c = LivePlot("C", "V", 0, 5)
        d = LivePlot("D", "V", 0, 5)
        self.assertEqual(list(c.replay_session([(c, x), (d, y)])), [(1, 0, 3)])
        self.assertEqual([(c.sample(i), d.sample(i)) for i in range(3)],
                         [(2, 4), (None, 3), (4, 2)])

    def test_session_retention(self):
        a = LivePlot("A", "V", 0, 5, capacity=4)
        b = LivePlot("B", "V", 0, 5, capacity=8, view=a.view)
        channels = [(a, StringIO("index,value\n80,1\n81,2\n82,3\n83,4\n84,")),
                    (b, StringIO("index,value\n80,5\n81,4\n82,3\n83,2\n84,1"))]
        self.assertEqual(list(LivePlot.replay_session(channels, 2)),
                         [(80, 0, 2), (82, 2, 2), (84, 4, 1)])
        self.assertEqual((a.interval(), b.interval()), ((1, 5), (0, 5)))
        a.view.probe(4)
        self.assertEqual((a.sample(a.view.cursor), b.sample(b.view.cursor)), (None, 1))

    def test_session_incomplete_batch(self):
        for tail in ("", "13,x", "14,4"):
            with self.subTest(tail=tail):
                a = LivePlot("A", "V", 0, 5)
                b = LivePlot("B", "V", 0, 5, view=a.view)
                channels = [(a, StringIO("index,value\n10,1\n11,\n12,3\n13,4")),
                            (b, StringIO("index,value\n10,2\n11,5\n12,1\n" + tail))]
                session = LivePlot.replay_session(channels, 2)
                self.assertEqual(next(session), (10, 0, 2))
                with self.assertRaises(ValueError):
                    next(session)
                self.assertEqual((a.count, b.count), (2, 2))
                self.assertEqual((a.sample(1), b.sample(1)), (None, 5))

    def test_session_offsets(self):
        for start, prior in ((81, False), (80, True)):
            a = LivePlot("A", "V", 0, 5)
            b = LivePlot("B", "V", 0, 5)
            if prior:
                b.push(3)
            channels = [(a, StringIO("index,value\n80,1")),
                        (b, StringIO(f"index,value\n{start},2"))]
            with self.assertRaises(ValueError):
                next(a.replay_session(channels))
            self.assertEqual((a.count, b.count), (0, int(prior)))

    def test_large_origin_measurement_after_zoom_pan(self):
        base = 2**53 + 1
        plot = LivePlot("A", "V", 0, 10)
        stream = StringIO("index,value\n" + "".join(
            f"{base+i},{i}\n" for i in range(8)))
        batches = list(plot.replay_csv(stream, 3))
        view = plot.view
        view.select(0, 8)
        view.zoom(2, center=2)
        view.pan(1)
        self.assertEqual(view.bounds, (2, 6))
        view.probe_original(base + 3, batches)
        self.assertEqual(view.cursor, 3)
        result = view.measurement_readings(
            {"A": plot}, base + 2, base + 5, batches=iter(batches))
        self.assertEqual(result, {"A": (("value", 2), ("value", 5), 3)})
        self.assertEqual((view.bounds, view.cursor), ((2, 6), 3))

    def test_large_origin_reverse_csv_after_eviction(self):
        base = 2**53 + 1
        plot = LivePlot("A", "V", 0, 10, capacity=4)
        stream = StringIO("index,value\n" + "".join(
            f"{base+i},{i}\n" for i in range(6)))
        batches = list(plot.replay_csv(stream, 2))
        for offset, expected in [(2, "value,2.0,-3.0"), (1, "expired,,")]:
            with self.subTest(offset=offset):
                row = plot.view.measurement_csv(
                    {"A": plot}, base + 5, base + offset, batches=batches)
                self.assertEqual(row.splitlines()[1],
                                 f"A,{base+5},value,5.0,{base+offset},{expected}")

    def test_table_stats_empty_column(self):
        a = LivePlot("A", "V", 0, 10)
        channels = {"A": a, "B": LivePlot("B", "V", 0, 10, view=a.view)}
        batches = LivePlot.replay_table(channels, StringIO("index,A,B\n7,,3\n"))
        stats = LivePlot.replay_table_stats(channels, list(batches), 7, 8)
        self.assertEqual(stats["A"], dict(count=0, min=None, max=None, mean=None))
        self.assertEqual(stats["B"], dict(count=1, min=3, max=3, mean=3))

    def test_table_stats_requires_shared_view(self):
        channels = {n: LivePlot(n, "V", 0, 10) for n in "AB"}
        with self.assertRaises(ValueError):
            LivePlot.replay_table_stats(channels, [], 0, 1)

    def test_visible_table_outside_history(self):
        a = LivePlot("A", "V", 0, 10)
        channels = {"A": a, "B": LivePlot("B", "V", 0, 10, view=a.view)}
        batches = list(LivePlot.replay_table(channels, StringIO("index,A,B\n7,2,3\n")))
        args = (batches, 7, 8)
        self.assertEqual(LivePlot.replay_table_stats(channels, *args, visible_only=True),
                         LivePlot.replay_table_stats(channels, *args))
        a.view.select(1, 3)
        output = StringIO()
        LivePlot.write_replay_table(channels, output, *args, visible_only=True)
        self.assertEqual(output.getvalue().splitlines(), ["index,A,B"])
        stats = LivePlot.replay_table_stats(channels, *args, visible_only=True)
        self.assertEqual([s["count"] for s in stats.values()], [0, 0])
        self.assertEqual(LivePlot.replay_table_stats(channels, *args)["A"]["count"], 1)

    def test_visible_table_after_batch_eviction(self):
        base = 2**53 + 1
        a = LivePlot("A", "V", 0, 10, capacity=8)
        channels = {"A": a, "B": LivePlot("B", "V", 0, 10, capacity=4, view=a.view)}
        source = StringIO("index,A,B\n" + "".join(
            f"{base+i},{i},{i+1}\n" for i in range(8)))
        batches = list(LivePlot.replay_table(channels, source, 2))
        a.view.select(0, 8)
        a.view.zoom(2, center=2)
        for delta, expected in [(0, range(4, 5)), (4, range(5, 8))]:
            a.view.pan(delta)
            output = StringIO()
            LivePlot.write_replay_table(channels, output, iter(batches), base, base+8,
                                        visible_only=True)
            self.assertEqual(output.getvalue().splitlines(), ["index,A,B"] + [
                f"{base+i},{i}.0,{i+1}.0" for i in expected])
            stats = LivePlot.replay_table_stats(channels, iter(batches), base, base+8,
                                                visible_only=True)
            for offset, name in enumerate(channels):
                self.assertEqual(stats[name]["mean"], sum(expected)/len(expected) + offset)

    def test_visible_table_partial_eviction_after_pan(self):
        base = 2**53 + 1
        a = LivePlot("A", "V", 0, 10, capacity=8)
        channels = {"A": a, "B": LivePlot("B", "V", 0, 10, capacity=4, view=a.view)}
        source = StringIO("index,A,B\n" + "".join(
            f"{base+i},{i},{6-i}\n" for i in range(7)))
        batches = list(LivePlot.replay_table(channels, source, 8))
        self.assertEqual(batches, [(base, 0, 7)])
        a.view.select(0, 3)
        a.view.pan(1)
        output = StringIO()
        LivePlot.write_replay_table(channels, output, batches, base, base + 7,
                                    visible_only=True)
        self.assertEqual(output.getvalue().splitlines(), ["index,A,B", f"{base+3},3.0,3.0"])

        stats = LivePlot.replay_table_stats(channels, batches, base, base + 7,
                                            visible_only=True, include_indices=True)
        for result in stats.values():
            self.assertEqual((result["count"], result["mean"], result["min_index"],
                              result["max_index"]), (1, 3.0, base + 3, base + 3))

    def test_restored_cursor_csv_unequal_retention(self):
        a = LivePlot("A", "V", 0, 10, capacity=8)
        b = LivePlot("B", "V", 0, 10, capacity=4, view=a.view)
        channels = {"A": a, "B": b}
        source = StringIO("index,A,B\n101,5,6\n110,,7\n111,1,2\n112,2,3\n113,3,4\n")
        batches = list(LivePlot.replay_table(channels, source, allow_gaps=True))
        self.assertEqual(a.probe_retained(101, batches), 0)
        header = "index,channel,state,value"
        self.assertEqual(a.view.cursor_csv(channels).splitlines(),
                         [header, "0,A,value,5.0", "0,B,expired,"])
        self.assertEqual(a.probe_retained(110, batches, common_with=[b]), 1)
        self.assertEqual(a.view.cursor_csv(channels).splitlines(),
                         [header, "1,A,gap,", "1,B,value,7.0"])
        self.assertEqual(a.view.cursor_csv(channels, batches=iter(batches)).splitlines(),
                         [header, "110,A,gap,", "110,B,value,7.0"])
        with self.assertRaises(ValueError):
            a.view.cursor_csv(channels, batches=batches[:1])
        self.assertEqual(a.view.cursor, 1)

    def test_cursor_csv_large_origin_and_invalid_tail(self):
        a = LivePlot("A", "V", 0, 10)
        channels = {"A": a}
        base = 2**53
        source = StringIO(f"index,A\n{base},2\n{base+1},3\n")
        batches = list(LivePlot.replay_table(channels, source))
        self.assertEqual(a.probe_retained(base + 1, batches), 1)
        self.assertEqual(a.view.cursor_csv(channels, batches=batches).splitlines()[1],
                         f"{base+1},A,value,3.0")
        with self.assertRaises(ValueError):
            a.view.cursor_csv(channels, batches=batches * 2)

    def test_cursor_across_reordered_parts(self):
        a = LivePlot("A", "V", 0, 10)
        b = LivePlot("B,V", "V", 0, 10, view=a.view)
        channels = {"A": a, "B,V": b}
        parts = [("first", StringIO('index,A,"B,V",extra\n6,1,8,9\n')),
                 ("last", StringIO('index,"B,V",extra,A\n12,3,7,4\n'))]
        batches = list(LivePlot.replay_table_parts(channels, parts, subset=True))
        a.view.select(0, 2)
        a.view.zoom(2, center=0)
        for index, local, x, y in [(12, 1, 4, 3), (6, 0, 1, 8)]:
            with self.subTest(index=index):
                self.assertEqual(b.probe_retained(index, batches, common_with=[a]), local)
                a.view.pan(1 if local else -1)
                self.assertEqual(a.view.bounds, (local, local + 1))
                visible = StringIO()
                LivePlot.write_replay_table(channels, visible, batches, 6, 13, visible_only=True)
                self.assertEqual(visible.getvalue().splitlines()[1:], [f"{index},{x}.0,{y}.0"])
                rows = a.view.cursor_csv(channels, batches=iter(batches))
                self.assertEqual(rows.splitlines()[1:], [
                    f"{index},A,value,{x}.0", f'{index},"B,V",value,{y}.0'])

    def test_offscreen_cursor_across_parts(self):
        plot = LivePlot("A", "V", 0, 10)
        channels = {"A": plot}
        parts = [("first", StringIO("index,A\n6,1\n")),
                 ("last", StringIO("index,A\n12,4\n"))]
        batches = list(LivePlot.replay_table_parts(channels, parts))
        view = plot.view
        view.select(0, 1)
        for index, step, value, visible in [(6, 1, 1, "12,4.0"), (12, -1, 4, "6,1.0")]:
            plot.probe_retained(index, batches)
            view.pan(step)
            output = StringIO()
            LivePlot.write_replay_table(channels, output, batches, 6, 13, visible_only=True)
            self.assertEqual(output.getvalue().splitlines()[1:], [visible])
            self.assertEqual(view.cursor_csv(channels, batches=iter(batches)).splitlines()[1:],
                             [f"{index},A,value,{value}.0"])

    def test_offscreen_cursor_expires_after_next_part(self):
        plot = LivePlot("A", "V", 0, 10, capacity=2)
        channels = {"A": plot}
        parts = [("first", StringIO("index,A\n6,1\n7,2\n")),
                 ("last", StringIO("index,A\n12,4\n"))]
        source = iter(LivePlot.replay_table_parts(channels, parts))
        batches = [next(source)]
        plot.probe_retained(6, batches)
        plot.view.select(0, 1)
        plot.view.pan(1)
        self.assertEqual(plot.view.cursor_csv(channels, batches=batches).splitlines()[1],
                         "6,A,value,1.0")
        batches.extend(source)
        self.assertEqual(plot.view.cursor_csv(channels, batches=batches).splitlines()[1],
                         "6,A,expired,")

    def test_shared_cursor_expires_per_channel_across_parts(self):
        a = LivePlot("A", "V", 0, 10, capacity=2)
        b = LivePlot("B", "V", 0, 10, capacity=4, view=a.view)
        channels = {"A": a, "B": b}
        parts = [("first", StringIO("index,A,B\n6,1,8\n7,2,9\n")),
                 ("last", StringIO("index,B,A\n12,3,4\n"))]
        source = iter(LivePlot.replay_table_parts(channels, parts))
        batches = [next(source)]
        a.probe_retained(6, batches, common_with=[b])
        a.view.select(0, 1)
        a.view.pan(1)
        batches.extend(source)
        self.assertEqual(a.view.cursor_csv(channels, batches=batches).splitlines()[1:],
                         ["6,A,expired,", "6,B,value,8.0"])
        rows = a.view.measurement_csv(channels, 6, 12, batches=iter(batches))
        self.assertEqual(rows.splitlines()[1:], [
            "A,6,expired,,12,value,4.0,",
            "B,6,value,8.0,12,value,3.0,-5.0",
        ])
        missing = a.view.measurement_csv(channels, 6, 11, batches=batches)
        self.assertEqual(missing.splitlines()[1:], [
            "A,6,expired,,11,unavailable,,",
            "B,6,value,8.0,11,unavailable,,",
        ])

    def test_boundary_gap_with_partial_retention(self):
        a = LivePlot("A", "V", 0, 10, capacity=2)
        b = LivePlot("B", "V", 0, 10, capacity=4, view=a.view)
        channels = {"A": a, "B": b}
        parts = [("first", StringIO("index,A,B\n6,1,8\n7,2,9\n")),
                 ("last", StringIO("index,B,A\n12,,4\n13,5,6\n"))]
        batches = list(LivePlot.replay_table_parts(channels, parts))
        rows = a.view.measurement_csv(channels, 6, 12, batches=iter(batches))
        self.assertEqual(rows.splitlines()[1:], [
            "A,6,expired,,12,value,4.0,",
            "B,6,value,8.0,12,gap,,",
        ])
        for index, expected in [(12, ["12,A,value,4.0", "12,B,gap,"]),
                                (13, ["13,A,value,6.0", "13,B,value,5.0"])]:
            with self.subTest(index=index):
                a.probe_retained(index, batches, common_with=[b])
                cursor = a.view.cursor_csv(channels, batches=iter(batches))
                self.assertEqual(cursor.splitlines()[1:], expected)

        for start, end, expected in [
            (6, 13, "B,6,value,8.0,13,value,5.0,-3.0"),
            (13, 6, "B,13,value,5.0,6,value,8.0,3.0"),
        ]:
            with self.subTest(start=start, end=end):
                rows = a.view.measurement_csv(channels, start, end, batches=iter(batches))
                self.assertEqual(rows.splitlines()[2], expected)
                self.assertEqual(a.view.cursor_csv(channels, batches=batches), cursor)

    def test_visible_boundary_gap_after_pan(self):
        a = LivePlot("A", "V", 0, 10, capacity=2)
        b = LivePlot("B", "V", 0, 10, capacity=4, view=a.view)
        channels = {"A": a, "B": b}
        parts = [("first", StringIO("index,A,B\n6,1,8\n7,2,9\n")),
                 ("last", StringIO("index,B,A\n12,,4\n13,5,6\n"))]
        batches = list(LivePlot.replay_table_parts(channels, parts))
        a.view.select(0, 2)
        for step, expected in [(1, ["12,4.0,"]), (1, ["12,4.0,", "13,6.0,5.0"])]:
            a.view.pan(step)
            output = StringIO()
            LivePlot.write_replay_table(channels, output, iter(batches), 6, 14,
                                        visible_only=True)
            self.assertEqual(output.getvalue().splitlines(), ["index,A,B", *expected])

        a.view.zoom(2, center=2)
        for index, row, count in [(12, "12,4.0,", 0), (13, "13,6.0,5.0", 1)]:
            with self.subTest(index=index):
                if index == 13:
                    a.view.pan(1)
                output = StringIO()
                LivePlot.write_replay_table(channels, output, iter(batches), 6, 14,
                                            visible_only=True)
                self.assertEqual(output.getvalue().splitlines(), ["index,A,B", row])
                stats = LivePlot.replay_table_stats(channels, iter(batches), 6, 14,
                                                    visible_only=True, include_indices=True)
                self.assertEqual(stats["A"]["min_index"], index)
                self.assertEqual(stats["B"]["count"], count)

        a.view.follow()
        output = StringIO()
        LivePlot.write_replay_table(channels, output, iter(batches), 6, 14,
                                    visible_only=True)
        self.assertEqual(output.getvalue().splitlines(),
                         ["index,A,B", "12,4.0,", "13,6.0,5.0"])
        output = StringIO()
        b.write_replay_csv(output, iter(batches), 6, 14, visible_only=True)
        self.assertEqual(output.getvalue().splitlines(),
                         ["index,value", "6,8.0", "7,9.0", "12,", "13,5.0"])

        more = [("next", StringIO("index,A,B\n14,7,8\n"))]
        batches.extend(LivePlot.replay_table_parts(channels, more))
        output = StringIO()
        LivePlot.write_replay_table(channels, output, iter(batches), 6, 15,
                                    visible_only=True)
        self.assertEqual(output.getvalue().splitlines(),
                         ["index,A,B", "13,6.0,5.0", "14,7.0,8.0"])

        more = [("replacement", StringIO("index,B,A\n15,9,3\n16,,1\n"))]
        batches.extend(LivePlot.replay_table_parts(channels, more))
        stats = LivePlot.replay_table_stats(channels, iter(batches), 6, 17,
                                            visible_only=True, include_indices=True)
        self.assertEqual(stats["A"]["min_index"], 16)
        self.assertEqual(stats["A"]["max_index"], 15)
        self.assertEqual(stats["B"]["count"], 1)
        self.assertEqual(stats["B"]["min_index"], 15)

        def visible_b():
            output = StringIO()
            b.write_replay_csv(output, iter(batches), 6, 17, visible_only=True)
            return output.getvalue().splitlines()

        self.assertEqual(visible_b(), ["index,value", "13,5.0", "14,8.0", "15,9.0", "16,"])
        a.view.select(5, 7)
        a.view.zoom(2, center=5)
        for step, single, common in [(0, "15,9.0", "15,3.0,9.0"), (1, "16,", "16,1.0,")]:
            with self.subTest(common=common):
                a.view.pan(step)
                self.assertEqual(visible_b(), ["index,value", single])
                output = StringIO()
                LivePlot.write_replay_table(channels, output, iter(batches), 6, 17,
                                            visible_only=True)
                self.assertEqual(output.getvalue().splitlines(), ["index,A,B", common])

        a.view.pan(-2)
        self.assertEqual(visible_b(), ["index,value", "14,8.0"])
        output = StringIO()
        LivePlot.write_replay_table(channels, output, iter(batches), 6, 17,
                                    visible_only=True)
        self.assertEqual(output.getvalue().splitlines(), ["index,A,B"])

    def test_cursor_csv_unset_and_unrelated_views(self):
        a = LivePlot("A", "V", 0, 10)
        b = LivePlot("B", "V", 0, 10)
        self.assertEqual(a.view.cursor_csv({"A": a}, batches=[]).splitlines()[1],
                         ",A,unset,")
        batches = iter([(100, 0, 1)])
        with self.assertRaises(ValueError):
            a.view.cursor_csv({"A": a, "B": b}, batches=batches)
        self.assertEqual(next(batches), (100, 0, 1))

    def test_visible_single_channel_replay(self):
        a = LivePlot("A", "V", 0, 10)
        batches = list(LivePlot.replay_table({"A": a}, StringIO(
            "index,A\n10,1\n11,2\n12,3\n13,4\n"), 2))
        a.view.select(0, 2)
        a.view.pan(1)
        output = StringIO()
        a.write_replay_csv(output, iter(batches), 10, 14, visible_only=True)
        self.assertEqual(output.getvalue().splitlines(), ["index,value", "11,2.0", "12,3.0"])
        stats = a.replay_stats(iter(batches), 10, 14, visible_only=True, include_indices=True)
        self.assertEqual((stats["count"], stats["min_index"], stats["max_index"]), (2, 11, 12))
        self.assertEqual(a.replay_stats(batches, 10, 14)["count"], 4)

    def test_reverse_pan_single_gap(self):
        a = LivePlot("A", "V", 0, 10, capacity=8)
        channels = {"A": a, "B": LivePlot("B", "V", 0, 10, capacity=4, view=a.view)}
        source = StringIO("index,A,B\n10,0,1\n11,1,2\n12,2,\n13,3,4\n14,4,5\n15,5,6\n")
        batches = list(LivePlot.replay_table(channels, source, 5, allow_gaps=True))
        a.view.select(2, 5)
        a.view.pan(-2)
        stats = LivePlot.replay_table_stats(channels, batches, 10, 15,
                                            visible_only=True, include_indices=True)
        self.assertEqual(stats["A"]["min_index"], 12)
        self.assertEqual(stats["B"]["count"], 0)
        output = StringIO()
        LivePlot.write_replay_table(channels, output, batches, 10, 15, visible_only=True)
        self.assertEqual(output.getvalue().splitlines(), ["index,A,B", "12,2.0,"])
        for name, other, row in [("A", "B", "12,2.0"), ("B", "A", "12,")]:
            with self.subTest(channel=name):
                plot = channels[name]
                options = dict(common_with=(channels[other],), visible_only=True)
                single = StringIO()
                plot.write_replay_csv(single, iter(batches), 10, 15, header=False, **options)
                self.assertEqual(single.getvalue().splitlines(), [row])
                self.assertEqual(plot.replay_stats(iter(batches), 10, 15,
                                                   include_indices=True, **options), stats[name])

    def test_visible_table_single_batch_intersection(self):
        base = 2**53 + 1
        a = LivePlot("A", "V", 0, 10)
        channels = {"A": a, "B": LivePlot("B", "V", 0, 10, view=a.view)}
        source = StringIO("index,A,B\n" + "".join(
            f"{base+i},{i},{6-i}\n" for i in range(7)))
        batches = list(LivePlot.replay_table(channels, source, 8))
        self.assertEqual(batches, [(base, 0, 7)])
        for left, right, start, stop in [(2, 7, 0, 5), (0, 5, 2, 7)]:
            with self.subTest(left=left):
                a.view.select(left, right)
                output = StringIO()
                LivePlot.write_replay_table(channels, output, iter(batches),
                                            base + start, base + stop, visible_only=True)
                self.assertEqual(output.getvalue().splitlines(), [
                    "index,A,B", f"{base+2},2.0,4.0", f"{base+3},3.0,3.0",
                    f"{base+4},4.0,2.0"])
                stats = LivePlot.replay_table_stats(
                    channels, iter(batches), base + start, base + stop,
                    visible_only=True, include_indices=True)
                for name, low, high in [("A", 2, 4), ("B", 4, 2)]:
                    result = stats[name]
                    self.assertEqual((result["count"], result["mean"],
                                      result["min_index"], result["max_index"]),
                                     (3, 3.0, base + low, base + high))
        for left, right, start, stop in [(0, 3, 3, 7), (3, 7, 0, 3)]:
            with self.subTest(adjacent=left):
                a.view.select(left, right)
                output = StringIO()
                LivePlot.write_replay_table(channels, output, iter(batches),
                                            base + start, base + stop, visible_only=True)
                self.assertEqual(output.getvalue().splitlines(), ["index,A,B"])
                stats = LivePlot.replay_table_stats(
                    channels, iter(batches), base + start, base + stop, visible_only=True)
                self.assertEqual([stats[k]["count"] for k in channels], [0, 0])

    def test_large_origin_common_reexport(self):
        base = 2**53 + 1
        a = LivePlot("A", "V", 0, 10, capacity=8)
        channels = {"A": a, "B": LivePlot("B", "V", 0, 10, capacity=4, view=a.view)}
        source = StringIO(f"index,A,B\n{base},0,0\n{base+1},1,1\n{base+2},2,\n"
                          f"{base+9},,3\n{base+10},4,4\n{base+11},5,5\n")
        batches = list(LivePlot.replay_table(channels, source, 2, allow_gaps=True))
        common = LivePlot.replay_table_stats(channels, iter(batches), base, base + 11,
                                             include_indices=True)
        output = StringIO()
        LivePlot.write_replay_table(channels, output, batches, base, base + 11)
        self.assertEqual(output.getvalue().splitlines(), [
            "index,A,B", f"{base+2},2.0,", f"{base+9},,3.0", f"{base+10},4.0,4.0"])
        output.seek(0)
        copies = {name: LivePlot(name, "V", 0, 10) for name in channels}
        restored = list(LivePlot.replay_table(copies, output, 8, allow_gaps=True))
        self.assertEqual(common, {name: plot.replay_stats(restored, base, base + 11,
                                                          include_indices=True)
                                  for name, plot in copies.items()})
        self.assertEqual(restored, [(base + 2, 0, 1), (base + 9, 1, 2)])
        a.view.select(2, 5)
        visible = LivePlot.replay_table_stats(channels, iter(batches), base, base + 12,
                                              visible_only=True, include_indices=True)
        self.assertEqual([(s["min_index"], s["max_index"]) for s in visible.values()],
                         [(base + 2, base + 10), (base + 9, base + 10)])
        self.assertEqual([(copies["A"].sample(i), copies["B"].sample(i))
                          for i in range(3)], [(2, None), (None, 3), (4, 4)])
        for name, minimum, offset in [("A", 2, 2), ("B", 3, 9)]:
            with self.subTest(channel=name):
                self.assertEqual(copies[name].replay_stats(
                    restored, base, base + 11, include_indices=True),
                    {"count": 2, "min": minimum, "max": 4, "mean": (minimum + 4) / 2,
                     "min_index": base + offset, "max_index": base + 10})

    def test_large_origin_extrema_across_discontinuous_batches(self):
        base = 2**53 + 1
        plot = LivePlot("A", "V", 0, 10)
        stream = StringIO(f"index,value\n{base},9\n{base+1},2\n"
                          f"{base+9},1\n{base+10},9\n")
        batches = list(plot.replay_csv(stream, allow_gaps=True))
        for start, peak in [(base, base), (base + 1, base + 10)]:
            stats = plot.replay_stats(batches, start, base + 11, include_indices=True)
            self.assertEqual((stats["min_index"], stats["max_index"]), (base + 9, peak))

    def test_shared_cursor(self):
        a = LivePlot("A", "V", 0, 5)
        b = LivePlot("B", "A", 0, 5, view=a.view)
        left = a.replay_csv(StringIO("index,value\n80,1\n81,\n82,3"), 2)
        right = b.replay_csv(StringIO("index,value\n80,4\n81,5\n82,2"), 2)
        for origin, local, size in left:
            self.assertEqual(next(right), (origin, local, size))
            a.view.probe(local + size - 1)
            self.assertEqual(b.view.cursor + origin - local, origin + size - 1)
            self.assertEqual((a.sample(a.view.cursor), b.sample(b.view.cursor)),
                             (None, 5) if origin == 80 else (3, 2))
        self.assertEqual(list(right), [])

    def test_replay_batches(self):
        plot = LivePlot("A", "V", 0, 5, capacity=4)
        plot.push(0)
        stream = StringIO("index,value\n90,1\n91,2\n92,\n93,4\n94,5\n")
        replay = plot.replay_csv(stream, 2)
        self.assertEqual(next(replay), (90, 1, 2))
        self.assertEqual(plot.count, 3)
        self.assertEqual(list(replay), [(92, 3, 2), (94, 5, 1)])
        self.assertEqual([plot.sample(i) for i in range(2, 6)], [2, None, 4, 5])

    def test_replay_invalid_batch(self):
        plot = LivePlot("A", "V", 0, 5)
        for size in (True, 0, -1, 1.5):
            with self.assertRaises(ValueError):
                list(plot.replay_csv(StringIO("index,value\n"), size))
        with self.assertRaises(ValueError):
            list(plot.replay_csv(StringIO("index,value\n0,1\n1,2\n2,3\n4,4"), 2))
        self.assertEqual(plot.count, 2)

    def test_selection(self):
        plot = LivePlot("A", "V", 0, 5, capacity=4)
        plot.extend([0, 1, 2, None, -1.25, 4])
        plot.view.select(3, 5)
        self.assertEqual(list(plot.read_csv(StringIO(plot.csv()))),
                         [(3, None), (4, -1.25)])

    def test_empty(self):
        self.assertEqual(list(LivePlot.read_csv(StringIO("index,value\n"))), [])

    def test_invalid(self):
        for body in ("-1,0", "2,1\n2,3", "2,1\n4,0", "1,nan", "2,inf", "3", "0,x"):
            with self.subTest(body=body), self.assertRaises(ValueError):
                list(LivePlot.read_csv(StringIO("index,value\n" + body)))
        with self.assertRaises(ValueError):
            list(LivePlot.read_csv(StringIO("value,index\n")))
