import unittest

from pymtiger.native_ui import Window
from pymtiger.ui import App, Appearance, Button, Column, Field, Label, Link, Page, TextArea
from pymtiger.web import layout_html


class AppearanceTests(unittest.TestCase):
    def window(self, *items):
        return Window(App("Teste", Page("A", layout=Column(*items)), initial={}, page_ms=0))

    def test_field_selection_and_submit(self):
        style = Appearance(x=8, y=7, width=280, height=54, padding=16, font_size=19,
                           selection="#884499", align="right")
        field = Field("price", "Preço", default="12345", prefix="R$", suffix="/kg",
                      show_label=False, appearance=style)
        view = self.window(field, Link("Salvar", lambda state, data: state.update(data)))
        x, y, w, h = view.boxes["f", 0]
        self.assertEqual((w, h), (280, 54))
        left = x + view.input_geometry["f", 0][0][0]
        self.assertGreater(left, x+16)
        a = left + view._field_width("1", 19)
        b = left + view._field_width("1234", 19)
        view.pointer(a, y+25, None, True)
        view.mouse_move(b, y+25)
        view.pointer(b, y+25, None, False)
        self.assertEqual((view.anchor, view.cursor), (1, 4))
        copied = []
        view.system_copy = copied.append
        view.key("Ctrl+c")
        self.assertEqual(copied, ["234"])
        self.assertIn("#884499", str(view.frame.commands))
        x, y, _, _ = view.boxes["a", 0]
        for down in (True, False):
            view.pointer(x+10, y+10, None, down)
        self.assertEqual(view.session.state["price"], "12345")

    def test_layout_and_multiline(self):
        area = TextArea("doc", "Texto", default="abc\ndef\nghi", prefix=">",
                        appearance=Appearance(height=62, font_size=18))
        button = Button("Ok", appearance=Appearance(x=13, y=9, width=130, height=56))
        view = self.window(Label("Título"), area, button)
        x, y, w, h = view.boxes["f", 0]
        self.assertEqual(view.boxes["a", 0], (x+13, y+h+12+9, 130, 56))
        self.assertEqual(view.hit_test(x+14, y+h+21+55), ("a", 0))
        left = x + view.input_geometry["f", 0][0][0]
        self.assertEqual(view.text_position(("f", 0), left, y+38), 4)

    def test_web_escaping_and_hint(self):
        field = Field("query", "Busca", placeholder='a"b', prefix="<tag>", suffix="km",
                      appearance=Appearance(width=230, height=52, radius=0))
        view = self.window(field, Link("Mais", lambda state, values: None))
        html = layout_html(view.session)
        for token in ('placeholder="a&quot;b"', '&lt;tag&gt;', 'width:230px', 'height:52px',
                      'border-radius:0px', 'text-decoration:underline'):
            self.assertIn(token, html)
        self.assertEqual(view.session.values["query"], "")

    def test_example_preserves_draft_and_saves(self):
        from exemplos.interface.exemplo_personalizacao import app
        view = Window(app)
        session = view.session
        self.assertIn("0,00", view.svg.decode())
        session.submit("a1", {"price": "", "notes": "Teste"})
        self.assertFalse(session.error)
        self.assertEqual(session.values["notes"], "Teste")
        session.submit("a0", {"price": "12,50", "notes": "Teste"})
        view.refresh()
        self.assertIn("12,50", view.svg.decode())
        self.assertIn("12,50", layout_html(session))

    def test_invalid_style(self):
        for kwargs in ({"width": 0}, {"color": "red;display:none"}, {"align": "wrong"}):
            with self.assertRaises(ValueError):
                Appearance(**kwargs)
