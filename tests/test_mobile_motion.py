import unittest

from exemplos.mobile.android.src.main.python.campo import Monitor
from pymtiger.mobile.motion import Accelerometer


class MotionTest(unittest.TestCase):
    def test_peak_and_reset(self):
        sensor = Accelerometer()
        self.assertEqual(sensor.sample(-3, 0, 4), 5)
        self.assertEqual(sensor.sample(1, 2, 2), 3)
        self.assertEqual(sensor.peak, 5)
        sensor.reset()
        self.assertIsNone(sensor.peak)
        self.assertEqual(sensor.sample(0, 0, 0), 0)
        self.assertEqual(sensor.peak, 0)

    def test_invalid_sample_preserves_peak(self):
        sensor = Accelerometer()
        sensor.sample(0, 0, 9.81)
        for invalid in (float("inf"), float("nan")):
            with self.assertRaises(ValueError):
                sensor.sample(invalid, 0, 0)
        self.assertEqual(sensor.peak, 9.81)

    def test_restored_peak_and_label(self):
        monitor = Monitor()
        monitor.peak = 12.5
        self.assertEqual(monitor.leitura(0, 0, 9.81),
                         (9.81, 12.5, "9,81 m/s²  ·  pico 12,50"))
