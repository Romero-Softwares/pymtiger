import asyncio
from concurrent.futures import ThreadPoolExecutor
from io import StringIO
import unittest

from pymtiger import DataStream, Sample, read_samples, write_samples


class StreamTests(unittest.TestCase):
    def test_bounds(self):
        for options in (dict(capacity=0), dict(max_per_frame=True),
                        dict(refresh_rate=float("nan")), dict(overflow="bad")):
            with self.assertRaises(ValueError):
                DataStream(**options)

    def test_lifecycle(self):
        stream = DataStream(3, max_per_frame=2)
        with self.assertRaises(RuntimeError):
            stream.push(1)
        stream.start()
        stream.pause()
        stream.push_many(iter(range(10)))
        self.assertEqual(stream.drain(), [])
        stream.resume()
        self.assertEqual(stream.drain(), [7, 8])
        stream.stop()
        stream.stop()
        self.assertEqual(stream.drain(), [9])
        self.assertEqual(stream.stats().dropped, 7)
        with self.assertRaises(RuntimeError):
            stream.push(2)

    def test_newest(self):
        stream = DataStream(3, overflow="drop_newest").start()
        stream.push(1)
        self.assertEqual(stream.push_many(range(2, 9)), 2)
        self.assertFalse(stream.push(9))
        self.assertEqual(stream.drain(), [1, 2, 3])
        self.assertEqual(stream.stats().dropped, 6)

    def test_frames(self):
        now = 0
        stream = DataStream(4, clock=lambda: now, refresh_rate=2, max_per_frame=2).start()
        stream.push_many(range(4))
        self.assertEqual(stream.tick(), [0, 1])
        stream.push_many([4, 5, 6])
        self.assertEqual(stream.tick(), [])
        now = 0.5
        self.assertEqual(stream.tick(), [3, 4])
        self.assertEqual(stream.stats().last_latency_ms, 500)
        self.assertEqual(stream.stats().samples_per_second, 14)
        self.assertEqual(stream.drain(), [5, 6])

    def test_producers(self):
        stream = DataStream(500).start()
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(stream.push_many, [range(100)] * 20))
        self.assertEqual(stream.drain(), list(range(100)) * 5)
        stats = stream.stats()
        self.assertEqual(stats.peak_pending, 500)
        self.assertEqual(stats.received, stats.delivered + stats.dropped)

    def test_csv(self):
        stream = DataStream().start()
        items = [Sample(1, 3, "a"), Sample(1, None, "b", "bad")]
        stream.push_many(items)
        file = StringIO()
        write_samples(file, stream.drain())
        file.seek(0)
        stream.push_many(read_samples(file))
        self.assertEqual(stream.drain(), items)

    def test_reconnect(self):
        stream = DataStream().start()

        async def connect():
            if not stream.stats().retries:
                raise OSError("offline")
            yield [(1, 2), (3, 4)]

        with self.assertRaises(OSError):
            asyncio.run(stream.acquire(connect, retries=0))
        asyncio.run(stream.acquire(connect, delay=0))
        self.assertEqual(stream.stats().retries, 1)
        self.assertEqual(stream.drain(), [(1, 2), (3, 4)])
