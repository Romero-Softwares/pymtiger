import sqlite3
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from exemplos.interface.exemplo_comandos import app
from pymtiger.editing import Editor
from pymtiger.native_ui import Window
from pymtiger.ui import Action, App, Page, TextArea, Toast
from pymtiger.user_state import UserState
from pymtiger.web import render
from pymtiger.x11 import xclip


class Commands(unittest.TestCase):
    def test_invalid_order_keeps_previous_toolbar_and_command_names(self):
        session = App("Teste", Page("A", actions=(Action("A", print), Action("B", print)))).session()
        for indices in [(False, True), (0, 1.0), (0, "1"), (1, 1), (1,), (1, -1)]:
            with self.subTest(indices=indices):
                session.reorder(1, 0)
                with self.assertRaises(ValueError):
                    session.reorder(*indices)
                self.assertEqual(session.toolbar, (1, 0))
                self.assertEqual([name for name, _ in session.commands()], ["a1", "a0"])

    def test_toolbar_order_and_disabled_commands_match_after_page_change(self):
        calls = []
        actions = tuple(Action(label, lambda s, v, name=label: calls.append(name))
                        for label in ("Abrir", "Salvar", "Fechar"))
        view = Window(App("Teste", Page("A", actions=actions), Page("B", actions=actions)))
        session = view.session
        session.reorder(2, 0, 1)
        view.set_enabled(actions[0], False)
        for width in (320, 840):
            view.resize(width, 500)
            keys = [key for key in view.boxes if key[0] == "a"]
            self.assertEqual(keys, [("a", 2), ("a", 0), ("a", 1)])
            for key in keys:
                x, y, w, h = view.boxes[key]
                view.activate(*view.hit_test(x + w // 2, y + h // 2))
        self.assertEqual(calls, ["Fechar", "Salvar"] * 2)
        self.assertEqual([name for name, _ in session.commands()], ["a2", "a1"])
        html = render(session, "teste")
        self.assertLess(html.index('value="a2"'), html.index('value="a0"'))
        self.assertLess(html.index('value="a0"'), html.index('value="a1"'))
        self.assertRegex(html, r'value="a0"[^>]*disabled')
        session.submit("p1", {})
        self.assertEqual(session.toolbar, (0, 1, 2))
        session.submit("p0", {})
        self.assertEqual(session.toolbar, (2, 0, 1))

    def test_commands(self):
        v = Window(app)
        s = v.session
        v.key("Tab")
        self.assertIn("Nome da estação", v.svg.decode())
        v.key("Escape")
        self.assertNotIn("Nome da estação", v.svg.decode())
        focus = v.focus
        s.state["ativo"] = True
        v.refresh()
        self.assertEqual(focus, v.focus)
        self.assertIn("Conectado", v.svg.decode())
        v.key("Ctrl+k")
        v.key("a")
        v.key("l")
        self.assertEqual(len(v.palette_rows()), 1)
        v.key("Return")
        self.assertFalse(s.state["ativo"])
        self.assertEqual(len(s.notifications), 1)
        self.assertEqual(s.toast_seconds, 5)
        html = render(s, "token")
        self.assertLess(html.index('value="a1"'), html.index('value="a0"'))
        self.assertIn("animation-delay:5s", html)
        v.key("Escape")
        self.assertFalse(s.toast)
        v.key("Ctrl+j")
        self.assertTrue(s.state["ativo"])
        v.set_enabled(s.page.actions[1], False)
        v.key("Ctrl+j")
        self.assertTrue(s.state["ativo"])
        self.assertEqual(len(s.commands()), 1)
        with self.assertRaises(ValueError):
            s.reorder(1, 1)

    def test_history(self):
        s = app.session()
        s.submit("a1", {})
        self.assertTrue(s.restore_action())
        self.assertFalse(s.state["ativo"])
        self.assertTrue(s.restore_action(redo=True))
        self.assertTrue(s.state["ativo"])
        self.assertEqual(len(s.notifications), 1)
        s.submit("a0", {})
        self.assertFalse(s.restore_action())
        for i in range(60):
            s.notify(Toast(str(i)))
        self.assertEqual(list(s.notifications), list(map(str, range(10, 60))))
        self.assertFalse(app.session().notifications)

    def test_reserved(self):
        for keys in (("Ctrl+x",), ("Ctrl+k",), ("Ctrl+j", "Ctrl+j")):
            with self.assertRaises(ValueError):
                Page("X", actions=tuple(Action(key, print, shortcut=key) for key in keys))

    def test_drag_and_failed_cut(self):
        text = "\n".join(["abcdefghij"] * 20)
        v = Window(App("X", Page("X", fields=(TextArea("t", "T", default=text),))))
        x, y, w, h = v.boxes["f", 0]
        v.pointer(x+10, y+8, (840, 660), True)
        for _ in range(7):
            v.mouse_move(x+30, y+h+8)
        self.assertGreater(v.area_start["f", 0], 0)
        v.pointer(x+30, y+h+8, (840, 660), False)
        v.key("Ctrl+a")
        v.system_copy = xclip
        with patch("pymtiger.x11.subprocess.run", side_effect=OSError):
            v.key("Ctrl+x")
        self.assertEqual(v.session.values["t"], text)
        self.assertTrue(v.session.error)

    def test_clipboard_failures_preserve_selection_and_local_copy(self):
        for key in ("Ctrl+c", "Ctrl+x", "Ctrl+v"):
            with self.subTest(key=key), patch.object(Editor, "clipboard", "anterior"):
                v = Window(App("X", Page("X", fields=(TextArea("t", "T", default="ação"),))))
                v.key("Tab")
                v.key("Ctrl+a")
                v.system_copy = v.system_paste = xclip
                with patch("pymtiger.x11.subprocess.run",
                           side_effect=subprocess.TimeoutExpired("xclip", 1)):
                    v.key(key)
                self.assertTrue(v.session.error)
                self.assertIn("área de transferência", v.session.message)
                self.assertEqual(v.session.values["t"], "ação")
                self.assertEqual((v.anchor, v.cursor), (0, 4))
                self.assertEqual(Editor.clipboard, "anterior")

    def test_empty_clipboard_preserves_selection_without_error(self):
        v = Window(App("X", Page("X", fields=(TextArea("t", "T", default="ação"),))))
        v.key("Tab")
        v.key("Ctrl+a")
        v.system_paste = lambda: ""
        v.key("Ctrl+v")
        self.assertFalse(v.session.error)
        self.assertEqual(v.session.values["t"], "ação")
        self.assertEqual((v.anchor, v.cursor), (0, 4))

    def test_rotation(self):
        web = app.wsgi(rotate_after=10)
        headers = {}
        env = {"PATH_INFO": "/", "REQUEST_METHOD": "GET"}
        with patch("pymtiger.web.monotonic", side_effect=[0, 11]):
            web(env, lambda status, fields: headers.update(fields))
            old, = web.sessions
            session = web.sessions[old][1]
            env["HTTP_COOKIE"] = headers["Set-Cookie"].split(";")[0]
            web(env, lambda status, fields: headers.update(fields))
            new, = web.sessions
            self.assertNotEqual(new, old)
            self.assertIs(session, web.sessions[new][1])
            self.assertIn(new, headers["Set-Cookie"])

    def test_process_conflict_and_recovery(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "users.db"
            db = UserState(path)
            stale = app.session(user_state=db, user="u")
            script = """
from exemplos.interface.exemplo_comandos import app
from pymtiger.user_state import UserState
import sys
s = app.session(user_state=UserState(sys.argv[1]), user='u')
s.submit('a1', {})
"""
            subprocess.run([sys.executable, "-c", script, str(path)], check=True, timeout=20)
            stale.submit("a1", {})
            self.assertTrue(stale.save_error)
            self.assertTrue(app.session(user_state=db, user="u").state["ativo"])
            conn = sqlite3.connect(path)
            conn.execute("DELETE FROM account_state")
            conn.close()
            self.assertTrue(app.session(user_state=UserState(path), user="u").state["ativo"])
