from http.client import HTTPConnection
from socket import create_connection
from threading import Thread
from unittest import TestCase

from exemplos.dados.exemplo_analytics import painel


class DashboardHTTPTests(TestCase):
    def test_idle_browser_connection_does_not_block_dashboard(self):
        with painel().server() as server:
            thread = Thread(target=server.serve_forever, args=(0.02,), daemon=True)
            thread.start()
            try:
                with create_connection(server.server_address, timeout=2):
                    client = HTTPConnection(*server.server_address, timeout=2)
                    try:
                        client.request("GET", "/")
                        with client.getresponse() as response:
                            self.assertEqual(response.status, 200)
                            self.assertIn(b"Anomalias 2", response.read())
                    finally:
                        client.close()
            finally:
                server.shutdown()
                thread.join()
