import sys
import unittest

from pymtiger.remote import Frame, codec
from pymtiger.remote.windows import swap_red_blue, video_dib


class VideoTests(unittest.TestCase):
    def test_incremental_colors(self):
        from pymtiger.remote.windows import _convert_pixels
        base = Frame(640, 361, bytes(range(256)) * (640 * 361 * 3 // 256) +
                     bytes(640 * 361 * 3 % 256))
        dib = video_dib(base)
        self.assertIs(video_dib(base, base, dib), dib)
        table = bytes(i & 240 for i in range(256))
        for step in (49151, 200000, 3):
            pixels = bytearray(base.rgb)
            for index in range(0, len(pixels), step):
                pixels[index] ^= 255
            pixels[-1] ^= 127
            frame = Frame(base.width, base.height, bytes(pixels))
            expected = video_dib(frame)
            self.assertEqual(video_dib(frame, base, dib), expected)
            self.assertEqual(_convert_pixels(frame.rgb, base.rgb, dib.translate(table), table),
                             expected.translate(table))

    def test_capture_reference_expires(self):
        from pymtiger.remote import RemoteSession

        class Source:
            def capture_incremental(self, reference):
                seen.append(reference)
                return Frame(1, 1, b"abc"), b"saved"

        seen = []
        session = RemoteSession(Source())
        session.request("peer")
        session.approve()
        session.snapshot()
        session.snapshot()
        session.pause()
        session.resume()
        session.snapshot()
        self.assertEqual(seen, [None, b"saved", None])
        session.close()
        self.assertIsNone(session._capture_reference)

    def test_dib_rows(self):
        for width in range(1, 9):
            frame = Frame(width, 2, bytes(range(6 * width)))
            expected = b"".join(
                b"".join(frame.rgb[i:i+3][::-1] for i in range(start, start+3*width, 3))
                + bytes(-3*width % 4)
                for start in (0, 3*width))
            self.assertEqual(video_dib(frame), expected)
            self.assertEqual(swap_red_blue(swap_red_blue(frame.rgb)), frame.rgb)

    def test_sparse_and_adjacent_runs(self):
        base = Frame(321, 300, bytes(321 * 300 * 3))
        for indices in ((0,), (31, 32, 33), (0, 32, 69, 70), range(1, 71, 2)):
            pixels = bytearray(base.rgb)
            for i in indices:
                pixels[i * codec.BLOCK] = 255
            frame = Frame(base.width, base.height, bytes(pixels))
            data = codec.encode(frame, base)
            self.assertEqual(data[:1], b"D")
            self.assertEqual(codec.decode(data, frame.width, frame.height, base), frame)

    def test_solid_last_byte(self):
        rgb = b"abc" * 10001
        self.assertEqual(codec.encode(Frame(137, 73, rgb), None), b"Cabc")
        frame = Frame(137, 73, rgb[:-1] + b"x")
        self.assertEqual(codec.decode(codec.encode(frame, None), 137, 73, None), frame)

    @unittest.skipUnless(sys.platform == "win32", "GDI")
    def test_filter_restores_mode(self):
        from pymtiger.remote.windows import filtered_scale
        from pymtiger.win32_ui import I, P, bind, gdi
        mode = bind(gdi, "GetStretchBltMode", I, P)
        dc = gdi.CreateCompatibleDC(None)
        self.assertTrue(dc)
        try:
            previous = mode(dc)
            with filtered_scale(dc):
                self.assertEqual(mode(dc), 4)
            self.assertEqual(mode(dc), previous)
        finally:
            gdi.DeleteDC(dc)
