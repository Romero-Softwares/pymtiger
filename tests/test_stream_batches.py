import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from pymtiger import DataStream


class BatchTests(unittest.TestCase):
    def test_whole_batch_ownership(self):
        stream = DataStream(max_per_frame=3).start()
        source = [1, 2, 3]
        stream.push_many(source)
        stream.push_many(source)
        first = stream.tick()
        self.assertEqual(first, source)
        first.clear()
        self.assertEqual(source, [1, 2, 3])
        self.assertEqual(stream.stats().pending, 3)
        stream.stop()
        self.assertEqual(stream.drain(), source)
        self.assertEqual(stream.stats().delivered, 6)
        self.assertEqual(stream.stats().pending, 0)

    def test_partial_then_combined(self):
        stream = DataStream(max_per_frame=3).start()
        stream.push_many(range(5))
        self.assertEqual(stream.drain(), [0, 1, 2])
        stream.push(5)
        self.assertEqual(stream.drain(), [3, 4, 5])
        self.assertEqual(stream.drain(), [])

    def test_combined_frame_latency_and_tail(self):
        now = 0
        stream = DataStream(max_per_frame=5, clock=lambda: now).start()
        for now in (0, 2, 4):
            stream.push_many([now, now + 1])
        now = 6
        frame = stream.drain()
        self.assertEqual(frame, list(range(5)))
        self.assertEqual(stream.stats().last_latency_ms, 6000)
        frame.clear()
        self.assertEqual(stream.drain(), [5])
        self.assertEqual(stream.stats().last_latency_ms, 2000)

    def test_overflow_across_batches(self):
        for policy, start in (("drop_oldest", 5), ("drop_newest", 0)):
            with self.subTest(policy=policy):
                stream = DataStream(capacity=8, overflow=policy).start()
                for start_id in (0, 2, 4, 6):
                    stream.push_many(range(start_id, start_id + 2))
                stream.push_many(range(8, 13))
                self.assertEqual(stream.drain(), list(range(start, start + 8)))
                stats = stream.stats()
                self.assertEqual((stats.received, stats.delivered, stats.dropped,
                                  stats.pending), (13, 8, 5, 0))

    def test_concurrent_producers_and_reader(self):
        stream = DataStream(capacity=4096, max_per_frame=31).start()
        barrier = Barrier(3, timeout=5)

        def produce(owner):
            for offset in range(0, 2048, 16):
                barrier.wait()
                stream.push_many((owner, i) for i in range(offset, offset + 16))

        result = []
        with ThreadPoolExecutor(max_workers=2) as pool:
            jobs = [pool.submit(produce, owner) for owner in (0, 1)]
            for _ in range(128):
                barrier.wait()
                result.extend(stream.drain())
            for job in jobs:
                job.result()
        stream.stop()
        while frame := stream.drain():
            result.extend(frame)
        for owner in (0, 1):
            self.assertEqual([i for key, i in result if key == owner], list(range(2048)))
        stats = stream.stats()
        self.assertEqual((stats.received, stats.delivered, stats.dropped,
                          stats.pending), (4096, 4096, 0, 0))
