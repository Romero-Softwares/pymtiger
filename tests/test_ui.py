import re
import unittest
from io import BytesIO
from urllib.parse import urlencode

from exemplos.interface.exemplo_universal import app
from pymtiger.ui import App, Page, Action, Field


class TestUI(unittest.TestCase):
    def test_flow(self):
        s = app.session()
        s.submit("a0", {"nome": "  "})
        self.assertTrue(s.error)
        s.submit("a0", {"nome": "A", "area": "Outra"})
        self.assertTrue(s.error)
        s.submit("a0", {"nome": " A ", "area": "Pessoal", "alta": True})
        self.assertEqual(s.page.table.rows(s.state)[-1], ("A", "Pessoal", "Alta"))
        self.assertEqual(len(app.session().state["tarefas"]), 2)
        s.submit("d0", {})
        s.submit("a1", {})
        self.assertEqual(s.state["historico"], [])
        s.submit("d1", {})
        s.submit("p1", {})
        self.assertEqual(s.page.table.rows(s.state)[0][0], "Revisar proposta")

    def test_dialog_transaction(self):
        from pymtiger.ui import Dialog, MessageBox

        def ask(state, values):
            state["items"].append(values["x"])
            return Dialog("Salvar?", values["x"], on_confirm=confirm)

        def confirm(state, values):
            return MessageBox("OK", values["x"], "success")

        session = App("Teste", Page("A", (Field("x", "X"),), (Action("Salvar", ask),)),
                      initial={"items": []}).session()
        session.submit("a0", {"x": "teste"})
        session.submit("d0", {})
        self.assertEqual(session.state["items"], [])
        self.assertEqual(session.values["x"], "teste")
        session.submit("a0", session.values)
        session.submit("d1", {})
        self.assertEqual(session.state["items"], ["teste"])
        self.assertIsInstance(session.dialog, MessageBox)
        session.submit("d0", {})
        self.assertIsNone(session.dialog)

    def test_window_icons(self):
        from pymtiger.icons import ICON_NAMES, window_pixels
        for icon in ICON_NAMES:
            pixels = window_pixels(icon, "#123456")
            self.assertEqual(len(pixels), 4096)
            self.assertIn(bytes.fromhex("ffffffff"), pixels)
        with self.assertRaises(ValueError):
            App("Teste", Page("A"), icon="unknown")

    def test_rollback(self):
        def reject(state, values):
            state["items"].append(1)
            raise ValueError("Inválido")

        s = App("Teste", Page("A", (Field("x", "X"),), (Action("OK", reject),)),
                initial={"items": []}).session()
        s.submit("a0", {"x": "valor"})
        self.assertEqual(s.state["items"], [])
        self.assertEqual(s.values["x"], "valor")
        self.assertEqual(s.message, "Inválido")

    def test_web(self):
        web = app.wsgi()

        def request(cookie="", data=None):
            body = urlencode(data or {}).encode()
            env = dict(PATH_INFO="/", REQUEST_METHOD="POST" if data else "GET",
                       HTTP_COOKIE=cookie, CONTENT_LENGTH=str(len(body)))
            env["wsgi.input"] = BytesIO(body)
            result = []
            html = b"".join(web(env, lambda status, headers: result.extend([status, dict(headers)])))
            return *result, html.decode()

        status, headers, html = request()
        self.assertEqual(status, "200 OK")
        cookie = headers["Set-Cookie"].split(";")[0]
        token = re.search('name="_token" value="([^"]+)"', html)[1]
        post = dict(_token=token, _cmd="a0", nome="<b>novo</b>", area="Pessoal")
        self.assertEqual(request("", post)[0], "403 Forbidden")
        self.assertEqual(request(cookie, post)[0], "303 See Other")
        self.assertEqual(request(cookie, post)[0], "403 Forbidden")
        page = request(cookie)[2]
        self.assertIn("&lt;b&gt;novo&lt;/b&gt;", page)
        self.assertNotIn("<b>novo</b>", page)
        self.assertNotIn("novo", request()[2])
        self.assertIn('<main inert', page)
        self.assertIn('role="dialog"', page)
        token = re.search('name="_token" value="([^"]+)"', page)[1]
        self.assertEqual(request(cookie, dict(_token=token, _cmd="p1"))[0], "400 Bad Request")
        self.assertEqual(request(cookie, dict(_token=token, _cmd="d0"))[0], "303 See Other")
        self.assertNotIn('role="dialog"', request(cookie)[2])

    def test_desktop(self):
        from pymtiger.native_ui import Window
        window = Window(app)

        def click(kind, index):
            x, y, w, h = window.boxes[kind, index]
            for down in (True, False):
                window.pointer(x+w//2, y+h//2, None, down)

        click("a", 0)
        self.assertTrue(window.session.error)
        click("f", 0)
        for char in "Téste!":
            window.key(char)
        window.key("BackSpace")
        click("f", 1)
        click("o", 2)
        click("f", 2)
        click("a", 0)
        self.assertEqual(window.session.state["tarefas"][-1],
                         {"nome": "Téste", "area": "Pessoal", "alta": True})
        click("a", 1)
        self.assertFalse(window.session.state["historico"])
        click("d", 0)
        click("a", 1)
        window.key("Escape")
        self.assertFalse(window.session.state["historico"])
        click("a", 1)
        window.key("Tab")
        window.key("Return")
        self.assertIn("1 concluída".encode(), window.svg)
        click("p", 1)
        self.assertEqual(len(window.session.state["historico"]), 1)
        self.assertIn(b"Revisar proposta", window.svg)
        window.key("Tab")
        window.key("Return")
        self.assertEqual(window.session.index, 0)
        window.resize(360, 320)
        window.key("Next")
        self.assertGreater(window.scroll, 0)
