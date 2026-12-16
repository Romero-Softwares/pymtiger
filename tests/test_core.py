import unittest
from pymtiger import Signal, DARK, gradient


class Tests(unittest.TestCase):
    def test_states(self):
        s = Signal("Motor", "rpm", 0, 100, warning=70, alarm=90, capacity=3)
        for v, state in [(0, "Normal"), (70, "Atenção"), (90, "Alarme"),
                         (101, "Fora da escala"), (None, "Sem dados"),
                         (float("nan"), "Sem dados"), (40, "Normal")]:
            s.push(v)
            self.assertEqual(s.state, state)
        self.assertEqual(list(s.history), [None, None, 40])

    def test_constraints(self):
        for low, high, options in [(1, 1, {}), (0, 10, dict(alarm=12)),
                                   (0, 10, dict(warning=9, alarm=7)), (0, 1, dict(capacity=1))]:
            with self.assertRaises(ValueError):
                Signal("Teste", "", low, high, **options)

    def test_palette(self):
        self.assertEqual(gradient("#000000", "#ffffff", 3),
                         ["#000000", "#808080", "#ffffff"])
        with self.assertRaises(ValueError):
            DARK.customize(accent="red")

    def test_range(self):
        s = Signal("T", "°C", -20, 20)
        self.assertEqual([s.ratio(x) for x in (-30, 0, 25)], [0, .5, 1])
