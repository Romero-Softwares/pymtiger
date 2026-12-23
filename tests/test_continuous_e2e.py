import csv
from contextlib import closing, contextmanager
from http.client import HTTPConnection
from io import StringIO
from pathlib import Path
import re
from threading import Thread
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import urlencode
from xml.etree import ElementTree as ET
import unittest
from wsgiref.simple_server import make_server

from pymtiger import (Dashboard, DataStream, Heatmap, Inbox, LivePlot, Metric,
                      Sample, SampleArchive, Signal, Telemetry)
from pymtiger.designer import LayoutDesigner
from pymtiger.property_editor import PropertyEditor
from pymtiger.scene import Scene3D
from pymtiger.ui import Action, App, Column, DisplayText, Field, Grid, Page, Row
from pymtiger.web import Web


class ContinuousExecutionE2ETests(unittest.TestCase):
    def test_pending_station_survives_sqlite_reopen_without_translating_values(self):
        from exemplos.interface.exemplo_idiomas import app
        from pymtiger.native_ui import Window
        from tests.test_shared_sessions import request, token

        window = Window(app)
        window.key("Ctrl+j")
        window.session.values["estacao"] = "Cancelar"
        window.activate("a", 1)
        window.refresh()
        self.assertIn(">Use this station?<", window.svg.decode())
        window.key("Return")
        window.key("Ctrl+j")
        self.assertEqual(window.session.state["confirmada"], "A-12")
        self.assertEqual(window.session.values["estacao"], "Cancelar")
        window.key("Ctrl+j")
        window.activate("a", 1)
        window.refresh()
        window.key("Tab")
        window.key("Return")
        self.assertEqual(window.session.state["confirmada"], "Cancelar")

        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "sessions.db"
            def reopen():
                return app.wsgi(session_db=path)

            _, cookie, page = request(reopen())

            def post(cmd, **fields):
                nonlocal page
                status, _, _ = request(reopen(), cookie, _cmd=cmd, _token=token(page), **fields)
                self.assertEqual(status, "303")
                status, _, page = request(reopen(), cookie)
                self.assertEqual(status, "200")
                self.assertIn('lang="en"', page)

            post("a0", estacao="Cancelar")
            self.assertIn('value="Cancelar"', page)
            self.assertIn("<td>A-12</td>", page)
            post("a1", estacao=" ")
            self.assertIn(">Station is required.</p>", page)
            for command, station in (("d0", "A-12"), ("d1", "Cancelar")):
                post("a1", estacao="Cancelar")
                self.assertIn("Use this station?</h2>", page)
                self.assertIn(">Cancelar</div>", page)
                self.assertIn(">Cancel</button>", page)
                self.assertIn(">Confirm</button>", page)
                self.assertIn("<td>A-12</td>", page)
                post(command)
                self.assertNotIn('role="dialog"', page)
                self.assertIn(f"<td>{station}</td>", page)

    def test_language_switch_is_local_and_survives_reopening_web_session(self):
        from exemplos.interface.exemplo_idiomas import app
        from pymtiger.native_ui import Window

        window = Window(app)
        window.session.values["estacao"] = "Estação"
        window.key("Ctrl+j")
        self.assertIn(">Stations<", window.svg.decode())
        self.assertIn(">Estação<", window.svg.decode())
        self.assertIn(">A-12<", window.svg.decode())
        window.key("Ctrl+j")
        self.assertIn(">Estações<", window.svg.decode())

        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "sessions.db"
            with make_server("127.0.0.1", 0, app.wsgi(session_db=path)) as server:
                def request(cookie="", data=None):
                    headers = {"Cookie": cookie}
                    if data is not None:
                        headers["Content-Type"] = "application/x-www-form-urlencoded"
                    client = HTTPConnection(*server.server_address, timeout=3)
                    try:
                        client.request("POST" if data else "GET", "/",
                                       urlencode(data) if data else None, headers)
                        response = client.getresponse()
                        self.assertEqual(response.status, 303 if data else 200)
                        sid = response.getheader("Set-Cookie", "").split(";")[0]
                        return sid, response.read().decode()
                    finally:
                        client.close()

                def submit(cookie, body, command="a0"):
                    token = re.search(r'name="_token" value="([^"]+)"', body).group(1)
                    request(cookie, {"_token": token, "_cmd": command, "estacao": "Estação"})

                thread = Thread(target=server.serve_forever, kwargs={"poll_interval": .02}, daemon=True)
                thread.start()
                try:
                    first, page = request()
                    second, _ = request()
                    self.assertNotEqual(first, second)
                    submit(first, page)
                    server.set_app(app.wsgi(session_db=path))
                    _, english = request(first)
                    self.assertIn('value="Estação"', english)
                    self.assertIn("<td>A-12</td>", english)
                    submit(first, english, "a1")
                    _, dialog = request(first)
                    self.assertIn("Use this station?</h2>", dialog)
                    submit(first, dialog, "d1")
                    _, english = request(first)
                    _, original = request(second)
                    self.assertIn('lang="en"', english)
                    self.assertIn("<th>Station</th><th>Reading</th>", english)
                    self.assertIn("<td>Estação</td>", english)
                    self.assertIn(">Português</button>", english)
                    self.assertIn('lang="pt-BR"', original)
                    self.assertIn("<td>A-12</td>", original)
                    submit(first, english)
                    _, restored = request(first)
                    self.assertIn('lang="pt-BR"', restored)
                    self.assertIn("<th>Estação</th>", restored)
                    self.assertIn("<td>Estação</td>", restored)
                finally:
                    server.shutdown()
                    thread.join(timeout=2)

    @contextmanager
    def _dashboard_http(self, board, tick):
        def request(method="GET", path="/"):
            if method == "GET":
                clock.return_value += 1
            with closing(HTTPConnection(*server.server_address, timeout=2)) as client:
                client.request(method, path)
                response = client.getresponse()
                self.assertEqual(response.status, 303 if method == "POST" else 200)
                if method == "POST":
                    self.assertEqual(response.getheader("Location"), "/")
                return response.read().decode("utf-8")

        # Advance the dashboard's one-second refresh gate deterministically.
        with patch("pymtiger.dashboard.monotonic", return_value=0) as clock:
            with board.server(tick) as server:
                thread = Thread(target=server.serve_forever,
                                kwargs={"poll_interval": .02}, daemon=True)
                thread.start()
                try:
                    yield request
                finally:
                    server.shutdown()
                    thread.join(timeout=2)

    def _dashboard_pages(self, board, tick, count=4):
        with self._dashboard_http(board, tick) as request:
            return [request() for _ in range(count)]

    def test_http_alarm_survives_failed_collection_and_archive_retry(self):
        plot = LivePlot("Histórico", "V", 0, 10, capacity=8)
        signal = Telemetry("Entrada", "V", 0, 10, alarm=8, clock=lambda: 3, plot=plot)
        inbox = Inbox(signal)
        sources = {"a": inbox}
        board = Dashboard("Coleta", Metric(signal))
        board.button("Reconhecer", signal.acknowledge)
        alarm = Sample(1, 9, "a")
        bad = Sample(2, 10, "a", "bad")
        recovery = Sample(3, 4, "a")

        with TemporaryDirectory() as tmp, self._dashboard_http(board, inbox.drain) as request:
            path = Path(tmp) / "history.sqlite3"
            with SampleArchive(path) as archive:
                self.assertEqual(archive.collect([alarm], sources), 1)
                page = request()
                self.assertIn("Entrada • 9,0 V • Alarme", page)
                action = re.search(r'formaction="([^"]+)"[^>]*>Reconhecer</button>', page)
                self.assertIsNotNone(action)
                request("POST", action.group(1))
                self.assertTrue(signal.acknowledged)
                before = inbox.stats()
                with self.assertRaises(KeyError):
                    archive.collect([bad, Sample(3, 4, "desconhecida")], sources)

            with SampleArchive(path) as archive:
                self.assertEqual(list(archive.read("a")), [alarm])
                self.assertEqual(archive.collect([alarm], sources), 0)
                self.assertIn("Entrada • 9,0 V • Alarme", request())
                self.assertEqual(inbox.stats(), before)
                self.assertTrue(signal.acknowledged)
                self.assertEqual(archive.collect([bad], sources), 1)
                self.assertIn("Entrada • — V • Sem dados", request())
                self.assertFalse(signal.acknowledged)
                self.assertEqual(archive.collect([bad, recovery], sources), 1)
                self.assertIn("Entrada • 4,0 V • Normal", request())
                self.assertEqual(list(archive.read("a")), [alarm, bad, recovery])

        self.assertEqual([(e.after, e.acknowledged) for e in signal.events], [
            ("Alarme", False), ("Alarme", True), ("Sem dados", False), ("Normal", False),
        ])
        self.assertEqual(inbox.stats().accepted, 3)
        self.assertEqual(inbox.stats().rejected, 0)
        self.assertEqual(plot.csv().splitlines()[1:], ["0,9.0", "1,", "2,4.0"])

    def test_reopen_and_compare_overloaded_channels_without_moving_live_alarms(self):
        queues = {name: Inbox(Telemetry(name, "V", 0, 10, alarm=8, clock=lambda: 10),
                              capacity=2) for name in ("a", "b")}
        samples = [
            Sample(1, 3, "a"), Sample(1, 1, "b"), Sample(2, 0, "a"),
            Sample(3, 4, "b"), Sample(4, 9, "a", "bad"), Sample(4, 6, "b"),
            Sample(6, 5, "a"), Sample(7, 7, "b", "uncertain"),
            Sample(8, 2, "a"), Sample(8, 3, "b"), Sample(10, 9, "a"),
        ]

        def live_state():
            return [(q.stats(), q.signal.latest, q.signal.state, q.signal.acknowledged,
                     tuple(q.signal.events)) for q in queues.values()]

        a = LivePlot("Entrada", "V", 0, 10, capacity=8)
        channels = {"a": a, "b": LivePlot("Saída", "V", 0, 10, capacity=8, view=a.view)}
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "archive.sqlite3"
            with SampleArchive(path) as archive:
                self.assertEqual(archive.collect(samples, queues), 11)
            self.assertEqual([q.dropped for q in queues.values()], [4, 3])
            self.assertEqual([q.drain() for q in queues.values()], [2, 2])
            self.assertTrue(queues["a"].signal.acknowledge())
            before = live_state()
            stamps = []
            with SampleArchive(path) as archive:
                for stamp, row in archive.read_aligned(channels):
                    stamps.append(stamp)
                    for name, sample in row.items():
                        value = sample.value if sample and sample.quality == "good" else None
                        channels[name].push(value)
        self.assertEqual(stamps, [1, 2, 3, 4, 6, 7, 8, 10])
        a.focus_samples(8)
        a.view.zoom(2, center=4)
        a.view.probe(3)
        self.assertEqual(a.view.cursor_readings(channels.values()), (("gap", None), ("value", 6)))
        self.assertEqual(LivePlot.table_csv(channels, shared_view=True).splitlines(),
                         ["index,a,b", "2,,4.0", "3,,6.0", "4,5.0,", "5,,"])
        a.view.pan(2)
        a.view.probe(6)
        self.assertEqual(LivePlot.table_csv(channels).splitlines(),
                         ["index,a,b", "4,5.0,", "5,,", "6,2.0,3.0", "7,9.0,"])
        page, = self._dashboard_pages(Dashboard("Arquivo", *channels.values()), lambda: None, 1)
        self.assertEqual(page.count(">#6</text>"), 2)
        self.assertEqual(live_state(), before)

    def test_expiry_and_reconnect_reach_http_heatmap_and_csv(self):
        plot = LivePlot("Histórico", "V", 0, 10, capacity=4)
        now = 0
        signal = Telemetry("Entrada", "V", 0, 10, plot=plot, ttl=2,
                           alarm=8, clock=lambda: now)
        queue = Inbox(signal)
        heatmap = Heatmap(plot, 2, 2)
        board = Dashboard("Telemetria", Metric(signal), heatmap)

        def tick():
            nonlocal now
            now += 1
            if now == 1:
                queue.put(Sample(now, 9))
            elif now == 4:
                queue.put(Sample(now, 10, quality="bad"))
            elif now == 5:
                queue.put(Sample(now, 4))
            queue.drain()

        pages = self._dashboard_pages(board, tick, count=5)
        for body in pages[:2]:
            self.assertIn("Entrada • 9,0 V • Alarme", body)
        for body in pages[2:4]:
            self.assertIn("Entrada • — V • Sem dados", body)
            self.assertNotIn("9,0 V", body)
        self.assertIn("Entrada • 4,0 V • Normal", pages[4])
        self.assertEqual(heatmap.matrix(), ((9.0, None), (None, 4.0)))
        self.assertEqual(heatmap.csv().splitlines()[1:], ["0,9.0,", "1,,4.0"])
        self.assertEqual(plot.csv().splitlines()[1:], ["0,9.0", "1,", "2,", "3,4.0"])
        self.assertEqual([e.after for e in signal.events], ["Alarme", "Sem dados", "Normal"])

    def test_dashboard_http_refresh_tracks_incremental_heatmap_with_gap(self):
        signal = Signal("Campo", "V", 0, 10, capacity=4)
        signal.push(0)
        heatmap = Heatmap(signal, 2, 2)
        board = Dashboard("Telemetria", heatmap)
        updates = iter((None, 10, 4, 7))
        first, second, third, fourth = self._dashboard_pages(board, lambda: signal.push(next(updates)))
        self.assertIn("1/4 amostras", first)
        self.assertIn("2/4 amostras", second)
        self.assertIn(heatmap.low_color, second)
        self.assertIn(heatmap.high_color, second)
        self.assertIn("3/4 amostras", third)
        self.assertIn("3/4 amostras", fourth)
        self.assertIn(heatmap.high_color, fourth)
        self.assertEqual(heatmap.matrix(), ((None, 10.0), (4.0, 7.0)))

    def test_dashboard_http_refresh_tracks_rolling_liveplot_heatmap(self):
        plot = LivePlot("Campo", "V", 0, 10, capacity=8)
        plot.push(0)
        heatmap = Heatmap(plot, 2, 3)
        board = Dashboard("Telemetria", heatmap)
        stream = DataStream(capacity=8, max_per_frame=2).start()
        stream.push_many((1, 2, None, 4, 5, 6, 7, 8))

        def tick():
            plot.extend(stream.drain())

        pages = self._dashboard_pages(board, tick)
        self.assertEqual(len(pages), 4)
        self.assertIn("3/6 amostras", pages[0])
        self.assertIn("4/6 amostras", pages[1])
        self.assertIn("5/6 amostras", pages[2])
        self.assertIn("5/6 amostras", pages[-1])
        self.assertEqual(heatmap.matrix(), ((None, 4.0, 5.0), (6.0, 7.0, 8.0)))
        stats = stream.stats()
        self.assertEqual((stats.received, stats.delivered, stats.dropped,
                          stats.pending), (8, 8, 0, 0))
        self.assertNotIn(heatmap.low_color, pages[-1])
        matrix_csv = list(csv.reader(StringIO(heatmap.csv())))
        self.assertEqual(matrix_csv[1], ["0", "", "4.0", "5.0"])
        self.assertEqual(matrix_csv[2], ["1", "6.0", "7.0", "8.0"])
        mesh = heatmap.mesh()
        self.assertEqual(len(mesh.faces), 1)
        scene = Scene3D("Superfície HTTP")
        scene.add(mesh)
        svg = ET.fromstring(Dashboard("Superfície HTTP", scene).svg())
        self.assertEqual(len(svg.findall(".//{*}polygon")), 1)

    def test_property_state_survives_local_web_server_restart(self):
        component = DisplayText("Valor", size=32)
        editor = PropertyEditor(component)
        size_field = next(field for field in editor.form_fields("inspector")
                          if field.key == "inspector_size")
        applied = []

        def apply(state, values):
            updated = editor.update_from(
                {"inspector_size": values["inspector_size"]}, prefix="inspector")
            state["size"] = updated.size
            applied.append(updated.size)
            return "Propriedade atualizada"

        app = App("Editor persistente", Page(
            "Propriedades", fields=(size_field,),
            summary=lambda state: f"Tamanho {state['size']}",
            actions=(Action("Aplicar", apply),),
        ), initial={"size": 32})

        with TemporaryDirectory() as tmp:
            database = Path(tmp)/"sessions.sqlite3"

            def start_server():
                server = make_server("127.0.0.1", 0,
                                     Web(app, session_db=database))
                thread = Thread(target=server.serve_forever,
                                kwargs={"poll_interval": .02}, daemon=True)
                thread.start()
                return server, thread

            server, thread = start_server()
            client = HTTPConnection(*server.server_address, timeout=2)
            try:
                client.request("GET", "/")
                response = client.getresponse()
                page = response.read().decode("utf-8")
                cookie = response.getheader("Set-Cookie").split(";", 1)[0]
                token = re.search(r'name="_token" value="([^"]+)"', page)
                self.assertIsNotNone(token)
                body = urlencode({"_token": token.group(1), "_cmd": "a0",
                                  "inspector_size": "48"})
                client.request("POST", "/", body=body, headers={
                    "Content-Type": "application/x-www-form-urlencoded",
                    "Cookie": cookie,
                })
                response = client.getresponse()
                self.assertEqual(response.status, 303)
                response.read()

                client.request("GET", "/", headers={"Cookie": cookie})
                response = client.getresponse()
                self.assertEqual(response.status, 200)
                updated_page = response.read().decode("utf-8")
                updated_token = re.search(r'name="_token" value="([^"]+)"', updated_page)
                self.assertIsNotNone(updated_token)

                invalid_body = urlencode({"_token": updated_token.group(1),
                                          "_cmd": "a0", "inspector_size": "9"})
                client.request("POST", "/", body=invalid_body, headers={
                    "Content-Type": "application/x-www-form-urlencoded",
                    "Cookie": cookie,
                })
                response = client.getresponse()
                self.assertEqual(response.status, 303)
                response.read()
            finally:
                client.close()
                server.shutdown()
                thread.join(timeout=2)
                server.server_close()

            server, thread = start_server()
            client = HTTPConnection(*server.server_address, timeout=2)
            try:
                client.request("GET", "/", headers={"Cookie": cookie})
                response = client.getresponse()
                self.assertEqual(response.status, 200)
                restored_page = response.read().decode("utf-8")

                restored_token = re.search(r'name="_token" value="([^"]+)"',
                                           restored_page)
                self.assertIsNotNone(restored_token)
                recovery_body = urlencode({"_token": restored_token.group(1),
                                           "_cmd": "a0", "inspector_size": "64"})
                client.request("POST", "/", body=recovery_body, headers={
                    "Content-Type": "application/x-www-form-urlencoded",
                    "Cookie": cookie,
                })
                response = client.getresponse()
                self.assertEqual(response.status, 303)
                response.read()

                client.request("GET", "/", headers={"Cookie": cookie})
                response = client.getresponse()
                self.assertEqual(response.status, 200)
                recovered_page = response.read().decode("utf-8")
            finally:
                client.close()
                server.shutdown()
                thread.join(timeout=2)
                server.server_close()

        self.assertEqual(applied, [48, 64])
        self.assertEqual(component.size, 32)
        self.assertIn("Tamanho 48", restored_page)
        self.assertIn("size deve estar entre 10 e 240", restored_page)
        self.assertIn("Tamanho 64", recovered_page)
        self.assertNotIn("size deve estar entre 10 e 240", recovered_page)

    def test_property_form_updates_value_through_local_http_session(self):
        component = DisplayText("Valor", size=32)
        editor = PropertyEditor(component)
        size_field = next(field for field in editor.form_fields("inspector")
                          if field.key == "inspector_size")
        applied = []

        def apply(state, values):
            updated = editor.update_from(
                {"inspector_size": values["inspector_size"]}, prefix="inspector")
            state["size"] = updated.size
            applied.append(updated.size)
            return "Propriedade atualizada"

        app = App("Editor", Page(
            "Propriedades", fields=(size_field,),
            summary=lambda state: f"Tamanho {state['size']}",
            actions=(Action("Aplicar", apply),),
        ), initial={"size": 32})
        server = make_server("127.0.0.1", 0, Web(app))
        thread = Thread(target=server.serve_forever,
                        kwargs={"poll_interval": .02}, daemon=True)
        thread.start()
        client = HTTPConnection(*server.server_address, timeout=2)
        try:
            client.request("GET", "/")
            response = client.getresponse()
            self.assertEqual(response.status, 200)
            page = response.read().decode("utf-8")
            cookie = response.getheader("Set-Cookie").split(";", 1)[0]
            token = re.search(r'name="_token" value="([^"]+)"', page)
            self.assertIsNotNone(token)

            body = urlencode({"_token": token.group(1), "_cmd": "a0",
                              "inspector_size": "48"})
            client.request("POST", "/", body=body, headers={
                "Content-Type": "application/x-www-form-urlencoded",
                "Cookie": cookie,
            })
            response = client.getresponse()
            self.assertEqual(response.status, 303)
            response.read()

            client.request("GET", "/", headers={"Cookie": cookie})
            response = client.getresponse()
            self.assertEqual(response.status, 200)
            updated_page = response.read().decode("utf-8")

            stale_body = urlencode({"_token": token.group(1), "_cmd": "a0",
                                    "inspector_size": "64"})
            client.request("POST", "/", body=stale_body, headers={
                "Content-Type": "application/x-www-form-urlencoded",
                "Cookie": cookie,
            })
            response = client.getresponse()
            self.assertEqual(response.status, 403)
            response.read()

            client.request("GET", "/", headers={"Cookie": cookie})
            response = client.getresponse()
            self.assertEqual(response.status, 200)
            after_stale_post = response.read().decode("utf-8")
        finally:
            client.close()
            server.shutdown()
            thread.join(timeout=2)
            server.server_close()

        self.assertEqual(applied, [48])
        self.assertEqual(component.size, 32)
        self.assertIn("Tamanho 48", updated_page)
        self.assertIn("Tamanho 48", after_stale_post)

    def test_invalid_property_submission_keeps_last_valid_server_state(self):
        component = DisplayText("Valor", size=32)
        editor = PropertyEditor(component)
        size_field = next(field for field in editor.form_fields("inspector")
                          if field.key == "inspector_size")
        applied = []

        def apply(state, values):
            updated = editor.update_from(
                {"inspector_size": values["inspector_size"]}, prefix="inspector")
            state["size"] = updated.size
            applied.append(updated.size)
            return "Propriedade atualizada"

        app = App("Editor", Page(
            "Propriedades", fields=(size_field,),
            summary=lambda state: f"Tamanho {state['size']}",
            actions=(Action("Aplicar", apply),),
        ), initial={"size": 32})
        server = make_server("127.0.0.1", 0, Web(app))
        thread = Thread(target=server.serve_forever,
                        kwargs={"poll_interval": .02}, daemon=True)
        thread.start()
        client = HTTPConnection(*server.server_address, timeout=2)
        try:
            client.request("GET", "/")
            response = client.getresponse()
            page = response.read().decode("utf-8")
            cookie = response.getheader("Set-Cookie").split(";", 1)[0]
            token = re.search(r'name="_token" value="([^"]+)"', page)
            self.assertIsNotNone(token)

            body = urlencode({"_token": token.group(1), "_cmd": "a0",
                              "inspector_size": "9"})
            client.request("POST", "/", body=body, headers={
                "Content-Type": "application/x-www-form-urlencoded",
                "Cookie": cookie,
            })
            response = client.getresponse()
            self.assertEqual(response.status, 303)
            response.read()

            client.request("GET", "/", headers={"Cookie": cookie})
            response = client.getresponse()
            self.assertEqual(response.status, 200)
            page_after_error = response.read().decode("utf-8")
        finally:
            client.close()
            server.shutdown()
            thread.join(timeout=2)
            server.server_close()

        self.assertEqual(applied, [])
        self.assertEqual(component.size, 32)
        self.assertIn("Tamanho 32", page_after_error)
        self.assertIn("size deve estar entre 10 e 240", page_after_error)

    def test_property_edit_flows_through_layout_to_native_and_web_previews(self):
        original = Field("value", "Valor")
        edited = PropertyEditor(original).update(label="Temperatura")
        designer = LayoutDesigner(Grid((edited, Field("state", "Estado")), columns=2))

        native = designer.preview("Painel")
        web = designer.html("Painel")

        self.assertEqual(original.label, "Valor")
        self.assertIn(b"Temperatura", native.svg)
        self.assertIn("Temperatura", web)
        self.assertIn(b"Estado", native.svg)
        self.assertIn("Estado", web)

    def _layout_over_http(self, current):
        server = make_server("127.0.0.1", 0, Web(App("Designer", current.page("Prévia"))))
        thread = Thread(target=server.serve_forever,
                        kwargs={"poll_interval": .02}, daemon=True)
        thread.start()
        client = HTTPConnection(*server.server_address, timeout=2)
        try:
            client.request("GET", "/")
            response = client.getresponse()
            body = response.read().decode("utf-8")
        finally:
            client.close()
            server.shutdown()
            thread.join(timeout=2)
            server.server_close()

        self.assertEqual(response.status, 200)
        return body

    def test_reapplied_layout_branch_is_served_over_local_http(self):
        original = LayoutDesigner(Grid((Field("name", "Antes"),), columns=1))
        changed = original.replace(0, Field("name", "Depois"))
        body = self._layout_over_http(changed.undo().redo())
        self.assertIn("Depois", body)
        self.assertNotIn("Antes", body)

    def test_docked_fields_after_redo_in_native_web_and_http(self):
        first, second = Field("a", "Entrada"), Field("b", "Pressão")
        target = Field("c", "Saída")
        designer = LayoutDesigner(Column(Row(first, second), target))
        docked = designer.drag(500, (300, 10), (10, 75), side="right")
        restored = docked.undo()
        current = restored.redo()
        self.assertEqual(restored.page("Teste").fields, (first, second, target))
        self.assertEqual(current.page("Teste").fields, (first, target, second))
        window = current.preview()
        for text in (window.svg.decode("utf-8"), current.html(), self._layout_over_http(current)):
            self.assertLess(text.index("Entrada"), text.index("Saída"))
            self.assertLess(text.index("Saída"), text.index("Pressão"))
        for width, same_row in ((840, True), (320, False)):
            window.resize(width, 500)
            labels = {item.text: int(item.attrib["y"]) for item in ET.fromstring(window.svg)
                      .iterfind(".//{*}text") if item.text in ("Saída", "Pressão")}
            self.assertEqual(labels["Saída"] == labels["Pressão"], same_row)

    def test_dragged_layout_order_in_native_web_and_http_after_redo(self):
        row = Row(Field("a", "Entrada"), Field("b", "Pressão"), Field("c", "Saída"),
                  weights=(2, 4, 6))
        original = LayoutDesigner(Column(row, Field("d", "Reserva")))
        moved = original.drag(400, (10, 10), (10, 72))
        restored = moved.undo()
        current = restored.redo()

        def check_order(text, names):
            positions = [text.index(name) for name in names]
            self.assertEqual(positions, sorted(positions))

        check_order(restored.html(), ["Entrada", "Pressão", "Saída", "Reserva"])
        expected = ["Pressão", "Saída", "Entrada", "Reserva"]
        for text in (current.preview().svg.decode("utf-8"), current.html(),
                     self._layout_over_http(current)):
            check_order(text, expected)
        self.assertEqual(current.layout.children[0].weights, (4, 6, 2))

    def test_signal_to_heatmap_csv_and_3d_svg_keeps_the_same_gap(self):
        signal = Signal("Campo", "V", 0, 10, capacity=9)
        for value in (None, 5, 5, 5, 5, 5, 5, 5, 5):
            signal.push(value)

        heatmap = Heatmap(signal, 3, 3)
        rows = list(csv.reader(StringIO(heatmap.csv())))
        mesh = heatmap.mesh()
        scene = Scene3D("Superfície")
        scene.add(mesh)
        svg = ET.fromstring(Dashboard("Telemetria", scene).svg())

        self.assertEqual(heatmap.matrix(), (
            (None, 5.0, 5.0),
            (5.0, 5.0, 5.0),
            (5.0, 5.0, 5.0),
        ))
        self.assertEqual(rows[1], ["0", "", "5.0", "5.0"])
        self.assertEqual(len(mesh.faces), 3)
        self.assertEqual(len(svg.findall(".//{*}polygon")), len(mesh.faces))

    def test_replayed_session_flows_into_heatmap_and_surface_svg(self):
        source_a = LivePlot("A", "V", 0, 20, capacity=32)
        source_b = LivePlot("B", "V", 0, 120, capacity=32, view=source_a.view)
        source_a.extend([None if index == 12 else index for index in range(20)])
        source_b.extend([100 + index for index in range(20)])
        session = LivePlot.session_csv([source_a, source_b], index_offset=800)

        restored_a = LivePlot("A", "V", 0, 20, capacity=16)
        restored_b = LivePlot("B", "V", 0, 120, capacity=16,
                              view=restored_a.view)
        batches = list(LivePlot.replay_session([
            (restored_a, StringIO(session[0])),
            (restored_b, StringIO(session[1])),
        ], batch_size=7))
        restored_a.view.probe(12)
        retained_session = LivePlot.session_csv(
            [restored_a, restored_b], index_offset=800)
        heatmap = Heatmap(restored_a, 4, 3)
        matrix_csv = list(csv.reader(StringIO(heatmap.csv())))
        mesh = heatmap.mesh()
        scene = Scene3D("Reprodução")
        scene.add(mesh)
        svg = ET.fromstring(Dashboard("Sessão", scene).svg())

        self.assertEqual(batches, [(800, 0, 7), (807, 7, 7), (814, 14, 6)])
        self.assertEqual(restored_a.view.cursor, 12)
        self.assertEqual((restored_a.sample(12), restored_b.sample(12)), (None, 112.0))
        self.assertEqual(list(LivePlot.read_csv(StringIO(retained_session[0]))),
                         list(LivePlot.read_csv(StringIO(session[0])))[4:])
        self.assertEqual(heatmap.matrix(), (
            (8.0, 9.0, 10.0),
            (11.0, None, 13.0),
            (14.0, 15.0, 16.0),
            (17.0, 18.0, 19.0),
        ))
        self.assertEqual(matrix_csv[2], ["1", "11.0", "", "13.0"])
        self.assertEqual(len(mesh.faces), 2)
        self.assertEqual(len(svg.findall(".//{*}polygon")), 2)


if __name__ == "__main__":
    unittest.main()
