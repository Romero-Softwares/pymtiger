import unittest
from xml.etree import ElementTree as ET
from app import Demo
from pymtiger import Dashboard, Gauge, Signal, Tank, Trend


class DemoTest(unittest.TestCase):
    def test_controls(self):
        a = Demo()
        a.toggle()
        a.disconnect()
        self.assertTrue(a.connected)
        a.toggle()
        a.disconnect()
        self.assertTrue(all(s.value is None for s in a.signals))
        a.adjust(100)
        a.disconnect()
        self.assertEqual(a.signals[1].state, "Alarme")
        for theme in a.themes[1:] + a.themes[:1]:
            a.change_theme()
            self.assertEqual(a.board.theme, theme)
            svg = ET.fromstring(a.board.svg())
            self.assertEqual(len(svg.findall("{*}g")), 6)

    def test_export(self):
        s = Signal("A&B", "<m>", 0, 10)
        s.push(8)
        board = Dashboard("<linha>", Gauge(s), Tank(s), Tank(s))
        root = ET.fromstring(board.svg())
        self.assertIn("<linha>", "".join(root.itertext()))
        ids = [node.get("id") for node in root.findall(".//{*}linearGradient")]
        self.assertEqual(len(set(ids)), 2)

    def test_gap(self):
        s = Signal("A", "V", 0, 10)
        for value in (1, 2, None, 4, 5):
            s.push(value)
        svg = ET.fromstring(Dashboard("Teste", Trend(s)).svg())
        self.assertEqual(len(svg.findall("{*}g/{*}polyline")), 2)
