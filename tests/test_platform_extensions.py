import os
import unittest
from contextlib import ExitStack
from unittest.mock import patch

from pymtiger.atspi import snapshot
from pymtiger.drawing import Drawing
from pymtiger.gpu_frame import pixels, batch
from pymtiger.native_ui import Window
from pymtiger.ui import App, Field, Page, Switch


class PlatformExtensions(unittest.TestCase):
    def setUp(self):
        self.view = Window(App("Teste", Page("P", (Field("a", "Nome", default="privado"),
                                                   Switch("b", "Avisos", default=True)))))

    def test_accessible_state(self):
        self.view.set_focus(("f", 0))
        nodes = list(snapshot(self.view).values())
        self.assertEqual(nodes[0][0], "Nome")
        self.assertTrue(nodes[0][2] & (1 << 12))
        self.assertTrue(nodes[1][2] & (1 << 4))
        self.assertTrue(nodes[1][2] & (1 << 8))
        self.assertNotIn("privado", repr(nodes))

    @unittest.skipUnless(os.getenv("PYMTIGER_ATSPI") == "1", "Sessão AT-SPI")
    def test_atspi(self):
        import dbus
        import time
        from concurrent.futures import ThreadPoolExecutor
        from pymtiger.atspi import attach, ROOT, ACCESS, PROPS

        def query(owner):
            bus = dbus.SessionBus(private=True)
            try:
                address = bus.get_object("org.a11y.Bus", "/org/a11y/bus").GetAddress(
                    dbus_interface="org.a11y.Bus", timeout=2)
                conn = dbus.bus.BusConnection(address)
                try:
                    root = conn.get_object(owner, ROOT, introspect=False)
                    children = root.GetChildren(dbus_interface=ACCESS, timeout=2)
                    child = conn.get_object(*children[0], introspect=False)
                    return len(children), child.Get(ACCESS, "Name", dbus_interface=PROPS, timeout=2)
                finally:
                    conn.close()
            finally:
                bus.close()

        with ExitStack() as stack, ThreadPoolExecutor(1) as pool:
            update = attach(self.view, stack)
            self.view.set_focus(("f", 0))
            result = pool.submit(query, update.owner)
            while not result.done():
                update()
                time.sleep(.01)
            self.assertEqual(result.result(), (2, "Nome"))

    def test_batch(self):
        d = Drawing(64, 64, pixel_font=True)
        d.rect(0, 0, 64, 64, "#ffffff")
        d.circle(10, 10, 2, "#ff0000")
        d.polygon([(1, 2), (20, 4), (5, 30)], "#000000")
        d.bezier([(4, 8), (12, 5), (10, 20)], "#ff0000")
        d.text(10, 40, "Aa", "#00ff00")
        for size in (64, 80, 96, 128):
            ops, offsets, indices = batch(d, (0, 0, size, size), size/64)
            self.assertEqual(len(offsets), 4*((size//16)**2+1))
            self.assertTrue(ops and indices)
        d.append("<g/>")
        self.assertIsNone(batch(d, (0, 0, 64, 64)))

    @unittest.skipUnless(os.getenv("PYMTIGER_TEST_GPU") == "1", "GPU OpenCL")
    def test_gpu_frame(self):
        d = Drawing(64, 64, pixel_font=True)
        d.rect(0, 0, 64, 64, "#ffffff")
        d.circle(16, 16, 8, "#ff0000")
        d.polygon([(32, 32), (60, 32), (60, 60)], "#0000ff")
        with patch.dict(os.environ, PYMTIGER_GPU_FRAME="1"):
            for size in (64, 80, 96, 128):
                raw = pixels(d, (0, 0, size, size), size/64)
                self.assertEqual(len(raw), size*size*4)
                for x, y, color in ((16,16,"0000ffff"), (50,40,"ff0000ff"), (5,5,"ffffffff")):
                    offset = 4*((y*size//64)*size+x*size//64)
                    self.assertEqual(raw[offset:offset+4], bytes.fromhex(color))
