import unittest
import sys
from xml.etree import ElementTree

from pymtiger import Dashboard, Drawing, Gauge, Signal, Slides, Tank
from pymtiger.slide_window import SlideWindow


class SlideTests(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "win32", "GDI exige Windows")
    def test_gdi(self):
        from exemplos.interface.exemplo_slides import apresentacao
        from pymtiger.win32_ui import I, P, c, draw_region, gdi

        slides = apresentacao()
        slides.clock = lambda: self.now
        view = SlideWindow(slides, "Teste")
        w, h = slides.width, slides.height
        dc = gdi.CreateCompatibleDC(None)
        header = (I * 10)(40, w, -h, (32 << 16) | 1)
        bits = P()
        bitmap = gdi.CreateDIBSection(dc, header, 0, c.byref(bits), None, 0)
        old = gdi.SelectObject(dc, bitmap)
        try:
            frames = set()
            for index in range(3):
                slides.go(index)
                for _ in range(2):
                    self.now += slides.duration/2
                    view.refresh()
                    draw_region(dc, view.frame, (0, 0, w, h))
                    gdi.GdiFlush()
                    frames.add(c.string_at(bits, w*h*4))
            self.assertGreaterEqual(len(frames), 5)
        finally:
            gdi.SelectObject(dc, old)
            gdi.DeleteObject(bitmap)
            gdi.DeleteDC(dc)

    def setUp(self):
        self.now = 0
        self.a = Drawing(400, 300)
        self.a.text(0, 20, "A", "#ffffff")
        self.b = Drawing(400, 300)
        self.b.text(0, 20, "B", "#ffffff")
        self.deck = Slides(400, 300, duration=1, interval=2, clock=lambda: self.now)
        self.deck.add(self.a).add(self.b)

    def offsets(self):
        return [c.args[:2] for c in self.deck.drawing().commands if c.operation == "group"]

    def test_motion(self):
        self.deck.step()
        self.now = .25
        self.assertEqual(self.offsets(), [(-62, 0), (338, 0)])
        self.now = 1
        self.assertEqual(self.offsets(), [(0, 0)])
        self.now = 3
        self.offsets()
        self.assertEqual(self.deck.index, 0)
        self.deck.vertical = True
        self.now = 3.5
        self.assertEqual(self.offsets(), [(0, -150), (0, 150)])

    def test_native(self):
        window = SlideWindow(self.deck, "Teste")
        window.key("Left")
        self.assertEqual(self.deck.index, 1)
        window.mouse_move(2, 3)
        window.key(" ")
        self.now = 10
        window.expire()
        self.assertEqual(self.deck.index, 1)
        window.pointer(350, 35, None, True)
        self.assertEqual(self.deck.index, 0)

    def test_live(self):
        self.deck.replace(0, lambda: self.b, (self.a, 20))
        frame = self.deck.drawing((400, 0))
        self.assertEqual(frame.commands[-1].args[:2], (20, -20))
        self.b.text(0, 10, "live", "#ffffff")
        self.assertIn("live", str(self.deck.drawing().commands))
        self.deck.reduced_motion = True
        self.now = 10
        self.assertEqual(self.offsets(), [(0, 0), (0, 0)])
        self.deck.step()
        self.assertEqual(len(self.offsets()), 1)

    def test_dashboard(self):
        signal = Signal("Carga", "%", 0, 100)
        signal.push(57)
        self.deck.replace(0, Dashboard("Sala", Gauge(signal), Tank(signal)))
        view = SlideWindow(self.deck, "Painel")
        ops = {cmd.operation for cmd in view.frame.commands}
        self.assertFalse(ops.intersection({"title", "arc", "gradient_rect", "group"}))
        self.assertIn("smooth_gradient", ops)
        ElementTree.fromstring(self.deck.svg())

    def test_export(self):
        self.a.gradient(0, 0, 400, 300, "#ffffff", "#000000", steps=None)
        self.deck.replace(1, self.a)
        root = ElementTree.fromstring(self.deck.svg())
        ids = [e.get("id") for e in root.iter() if "id" in e.attrib]
        self.assertEqual(len(set(ids)), 2)
        self.assertIn("&lt;x&gt;", self.deck.html("<x>"))

    def test_invalid(self):
        with self.assertRaises(ValueError):
            Slides(200, 200).drawing()
        with self.assertRaises(IndexError):
            self.deck.go(-1)
        with self.assertRaises(ValueError):
            self.deck.add(self.a, (self.b, float("nan")))
