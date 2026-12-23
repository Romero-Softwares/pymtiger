import unittest

from pymtiger.native_ui import Window
from pymtiger.ui import Action, App, Field, Page, Slider
from pymtiger.web import render


class InteractionTests(unittest.TestCase):
    def test_queue(self):
        from exemplos.interface.exemplo_universal import app
        s = app.session()
        finish = s.page.actions[1]
        for _ in range(2):
            s.submit("a1", {})
            s.submit("d1", {})
        self.assertFalse(s.is_enabled(finish))
        s.submit("a0", {"nome": "Teste"})
        self.assertTrue(s.is_enabled(finish))

    def setUp(self):
        self.calls = []
        self.button = Action("OK", lambda state, values: self.calls.append(values))
        self.field = Field("x", "X", default="original")
        self.app = App("Demo", Page("A", (self.field,), (self.button,)))
        self.view = Window(self.app)
        self.x, self.y, _, _ = self.view.boxes["a", 0]

    def test_drag_cancel(self):
        v = self.view
        normal = v.svg
        v.mouse_move(self.x, self.y)
        self.assertEqual(v.mouse_cursor, "pointer")
        self.assertNotEqual(normal, v.svg)
        hover = v.svg
        v.pointer(self.x, self.y, None, True)
        self.assertNotEqual(hover, v.svg)
        v.pointer(-1, -1, None, False)
        self.assertFalse(self.calls)
        v.mouse_leave()
        self.assertEqual(v.mouse_cursor, "default")

    def test_disable_during_press(self):
        v = self.view
        v.pointer(self.x, self.y, None, True)
        v.set_enabled(self.button, False)
        self.assertIsNone(v.pressed)
        self.assertEqual(v.mouse_cursor, "not-allowed")
        v.pointer(self.x, self.y, None, False)
        v.key("Tab")
        v.key("Tab")
        self.assertEqual(v.focus, ("f", 0))
        v.key("Return")
        self.assertFalse(self.calls)
        self.assertTrue(self.app.session().is_enabled(self.button))
        v.set_enabled(self.button, True)
        v.key("Return")
        self.assertEqual(len(self.calls), 1)

    def test_choice_keyboard(self):
        field = Field("city", "Cidade", ("Belém", "Brasília", "Curitiba"))
        view = Window(App("Demo", Page("A", (field,))))
        view.set_focus(("f", 0))
        view.key("Return")
        from unittest.mock import patch
        with patch("pymtiger.native_ui.monotonic", return_value=10) as clock:
            view.key("B")
            self.assertEqual(view.session.values["city"], "Belém")
            view.key("r")
            self.assertEqual(view.session.values["city"], "Brasília")
            clock.return_value = 11
            view.key("b")
            self.assertEqual(view.session.values["city"], "Belém")
            view.key("b")
            self.assertEqual(view.session.values["city"], "Brasília")
        view.key("End")
        self.assertEqual(view.session.values["city"], "Curitiba")
        view.key("Home")
        self.assertEqual(view.session.values["city"], "Belém")
        view.key("Up")
        self.assertEqual(view.session.values["city"], "")

    def test_slider_keyboard_limits(self):
        slider = Slider("n", "N", minimum=-10, maximum=20, step=5)
        view = Window(App("Demo", Page("A", (slider,))))
        view.set_focus(("f", 0))
        view.key("End")
        self.assertEqual(view.session.values["n"], "20")
        view.key("Home")
        self.assertEqual(view.session.values["n"], "-10")
        view.set_enabled(slider, False)
        view.key("End")
        self.assertEqual(view.session.values["n"], "-10")

    def test_web(self):
        s = self.app.session()
        s.set_enabled(self.button, False)
        self.assertIn('value="a0" disabled', render(s, "token"))
        with self.assertRaises(ValueError):
            s.submit("a0", {})
        s.set_enabled(self.button, None)
        s.set_enabled(self.field, False)
        s.submit("a0", {"x": "alterado"})
        self.assertEqual(self.calls, [{"x": "original"}])

    def test_cursor(self):
        v = self.view
        v.mouse_move(*v.boxes["f", 0][:2])
        self.assertEqual(v.mouse_cursor, "text")
        v.set_cursor(self.field, "wait")
        self.assertEqual(v.mouse_cursor, "wait")
        self.assertIn("cursor:wait", render(v.session, "token"))
        with self.assertRaises(ValueError):
            v.set_cursor(self.field, "invalid")
