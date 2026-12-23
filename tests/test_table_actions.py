from contextlib import closing
from io import BytesIO
from pathlib import Path
import re
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from urllib.parse import urlencode

from exemplos.interface.exemplo_chamados import criar_app
from pymtiger.accessibility import announcement
from pymtiger.atspi import snapshot
from pymtiger.native_ui import Window
from pymtiger.sqlite_rows import SQLiteRows
from pymtiger.ui import Action, App, DataTable, Field, Page
from pymtiger.web import render


def select(state, values, row):
    state["selected"] = row[0]
    state["text"] = values["text"]


def table_app(rows, **kwargs):
    action = Action("Abrir", select, **kwargs)
    table = DataTable(("ID",), lambda _: rows, 2, row_action=action)
    return App("Teste", Page("Lista", fields=(Field("text", "Texto", required=True, remember=True),),
                             table=table))


class TableActionTests(unittest.TestCase):
    def test_desktop_virtual_rows_keyboard_mouse_and_accessibility(self):
        calls = []

        class Rows:
            def __len__(self):
                return 100_000

            def rows_in_range(self, start, stop):
                calls.append((start, stop))
                return ((i,) for i in range(start, stop))

        view = Window(table_app(Rows(), validate=False))
        view.wheel(view.limit)
        self.assertIn(("r", 99999), view.boxes)
        self.assertTrue(all(end - start < 25 for start, end in calls))
        calls.clear()
        x, y, _, _ = view.boxes["r", 99999]
        view.mouse_move(x + 5, y + 5)
        self.assertEqual(calls, [])
        for down in (True, False):
            view.pointer(x + 5, y + 5, 1, down)
        self.assertEqual(calls[0], (99999, 100000))
        self.assertEqual(view.session.state["selected"], 99999)
        self.assertEqual(view.scroll, 0)
        view.key("Tab")
        view.key("Tab")
        view.key("Down")
        self.assertEqual(view.focus, ("r", 1))
        self.assertEqual(announcement(view), "Abrir · Linha 2")
        self.assertIn("Abrir · Linha 2", [v[0] for v in snapshot(view).values()])
        view.key("Return")
        self.assertEqual(view.session.state["selected"], 1)

    def test_changed_or_deleted_row_is_not_executed(self):
        rows = [(1,), (2,)]
        view = Window(table_app(rows, validate=False))
        rows.reverse()
        view.activate("r", 0)
        self.assertTrue(view.session.error)
        self.assertEqual(view.session.state, {})
        rows.clear()
        view.activate("r", 1)
        self.assertIn("tabela mudou", view.session.message)
        self.assertEqual(view.session.state, {})

    def test_refresh_during_click_cancels_replaced_record(self):
        rows = [(1,), (2,)]
        view = Window(table_app(rows, validate=False))
        view.session.on(view.session.page.table.row_action, "press", lambda *_: rows.reverse())
        x, y, _, _ = view.boxes["r", 0]
        for down in (True, False):
            view.pointer(x + 5, y + 5, 1, down)
        self.assertEqual(view.session.state, {})

    def test_validation_enabled_undo_and_rejection_of_other_pages(self):
        s = table_app([(1,), (2,), (3,)], reversible=True).session()
        table = s.page.table
        first = table.row_command(0, (1,))
        for invalid in ("row-1", "row", table.row_command(2, (3,))):
            with self.assertRaises(ValueError):
                s.submit(invalid, {})
        s.set_enabled(table.row_action, False)
        with self.assertRaises(ValueError):
            s.submit(first, {})
        self.assertRegex(render(s, "token"), r'value="row0-\w+"[^>]+ disabled')
        s.set_enabled(table.row_action, True)
        s.submit(first, {})
        self.assertTrue(s.error)
        self.assertEqual(s.state, {})
        s.submit(first, {"text": "  projeto  "})
        self.assertEqual(s.state, {"selected": 1, "text": "projeto"})
        self.assertTrue(s.restore_action())
        self.assertEqual(s.state, {})

    def test_wsgi_page_and_form_token(self):
        app = table_app([(1,), (2,), ("<teste>",)], validate=False)
        web = app.wsgi()
        cookie = ""

        def request(expected, **fields):
            nonlocal cookie
            body = urlencode(fields).encode()
            env = {"PATH_INFO": "/", "REQUEST_METHOD": "POST" if fields else "GET",
                   "HTTP_COOKIE": cookie, "wsgi.input": BytesIO(body), "CONTENT_LENGTH": str(len(body))}
            result = []
            html = b"".join(web(env, lambda s, h: result.extend([s, dict(h)]))).decode()
            self.assertTrue(result[0].startswith(expected), result[0])
            if "Set-Cookie" in result[1]:
                cookie = result[1]["Set-Cookie"].split(";")[0]
            return html

        def token(html):
            return re.search(r'name="_token" value="([^"]+)"', html)[1]

        html = request("200")
        old = re.search(r'value="(row0-\w+)"', html)[1]
        request("303", _token=token(html), _cmd="next")
        html = request("200")
        self.assertIn('aria-label="Abrir · Linha 3"', html)
        self.assertIn("&lt;teste&gt;", html)
        command = re.search(r'value="(row2-\w+)"', html)[1]
        request("400", _token=token(html), _cmd=old)
        request("303", _token=token(html), _cmd=command, text="pedido")
        request("403", _token=token(html), _cmd=command)
        self.assertIn('value="pedido"', request("200"))


class TicketTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "base #1.sqlite3"
        self.app = criar_app(self.path)

    def test_sqlite_ranges_and_parameters(self):
        query = "SELECT id FROM chamados WHERE id > ? ORDER BY id;"
        rows = SQLiteRows(self.path, query, (1,))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows.rows_in_range(1, 8), [(3,)])
        self.assertEqual(rows.rows_in_range(1, 1), [])
        with self.assertRaises(ValueError):
            rows.rows_in_range(-1, 2)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("DELETE FROM chamados")
        self.assertEqual(len(SQLiteRows(self.path, query, (1,))), 0)
        self.assertEqual(len(criar_app(self.path).pages[0].table.rows({"ordem": "Recentes"})), 0)

    def test_crud_filter_and_optimistic_lock(self):
        a, b = self.app.session(), self.app.session()
        table = a.page.table
        a.submit("a0", dict(assunto="A 100%", equipe="Suporte", status="Aberto"))
        self.assertFalse(a.error)
        a.submit("a3", dict(busca="%", ordem="Assunto"))
        result = table.rows(a.state)
        self.assertEqual(len(result), 1)
        self.assertEqual(len(table.rows(b.state)), 4)
        first = table.row_command(0, result.rows_in_range(0, 1)[0])
        for s in (a, b):
            s.submit(first, s.values)
            self.assertEqual(s.values["assunto"], "A 100%")
        a.submit("a0", dict(a.values, status="Resolvido"))
        b.submit("a0", dict(b.values, assunto="Mudança concorrente"))
        self.assertTrue(b.error)
        self.assertEqual(b.values["assunto"], "Mudança concorrente")
        b.submit("a2", b.values)
        b.submit("d1", {})
        self.assertIn("Outra sessão", b.dialog.message)
        row = table.rows(a.state).rows_in_range(0, 1)[0]
        self.assertEqual(row[3:], ("Resolvido", 2))
        a.submit(table.row_command(0, row), a.values)
        a.submit("a2", a.values)
        a.submit("d0", {})
        self.assertEqual(len(table.rows(a.state)), 1)
        a.submit("a2", a.values)
        a.submit("d1", {})
        self.assertEqual(len(table.rows(a.state)), 0)
        self.assertEqual(len(table.rows(b.state)), 3)
