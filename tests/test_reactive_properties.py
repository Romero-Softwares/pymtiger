import unittest

from pymtiger.native_ui import Window
from pymtiger.ui import Action, App, Bar, DARK, LIGHT, Page
from pymtiger.web import render


class ReactivePropertyTests(unittest.TestCase):
    def test_enabled_rule_and_session_override_match_native_and_web(self):
        action = Action("Continuar", lambda *_: None,
                        enabled=lambda state: state.get("ready", False))
        view = Window(App("Teste", Page("Acesso", actions=(action,)),
                          initial={"ready": False}))
        key = ("a", 0)

        self.assertFalse(view.enabled(key))
        self.assertIn('value="a0" disabled', render(view.session, "teste"))

        view.session.state["ready"] = True
        view.refresh()
        self.assertTrue(view.enabled(key))
        self.assertNotIn('value="a0" disabled', render(view.session, "teste"))

        view.set_enabled(action, False)
        self.assertFalse(view.enabled(key))
        self.assertIn('value="a0" disabled', render(view.session, "teste"))

        view.set_enabled(action, None)
        self.assertTrue(view.enabled(key))
        self.assertNotIn('value="a0" disabled', render(view.session, "teste"))

    def test_status_bar_callback_tracks_session_state_on_both_surfaces(self):
        app = App("Teste", Page("Início"), initial={"status": "AGUARDANDO"},
                  statusbar=Bar(lambda state: state["status"]))
        view = Window(app)

        self.assertIn("AGUARDANDO", render(view.session, "teste"))
        self.assertIn(b"AGUARDANDO", view.svg)

        view.session.state["status"] = "PRONTO"
        view.refresh()
        self.assertIn("PRONTO", render(view.session, "teste"))
        self.assertIn(b"PRONTO", view.svg)
        self.assertNotIn(b"AGUARDANDO", view.svg)

    def test_web_status_bar_is_a_live_region_and_escapes_dynamic_text(self):
        app = App("Teste", Page("Início"), initial={"status": "<strong>PRONTO</strong>"},
                  statusbar=Bar(lambda state: state["status"]))
        html = render(app.session(), "teste")

        self.assertIn('role="status"', html)
        self.assertIn("&lt;strong&gt;PRONTO&lt;/strong&gt;", html)
        self.assertNotIn("<strong>PRONTO</strong>", html)

    def test_theme_switch_updates_native_svg_and_web_html(self):
        view = Window(App("Teste", Page("Início"), theme=LIGHT))
        before_svg = view.svg
        before_html = render(view.session, "teste")
        self.assertIn(LIGHT.background.encode(), before_svg)
        self.assertIn(LIGHT.background, before_html)

        view.session.theme = DARK
        view.refresh()
        after_html = render(view.session, "teste")
        self.assertIn(DARK.background.encode(), view.svg)
        self.assertIn(DARK.background, after_html)
        self.assertNotIn(LIGHT.background.encode(), view.svg)


if __name__ == "__main__":
    unittest.main()
