"""Símbolos originais em uma grade de 24 unidades, sem fontes externas."""
from math import isfinite


# Cada sequência representa um traço independente.
_STROKES = {
    "calendar": (((3, 5), (21, 5), (21, 21), (3, 21), (3, 5)), ((3, 10), (21, 10)),
                 ((8, 3), (8, 7)), ((16, 3), (16, 7))),
    "image": (((3, 4), (21, 4), (21, 20), (3, 20), (3, 4)),
              ((3, 17), (9, 11), (14, 16), (18, 12), (21, 15))),
    "undo": (((9, 4), (3, 10), (9, 16)), ((3, 10), (17, 10), (21, 14), (21, 20))),
    "redo": (((15, 4), (21, 10), (15, 16)), ((21, 10), (7, 10), (3, 14), (3, 20))),
    "app": (((5, 19), (5, 10)), ((12, 19), (12, 4)), ((19, 19), (19, 7))),
    "info": (((9, 10), (12, 10), (12, 20)), ((8, 20), (16, 20)), ((12, 4), (12, 6))),
    "question": (((5, 8), (8, 4), (16, 4), (19, 8), (12, 14), (12, 16)), ((12, 19), (12, 21))),
    "warning": (((2, 21), (12, 3), (22, 21), (2, 21)), ((12, 10), (12, 15)), ((12, 17), (12, 19))),
    "error": (((5, 5), (19, 19)), ((5, 19), (19, 5))),
    "success": (((4, 12), (10, 18), (20, 5)),),
    "add": (((4, 12), (20, 12)), ((12, 4), (12, 20))),
    "remove": (((4, 12), (20, 12)),),
    "close": (((5, 5), (19, 19)), ((5, 19), (19, 5))),
    "check": (((4, 12), (10, 18), (20, 5)),),
    "down": (((4, 8), (12, 16), (20, 8)),),
    "back": (((11, 4), (3, 12), (11, 20)), ((3, 12), (21, 12))),
    "menu": tuple(((4, y), (20, y)) for y in (5, 12, 19)),
    "list": tuple(((8, y), (21, y)) for y in (5, 12, 19)),
    "home": (((2, 11), (12, 3), (22, 11)),
             ((5, 9), (5, 21), (10, 21), (10, 14), (14, 14), (14, 21), (19, 21), (19, 9))),
    "folder": (((3, 19), (3, 5), (10, 5), (13, 8), (21, 8), (21, 19), (3, 19)),),
    "save": (((4, 20), (4, 4), (16, 4), (20, 8), (20, 20), (4, 20)),
             ((8, 20), (8, 13), (16, 13), (16, 20)), ((9, 4), (9, 8), (14, 8))),
    "search": (((15, 15), (21, 21)),),
}
ICON_NAMES = tuple(sorted(_STROKES))


def validate_icon(name):
    if name not in ICON_NAMES:
        raise ValueError(f"Ícone desconhecido {name!r}. Opções disponíveis: {', '.join(ICON_NAMES)}")


def draw_icon(drawing, x, y, name, color, size):
    validate_icon(name)
    if not all(map(isfinite, (x, y, size))) or size <= 0:
        raise ValueError("Posição inválida ou tamanho de ícone não positivo")
    scale = size / 24

    def points(path):
        return tuple((x + u * scale, y + v * scale) for u, v in path)

    for path in _STROKES[name]:
        drawing.line(points(path), color, 2.4 * scale)
    if name == "list":
        for v in (5, 12, 19):
            drawing.circle(x + 3 * scale, y + v * scale, 1.5 * scale, color)
    elif name == "search":
        # Quatro quadrantes cúbicos de raio 7, com o centro vazado.
        for path in (((17, 10), (17, 13.866), (13.866, 17), (10, 17)),
                     ((10, 17), (6.134, 17), (3, 13.866), (3, 10)),
                     ((3, 10), (3, 6.134), (6.134, 3), (10, 3)),
                     ((10, 3), (13.866, 3), (17, 6.134), (17, 10))):
            drawing.bezier(points(path), color, 2.4 * scale)


def window_pixels(name, color):
    from .drawing import Drawing
    from . import raster

    drawing = Drawing(32, 32)
    drawing.icon(4, 4, name, "#ffffff", 24)
    buf = bytearray(32 * 32 * 4)
    raster.rect(buf, (32, 32), (0, 0, 32, 32), color, 7)
    for cmd in drawing.commands:
        getattr(raster, cmd.operation)(buf, (32, 32), *cmd.args)
    return buf
