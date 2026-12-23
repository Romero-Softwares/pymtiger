"""B01 em malha fechada e comparação com uma tabela de transições."""
import itertools
import unittest

from pymtiger import FillController, Sample, Telemetry


class VirtualB01(unittest.TestCase):
    def controller(self):
        self.now = 0
        level = Telemetry("LT01", "%", 0, 100, ttl=3, alarm=90,
                          warning=75, hysteresis=3, clock=lambda: self.now)
        return FillController(level, start=30, stop=80)

    def read_level(self, pump, value, elapsed=1):
        self.now += elapsed
        return pump.update(Sample(self.now, value, "LT01"))

    def test_closed_loop(self):
        for inflow, drain in ((3, 1), (5, 2), (7, 4)):
            with self.subTest(inflow=inflow, drain=drain):
                pump = self.controller()
                level = 50
                starts = stops = 0
                for _ in range(1200):
                    previous = pump.running
                    on = self.read_level(pump, level)
                    self.assertIsNone(pump.fault)
                    self.assertEqual(on, level <= 30 or (previous and level < 80))
                    starts += on and not previous
                    stops += previous and not on
                    level += (inflow if on else 0) - drain
                    self.assertTrue(26 <= level <= 83)
                self.assertGreaterEqual(stops, 10)
                self.assertIn(starts - stops, (0, 1))

    def test_event_sequences(self):
        # Estados: parada, ligada, bloqueada com falha, bloqueada com
        # leitura baixa válida, bloqueada com leitura válida acima de 30.
        transitions = {
            30: "LLBBB",
            50: "PLAAA",
            80: "PPAAA",
            90: "FFFFF",
            -1: "FFFFF",
            101: "FFFFF",
            None: "FFFFF",
            "ttl": "FFFFF",
            "reset": "PLFLP",
        }
        for events in itertools.product(transitions, repeat=4):
            pump = self.controller()
            self.assertTrue(self.read_level(pump, 30))
            state = "L"
            for event in events:
                if event == "reset":
                    self.assertEqual(pump.reset(), state in "BA", events)
                elif event == "ttl":
                    self.now += 3
                    pump.update()
                else:
                    self.read_level(pump, event)
                state = transitions[event]["PLFBA".index(state)]
                self.assertEqual(pump.running, state == "L", events)
                self.assertEqual(pump.fault is not None, state in "FBA", events)

    def test_expiry_on_recovery(self):
        pump = self.controller()
        self.assertTrue(self.read_level(pump, 30))
        self.assertFalse(self.read_level(pump, 30, elapsed=3))
        self.assertTrue(pump.fault)
        self.assertTrue(pump.reset())
        self.assertTrue(pump.running)
