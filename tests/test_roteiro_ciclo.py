import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import roteiro_ciclo as ciclo


class TestCicloRoteiro(unittest.TestCase):
    def setUp(self):
        temporario = tempfile.TemporaryDirectory()
        self.addCleanup(temporario.cleanup)
        self.raiz = Path(temporario.name)
        self.local = self.raiz / ".test-env" / "roteiro"
        self.local.mkdir(parents=True)
        self.roteiro = self.raiz / "ROTEIRO.md"
        self.roteiro.write_text(
            f"# Projeto\n{ciclo.SECAO}\n\n"
            "- [ ] 1.7 Zoom <!-- roteiro:zoom adiar -->\n"
            "- [x] 1.7 Histórico do zoom\n"
            "- [ ] 1.7 Linux <!-- roteiro:linux -->\n  e Wayland\n"
            "### Retomada\n- [ ] 3.0 Integração <!-- roteiro:fim -->\n"
            "## Outra seção\n- [ ] Tarefa antiga\n", encoding="utf-8")
        self.chamadas = []
        espera = patch.object(ciclo.time, "sleep")
        espera.start()
        self.addCleanup(espera.stop)

    def fila(self):
        return json.loads((self.local / "ciclo.json").read_text(encoding="utf-8"))

    def rodar(self, responder):
        def simular(cli, raiz, prompt, resposta, log):
            item = prompt.splitlines()[0].split()[-1].rstrip(".")
            self.chamadas.append(item)
            self.assertIn("Objetivo exclusivo:", prompt)
            if item == "linux":
                self.assertIn("1.7 Linux e Wayland", prompt)
            return responder(item, resposta, log)

        with patch.object(ciclo, "chamar_cli", side_effect=simular):
            ciclo.executar_ciclo(self.raiz, "simulado")

    def test_economico_sem_repeticao_e_com_pausa_por_cota(self):
        ciclo.salvar(self.local / "ciclo.json", {
            k: {"estado": "aberta", "tentativas": 0, "foco": "teste local"}
            for k in ("linux", "fim")
        })

        def responder(item, resposta, log):
            if item == "linux":
                log.write("ERROR: usage limit\n")
                return 1
            return 0

        self.rodar(responder)
        self.rodar(responder)
        self.assertEqual(self.chamadas, ["linux"])
        self.assertEqual(self.fila()["fim"]["tentativas"], 0)
        (self.local / "pausa").unlink()
        self.rodar(responder)
        self.assertEqual(self.chamadas, ["linux", "fim"])
        self.assertEqual(self.fila()["fim"]["estado"], "revisar")

    def test_avanca_apesar_de_edicoes_e_nao_reinicia_o_ciclo(self):
        def parcial(item, resposta, log):
            with self.roteiro.open("a", encoding="utf-8") as arquivo:
                arquivo.write("Mais uma evidência.\n")
            return 0

        self.rodar(parcial)
        self.assertEqual(self.chamadas, ["linux"] * 3 + ["fim"] * 3)
        self.assertEqual(self.fila()["zoom"], {"estado": "adiada", "tentativas": 0})
        self.assertEqual(self.fila()["linux"]["estado"], "esgotada")
        self.assertEqual(self.fila()["fim"]["estado"], "esgotada")
        self.assertIn("Fim do ciclo", (self.local / "pausa").read_text(encoding="utf-8-sig"))
        (self.local / "pausa").unlink()
        self.rodar(parcial)
        self.assertEqual(len(self.chamadas), 6)

    def test_bloqueio_e_conclusao_avancam_de_imediato(self):
        def responder(item, resposta, log):
            if item == "linux":
                resposta.write_text("Sem hardware.\nBLOQUEADA\n", encoding="utf-8")
            else:
                texto = self.roteiro.read_text(encoding="utf-8")
                self.roteiro.write_text(texto.replace("[ ] 3.0", "[x] 3.0"), encoding="utf-8")
            return 0

        self.rodar(responder)
        self.assertEqual(self.chamadas, ["linux", "fim"])
        self.assertEqual(self.fila()["linux"]["estado"], "bloqueada")
        self.assertEqual(self.fila()["fim"]["estado"], "concluida")

    def test_interrupcao_no_terceiro_envio_e_erros_do_cli(self):
        def interromper(item, resposta, log):
            if self.fila()[item]["tentativas"] == 3:
                raise InterruptedError
            return 1

        with self.assertRaises(InterruptedError):
            self.rodar(interromper)
        self.rodar(lambda *args: 124)
        self.assertEqual(self.chamadas, ["linux"] * 3 + ["fim"] * 3)
        self.assertEqual(self.fila()["linux"]["tentativas"], 3)
        self.assertTrue((self.local / "pausa").exists())

    def test_cota_e_pausa_preservam_a_posicao(self):
        def cota(item, resposta, log):
            log.write("ERROR: You've hit your usage limit.\n")
            return 1

        self.rodar(cota)
        self.assertEqual(self.chamadas, ["linux"])
        self.assertFalse((self.local / "pausa").exists())
        (self.local / "pausa").touch()
        self.rodar(cota)
        self.assertEqual(self.chamadas, ["linux"])
        (self.local / "pausa").unlink()
        self.rodar(cota)
        self.assertEqual(self.fila()["linux"]["tentativas"], 2)
        self.assertEqual(self.fila()["fim"]["tentativas"], 0)

    def test_chamada_travada_termina_sem_perder_log(self):
        abrir = subprocess.Popen

        def travar(args, **opcoes):
            return abrir([sys.executable, "-c", "import time; time.sleep(20)"], **opcoes)

        caminho = self.local / "timeout.log"
        with patch.object(ciclo, "TEMPO_POR_CHAMADA", 0.2), \
                patch.object(subprocess, "Popen", side_effect=travar), \
                caminho.open("w", encoding="utf-16") as log:
            codigo = ciclo.chamar_cli("simulado", self.raiz, "teste", self.local / "resposta.txt", log)
        self.assertEqual(codigo, 124)
        self.assertIn("Tempo limite", caminho.read_text(encoding="utf-16"))

    def test_pausa_entre_questoes_e_retomada(self):
        def pausar(item, resposta, log):
            resposta.write_text("BLOQUEADA", encoding="utf-8")
            (self.local / "pausa").touch()
            return 0

        self.rodar(pausar)
        self.assertEqual(self.chamadas, ["linux"])
        (self.local / "pausa").unlink()
        self.rodar(pausar)
        self.assertEqual(self.chamadas, ["linux", "fim"])
