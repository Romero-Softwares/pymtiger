from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest

from exemplos.interface.exemplo_gestao import criar_app
from pymtiger.business import SQLiteStore
from pymtiger.native_ui import Window
from pymtiger.ui import App, Field
from tests.test_shared_sessions import request, token


def rows(session):
    return session.page.table.rows(session.state).rows_in_range(0, 20)


def select(session):
    session.submit(session.page.table.row_command(0, rows(session)[0]), session.values)


class StoreTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.store = SQLiteStore(Path(directory.name) / "dados" / "loja #1.db")
        with self.store.transaction() as db:
            db.execute("""CREATE TABLE pessoas(id INTEGER PRIMARY KEY AUTOINCREMENT,
                          nome TEXT UNIQUE, version INTEGER NOT NULL DEFAULT 1)""")
        self.page = self.store.record_page("Contatos", "pessoas", Field("nome", "Nome", required=True),
                                           allow_delete=True, page_size=2)
        self.app = App("CRM", self.page)
        self.name, self.search = (field.key for field in self.page.fields)

    def test_record_filter_conflict_and_confirmed_delete(self):
        a, b = self.app.session(), self.app.session()
        a.submit("a0", {})
        self.assertTrue(a.error)
        for name in ("Equipe", "100% d'água"):
            a.submit("a0", {self.name: name})
            self.assertFalse(a.error)
        a.submit("a3", {self.search: "%", self.name: "Rascunho"})
        self.assertEqual(a.values[self.name], "Rascunho")
        self.assertEqual(rows(a), [(2, "100% d'água", 1)])
        self.assertEqual(len(rows(b)), 2)
        select(a)
        select(b)
        a.submit("a0", {self.name: "50%"})
        b.submit("a0", {self.name: "Conflito"})
        self.assertTrue(b.error)
        self.assertEqual(b.values[self.name], "Conflito")
        b.submit("a2", b.values)
        b.submit("d1", {})
        self.assertIn("Outra sessão", b.dialog.message)
        self.assertEqual(rows(a), [(2, "50%", 2)])
        select(a)
        a.submit("a2", a.values)
        a.submit("d0", {})
        self.assertEqual(len(rows(a)), 1)
        a.submit("a2", a.values)
        a.submit("d1", {})
        self.assertEqual(rows(a), [])

    def test_transaction_rolls_back_on_constraint_and_business_error(self):
        for error in ("duplicate", "rule"):
            with self.assertRaises(ValueError), self.store.transaction() as db:
                self.assertEqual(db.execute("PRAGMA foreign_keys").fetchone(), (1,))
                db.execute("INSERT INTO pessoas(nome) VALUES ('A')")
                if error == "rule":
                    raise ValueError("Operação recusada")
                db.execute("INSERT INTO pessoas(nome) VALUES ('A')")
            self.assertEqual(len(self.store.rows("SELECT * FROM pessoas")), 0)

    def test_rejects_invalid_schema(self):
        for table, keys in (("pessoas; DROP TABLE pessoas", ["nome"]), ("t", ["ID"]),
                            ("t", ["version"]), ("t", ["Nome", "nome"])):
            with self.assertRaises(ValueError):
                self.store.record_page("Teste", table, *(Field(k, k) for k in keys))
        with self.assertRaises(TypeError):
            self.store.record_page("Teste", "pessoas", Field("ativo", "Ativo", checkbox=True))


class ManagementTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "gestao.db"
        self.app = criar_app(self.path)
        self.desktop = Window(self.app)
        self.s = self.desktop.session
        for index, data in ((1, ("Ana", "Ramal 23", "Negociação")), (2, ("P1", "Motor"))):
            self.desktop.activate("p", index)
            self.s.values.update((f.key, v) for f, v in zip(self.s.page.fields, data))
            self.desktop.activate("a", 0)
            self.assertFalse(self.s.error, self.s.message)
        self.desktop.activate("p", 3)
        self.lot = dict(lote="L1", maquina="Linha A", codigo="P1", quantidade="5")
        self.s.values.update(self.lot)
        self.desktop.activate("a", 0)
        self.assertFalse(self.s.error, self.s.message)
        self.order = dict(cliente="1", codigo="P1", quantidade="5")

    def balance(self):
        return rows(self.app.session())[0][-1]

    def test_desktop_production_web_sale_and_concurrent_reversal(self):
        web = criar_app(self.path).wsgi(session_db=self.path.with_name("sessoes.db"))
        status, cookie, html = request(web)
        self.assertEqual(status, "200")

        def post(command, **values):
            nonlocal html
            self.assertEqual(request(web, cookie, _token=token(html), _cmd=command, **values)[0], "303")
            status, _, html = request(web, cookie)
            self.assertEqual(status, "200")

        self.desktop.activate("p", 1)
        self.desktop.refresh()
        self.desktop.activate("r", 0)
        self.assertIn("Negociação", self.s.values.values())
        post("p4")
        post("a0", **self.order)
        self.assertIn("Pedido #1 registrado", html)
        self.assertEqual(self.balance(), 0)
        self.assertEqual(rows(self.s)[0][-2:], ("Cliente", 2))
        self.desktop.activate("a", 0)
        self.assertIn("Outra sessão", self.s.message)
        self.desktop.activate("p", 4)
        self.desktop.refresh()
        self.desktop.activate("r", 0)
        post(re.search(r'value="(row0-\w+)"', html)[1])
        self.assertIn("Estornar pedido #1?", html)
        self.desktop.activate("a", 1)
        self.assertIn("estornado", self.s.message)
        post("a1")
        self.assertIn("já estornado", html)
        self.assertEqual(self.balance(), 5)
        self.assertEqual(rows(self.s)[0][-1], "Estornado")

    def test_two_buyers_one_lot(self):
        barrier = Barrier(2)

        def buy(app):
            session = app.session()
            session.submit("p4", {})
            barrier.wait(timeout=5)
            session.submit("a0", self.order)
            return session.message

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(buy, (self.app, criar_app(self.path))))
        self.assertEqual(sum("registrado" in m for m in results), 1)
        self.assertEqual(sum("insuficiente" in m for m in results), 1)
        self.assertEqual(self.balance(), 0)
        self.s.submit("p4", {})
        self.assertEqual(len(rows(self.s)), 1)

    def test_invalid_movements_do_not_change_stock(self):
        for data in (self.lot, dict(self.lot, lote="L2", codigo="X"),
                     dict(self.lot, lote="L3", quantidade="-3")):
            self.s.submit("a0", data)
            self.assertTrue(self.s.error)
        self.assertEqual(len(rows(self.s)), 1)
        self.s.submit("p4", {})
        for data in (dict(self.order, quantidade="0"), dict(self.order, cliente="2"),
                     dict(self.order, quantidade="6"), dict(self.order, quantidade="2.1")):
            self.s.submit("a0", data)
            self.assertTrue(self.s.error)
        self.assertEqual(rows(self.s), [])
        self.assertEqual(self.balance(), 5)
