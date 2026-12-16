import os
import unittest
from unittest.mock import patch

from pymtiger import opencl_shadow as gpu
from pymtiger.shadow import pixels


class GPUShadowTests(unittest.TestCase):
    def setUp(self):
        pixels.cache_clear()
        self.addCleanup(pixels.cache_clear)

    def test_default_cpu(self):
        with patch.dict(os.environ, PYMTIGER_GPU="0"), patch.object(gpu, "render") as render:
            pixels(19, 12, 4, 8, "#abcdef")
            os.environ["PYMTIGER_GPU"] = "1"
            pixels(19, 12, 4, 2, "#abcdef")
            render.assert_not_called()

    def test_driver_failure(self):
        with patch.dict(os.environ, PYMTIGER_GPU="1"), patch.object(gpu, "_gpu", None), \
                patch.object(gpu, "_failed", False), patch.object(gpu, "_GPU", side_effect=OSError) as init, \
                self.assertLogs(gpu.__name__, level="WARNING"):
            for width in (19, 20):
                args = (width, 12, 4, 8, "#abcdef")
                actual = pixels(*args)
                with patch.dict(os.environ, PYMTIGER_GPU="0"):
                    self.assertEqual(actual, pixels.__wrapped__(*args))
            init.assert_called_once()

    @unittest.skipUnless(os.getenv("PYMTIGER_TEST_GPU") == "1", "Requer GPU OpenCL")
    def test_gpu_pixels(self):
        for dims in [(1, 1, 0, 8), (21, 19, 5, 12), (120, 38, 20, 8), (301, 90, 12, 32)]:
            with self.subTest(dims=dims):
                args = (*dims, "#b032ff")
                with patch.dict(os.environ, PYMTIGER_GPU="0"):
                    expected = pixels.__wrapped__(*args)
                with patch.dict(os.environ, PYMTIGER_GPU="1"):
                    actual = pixels(*args)
                    self.assertIs(actual, pixels(*args))
                self.assertFalse(gpu._failed)
                self.assertIsNotNone(gpu._gpu)
                self.assertEqual(len(expected), len(actual))
                self.assertLessEqual(max(abs(x-y) for x, y in zip(expected, actual)), 1)
