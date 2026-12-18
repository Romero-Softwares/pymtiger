import sys
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

from pymtiger.desktop import Desktop

from bancada import Bancada


class TestBancada(unittest.TestCase):
    def setUp(self):
        self.b = Bancada()
        self.desktop = Desktop(self.b)

    def clicar(self, nome):
        x, y, largura = self.desktop.buttons[nome]
        for pressionado in (True, False):
            self.desktop.pointer(x + largura/2, y + 19, (self.desktop.width, self.desktop.height), pressionado)

    @unittest.skipUnless(sys.platform == "win32", "Moldura nativa do Windows")
    def test_controles_visiveis_por_dpi(self):
        from pymtiger.win32_ui import window_size, mouse_point
        self.assertEqual(len(self.desktop.buttons), 5)
        for dpi in (96, 120, 144, 192):
            w, h = self.desktop.width, self.desktop.height
            outer = window_size(w, h, dpi)
            self.assertGreater(outer[0], w*dpi/96)
            self.assertGreater(outer[1], h*dpi/96)
            for name, (x, y, width) in self.desktop.buttons.items():
                self.assertLessEqual(x + width, w)
                self.assertLessEqual(y + 38, h)
                packed = round((x+width/2)*dpi/96) | round((y+19)*dpi/96) << 16
                self.desktop.pointer(*mouse_point(packed, dpi), (w, h), True)
                self.assertEqual(self.desktop.pressed, name)

    @unittest.skipUnless(sys.platform == "win32", "Cache da janela nativa")
    def test_amostra_preserva_fundo_e_atualiza_graficos(self):
        from app import JanelaBancada

        janela = JanelaBancada(self.b, None)

        def quadro():
            janela.refresh()
            frame = janela.frame
            fundo = frame.commands[:frame.dynamic_start]
            from pymtiger.win32_ui import batches
            ops = batches(frame.commands, frame.dynamic_start, len(frame.commands))
            barras = [c for c in ops if c.operation == "segments"
                      and len(c.args[0]) == 120]
            self.assertEqual(len(barras), 3)
            self.assertTrue(any(c.operation == "overlay" for c in fundo))
            self.assertEqual(sum(c.operation == "smooth_gradient" for c in fundo), 6)
            self.assertEqual(sum(c.operation == "shadow" and c.args[1] < 408
                                 for c in fundo), 6)
            return fundo, barras

        fundo, barras = quadro()
        self.b.tick()
        novo_fundo, novas_barras = quadro()
        self.assertEqual(fundo, novo_fundo)
        self.assertNotEqual(barras, novas_barras)

    def test_rotor_entre_amostras(self):
        with patch("bancada.monotonic", return_value=10) as relogio:
            b = Bancada()
            inicial = b.svg()
            relogio.return_value = 10.016
            self.assertNotEqual(inicial, b.svg())
            self.assertAlmostEqual(b.fase, b.rpm.value * .016 / 20)
            b.pausar()
            fase = b.fase
            relogio.return_value = 15
            b.pausar()
            self.assertEqual(b.fase, fase)
            relogio.return_value = 15.032
            b.animar()
            self.assertAlmostEqual(b.fase, 3 * fase)
            self.assertEqual(b.tempo, 0)

    def test_acabamento_e_sinalizacao(self):
        from pymtiger.effects import Glow, Metal, Shimmer

        for nome in self.desktop.buttons:
            brilho, metal, reflexo = self.b.button_effects[nome]
            self.assertIsInstance(brilho, Glow)
            self.assertIsInstance(metal, Metal)
            self.assertIsInstance(reflexo, Shimmer)
            self.assertGreater(reflexo.period, 0)
            borda = self.b.button_borders[nome]
            self.assertEqual(borda.style, "outset")
            self.assertEqual(borda.resolve(pressed=True, focus=True).style, "inset")
        efeitos = self.b.button_effects
        inicial = efeitos.copy()
        for nome, retorno in (("Simular falha", "Refrigerar"),
                              ("Pausar / seguir", "Pausar / seguir")):
            self.clicar(nome)
            self.assertGreater(efeitos[nome][0].opacity, inicial[nome][0].opacity)
            self.clicar(retorno)
            self.assertEqual(efeitos, inicial)

    @unittest.skipUnless(sys.platform == "win32", "Iluminação nativa")
    def test_luzes_em_pausa_preservam_cache(self):
        from app import JanelaBancada

        self.b.pausar()
        janela = JanelaBancada(self.b, None)
        janela.refresh()
        antes = janela.frame.commands[:]
        corte = janela.frame.dynamic_start
        janela.effect_start -= .6
        janela.refresh()
        depois = janela.frame.commands
        self.assertEqual(antes[:corte], depois[:corte])
        self.assertNotEqual(antes[corte:], depois[corte:])

    def test_protecao(self):
        self.clicar("Simular falha")
        estados = []
        for _ in range(10):
            self.b.tick()
            estados.append(self.b.temp.state)
        self.assertIn("Atenção", estados)
        self.assertEqual(estados[-1], "Alarme")
        self.assertLess(self.b.rpm.value, 2500)
        self.clicar("Refrigerar")
        for _ in range(10):
            self.b.tick()
        self.assertEqual(self.b.temp.state, "Normal")
        self.assertGreater(self.b.rpm.value, 3500)

    def test_controles(self):
        self.clicar("Pausar / seguir")
        self.b.tick()
        self.assertEqual(self.b.tempo, 0)
        self.clicar("Pausar / seguir")
        self.clicar("Carga")
        self.b.tick()
        self.assertGreater(self.b.rpm.value, 5000)
        self.assertEqual(len(self.b.kw.history), 60)
        self.clicar("Carga")
        self.b.tick()
        self.assertLess(self.b.rpm.value, 2600)

    def test_vistas(self):
        imagens = set()
        for _ in range(3):
            svg = self.b.svg()
            ElementTree.fromstring(svg)
            imagens.add(svg)
            self.clicar("Vista 3D")
        self.assertEqual(len(imagens), 3)
        self.assertEqual(self.b.vista, 0)
        self.assertEqual(self.b.html("teste", True).count("<button"), 5)


class TestProducao(unittest.TestCase):
    def test_turno(self):
        from app import criar_app, situacao
        from pymtiger.ui import DARK, LIGHT
        from pymtiger.web import render

        for tema in (LIGHT, DARK):
            sessao = criar_app(tema).session()
            for valor, total in (("25", 25), ("0", 25), ("90", 115)):
                sessao.submit("a0", {"quantidade": valor})
                self.assertEqual(sessao.error, valor == "0")
                self.assertEqual(sessao.state["total"], total)
                for chave in ("meta", "anel"):
                    self.assertEqual(sessao.values[chave], str(min(100, total)))
            self.assertIn("Meta atingida", render(sessao, "teste"))
            sessao.submit("a1", {})
            self.assertEqual(sessao.state["total"], 0)
            self.assertEqual(situacao(sessao.state), "Pronto")
