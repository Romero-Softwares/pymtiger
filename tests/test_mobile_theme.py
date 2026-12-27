import unittest
from unittest.mock import Mock, call

from exemplos.mobile.temas import app
from pymtiger import Border
from pymtiger.mobile.android_ui import render
from pymtiger.native_ui import Window
from pymtiger.ui import App, Button, DARK, Field, LIGHT, Page, TextArea, Theme
from pymtiger.web import render as html


class ThemeTests(unittest.TestCase):
    def test_metrics_and_palette(self):
        self.assertEqual((LIGHT.surface, LIGHT.disabled, LIGHT.success, LIGHT.error),
                         ("#ffffff", "#dce2eb", "#08643f", "#a51632"))
        for name, value in (("field_radius", -1), ("card_radius", 65),
                            ("field_elevation", True), ("card_elevation", 25),
                            ("field_elevation", "1px"), ("accent", "red")):
            with self.subTest(name=name), self.assertRaises(ValueError):
                Theme(**{name: value})

    def test_android_state_variants(self):
        border = Border("dashed", "#334455", (1, 2, 3, 1), (1, 2, 3, 4),
                        focus=Border("rounded", "#abcdef", 2), disabled=Border("none"))
        page = Page("Página", (TextArea("memo", "Memo", border=border),
                               Field("tipo", "Tipo", ("A",), required=True)),
                    (Button("Salvar", border=border),))
        session = App("App", page, theme=DARK).session()
        session.submit("a0", {})
        view = Mock()
        render(session, view)
        view.theme.assert_called_once_with(
            DARK.background, DARK.surface, DARK.ink, DARK.muted, DARK.accent, DARK.line,
            DARK.disabled, DARK.success, DARK.error, 9, 1, 16, 3)
        for control in (view.input.return_value, view.button.return_value):
            self.assertEqual(control.border.call_args_list, [
                call("disabled", "none", "#38bdf8", 1, 1, [0]*4),
                call("focus", "rounded", "#abcdef", 1, 2, [12]*4),
                call("normal", "dashed", "#334455", 1, 3, [1, 2, 3, 4]),
            ])
            control.apply.assert_called_once_with(False)
        view.choice.return_value.apply.assert_called_once_with(True)
        view.feedback.assert_called_once_with("Preencha Tipo.", True)

    def test_error_and_theme_change_are_per_session(self):
        window = Window(app)
        session = window.session
        session.submit("a0", {})
        self.assertEqual(session.invalid_field, "nome")
        window.refresh()
        self.assertEqual(window.control_border(("f", 0)).color, DARK.error)
        self.assertIn(DARK.error.encode(), window.svg)
        page = html(session, "token")
        self.assertIn('data-field="nome" aria-invalid="true" aria-describedby="mt-feedback"', page)
        self.assertEqual(page.count('aria-invalid="true"'), 1)
        session.submit("a0", {"nome": "Ana", "tema": "Claro", "avisos": True})
        window.refresh()
        self.assertIsNone(session.invalid_field)
        self.assertEqual(session.theme.surface, LIGHT.surface)
        self.assertEqual(app.session().theme.surface, DARK.surface)
        self.assertEqual(session.values["nome"], "Ana")
        self.assertIn(LIGHT.background.encode(), window.svg)
        page = html(session, "token")
        self.assertNotIn('aria-invalid="true"', page)
        self.assertIn("box-shadow:0 2px 6px", page)
        self.assertIn("border-radius:12px", page)
        view = Mock()
        view.contentWidth.return_value = 320
        render(session, view)
        self.assertEqual(view.theme.call_args.args[:2], (LIGHT.background, LIGHT.surface))
        view.check.assert_called_once_with("avisos", "Receber avisos", True, True)

    def test_callback_error_does_not_blame_a_field(self):
        def reject(state, values):
            raise ValueError("Falha ao gravar")

        page = Page("Página", (Field("x", "X", required=True),), (Button("Salvar", reject),))
        session = App("App", page, theme=Theme(field_elevation=0, card_elevation=0)).session()
        session.submit("a0", {})
        self.assertEqual(session.invalid_field, "x")
        session.submit("a0", {"x": "OK"})
        self.assertTrue(session.error)
        self.assertIsNone(session.invalid_field)
        self.assertIn("section{border-radius:16px;box-shadow:none}", html(session, "token"))
