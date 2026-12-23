from http.client import HTTPConnection
from re import search
from threading import Thread
from unittest import TestCase
from unittest.mock import Mock

from exemplos.interface.exemplo_controles import criar_painel
from pymtiger import Dashboard, Toggle
from pymtiger.desktop import Desktop


class TestControls(TestCase):
    def test_changes(self):
        events = []
        control = Toggle(events.append, checked=True)
        control.set_checked(True)
        control()
        control.set_checked(False)
        control.set_checked(True)
        self.assertEqual(events, [False, True])

    def test_desktop(self):
        board = Dashboard("Teste")
        label = "Simulador" * 10
        control = board.toggle(label)
        view = Desktop(board)
        self.assertIn(b"Desligado", view.svg)
        view.key("Tab")
        view.key("space")
        self.assertTrue(control.checked)
        self.assertIn(b"Ligado", view.svg)
        x, y, width = view.buttons[label]
        size = view.width * 2, view.height * 2
        for down in (True, False):
            view.pointer((x + width - 20) * 2, (y + 10) * 2, size, down)
        self.assertFalse(control.checked)
        self.assertEqual(view.buttons[label], (x, y, width))

    def test_cancelled_refresh(self):
        with Dashboard("Teste").server() as server:
            handler = server.RequestHandlerClass
            for error in (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
                with self.subTest(error=error):
                    request = Mock(path="/", close_connection=False)
                    request.wfile.write.side_effect = error
                    handler.do_GET(request)
                    request.wfile.write.assert_called_once()
                    self.assertTrue(request.close_connection)

    def test_http(self):
        board = Dashboard("Teste")
        control = board.toggle("A & B")
        with board.server() as server:
            thread = Thread(target=server.serve_forever, args=(0.02,), daemon=True)
            thread.start()
            client = HTTPConnection(*server.server_address, timeout=3)
            try:
                client.request("GET", "/")
                page = client.getresponse().read().decode()
                self.assertIn('aria-pressed="false">A &amp; B', page)
                client.request("POST", search('formaction="([^"]+)"', page)[1])
                response = client.getresponse()
                self.assertEqual(response.status, 303)
                response.read()
                client.request("GET", "/")
                self.assertIn(b'aria-pressed="true"', client.getresponse().read())
                self.assertTrue(control.checked)
            finally:
                client.close()
                server.shutdown()
                thread.join()

    def test_pause(self):
        board, tick = criar_painel()
        sensor = board.widgets[0].signal
        board.actions["Simulador"]()
        tick()
        self.assertEqual(list(sensor.history), [45])
        self.assertIn("Pausa", board.status)
        board.actions["Simulador"]()
        tick()
        self.assertEqual(list(sensor.history), [45, 56])
