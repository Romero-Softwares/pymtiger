"""Adaptador experimental de telas e eventos em pixels físicos."""
from dataclasses import dataclass
from math import dist, isfinite

from ..layout import Screen


@dataclass(frozen=True)
class Insets:
    """Recuos físicos informados pelo dispositivo na orientação atual."""
    left: float = 0
    top: float = 0
    right: float = 0
    bottom: float = 0

    def __post_init__(self):
        for value in (self.left, self.top, self.right, self.bottom):
            if not isfinite(value) or value < 0:
                raise ValueError("Recuos devem ser finitos e não negativos")


@dataclass(frozen=True)
class TouchEvent:
    phase: str
    pointer: int
    x: float
    y: float
    contacts: int
    scale: float
    inside: bool = True


class MobileScreen(Screen):
    """Screen com tamanho lógico e rastreamento de contatos por tela."""

    def __init__(self, title, content, *, width, height, density=1, insets=Insets(), **options):
        w, h = self._size(width, height, density, insets)
        super().__init__(title, content, width=w, height=h, **options)
        self.insets = insets
        self.density = density
        self._points = {}

    @staticmethod
    def _size(width, height, density, insets):
        if not all(isfinite(v) and v > 0 for v in (width, height, density)):
            raise ValueError("Dimensões e densidade devem ser positivas e finitas")
        w = (width - insets.left - insets.right) / density
        h = (height - insets.top - insets.bottom) / density
        if not all(isfinite(v) and v > 0 for v in (w, h)):
            raise ValueError("Área segura inválida")
        return w, h

    def resize(self, width, height, *, density=None, insets=None):
        """Preserva recuos omitidos. Na rotação, informe os novos recuos físicos."""
        density = self.density if density is None else density
        insets = self.insets if insets is None else insets
        self.width, self.height = self._size(width, height, density, insets)
        self.insets = insets
        self.density = density
        self.cancel_all()

    def cancel_all(self):
        """Interrompe os gestos ao perder foco."""
        self._points.clear()

    def touch(self, phase, pointer, x, y):
        """Recebe pixels e retorna posição lógica e escala relativa ao movimento anterior."""
        if phase not in ("down", "move", "up", "cancel"):
            raise ValueError("Fase de toque inválida")
        if type(pointer) is not int or pointer < 0 or not all(map(isfinite, (x, y))):
            raise ValueError("Identificador ou coordenadas inválidos")
        points = self._points
        if (phase == "down") == (pointer in points):
            raise ValueError("Contato duplicado ou sem início")
        x = (x - self.insets.left) / self.density
        y = (y - self.insets.top) / self.density
        inside = 0 <= x < self.width and 0 <= y < self.height
        if phase == "down" and not inside:
            raise ValueError("Contato iniciado fora da área segura")
        scale = 1.0
        if phase in ("up", "cancel"):
            del points[pointer]
        else:
            position = (x, y)
            if phase == "move" and len(points) == 2:
                first, second = points
                other = points[second if first == pointer else first]
                before = dist(points[pointer], other)
                after = dist(position, other)
                if before and after:
                    scale = after / before
            points[pointer] = position
        return TouchEvent(phase, pointer, x, y, len(points), scale, inside)
