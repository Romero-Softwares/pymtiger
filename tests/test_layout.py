from io import BytesIO
import re
import unittest
from urllib.parse import urlencode

from exemplos.interface.exemplo_layout import Records, app
from pymtiger.native_ui import Window
from pymtiger.ui import Action, App, Column, DataTable, Field, Grid, Label, Page, Row, Theme
from pymtiger.web import render


def bilingual_table():
    switch = Action("English", lambda state, values: None)
    refresh = Action("Atualizar", lambda state, values: None)
    catalog = {"Lista": "List", "English": "Português", "Anterior": "Previous",
               "Próxima": "Next", "Atualizar": "Refresh",
               "Linhas {first} a {last} de {total}": "Rows {first} to {last} of {total}"}

    def toggle(session, *_):
        if session.language == "pt-BR":
            session.set_language("en", catalog)
        else:
            session.set_language("pt-BR")

    def setup(session):
        session.on(switch, "submit", toggle)

    table = DataTable(("ID",), lambda _: [(i,) for i in range(1, 6)], 2)
    return App("PyMTiger", Page("Lista", table=table, actions=(switch, refresh)), setup=setup)


class LayoutTests(unittest.TestCase):
    def test_responsive(self):
        view = Window(app)
        a, b = view.boxes["f", 0], view.boxes["f", 1]
        self.assertEqual(a[1], b[1])
        self.assertLess(a[0] + a[2], b[0])
        view.activate("f", 1)
        view.refresh()
        self.assertEqual(view.boxes["o", 0][0::2], b[0::2])
        view.resize(300, 520)
        self.assertLess(view.boxes["f", 0][1], view.boxes["f", 1][1])
        self.assertIn(app.theme.background.encode(), view.svg)

    def test_events(self):
        view = Window(app)
        s = view.session
        log = []
        field = s.page.fields[0]
        off = s.on(field, "change", lambda session, target, value: log.append(value))
        s.on(field, "focus", lambda *_: log.append("focus"))
        s.on(s.page.actions[0], "submit", lambda *_: log.append("saved"))
        view.key("Tab")
        view.key("A")
        off()
        view.key("B")
        view.key("Return")
        self.assertEqual(log, ["focus", "A", "saved"])
        self.assertEqual(s.state["name"], "AB")

    def test_virtual_table(self):
        reads = []

        class Counting(Records):
            def __getitem__(self, index):
                reads.append(index)
                return super().__getitem__(index)

        page = Page("List", actions=(Action("OK", lambda *_: None),),
                    table=DataTable(("ID",), lambda _: Counting()))
        view = Window(App("Test", page))
        self.assertTrue(0 < len(reads) <= 17)
        reads.clear()
        view.mouse_move(*view.boxes["a", 0][:2])
        self.assertEqual(reads, [])
        view.wheel(view.limit)
        self.assertEqual(reads[-1], 99999)
        self.assertLessEqual(len(reads), 17)

    def test_sized_iterable_stops_at_viewport(self):
        reads = []

        class Rows:
            def __len__(self):
                return 100000

            def __iter__(self):
                for i in range(len(self)):
                    reads.append(i)
                    yield (i,)

        page = Page("List", table=DataTable(("ID",), lambda _: Rows()))
        view = Window(App("Test", page))
        self.assertTrue(0 < len(reads) <= 17)
        self.assertGreater(view.limit, 3900000)
        reads.clear()
        view.wheel(4000)
        self.assertTrue(90 < len(reads) <= 117)

    def range_app(self, calls, count=lambda: 100000):
        class Rows:
            def __len__(self):
                return count()

            def rows_in_range(self, start, stop):
                calls.append((start, stop))
                return ((i,) for i in range(start, stop))

        return App("Test", Page("List", table=DataTable(("ID",), lambda _: Rows(), 10)))

    def test_native_range(self):
        calls = []
        view = Window(self.range_app(calls))
        self.assertEqual(calls[0][0], 0)
        calls.clear()
        view.wheel(view.limit)
        [(start, stop)] = calls
        self.assertEqual(stop, 100000)
        self.assertLessEqual(stop - start, 17)
        self.assertIn(b"99999", view.svg)

    def test_native_shrinking_range(self):
        count = 100000
        calls = []
        view = Window(self.range_app(calls, lambda: count))
        view.wheel(view.limit)
        count = 21
        calls.clear()
        view.refresh()
        self.assertEqual(view.scroll, view.limit)
        self.assertEqual(calls[-1][1], 21)
        self.assertIn(b">20</text>", view.svg)
        count = 0
        calls.clear()
        view.refresh()
        self.assertEqual(view.scroll, 0)
        self.assertEqual(calls, [])
        self.assertNotIn(b">20</text>", view.svg)

    def test_web_range(self):
        calls = []
        session = self.range_app(calls).session()
        session.offset = 90000
        html = render(session, "test")
        self.assertEqual(calls, [(90000, 90011)])
        self.assertIn("<td>90009</td>", html)
        self.assertNotIn("<td>90010</td>", html)

    def test_web_table_announces_absolute_rows_and_translated_range(self):
        calls = []
        session = self.range_app(calls).session()
        session.offset = 90000
        session.set_language("en", {
            "List": 'Items "A" & B',
            "Linhas {first} a {last} de {total}": "{total} items <{first}–{last}>",
        })
        html = render(session, "token")
        self.assertEqual(calls, [(90000, 90011)])
        self.assertIn('aria-label="Items &quot;A&quot; &amp; B"', html)
        self.assertIn('>100000 items &lt;90001–90010&gt;</div>', html)
        self.assertEqual(html.count('aria-describedby="mt-range"'), 3)
        self.assertEqual(html.count('aria-controls="mt-table"'), 2)
        self.assertIn('aria-rowcount="100001"', html)
        self.assertIn('<thead><tr aria-rowindex="1">', html)
        self.assertEqual(html.count('aria-rowindex='), 11)
        for i in range(90000, 90010):
            self.assertIn(f'<tr aria-rowindex="{i+2}"><td>{i}</td></tr>', html)

    def test_web_range_focus_after_paging_and_language_change(self):
        web = bilingual_table().wsgi()

        def request(cookie="", data=None):
            body = urlencode(data or {}).encode()
            env = {"PATH_INFO": "/", "REQUEST_METHOD": "POST" if data else "GET",
                   "HTTP_COOKIE": cookie, "CONTENT_LENGTH": str(len(body)), "wsgi.input": BytesIO(body)}
            result = []
            html = b"".join(web(env, lambda status, headers: result.extend([status, dict(headers)])))
            self.assertEqual(result[0], "303 See Other" if data else "200 OK")
            return result[1], html.decode()

        headers, html = request()
        cookie = headers["Set-Cookie"].split(";")[0]
        self.assertNotIn("autofocus", html)
        self.assertIn('<form method="post" action="./">', html)
        for command, lang, expected in (
            ("next", "pt-BR", "Linhas 3 a 4 de 5"),
            ("prev", "pt-BR", "Linhas 1 a 2 de 5"),
            ("a0", "en", "Rows 1 to 2 of 5"),
            ("next", "en", "Rows 3 to 4 of 5"),
            ("next", "en", "Rows 5 to 5 of 5"),
            ("a0", "pt-BR", "Linhas 1 a 2 de 5"),
        ):
            token = re.search('name="_token" value="([^"]+)"', html)[1]
            headers, _ = request(cookie, {"_token": token, "_cmd": command})
            self.assertEqual(headers["Location"], "/#mt-range")
            _, html = request(cookie)
            self.assertIn(f'<html lang="{lang}">', html)
            self.assertIn('<div id="mt-range" role="heading" aria-level="3" tabindex="-1">'
                          f'{expected}</div>', html)
        token = re.search('name="_token" value="([^"]+)"', html)[1]
        headers, _ = request(cookie, {"_token": token, "_cmd": "a1"})
        self.assertEqual(headers["Location"], "/")

    def test_web_table_unknown_length_reads_only_one_extra_row(self):
        reads = []

        def rows(state):
            for i in range(4):
                reads.append(i)
                yield (i,)

        session = App("Test", Page("List", table=DataTable(("ID",), rows, 2))).session()
        html = render(session, "token")
        self.assertEqual(reads, [0, 1, 2])
        self.assertIn('aria-rowcount="-1"', html)
        self.assertIn('>Linhas 1 a 2</div>', html)
        self.assertNotIn('<td>2</td>', html)
        session.submit("next", {})
        html = render(session, "token")
        self.assertIn('aria-rowcount="5"', html)
        self.assertIn('>Linhas 3 a 4 de 4</div>', html)
        self.assertIn('<tr aria-rowindex="5"><td>3</td></tr>', html)
        self.assertNotIn('name="_cmd" value="next"', html)

    def test_last_page(self):
        calls = []
        session = self.range_app(calls).session()
        session.offset = 99990
        html = render(session, "test")
        self.assertEqual(calls, [(99990, 100000)])
        self.assertIn("<td>99999</td>", html)
        self.assertNotIn('name="_cmd" value="next"', html)

    def test_shrinking_pages(self):
        calls = []
        count = 100000
        session = self.range_app(calls, lambda: count).session()
        session.offset = 99990
        render(session, "test")
        count = 21
        html = render(session, "test")
        self.assertEqual(session.offset, 20)
        self.assertIn("<td>20</td>", html)
        self.assertIn('>Linhas 21 a 21 de 21</div>', html)
        self.assertIn('<tr aria-rowindex="22"><td>20</td></tr>', html)
        count = 0
        html = render(session, "test")
        self.assertEqual(session.offset, 0)
        self.assertIn('aria-rowcount="1"', html)
        self.assertEqual(html.count('aria-rowindex='), 1)
        self.assertIn('>Nenhuma linha nesta página</div>', html)
        self.assertNotIn('name="_cmd" value="prev"', html)
        self.assertEqual(calls, [(99990, 100000), (20, 21)])

    def test_web(self):
        s = app.session()
        html = render(s, "test")
        self.assertIn("grid-template-columns", html)
        self.assertIn(app.theme.background, html)
        self.assertNotIn("Estação 101<", html)
        s.submit("next", {"nome": "<abc>"})
        html = render(s, "test")
        self.assertIn("Estação 101<", html)
        self.assertIn("&lt;abc&gt;", html)
        s.submit("prev", s.values)
        self.assertEqual(s.offset, 0)

    def test_validation(self):
        with self.assertRaises(ValueError):
            Theme(ink="red;")
        with self.assertRaises(ValueError):
            Grid((), columns=0)
        with self.assertRaises(ValueError):
            Page("X", layout=Column(Label("X"), Row(Field("x", "A"), Field("x", "B"))))
