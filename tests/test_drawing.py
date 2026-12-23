from unittest import TestCase
from unittest.mock import Mock
from xml.etree import ElementTree as ET

from pymtiger import Dashboard, Gauge, Instrument, Metric, Signal, Tank, Trend


class DrawingTest(TestCase):
    def test_snapshot(self):
        s = Signal("A&B", "V", 0, 10)
        for value in (1, 2, None, 5):
            s.push(value)
        board = Dashboard("Dados", Gauge(s), Tank(s), Trend(s), Metric(s), columns=2)
        frame = board.drawing()
        s.push(9)
        target = Mock()
        frame.replay(target)
        target.raw_svg.assert_not_called()
        target.push.assert_any_call(392, 338)
        self.assertEqual(target.push.call_count, target.pop.call_count)
        self.assertEqual(target.arc.call_args.args[4], 130)
        self.assertEqual(target.gradient_rect.call_args.args[3], 78)
        self.assertEqual(target.circle.call_count, 2)
        self.assertIn("9,0", board.svg())

    def test_extension(self):
        class Custom(Instrument):
            def draw(self, parts, theme, color, reading, key):
                parts.text(20, 80, "<A&B>", color)
                parts.append("<desc>Legado</desc>")

        board = Dashboard("Painel", Custom(Signal("A", "V", 0, 10)))
        root = ET.fromstring(board.svg())
        self.assertIn("<A&B>", "".join(root.itertext()))
        self.assertEqual(root.find(".//{*}desc").text, "Legado")

    def test_solar(self):
        from exemplos.cenas.exemplo_solar import criar_painel
        board = criar_painel()
        for name, value in (("Sem sinal", None), ("Noite", 30), ("Sol", 85), ("Nublado", 55)):
            board.actions[name]()
            self.assertEqual(board.widgets[1].signal.value, value)
            ET.fromstring(board.svg())
