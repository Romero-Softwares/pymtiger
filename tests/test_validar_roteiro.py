import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import validar_roteiro as v


class TestValidacao(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.raiz = Path(temp.name)
        self.arquivo = self.raiz / "ROTEIRO.md"
        texto = v.SECAO + "\n" + "".join(
            f"- [ ] item <!-- roteiro:{k} adiar -->\n  histórico\n" for k in v.CRITERIOS)
        self.original = (texto + "## Outra\n- [ ] manter\n").replace("\n", "\r\n").encode()
        self.arquivo.write_bytes(self.original)
        self.aceites = {k: dict(criterio=c, aprovado=True, registro="ensaio 42")
                        for k, c in v.CRITERIOS.items()}

    def test_aceite_incompleto(self):
        itens = v.ler_questoes(self.arquivo)
        self.assertEqual(len(v.pendencias(itens, {})), 3)
        self.aceites["1.8-layout"]["registro"] = " "
        self.aceites["2.2-automacao"]["aprovado"] = "false"
        self.assertEqual(len(v.pendencias(itens, self.aceites)), 2)

    def test_aceite_nao_se_transfere_entre_criterios(self):
        self.aceites["2.2-automacao"]["criterio"] = "outro ensaio"
        faltas = v.pendencias(v.ler_questoes(self.arquivo), self.aceites)
        self.assertEqual(len(faltas), 1)
        self.assertIn("2.2-automacao", faltas[0])

    def test_bancada_exige_sucesso_nos_tres_cenarios(self):
        resultado = v.ResultadoRegressao(io.StringIO(), True, 0)
        self.assertEqual(len(resultado.cenarios_b01), 3)
        for nome in sorted(resultado.cenarios_b01):
            with patch.object(self, "id", return_value=nome):
                resultado.addSkip(self, "ignorado")
                self.assertIn(nome, resultado.cenarios_b01)
                resultado.addSuccess(self)
        self.assertFalse(resultado.cenarios_b01)

    def test_fechamento_preserva_historico_e_idempotencia(self):
        v.fechar(self.arquivo, self.original, self.aceites, "teste")
        dados = self.arquivo.read_bytes()
        self.assertEqual(dados.count(b"ensaio 42"), 3)
        self.assertTrue(dados.endswith(b"## Outra\r\n- [ ] manter\r\n"))
        self.assertNotIn(b"adiar", dados)
        v.fechar(self.arquivo, dados, {}, "teste")
        self.assertEqual(self.arquivo.read_bytes(), dados)

    def test_edicao_concorrente(self):
        self.arquivo.write_bytes(self.original + b"novo")
        with self.assertRaises(ValueError):
            v.fechar(self.arquivo, self.original, self.aceites, "teste")
        self.assertTrue(self.arquivo.read_bytes().endswith(b"novo"))

    def test_regressao_e_modo_auditoria_preservam_roteiro_ate_aprovacao(self):
        pasta = self.raiz / ".test-env" / "roteiro"
        pasta.mkdir(parents=True)
        v.salvar(pasta / "aceites.json", self.aceites)
        resultado = v.ResultadoRegressao(io.StringIO(), True, 0)
        resultado.testsRun = 600
        resultado.failures.append(("teste", "erro"))
        with patch.object(unittest.defaultTestLoader, "discover"), \
                patch.object(unittest.TextTestRunner, "run", return_value=resultado), \
                patch("builtins.print"):
            self.assertEqual(v.validar(self.raiz, True), 1)
            self.assertEqual(self.arquivo.read_bytes(), self.original)
            resultado.failures.clear()
            self.assertEqual(v.validar(self.raiz, True), 1)
            self.assertEqual(self.arquivo.read_bytes(), self.original)
            resultado.cenarios_b01.clear()
            self.assertEqual(v.validar(self.raiz, False), 0)
            self.assertEqual(self.arquivo.read_bytes(), self.original)
            self.assertEqual(v.validar(self.raiz, True), 0)
        self.assertEqual(self.arquivo.read_bytes().count(b"ensaio 42"), 3)
