import unittest
from io import StringIO
from xml.etree import ElementTree

from exemplos.dados.exemplo_analytics import amostras, painel
from pymtiger import AnalyzedTelemetry, Inbox, Sample, read_samples, write_samples


class StreamTests(unittest.TestCase):
    def test_inbox(self):
        now = 4
        signal = AnalyzedTelemetry("T", "°C", 0, 100, window=2, capacity=3,
                                   clock=lambda: now, alarm=80)
        queue = Inbox(signal)
        for item in (Sample(1, 10), Sample(2, 12), Sample(2, 42),
                     Sample(3, 90), Sample(5, 15)):
            queue.put(item)
        self.assertEqual(queue.drain(), 3)
        self.assertEqual(queue.stats().rejected, 2)
        self.assertEqual(list(signal.smoothed.history), [10, 11, 51])
        self.assertTrue(signal.is_outlier)
        self.assertEqual(signal.state, "Alarme")
        now = 8
        queue.drain()
        self.assertIsNone(signal.smoothed.value)
        self.assertFalse(signal.is_outlier)
        self.assertTrue(signal.push(20))
        self.assertEqual(signal.smoothed.value, 20)
        self.assertEqual(signal.stats.count, 4)
        self.assertEqual(signal.stats.mean, 33)
        self.assertEqual(signal.outlier_count, 1)

    def test_quality(self):
        signal = AnalyzedTelemetry("T", "", 0, 100, clock=lambda: 10)
        for item in (Sample(1, 12), Sample(6, None), Sample(7, 21),
                     Sample(8, 40, quality="uncertain"), Sample(9, 18)):
            self.assertTrue(signal.accept(item))
        self.assertEqual(list(signal.smoothed.history), [None, None, 21, None, 18])
        self.assertEqual(signal.stats.count, 2)
        with self.assertRaises(ValueError):
            AnalyzedTelemetry("T", "", 0, 100, sigma=0)

    def test_csv(self):
        stream = StringIO(newline="")
        items = [Sample(0, None, 'Área, "A"', "bad"), Sample(1, 0)]
        write_samples(stream, iter(items))
        stream.seek(0)
        self.assertEqual(list(read_samples(stream)), items)
        stream = StringIO(newline="")
        write_samples(stream, amostras())
        stream.seek(0)
        board = painel(read_samples(stream))
        self.assertEqual(board.status, painel().status)
        self.assertIn("n = 120", board.svg())
        ElementTree.fromstring(painel([]).svg())

    def test_csv_localized(self):
        samples = [Sample(1.25, -0.125, 'Área; "A"\n1.2'), Sample(2, None, "B", "bad")]
        stream = StringIO(newline="")
        write_samples(stream, iter(samples), delimiter=";", decimal=",")
        self.assertIn("1,25;-0,125;", stream.getvalue())
        data = StringIO("\ufeff" + stream.getvalue(), newline="")
        self.assertEqual(list(read_samples(data, delimiter=";", decimal=",")), samples)

    def test_csv_format_errors(self):
        stream = StringIO()
        for delimiter in (",", "", ";;", '"', "\n"):
            with self.assertRaises(ValueError):
                write_samples(stream, [], delimiter=delimiter, decimal=",")
        self.assertEqual(stream.getvalue(), "")
        data = StringIO('\ufeff"timestamp";value;source;quality\n1;1.234,5;x;good')
        with self.assertRaisesRegex(ValueError, "linha 2.*value"):
            next(read_samples(data, delimiter=";", decimal=","))

    def test_csv_errors(self):
        with self.assertRaisesRegex(ValueError, "linha 1"):
            list(read_samples(StringIO("value\n")))
        for row in ("1,nan,x,good", "1,2", "1,2,x,unknown"):
            records = read_samples(StringIO("timestamp,value,source,quality\n0,0,x,good\n" + row))
            self.assertEqual(next(records).value, 0)
            with self.assertRaisesRegex(ValueError, "linha 3"):
                next(records)
