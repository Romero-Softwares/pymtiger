"""Imagens locais reutilizáveis nos renderizadores da PyMTiger."""
from itertools import groupby
from math import isfinite
from pathlib import Path

from .drawing import Drawing
from .png import decode


def _ppm(source):
    tokens = iter(" ".join(line.partition("#")[0] for line in
                           source.decode("ascii").splitlines()).split())
    if next(tokens, "") != "P3":
        raise ValueError("Esperado PPM P3")
    w, h, maximum = (int(next(tokens, "0")) for _ in range(3))
    if min(w, h, maximum) < 1 or w*h > 4000000:
        raise ValueError("Dimensões inválidas")
    data = bytearray(b"\xff" * (w*h*4))
    for i in range(w*h):
        for c in range(3):
            value = int(next(tokens, "-1"))
            if not 0 <= value <= maximum:
                raise ValueError("Componente PPM inválido ou ausente")
            data[i*4+c] = round(value*255/maximum)
    if next(tokens, None) is not None:
        raise ValueError("Dados PPM excedentes")
    return w, h, data


class Picture:
    """PNG ou PPM P3 de arquivo ou bytes. Decodifica apenas na criação."""
    def __init__(self, source, *, fit="contain", resolution=192, border=None):
        from .borders import check_border
        self.border = check_border(border)
        if fit not in ("contain", "cover", "stretch"):
            raise ValueError("Use contain, cover ou stretch")
        if type(resolution) is not int or not 1 <= resolution <= 1024:
            raise ValueError("Resolução entre 1 e 1024")
        limit = 32*1024*1024
        if isinstance(source, (bytes, bytearray)):
            data = source
        else:
            with Path(source).open("rb") as file:
                data = file.read(limit+1)
        if len(data) > limit:
            raise ValueError("Imagem maior que 32 MiB")
        w, h, pixels = decode(data, rgba=True) if data.startswith(b"\x89PNG") else _ppm(data)
        self.width, self.height = w, h
        self.fit, self.resolution = fit, resolution
        self._data = bytes(pixels)

    def _rows(self, cols, rows, sw, sh):
        w, h = self.width, self.height
        xs = [int((w-sw)/2 + (i+.5)*sw/cols) for i in range(cols)]
        for j in range(rows):
            start = int((h-sh)/2 + (j+.5)*sh/rows)*w
            yield tuple(self._data[k:k+4] for k in (4*(start+i) for i in xs))

    def draw(self, frame, x, y, w, h):
        if not all(map(isfinite, (x,y,w,h))) or min(w,h) <= 0:
            raise ValueError("Área de imagem inválida")
        sw, sh = self.width, self.height
        if self.fit == "contain":
            scale = min(w/sw, h/sh)
            x, y = x+(w-sw*scale)/2, y+(h-sh*scale)/2
            w, h = sw*scale, sh*scale
        elif self.fit == "cover":
            scale = max(w/sw, h/sh)
            sw, sh = w/scale, h/scale
        ratio = min(1, self.resolution/max(sw, sh))
        cols = max(1, round(min(w, sw*ratio)))
        rows = max(1, round(min(h, sh*ratio)))
        for j, row in enumerate(self._rows(cols, rows, sw, sh)):
            i = 0
            for pixel, run in groupby(row):
                end = i + sum(1 for _ in run)
                if pixel[3]:
                    box = (x+w*i/cols, y+h*j/rows, w*(end-i)/cols, h/rows)
                    color = "#" + pixel[:3].hex()
                    if pixel[3] == 255:
                        frame.rect(*box, color)
                    else:
                        frame.overlay(*box, color, pixel[3]/255)
                i = end
        frame.border(x, y, w, h, self.border)

    def paint(self, frame, theme, x, y, w, h, keys):
        self.draw(frame, x, y, w, h)

    def drawing(self, theme=None, *, key=0):
        tile = Drawing(360, 250)
        self.draw(tile, 0, 0, 360, 250)
        return tile
