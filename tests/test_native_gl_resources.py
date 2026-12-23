import ctypes
import unittest
from collections import Counter

from pymtiger.native_gl import Renderer


class NativeResources(unittest.TestCase):
    def setUp(self):
        self.calls = Counter()

    def bind(self, name, *signature):
        def invoke(*args):
            self.calls[name] += 1
            if name in ("glGetIntegerv", "glGetShaderiv", "glGetProgramiv"):
                ctypes.cast(args[-1], ctypes.POINTER(ctypes.c_int))[0] = 64
            return 0 if name == "glGetError" else 1
        return invoke

    def test_resize_and_preview_reuse_scene(self):
        cfg = dict(rows=[[0] * 16], yaw=0, pitch=0, distance=1, shadows=True)
        renderer = Renderer(self.bind, cfg, "vertex", "fragment")
        for i in range(10):
            cfg["yaw"] += .1
            renderer.draw(320 + i, 240, i, preview=bool(i % 2))
        self.assertEqual(self.calls["glDrawArrays"], 10)
        self.assertEqual(self.calls["glCompileShader"], 2)
        for name in ("glCreateProgram", "glLinkProgram", "glGenTextures", "glTexImage2D"):
            self.assertEqual(self.calls[name], 1, name)

    def test_oversized_scene_fails_before_allocation(self):
        with self.assertRaisesRegex(RuntimeError, "textura"):
            Renderer(self.bind, dict(rows=[[0] * 16] * 65), "", "")
        self.assertEqual(self.calls["glCreateProgram"], 0)
        self.assertEqual(self.calls["glGenTextures"], 0)
