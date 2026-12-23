from http.client import HTTPConnection
from re import findall
from threading import Thread
from unittest import TestCase

from exemplos.automacao.exemplo_motor import criar_painel


class TestMotor(TestCase):
    def test_interacao_sem_recarga(self):
        painel = criar_painel()
        with painel.server() as servidor:
            thread = Thread(target=servidor.serve_forever, daemon=True)
            thread.start()
            cliente = HTTPConnection(*servidor.server_address, timeout=3)
            try:
                def pagina():
                    cliente.request("GET", "/")
                    resposta = cliente.getresponse()
                    self.assertEqual(resposta.status, 200)
                    return resposta.read().decode()

                html = pagina()
                cliente.request("GET", "/favicon.ico")
                icone = cliente.getresponse()
                self.assertEqual(icone.status, 200)
                self.assertEqual(icone.getheader("Content-Type"), "image/x-icon")
                self.assertTrue(icone.read().startswith(b"\x00\x00\x01\x00"))
                self.assertNotIn('http-equiv="refresh"', html)
                acoes = dict(findall(r'<button formaction="([^"]+)">([^<]+)</button>', html))
                destinos = {nome: rota for rota, nome in acoes.items()}
                for nome, estado in (("Atenção", "Atenção"), ("Alarme", "Alarme"),
                                     ("Perder sinal", "Sem dados"), ("Carga normal", "Normal")):
                    cliente.request("POST", destinos[nome])
                    resposta = cliente.getresponse()
                    self.assertEqual(resposta.status, 303)
                    self.assertEqual(resposta.getheader("Location"), "/")
                    resposta.read()
                    self.assertIn(f"Simulação por etapas • {estado}", pagina())
            finally:
                cliente.close()
                servidor.shutdown()
                thread.join()
