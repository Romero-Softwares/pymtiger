import unittest

from pymtiger import PropertyEditor, Tooltip
from pymtiger.native_ui import Window
from pymtiger.ui import Action, App, Column, Label, Page
from pymtiger.web import render


class TooltipTests(unittest.TestCase):
    def setUp(self):
        self.tip = Tooltip("Ajuda", background="#123456", color="#ffeedd",
                           border="#abcdef", font_size=16, padding=6, radius=4,
                           max_width=210)
        self.action = Action("Salvar", lambda s, v: None, tooltip=self.tip)
        self.window = Window(App("Teste", Page("A", actions=(self.action,))))
        self.window.session.set_language("en", {"Ajuda": "Save changes\nCtrl+S"})

    def test_native_focus_translation_and_escape(self):
        w = self.window
        w.set_focus(("a", 0))
        w.refresh()
        for part in ("Save changes", "Ctrl+S", "#123456", "#ffeedd", "#abcdef"):
            self.assertIn(part, w.svg.decode())
        w.key("Escape")
        w.refresh()
        self.assertNotIn("Save changes", w.svg.decode())

    def test_web_style_and_escaping(self):
        s = self.window.session
        s.set_language("en", {"Ajuda": 'Save "<script>"'})
        html = render(s, "token")
        self.assertIn('data-tip="Save &quot;&lt;script&gt;&quot;"', html)
        self.assertIn('border:1px solid #abcdef', html)
        self.assertIn('font-size:16px;padding:6px;border-radius:4px', html)
        self.assertNotIn('title="Save ', html)

    def test_editor_preserves_style_and_plain_text(self):
        changed = PropertyEditor(self.action).update(tooltip="Nova")
        self.assertEqual(changed.tooltip.text, "Nova")
        self.assertEqual(changed.tooltip.background, self.tip.background)
        self.assertEqual(self.action.tooltip.text, "Ajuda")
        plain = Action("Sair", lambda s, v: None, tooltip="Fechar")
        self.assertIn('title="Fechar"', render(Window(App("A", Page("B", actions=(plain,)))).session, "t"))

    def test_label_hover_and_leave(self):
        label = Label("Nome", tooltip=self.tip)
        w = Window(App("Teste", Page("A", layout=Column(label))))
        x, y, _, _ = next(iter(w.label_tips))
        w.mouse_move(x + 1, y + 1)
        self.assertIn("Ajuda", w.svg.decode())
        w.key("Escape")
        self.assertNotIn("Ajuda", w.svg.decode())
        w.mouse_move(0, 0)
        w.mouse_move(x + 2, y + 2)
        self.assertIn("Ajuda", w.svg.decode())
        w.mouse_leave()
        self.assertNotIn("Ajuda", w.svg.decode())
        self.assertIn('data-tip="Ajuda"', render(w.session, "t"))

    def test_validation(self):
        for attrs in (dict(background="red"), dict(border="#fffffe;display:none"),
                      dict(font_size=True), dict(padding=-1), dict(max_width=5)):
            with self.subTest(attrs=attrs), self.assertRaises(ValueError):
                Tooltip("Ajuda", **attrs)
