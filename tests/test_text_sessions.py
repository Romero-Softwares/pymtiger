import ctypes as c
import unittest
from unittest.mock import patch
from io import BytesIO

from pymtiger import x11
from pymtiger.editing import Editor
from pymtiger.native_ui import Window
from pymtiger.ui import App, Field, Page


class TextSessions(unittest.TestCase):
    def setUp(self):
        self.field = Field("text", "Texto")
        self.app = App("Teste", Page("A", (self.field,)))

    def test_no_xim(self):
        class X:
            def XLookupString(self, event, buf, size, symbol, compose):
                symbol._obj.value = self.key
                buf[0] = 233
                return 1

        x = X()
        for x.key, expected in [(233, "é"), (0x01004E2D, "中"), (0x0101F42F, "🐯")]:
            self.assertEqual(x11.lookup_text(x, None, c.c_int()), expected)
        with patch.object(x11, "keysym_converter", return_value=lambda key: ord("Ж")):
            x.key = 0x06F6
            self.assertEqual(x11.lookup_text(x, None, c.c_int()), "Ж")

    def test_mouse_drag(self):
        view = Window(self.app)
        view.session.values["text"] = "ação"
        view.refresh()
        x, y, w, h = view.boxes["f", 0]
        y += h // 2
        size = view.width, view.height
        view.pointer(x+w-10, y, size, True)
        view.mouse_move(x+10, y)
        self.assertEqual((view.anchor, view.cursor), (4, 0))
        view.pointer(x+10, y, size, False)
        view.key("中")
        self.assertEqual(view.session.values["text"], "中")

    def test_selection(self):
        editor = Editor()
        editor.init_editor()
        editor.session = self.app.session()
        editor.session.values["text"] = "Ae\u0301"
        editor.cursor = 3
        copied = []
        editor.system_copy = copied.append
        editor.system_paste = lambda: "中"
        with patch.object(Editor, "clipboard", ""):
            for key in ("Left", "Ctrl+c", "Right", "Left", "Ctrl+v"):
                editor.edit(self.field, key, key == "Left", False)
                if key == "Right":
                    self.assertEqual(editor.cursor, 3)
        self.assertEqual(copied, ["e\u0301"])
        self.assertEqual(editor.session.values["text"], "A中")

    def test_multiline_reverse_drag(self):
        from pymtiger.ui import TextArea
        view = Window(App("Teste", Page("A", (TextArea("text", "Texto"),))))
        view.session.values["text"] = "ação\n🐯\nfim"
        view.refresh()
        x, y, w, _ = view.boxes["f", 0]
        size = view.width, view.height
        view.pointer(x+w-15, y+40, size, True)
        view.mouse_move(x+10, y+15)
        view.pointer(x+10, y+15, size, False)
        self.assertEqual((view.anchor, view.cursor), (6, 0))
        view.key("中")
        self.assertEqual(view.session.values["text"], "中\nfim")

    def test_sessions(self):
        web = self.app.wsgi(require_user=True, idle_timeout=10, max_sessions=2)

        def request(user, cookie="", post=False):
            result = []
            env = {"PATH_INFO": "/", "REQUEST_METHOD": "POST" if post else "GET",
                   "REMOTE_USER": user, "HTTP_COOKIE": cookie, "HTTP_REMOTE_USER": "fake",
                   "wsgi.url_scheme": "https", "wsgi.input": BytesIO(b"x=y"), "CONTENT_LENGTH": "3"}
            web(env, lambda status, headers: result.append((status, dict(headers))))
            status, headers = result[0]
            return status[:3], headers.get("Set-Cookie", "")

        with patch("pymtiger.web.monotonic", return_value=0) as clock:
            self.assertEqual(request(None)[0], "403")
            first = request("Ana")[1]
            self.assertIn("; Secure", first)
            cookie = first.split(";")[0]
            self.assertEqual(request("Bia", cookie, True)[0], "403")
            second = request("Bia", cookie)[1]
            self.assertNotEqual(first, second)
            clock.return_value = 5
            self.assertEqual(request("Ana", cookie, True)[0], "403")
            request("Caio")
            self.assertEqual(len(web.sessions), 2)
            self.assertNotIn(cookie.split("=")[1], web.sessions)
            clock.return_value = 15
            self.assertNotEqual(request("Bia", second.split(";")[0])[1], second)
            self.assertEqual(len(web.sessions), 1)

    def test_invalid_limits(self):
        with self.assertRaises(ValueError):
            self.app.wsgi(user_db="unsafe.sqlite")
        for limit in (0, -1, True, 1.5):
            with self.assertRaises(ValueError):
                self.app.wsgi(max_sessions=limit)
        with self.assertRaises(ValueError):
            App("A", Page("A"), storage="shared.json").wsgi(require_user=True)

    def test_account_state(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from pymtiger.ui import Action

        save = Action("Salvar", lambda state, values: state.update(values))
        app = App("Teste", Page("A", (self.field,), (save,)))
        with TemporaryDirectory() as folder:
            path = Path(folder) / "accounts.db"

            def visit(user):
                web = app.wsgi(require_user=True, user_db=path)
                web({"PATH_INFO": "/", "REQUEST_METHOD": "GET", "REMOTE_USER": user},
                    lambda status, headers: self.assertEqual(status, "200 OK"))
                return next(iter(web.sessions.values()))[1]

            first, stale = visit("Ana"), visit("Ana")
            first.submit("a0", {"text": "ação"})
            stale.submit("a0", {"text": "perdido"})
            self.assertTrue(stale.save_error)
            self.assertNotIn("text", visit("Bia").state)
            visit("Bia").submit("a0", {"text": "中"})
            self.assertEqual(visit("Ana").state["text"], "ação")
            self.assertEqual(visit("Bia").state["text"], "中")
            fresh = visit("Ana")
            fresh.submit("a0", {"text": "novo"})
            first.submit("a0", {"text": "antigo"})
            self.assertTrue(first.save_error)
            self.assertEqual(visit("Ana").state["text"], "novo")
