"""Compatibilidade com a bancada anterior. A fábrica pertence à janela."""
from pymtiger.win32_ui import FastSurface, show, vertices_gdi


class SuperficieRotor(FastSurface):
    segmentos = FastSurface.segments


def exibir(janela):
    return show(janela, surface_factory=SuperficieRotor)
