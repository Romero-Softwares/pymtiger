"""Com --interactive no Windows, acione os quatro botões em ordem e feche a janela.

    python -m tests.test_alarm_window --interactive

A descoberta normal testa o mesmo painel pelo teclado, sem abrir a janela.
"""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

from pymtiger import Dashboard, Inbox, LivePlot, Metric, Sample, SampleArchive, Telemetry
from pymtiger.native_ui import show_window
from pymtiger.qt import Window


class AlarmWindowTests(unittest.TestCase):
    interactive = False

    def test_alarm_acknowledgement_and_recovery_in_native_panel(self):
        plot = LivePlot("Histórico", "V", 0, 10, capacity=8)
        signal = Telemetry("Entrada", "V", 0, 10, alarm=8, clock=lambda: 3, plot=plot)
        inbox = Inbox(signal)
        sources = {"a": inbox}
        alarm = Sample(1, 9, "a")
        bad = Sample(2, 10, "a", "bad")
        recovery = Sample(3, 4, "a")
        board = Dashboard("PyMTiger 3.0 - Coleta", Metric(signal))
        steps = []

        def check_frame(reading, state, acknowledged):
            self.assertEqual((signal.state, signal.acknowledged), (state, acknowledged))
            svg = window.svg.decode()
            self.assertIn(f">{reading}<", svg)
            self.assertIn(f">{state}<", svg)
            self.assertEqual("Reconhecido" in svg, acknowledged)

        def acknowledge():
            check_frame("9,0", "Alarme", False)
            self.assertTrue(signal.acknowledge())
            board.status = "Reconhecido"

        def retry():
            check_frame("9,0", "Alarme", True)
            before = inbox.stats()
            with SampleArchive(path) as archive, self.assertRaises(KeyError):
                archive.collect([bad, Sample(3, 4, "desconhecida")], sources)
            with SampleArchive(path) as archive:
                self.assertEqual(list(archive.read("a")), [alarm])
                self.assertEqual(archive.collect([alarm], sources), 0)
            self.assertEqual(inbox.drain(), 0)
            self.assertEqual(inbox.stats(), before)
            self.assertTrue(signal.acknowledged)
            board.status = "Reconhecido · Sem duplicata"

        def gap():
            check_frame("9,0", "Alarme", True)
            with SampleArchive(path) as archive:
                self.assertEqual(archive.collect([bad], sources), 1)
            self.assertEqual(inbox.drain(), 1)
            board.status = "Amostra inválida"

        def recover():
            check_frame("—", "Sem dados", False)
            with SampleArchive(path) as archive:
                self.assertEqual(archive.collect([bad, recovery], sources), 1)
                self.assertEqual(list(archive.read("a")), [alarm, bad, recovery])
            self.assertEqual(inbox.drain(), 1)
            board.status = "Coleta recuperada"

        actions = {"Reconhecer": acknowledge, "Reenviar": retry,
                   "Lacuna": gap, "Recuperar": recover}

        def dispatch(label):
            if self.interactive:
                # GetFocus consulta apenas a thread que processa a ação da janela.
                focused = user.GetFocus()
                self.assertTrue(focused)
                self.assertEqual(focused, user.GetForegroundWindow())
                print(f"{label} em primeiro plano (HWND {focused})", flush=True)
            actions[label]()
            steps.append(label)

        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "history.sqlite3"
            with SampleArchive(path) as archive:
                self.assertEqual(archive.collect([alarm], sources), 1)
            self.assertEqual(inbox.drain(), 1)
            for label in actions:
                board.button(label, lambda name=label: dispatch(name))
            window = Window(board, client_size=True)
            if self.interactive:
                import ctypes
                user = ctypes.WinDLL("user32")
                user.GetFocus.restype = user.GetForegroundWindow.restype = ctypes.c_void_p
                show_window(window)
            else:
                for label in actions:
                    window.key("Tab")
                    self.assertEqual(window.panel.focus, label)
                    window.key("Return")
            self.assertEqual(steps, list(actions))
            check_frame("4,0", "Normal", False)
            self.assertEqual(inbox.stats().accepted, 3)
            self.assertEqual(inbox.stats().rejected, 0)
            self.assertEqual(plot.csv().splitlines()[1:], ["0,9.0", "1,", "2,4.0"])


if __name__ == "__main__":
    if "--interactive" in sys.argv:
        sys.argv.remove("--interactive")
        AlarmWindowTests.interactive = True
    unittest.main()
