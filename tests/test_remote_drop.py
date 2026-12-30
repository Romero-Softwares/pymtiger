import sys
import unittest


@unittest.skipUnless(sys.platform == "win32", "Windows")
class DropTests(unittest.TestCase):
    def test_explorer_payload(self):
        import ctypes as c
        import struct
        from pymtiger.win32_ui import _dropped_files, bind, P, w
        allocate = bind(c.WinDLL("kernel32"), "GlobalAlloc", P, w.UINT, c.c_size_t)
        for names in (["ação.txt"], ["um.txt", "dois.txt"]):
            data = struct.pack("<IiiII", 20, 0, 0, 0, 1)
            data += ("\0".join(names) + "\0\0").encode("utf-16-le")
            handle = allocate(0, len(data))
            self.assertTrue(handle)
            c.memmove(handle, data, len(data))
            self.assertEqual(_dropped_files(handle), names if len(names) == 1 else [])
