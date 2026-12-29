import socket
import unittest
import zlib

from pymtiger.remote import Frame, RemoteHost
from pymtiger.remote import codec
from pymtiger.remote.transport import Channel


class CodecTests(unittest.TestCase):
    def setUp(self):
        self.frame = Frame(101, 100, bytes(range(100)) * 303)

    def test_modes(self):
        base = self.frame
        for rgb, mode in (
            (base.rgb, b"="),
            (b"abc" * 10100, b"C"),
            (b"x" + base.rgb[1:-1] + b"y", b"D"),
            (base.rgb[::-1], b"Z"),
        ):
            frame = Frame(101, 100, rgb)
            data = codec.encode(frame, base)
            self.assertEqual(data[:1], mode)
            self.assertEqual(codec.decode(data, 101, 100, base), frame)

    def test_noise(self):
        from random import Random
        frame = Frame(400, 300, Random(42).randbytes(360000))
        data = codec.encode(frame, None)
        self.assertEqual(data[:1], b"R")
        self.assertEqual(codec.decode(data, 400, 300, None), frame)

    def test_invalid(self):
        mask = bytes([1]) + bytes(7)
        for data in (b"?", b"Rxy", b"Cxy", b"=x", b"D", b"D" + bytes([2])*8,
                     b"D" + mask + zlib.compress(bytes(4097)),
                     b"D" + mask + zlib.compress(bytes(4095)),
                     b"Z" + zlib.compress(self.frame.rgb) + b"x"):
            with self.assertRaises(ValueError):
                codec.decode(data, 101, 100, self.frame)
        with self.assertRaises(ValueError):
            codec.decode(b"=", 101, 100, None)

    def test_reference_and_legacy(self):
        for enabled in (False, True):
            a, b = socket.socketpair()
            with a, b:
                sender = Channel(a, blocks=enabled)
                receiver = Channel(b, blocks=enabled)
                last = None
                for epoch, frame in (("a", self.frame), ("a", self.frame),
                                     ("b", self.frame), ("b", None), ("b", self.frame)):
                    fields = ["view", epoch, False, None, 101 if frame else 0, 100 if frame else 0]
                    sender.send(2, fields, frame)
                    _, result = receiver.receive(2)
                    self.assertEqual(result, frame)
                    if frame and last:
                        self.assertEqual(result is last, enabled and epoch == "a")
                    if not frame:
                        self.assertIsNone(receiver.reference)
                        self.assertIsNone(sender.reference)
                    last = result

    def test_fps(self):
        for fps in (0, True, 61, 1.5):
            with self.assertRaises(ValueError):
                RemoteHost(None, "", None, None, None, fps=fps)
