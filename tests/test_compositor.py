import os
import unittest
from unittest.mock import patch

from pymtiger import opencl_shadow as gpu
from pymtiger.compositor import _cached_cpu, blend
from pymtiger.gradient import strip
from pymtiger.shadow import pixels


class CompositorTests(unittest.TestCase):
    @patch.dict(os.environ, PYMTIGER_GPU="0")
    def test_cpu_cache_tracks_background_source_and_geometry(self):
        _cached_cpu.cache_clear()
        self.addCleanup(_cached_cpu.cache_clear)
        source = bytearray.fromhex("20000080") * (65 * 64)

        def draw(background=0, opacity=255, x=0, radius=0):
            buf = bytearray([background, 0, 0, 255]) * (64 * 64)
            blend(buf, (64, 64), (x, 0, x+65, 64), source, (65, 64), opacity, radius)
            return buf

        first = draw()
        first[0] = 0
        self.assertEqual(draw()[0], 32)
        self.assertEqual(_cached_cpu.cache_info().hits, 1)
        self.assertEqual(draw(background=255)[0], 159)
        self.assertEqual(draw(opacity=128)[0], 16)
        self.assertEqual(draw(radius=8)[0], 0)
        source[0] = 64
        self.assertEqual(draw()[0], 64)
        self.assertEqual(draw(x=-1)[0], 32)

    @patch.dict(os.environ, PYMTIGER_GPU="0")
    def test_large_source_bypasses_cache_even_when_clipped(self):
        before = _cached_cpu.cache_info()
        blend(bytearray(64*64*4), (64, 64), (0, 0, 512, 512),
              bytes(512*512*4), (512, 512))
        self.assertEqual(_cached_cpu.cache_info(), before)

    def test_order_and_global_alpha(self):
        buf = bytearray.fromhex("0000ff00")
        blend(buf, (1, 1), (0, 0, 1, 1), bytes.fromhex("80000080"), (1, 1), 128)
        self.assertEqual(buf, bytes.fromhex("4000bfff"))
        blend(buf, (1, 1), (0, 0, 1, 1), bytes.fromhex("00800080"), (1, 1))
        self.assertEqual(buf, bytes.fromhex("20805fff"))

    def scene(self, enabled):
        buf = bytearray(range(256)) * 128
        layers = [
            (strip(47, "#ff0000", "#123456", .1, .9), (47, 1), 0),
            (strip(31, "#004466", "#ff00ff", 1, 0), (1, 31), 0),
            (pixels(55, 33, 11, 3, "#754422"), (73, 51), 0),
            (bytes.fromhex("ff8822ff"), (1, 1), 30),
        ]
        with patch.dict(os.environ, PYMTIGER_GPU=enabled):
            for src, size, radius in layers:
                blend(buf, (128, 64), (-5, -3, 123, 67), src, size, 171, radius)
        return buf

    def test_fallback(self):
        with patch.object(gpu, "render", return_value=None) as render:
            self.assertEqual(self.scene("1"), self.scene("0"))
            self.assertEqual(render.call_count, 4)

    @unittest.skipUnless(os.getenv("PYMTIGER_TEST_GPU") == "1", "Requer GPU OpenCL")
    def test_opencl(self):
        with patch.object(gpu, "render", wraps=gpu.render) as render:
            self.assertTrue(self.scene("1") == self.scene("0"))
            self.assertEqual(render.call_count, 4)
            self.assertFalse(gpu._failed)
