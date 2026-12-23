"""Leitura simulada do painel, com transcrição opcional para síntese."""
import json
import unittest
from pathlib import Path

from exemplos.dados.exemplo_sinais import demo
from pymtiger.accessibility import announcement
from pymtiger.qt import Window


class SimulatedReader(unittest.TestCase):
    def test_navigation(self):
        view = Window(demo())
        labels = ("Ampliar", "Reduzir", "Anterior", "Próximo", "Tudo",
                  "Ajuste vertical, Desligado", "Medir trecho", "Pico da entrada",
                  "Subida por zero", "Pico FFT")
        self.lines = []

        def check(expected):
            focused = [item for item in view.accessible_items() if item[3] & 4096]
            self.assertEqual(len(focused), 1)
            _, name, role, flags = focused[0][:4]
            spoken = announcement(view)
            self.assertEqual(spoken, expected)
            self.assertEqual(name, spoken)
            toggle = expected.startswith("Ajuste vertical,")
            self.assertEqual(role, "check box" if toggle else "push button")
            self.assertTrue(flags & (1 << 25), "Controle focado fora da área visível")
            self.lines.append(spoken)

        for label in (*labels, labels[0]):
            view.key("Tab")
            check(label)
            if label == labels[5]:
                view.key("Return")
                check("Ajuste vertical, Ligado")
                view.key("Return")
                check(label)
        for label in reversed(labels):
            view.key("Tab", shift=True)
            check(label)


if __name__ == "__main__":
    reader = SimulatedReader("test_navigation")
    reader.debug()
    output = Path(".test-env/leitora.json")
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(reader.lines), encoding="utf-8")
    print(len(reader.lines), "anúncios conferidos", output)
