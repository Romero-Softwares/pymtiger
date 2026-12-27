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

    def test_buffered_capture_retries_after_mapping_failure(self):
        bindings = []

        def bind(name, *signature):
            if name == "glBindBuffer":
                return lambda target, buffer: bindings.append(buffer)
            if name == "glGenBuffers":
                def generate(count, buffers):
                    buffers[0], buffers[1] = 11, 12
                return generate
            if name == "glMapBufferRange":
                return lambda *args: None
            return self.bind(name, *signature)

        cfg = dict(rows=[[0] * 16], yaw=0, pitch=0, distance=1, shadows=True)
        renderer = Renderer(bind, cfg, "vertex", "fragment")
        renderer.read = lambda w, h: self.calls["glDrawArrays"]
        self.assertEqual(renderer.capture_batch(4, 3, (0, 1, 2)), [3, 4, 5])
        self.assertEqual(bindings[-1], 0)
        self.assertEqual(self.calls["glDeleteBuffers"], 1)
        self.assertEqual(self.calls["glBufferData"], 2)

    def test_short_batch_skips_pixel_buffers(self):
        cfg = dict(rows=[[0] * 16], yaw=0, pitch=0, distance=1, shadows=True)
        renderer = Renderer(self.bind, cfg, "vertex", "fragment")
        self.assertEqual(renderer.capture_batch(3, 1, (0, 1)), [bytes(12)] * 2)
        self.assertEqual(self.calls["glGenBuffers"], 0)

    def test_stream_resumes_after_partial_read(self):
        data = ctypes.create_string_buffer(b"abcd")
        addresses = iter((ctypes.addressof(data), None))

        def bind(name, *signature):
            if name == "glMapBufferRange":
                return lambda *args: next(addresses)
            return self.bind(name, *signature)

        renderer = Renderer(bind, dict(rows=[[0] * 16]), "vertex", "fragment")
        renderer.draw = lambda w, h, phase: setattr(renderer, "phase", phase)
        renderer.read = lambda w, h: renderer.phase
        received = []
        renderer.capture_batch(1, 1, (0, 1, 2, 3), received.append)
        self.assertEqual(received, [b"abcd", 1, 2, 3])
        self.assertEqual(self.calls["glDeleteBuffers"], 1)
