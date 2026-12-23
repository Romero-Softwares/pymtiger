import unittest

from exemplos.interface.exemplo_janela import app
from pymtiger.native_ui import Window
from pymtiger.ui import App, Bar, ButtonStyle, Column, Label, Page, Row
from pymtiger.web import render


class WindowBarsTest(unittest.TestCase):
    def test_default_depth_and_custom_colors(self):
        from pymtiger.ui import LIGHT, DARK
        for theme in (LIGHT, DARK):
            title = Bar("Local", fill="#183354", ink="#ffffff", line="#7797bc")
            status = Bar("Pronto")
            view = Window(App("A", Page("B"), theme=theme, titlebar=title, statusbar=status))
            view.refresh()
            html = render(view.session, "test")
            svg = view.svg.decode()
            for bar in (title, status):
                light, start, end, shade = bar.relief(theme)
                self.assertIn(f"linear-gradient({start},{end})", html)
                self.assertIn(light, svg)
                self.assertIn(shade, svg)
            self.assertIn("#7797bc", svg)
            self.assertIn("--divider:#7797bc", html)
        with self.assertRaises(ValueError):
            Bar("A", fill="red")

    def test_flat_status_only(self):
        view = Window(App("A", Page("B"), titlebar=Bar("Local"),
                          statusbar=Bar("Fim", fill="#123456", depth=False)))
        view.refresh()
        self.assertIn("#123456", view.svg.decode())
        html = render(view.session, "test")
        self.assertIn('background:#123456"', html)
        self.assertEqual(html.count("--shine:"), 1)

    def test_progress_and_status(self):
        view = Window(app)
        view.titlebar = True
        view.refresh()
        self.assertIn(("window", 2), view.boxes)
        for _ in range(5):
            view.activate("a", 0)
        view.refresh()
        self.assertFalse(view.enabled(("a", 0)))
        self.assertIn("Concluído", view.svg.decode())
        self.assertIn("100%", view.svg.decode())
        html = render(view.session, "test")
        self.assertIn('value="100"', html)
        self.assertIn('role="status"', html)
        self.assertIn("#075648", html)
        view.activate("a", 1)
        self.assertEqual(view.session.values["carga"], "0")

    def test_drag_and_page(self):
        view = Window(App("Teste", Page("Lista", layout=Column(
            *(Label(str(i)) for i in range(40)))), titlebar=Bar("Itens"), statusbar=Bar("Fim")))
        view.resize(400, 300)
        view.pointer(388, view.thumb_top+3, None, True)
        view.mouse_move(300, 400)
        view.pointer(300, 400, None, False)
        self.assertEqual(view.scroll, view.limit)
        self.assertGreater(view.limit, 0)
        view.pointer(388, 60, None, True)
        self.assertLess(view.scroll, view.limit)
        view.resize(400, 3000)
        self.assertEqual(view.scroll, 0)

    def test_layout(self):
        view = Window(app)
        view.resize(800, 170)
        x, y, width, height = view.boxes[("a", 0)]
        self.assertLess(y, view.bottom)
        self.assertGreater(y + height, view.bottom)
        self.assertIsNone(view.hit_test(x + 10, view.bottom + 1))
        self.assertEqual(view.hit_test(x + 10, y + 1), ("a", 0))
        row = Row(Label("a"), Label("b"), min_width=100, gap=10, weights=(2, 1))
        boxes = []
        row.arrange(0, 0, 510, boxes)
        self.assertEqual([b[3] for b in boxes], [300, 200])
        boxes.clear()
        row.arrange(0, 0, 180, boxes)
        self.assertEqual(boxes[1][1:], (0, 48, 180))
        with self.assertRaises(ValueError):
            Row(Label("a"), weights=(0,))

    def test_escape_and_validation(self):
        session = App("A", Page("B"), statusbar=Bar(lambda s: "<script>")).session()
        self.assertIn("&lt;script&gt;", render(session, "test"))
        with self.assertRaises(ValueError):
            ButtonStyle("red", "#000000", "#ffffff")
