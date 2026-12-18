import unittest

from pymtiger import Bloom, BloomFilter


class BloomFilterTests(unittest.TestCase):
    def test_stream(self):
        self.assertIsNot(Bloom, BloomFilter)
        seen = BloomFilter(100)
        self.assertEqual(seen.estimated_false_positive_rate, 0)
        for key in ("ação", "1", b"1", 1, -1, 0):
            self.assertNotIn(key, seen)
            self.assertTrue(seen.add(key))
            rate = seen.estimated_false_positive_rate
            self.assertFalse(seen.add(key))
            self.assertEqual(rate, seen.estimated_false_positive_rate)
            self.assertIn(key, seen)

    def test_batch(self):
        seen = BloomFilter(2000, false_positive_rate=0.01)
        seen.update(i for i in range(2000))
        self.assertTrue(all(i in seen for i in range(2000)))
        observed = sum(i in seen for i in range(2000, 22000)) / 20000
        self.assertLess(observed, 0.02)
        self.assertAlmostEqual(observed, seen.estimated_false_positive_rate, delta=0.005)

    def test_over_capacity(self):
        seen = BloomFilter(1)
        seen.update(range(100))
        self.assertTrue(all(i in seen for i in range(100)))
        self.assertGreater(seen.estimated_false_positive_rate, 0.01)

    def test_invalid_inputs(self):
        for capacity in (0, -1, 1.5, True):
            with self.assertRaises(ValueError):
                BloomFilter(capacity)
        for rate in (0, 1, -0.1, float("nan")):
            with self.assertRaises(ValueError):
                BloomFilter(10, rate)
        with self.assertRaises(TypeError):
            BloomFilter(10).add(None)
