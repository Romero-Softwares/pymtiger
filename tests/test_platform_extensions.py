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
        from pymtiger._bus import accessibility_bus
        import time
        from concurrent.futures import ThreadPoolExecutor
        from pymtiger.atspi import attach, ROOT, ACCESS, PROPS, ACTION

        def query(owner):
            with ExitStack() as resources:
                conn = accessibility_bus(resources)
                children, = conn.call(owner, ROOT, ACCESS, "GetChildren")
                name, = conn.call(*children[0], PROPS, "Get", "ss", ACCESS, "Name")
                self.assertIn(ACTION, conn.call(*children[1], ACCESS, "GetInterfaces")[0])
                self.assertEqual(conn.call(*children[1], ACTION, "DoAction", "i", 0)[0], 1)
                return len(children), name

        with ExitStack() as stack, ThreadPoolExecutor(1) as pool:
            update = attach(self.view, stack)
            self.view.set_focus(("f", 0))
            result = pool.submit(query, update.owner)
            while not result.done():
                update()
                time.sleep(.01)
            self.assertEqual(result.result(), (2, "Nome"))
            self.assertFalse(self.view.session.values["b"])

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
