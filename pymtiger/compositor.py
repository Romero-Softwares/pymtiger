"""Composição source-over em uma superfície opaca BGRA, de cima para baixo."""
import os
from functools import lru_cache
from math import isqrt


@lru_cache(maxsize=1024)
def _table(value, alpha):
    return bytes(value + (d * (255 - alpha) + 127) // 255 for d in range(256))


def _span(buf, start, step, count, pixel):
    # Uma linha ou coluna de cor constante, inclusive faixas de gradiente.
    stop = start + step * count
    if step == 4 and pixel[3] == 255:
        buf[start:stop] = pixel * count
        return
    for k in range(3):
        channel = slice(start + k, stop + k, step)
        buf[channel] = buf[channel].translate(_table(pixel[k], pixel[3]))
    buf[start+3:stop+3:step] = b"\xff" * count


def _cpu(buf, source, shape, params):
    cols, rows = shape
    sw, sh, width, height, dx, dy, opacity, radius = params
    if opacity != 255:
        source = source.translate(bytes((v*opacity+127)//255 for v in range(256)))
    if sh == 1 and sw > 1 and not radius:
        for x in range(cols):
            i = (x+dx)*sw//width * 4
            _span(buf, x*4, cols*4, rows, source[i:i+4])
        return
    for row in range(rows):
        y = row + dy
        v = max(0, 2*(radius-min(y, height-1-y))-1)
        inset = (2*radius - isqrt(4*radius*radius-v*v)) // 2
        left, right = max(0, inset-dx), min(cols, width-inset-dx)
        if right <= left:
            continue
        base = y*sh//height * sw
        if sw == 1:
            _span(buf, (row*cols+left)*4, 4, right-left, source[base*4:base*4+4])
            continue
        for x in range(left, right):
            i = (base + (x+dx)*sw//width)*4
            j = (row*cols+x)*4
            inv = 255-source[i+3]
            for k in range(3):
                buf[j+k] = source[i+k] + (buf[j+k]*inv+127)//255
            buf[j+3] = 255


def blend(target, size, box, source, source_size, opacity=255, radius=0):
    """Mistura BGRA pré-multiplicado. box contém bordas físicas exclusivas à direita e abaixo."""
    tw, th = size
    sw, sh = source_size
    x, y, end_x, end_y = box
    width, height = end_x-x, end_y-y
    left, top = max(0, x), max(0, y)
    cols, rows = min(tw, end_x)-left, min(th, end_y)-top
    if cols <= 0 or rows <= 0 or not opacity:
        return
    if (min(sw, sh) <= 0 or len(source) != sw*sh*4 or len(target) != tw*th*4
            or not 0 <= opacity <= 255):
        raise ValueError("Superfície ou opacidade inválida")
    radius = max(0, min(radius, width//2, height//2))
    params = sw, sh, width, height, left-x, top-y, opacity, radius
    # Mantém a origem da camada ao recortar, inclusive em DPI fracionário.
    offsets = range((top*tw+left)*4, ((top+rows)*tw+left)*4, tw*4)
    pitch = cols*4
    buf = bytearray().join(target[p:p+pitch] for p in offsets)
    result = None
    if cols*rows >= 4096 and os.getenv("PYMTIGER_GPU") == "1":
        from .opencl_shadow import render
        result = render(bytes(buf), source, (cols, rows), params, composite=True)
    if result is None:
        _cpu(buf, source, (cols, rows), params)
        result = buf
    for row, p in enumerate(offsets):
        target[p:p+pitch] = result[row*pitch:(row+1)*pitch]
