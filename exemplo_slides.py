"""Execute com --web para exportar ou --qt para usar PySide6."""
from math import sin
from pathlib import Path
import sys
from time import monotonic

from pymtiger import Dashboard, Drawing, Gauge, Mesh, Scene3D, Signal, Slides, Tank


def apresentacao():
    slides = Slides(768, 354, interval=4, duration=.65)
    fundo = Drawing(768, 354)
    fundo.gradient(0, 0, 768, 354, "#102540", "#302053", horizontal=True)
    luz = Drawing(768, 354)
    luz.circle(585, 175, 130, "#474592")
    luz.circle(585, 175, 98, "#7166d9")
    texto = Drawing(768, 354)
    texto.text(62, 108, "PYMTIGER    /    01", "#68efd2", 16)
    texto.text(60, 180, "Em movimento", "#ffffff", 44)
    texto.text(62, 230, "Use as setas ou clique para navegar", "#cad2f3", 17)
    slides.add(fundo, (luz, -16), (texto, 9))

    nivel = Signal("Reservatório", "%", 0, 100)
    painel = Dashboard("Estação de água", Gauge(nivel), Tank(nivel))

    def leitura():
        nivel.push(55 + 32*sin(monotonic()))
        return painel

    slides.add(leitura)
    cena = Scene3D("Projeção vetorial")
    cena.add(Mesh.torus(), rotation=(35, 0, 0))
    slides.add(fundo, (cena, 24))
    return slides


if __name__ == "__main__":
    deck = apresentacao()
    if "--web" in sys.argv:
        Path("slides.html").write_text(deck.html(), encoding="utf-8")
        Path("slides.svg").write_text(deck.svg(), encoding="utf-8")
    elif "--qt" in sys.argv:
        deck.show_qt()
    else:
        deck.show_pc()
