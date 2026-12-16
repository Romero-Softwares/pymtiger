import os
import unittest
from functools import partial
from unittest.mock import patch
from xml.etree import ElementTree

from exemplo_processos import criar_painel
from pymtiger import Dashboard, Equipment, Inbox, InboxStats, Sample, Telemetry, Selector
from pymtiger.desktop import Desktop


class ProcessTests(unittest.TestCase):
    def setUp(self):
        self.now = 100
        self.signal = Telemetry("Teste", "%", 0, 100, warning=70, alarm=90,
                                hysteresis=3, ttl=5, clock=lambda: self.now, capacity=5)

    def test_transitions(self):
        s = self.signal
        for value, expected in [(90, "Alarme"), (87, "Alarme"), (86, "Atenção"),
                                (68, "Atenção"), (66, "Normal"), (101, "Fora da escala")]:
            self.now += 1
            s.push(value)
            self.assertEqual(s.state, expected)
            if value == 90:
                self.assertTrue(s.acknowledge())
                self.assertFalse(s.acknowledge())
            self.assertEqual(s.acknowledged, expected == "Alarme")
        self.assertEqual(len(s.events), 5)
        self.assertTrue(s.events[1].acknowledged)

    def test_ack_at_expiry_and_reconnection(self):
        signal = self.signal
        signal.push(95)
        self.now += signal.ttl
        self.assertFalse(signal.acknowledge())
        self.assertFalse(signal.acknowledge())
        self.assertIsNone(signal.value)
        self.assertEqual([e.after for e in signal.events], ["Alarme", "Sem dados"])
        self.assertFalse(signal.accept(Sample(100, 95)))
        signal.push(96)
        self.assertFalse(signal.acknowledged)
        self.assertTrue(signal.acknowledge())
        self.assertEqual(list(signal.history), [95, None, 96])

    def test_quality_and_order(self):
        s = self.signal
        self.assertTrue(s.accept(Sample(94, 88)))
        self.assertIsNone(s.value)
        s.accept(Sample(97, 25, "sensor"))
        for stamp in (97, 96, 101):
            self.assertFalse(s.accept(Sample(stamp, 99)))
        self.assertEqual(s.value, 25)
        self.assertEqual(s.latest.source, "sensor")
        for i, quality in enumerate(("bad", "uncertain"), 98):
            s.accept(Sample(i, 15, quality=quality))
            self.assertIsNone(s.value)
        with self.assertRaises(ValueError):
            Sample(0, float("nan"))

    def test_queue_and_reconnect(self):
        q = Inbox(self.signal, 2)
        for t in (98, 99, 100):
            q.put(Sample(t, t))
        self.assertEqual((q.dropped, q.drain()), (1, 2))
        self.now += 5
        q.drain()
        q.drain()
        self.assertIsNone(self.signal.value)
        q.put(Sample(self.now, 40))
        q.drain()
        self.assertEqual(list(self.signal.history), [99, 100, None, 40])

    def test_queue_stats(self):
        q = Inbox(self.signal, 3)
        for stamp in (98, 99, 99, 101):
            q.put(Sample(stamp, 42))
        snapshot = q.stats()
        self.assertEqual(q.drain(), 1)
        self.assertEqual(snapshot, InboxStats(3, 0, 0, 0, 1, 3))
        self.assertEqual(q.stats(), InboxStats(0, 0, 1, 2, 1, 3))
        q.put(Sample(100, None))
        self.assertEqual(q.drain(), 1)
        self.assertEqual(q.stats(), InboxStats(0, 0, 2, 2, 1, 3))

    def test_queue_during_drain(self):
        q = Inbox(self.signal)
        q.put(Sample(99, 42))
        def clock():
            self.assertEqual(q.stats().in_flight, 1)
            q.put(Sample(100, 43))
            self.signal.clock = lambda: 100
            return 100

        self.signal.clock = clock
        self.assertEqual(q.drain(), 1)
        self.assertEqual(q.stats(), InboxStats(1, 0, 1, 0, 0, 1))
        self.assertEqual(q.drain(), 1)
        self.assertEqual(self.signal.value, 43)

    def test_queue_consumer_failure(self):
        q = Inbox(self.signal)
        q.put(Sample(99, 42))
        q.put(Sample(100, 43))
        self.signal.clock = lambda: 1 / 0
        with self.assertRaises(ZeroDivisionError):
            q.drain()
        self.assertEqual(q.stats(), InboxStats(0, 0, 0, 0, 2, 2))

    def test_symbols(self):
        telemetry = partial(Telemetry, clock=lambda: self.now)
        with patch("exemplo_processos.Telemetry", telemetry):
            board, tick = criar_painel()
        for _ in range(3):
            for mode in Equipment.modes:
                board.actions["Bomba"].select(mode)
                board.actions["Motor"].select(mode)
                root = ElementTree.fromstring(board.svg())
                self.assertGreaterEqual(list(root.itertext()).count(mode), 2)
            board.actions["Tema"]()
        for _ in range(3):
            self.now += 1
            tick()
        self.assertIn("Alarme", board.status)
        board.actions["Reconhecer alarme"]()
        self.assertIn("Reconhecido", board.status)

    def test_selector(self):
        board = Dashboard("Título")
        changes = []
        control = board.selector("Ação", ["A", "<B>"], changes.append)
        view = Desktop(board)
        view.key("Tab")
        view.key("Return")
        self.assertIn("&lt;B&gt;", board.html("token"))
        control.select("<B>")
        control()
        self.assertEqual(changes, ["<B>", "A"])
        with self.assertRaises(ValueError):
            Selector(["A", "A"])

    @unittest.skipUnless(os.getenv("PYMTIGER_TEST_QT") == "1", "Requer PySide6")
    def test_qt(self):
        from pymtiger.qt import QApplication, Window
        app = QApplication.instance() or QApplication([])
        board, tick = criar_painel()
        window = Window(board, tick)
        window.show()
        app.processEvents()
        self.assertTrue(window.canvas.renderer().isValid())
        window.controls["Receber dados"].click()
        self.assertFalse(board.actions["Receber dados"].checked)
        window.controls["Bomba"].activated.emit(3)
        self.assertEqual(board.actions["Bomba"].value, "Falha")
        window.close()
        self.assertFalse(window.timer.isActive())
