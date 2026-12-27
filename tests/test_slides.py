import os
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

    def test_single_page_stays_visible_after_interval(self):
        deck = Slides(400, 300, interval=2, clock=lambda: self.now).add(self.a)
        deck.drawing()
        self.now = 3
        frame = deck.drawing()
        self.assertEqual(frame.commands[-1].args[:2], (0, 0))
        self.assertFalse(frame.animated_slides)

    def test_reverse_keeps_both_pages_in_place(self):
        self.deck.step()
        self.now = .25
        before = self.offsets()
        self.deck.step(-1)
        self.assertEqual(self.offsets(), before[::-1])
        self.now = .5
        self.assertEqual(self.offsets(), [(0, 0)])
        self.assertEqual(self.deck.drawing().slide_wait, 2)

    def test_native_motion_override_is_local(self):
        from unittest.mock import patch

        with patch("pymtiger.native_ui.show_window") as opened:
            self.deck.show_pc(force_motion=True)
            self.assertTrue(opened.call_args.args[0].force_slide_motion)
            self.deck.show_pc()
            self.assertFalse(opened.call_args.args[0].force_slide_motion)
            self.deck.reduced_motion = True
            self.deck.show_pc(force_motion=True)
            self.assertFalse(opened.call_args.args[0].force_slide_motion)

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

    @unittest.skipUnless(os.getenv("PYMTIGER_TEST_BROWSER"), "Requer Playwright e navegador")
    def test_web_reverse_preserves_positions(self):
        from playwright.sync_api import sync_playwright
        from pymtiger.slide_web import EMBEDDED_JS, export

        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel=os.environ["PYMTIGER_TEST_BROWSER"])
            try:
                page = browser.new_page(reduced_motion="no-preference")
                self.deck.paused = True
                for vertical in (False, True):
                    self.deck.vertical = vertical
                    html = (export(self.deck, embedded=True) + f"<script>{EMBEDDED_JS}</script>"
                            if vertical else self.deck.html())
                    page.set_content(html)
                    positions = page.evaluate("""() => {
                        const svg = document.querySelector('svg');
                        const pages = [...svg.querySelectorAll('[data-slide]')];
                        const read = () => pages.map(p => {
                            const m = new DOMMatrix(getComputedStyle(p).transform);
                            return [m.e, m.f];
                        });
                        svg.slides.next();
                        for (const a of svg.getAnimations({subtree:true})) {
                            a.pause();
                            a.currentTime = 250;
                        }
                        const before = read();
                        svg.slides.previous();
                        return [before, read(), svg.slides.index];
                    }""")
                    before, after, index = positions
                    self.assertLess(before[0][int(vertical)], 0)
                    self.assertGreater(before[1][int(vertical)], 0)
                    self.assertEqual(index, 0)
                    for a, b in zip(before, after):
                        self.assertAlmostEqual(a[int(vertical)], b[int(vertical)], delta=.01)
            finally:
                browser.close()

    def test_invalid(self):
        with self.assertRaises(ValueError):
            Slides(200, 200).drawing()
        with self.assertRaises(IndexError):
            self.deck.go(-1)
        with self.assertRaises(ValueError):
            self.deck.add(self.a, (self.b, float("nan")))
