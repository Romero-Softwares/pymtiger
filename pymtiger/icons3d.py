"""Relevo vetorial com luz superior esquerda, na grade do catálogo."""
from functools import lru_cache
from math import dist

from .colors import mix


# Partes abertas cujo fechamento representa uma superfície sólida.
_SOLID = {
    "trash": (1,), "user": (1,), "users": (2, 3), "lab": (1,),
    "car": (1,), "level": (0,), "cart": (2,),
}


def _geometry(name, paths):
    paths = list(paths)
    if name == "home":
        paths = [((2, 11), (12, 3), (22, 11), (19, 11),
                  *paths[1][-2:0:-1], (5, 11), (2, 11))]
    elif name in ("book", "package"):
        path = paths.pop(0)
        paths.extend((path[:7], path[6:]))
    elif name == "database":
        path = paths.pop(0)
        paths.extend((path[:7], path[6:] + path[3:7]))
    faces, lines = [], []
    for i, path in enumerate(paths):
        if i in _SOLID.get(name, ()) or dist(path[0], path[-1]) < 1e-6:
            faces.append(path)
        else:
            lines.append(path)
    return faces, lines


def _highlight(path):
    """Recorta a parte iluminada por uma reta inclinada."""
    levels = [y + .35*x for x, y in path]
    limit = min(levels) + .43 * (max(levels) - min(levels))
    for i, point in enumerate(path):
        a, b = levels[i-1] - limit, levels[i] - limit
        if (a < 0) != (b < 0):
            t = a / (a - b)
            yield tuple(u + (v-u)*t for u, v in zip(path[i-1], point))
        if b < 0:
            yield point


@lru_cache(maxsize=128)
def _relief_commands(x, y, name, paths, color, size):
    from .drawing import Drawing
    # As primitivas vetoriais não dependem das dimensões da janela.
    layer = Drawing(size, size)
    _draw_relief(layer, x, y, name, paths, color, size)
    return tuple(layer.commands)


def draw_relief(drawing, x, y, icon, color, size):
    from .drawing import Drawing
    if type(drawing) is Drawing and isinstance(color, str) and sum(map(len, icon.paths)) <= 256:
        drawing.commands.extend(_relief_commands(x, y, icon.name, icon.paths, color, size))
    else:
        _draw_relief(drawing, x, y, icon.name, icon.paths, color, size)


def _draw_relief(drawing, x, y, name, paths, color, size):
    faces, lines = _geometry(name, paths)
    scale = size / 30

    def points(path, offset=0):
        return tuple((x + (u+2.5+offset*.55)*scale, y + (v+2+offset)*scale)
                     for u, v in path)

    def tint(target, weight):
        if color == "currentColor":
            return f"color-mix(in srgb, currentColor, {target} {weight*100:g}%)"
        return mix(color, target, weight)

    dark = tint("#08132a", .64)
    edge = tint("#08132a", .33)
    light = tint("#ffffff", .42)
    shine = tint("#ffffff", .76)
    # Sombra e lateral contínuas antes das faces, inclusive nas interseções.
    for offset, ink in ((2, dark), (1, edge)):
        for path in faces:
            drawing.polygon(points(path, offset), ink, ink, scale)
        for path in lines:
            drawing.line(points(path, offset), ink, 2*scale if faces else 4*scale)
    for path in faces:
        drawing.polygon(points(path), color)
        top = tuple(_highlight(path))
        if len(top) >= 3:
            drawing.polygon(points(top), light)
    # Repassar os contornos mantém visíveis lentes, pupilas e outros encaixes.
    for path in faces:
        drawing.line(points(path + path[:1]), edge, 1.25*scale)
    for path in lines:
        if faces:
            drawing.line(points(path), light, 2.65*scale)
            drawing.line(points(path), dark, 1.45*scale)
        else:
            drawing.line(points(path), color, 4*scale)
    if not faces:
        for path in lines:
            drawing.line(points(path, -.85), shine, .95*scale)
