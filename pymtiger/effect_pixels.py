"""Composição dos efeitos no buffer BGRA do Windows."""
from functools import lru_cache
import os
from itertools import accumulate
from math import hypot, erf
from .colors import mix
from .compositor import blend
from .effects import Bloom, LiquidGlass, Glass, InnerShadow, Reflection, axis


def _blur(data, width, height, radius):
    # Média móvel separável com janelas truncadas nas bordas.
    for step, lines, length in ((4, range(0, len(data), width*4), width),
                                (width*4, range(0, width*4, 4), height)):
        windows = [(max(0, i-radius), min(length, i+radius+1)) for i in range(length)]
        for start in lines:
            for channel in range(3):
                k = start+channel
                span = slice(k, k+length*step, step)
                sums = list(accumulate(data[span], initial=0))
                data[span] = bytes((sums[b]-sums[a])//(b-a) for a, b in windows)


@lru_cache(maxsize=4)
def _glass_blur(background, width, height, radius):
    data = bytearray(background)
    _blur(data, width, height, radius)
    return bytes(data)


def _bloom(data, width, height, blur, effect):
    light = bytearray(len(data))
    cutoff = 255 * effect.threshold
    if cutoff >= 255 or not effect.intensity:
        return
    for i in range(0, len(data), 4):
        b, g, r = data[i:i+3]
        luminance = (722*b + 7152*g + 2126*r) / 10000
        if luminance > cutoff:
            gain = (luminance-cutoff)/(255-cutoff)
            light[i] = round(b*gain)
            light[i+1] = round(g*gain)
            light[i+2] = round(r*gain)
    if blur:
        # Duas médias móveis aproximam o perfil gaussiano do SVG.
        for _ in range(2):
            _blur(light, width, height, blur)
    boost = [round(v*effect.intensity) for v in range(256)]
    for i, value in enumerate(light):
        if value:
            data[i] = min(255, data[i]+boost[value])


def _pixel(color, opacity):
    return bytes(round(v*opacity) for v in bytes.fromhex(color[1:])[::-1]) + bytes([round(opacity*255)])


@lru_cache(maxsize=64)
def _palette(effect):
    stops = effect.stops()
    colors = []
    index = 1
    for i in range(513):
        t = i/512
        while index < len(stops)-1 and t > stops[index][0]:
            index += 1
        a, first, lo = stops[index-1]
        b, last, hi = stops[index]
        f = min(1, (t-a)/(b-a))
        colors.append(_pixel(mix(first, last, f), lo+(hi-lo)*f))
    return colors


def _gradient(effect, w, h, gpu):
    palette = _palette(effect)
    u, v = axis(effect.angle, w, h)
    norm = u*u+v*v
    cx, cy = getattr(effect, "center", (.5, .5))
    opaque = all(pixel[3] == 255 for pixel in palette)

    def sample(i, j):
        if effect.radial:
            t = 2*hypot((i+.5)/w-cx, (j+.5)/h-cy)
        else:
            t = .5+((i+.5-w/2)*u+(j+.5-h/2)*v)/norm
        return palette[min(512, max(0, round(t*512)))]

    if not effect.radial and abs(u) < 1e-9:
        return b"".join(sample(0, j) for j in range(h)), 1, opaque
    if gpu and w*h >= 4096:
        from .opencl_shadow import render
        data = render(b"".join(palette), (w, h), (u, v, cx, cy, effect.radial), ramp=True)
        if data is not None:
            return data, w, opaque
    if not effect.radial:
        if not v:
            return b"".join(sample(i, 0) for i in range(w))*h, w, opaque
        # Preserve a ordem das operações e os empates de round do caminho escalar.
        columns = [(i+.5-w/2)*u for i in range(w)]
        rows = []
        for j in range(h):
            dy = (j+.5-h/2)*v
            rows.append(b"".join(palette[min(512, max(0, round((.5+(dx+dy)/norm)*512)))]
                                 for dx in columns))
        return b"".join(rows), w, opaque
    data = b"".join(b"".join(sample(i, j) for i in range(w)) for j in range(h))
    return data, w, opaque


# Oito entradas de até 4 MiB cada. Gradientes maiores são transitórios.
_cached_gradient = lru_cache(maxsize=8)(_gradient)


def paint(target, size, box, radius, effect, scale=1):
    tw, th = size
    x, y, right, bottom = box
    w, h = right-x, bottom-y
    if w <= 0 or h <= 0 or x >= tw or y >= th or right <= 0 or bottom <= 0:
        return
    radius = min(radius, w//2, h//2)
    if isinstance(effect, (Glass, Bloom)):
        blur = round(effect.blur*scale)
        pad = 2*blur if isinstance(effect, Bloom) else blur
        left, top = max(0, x-pad), max(0, y-pad)
        cols, rows = min(tw, right+pad)-left, min(th, bottom+pad)-top
        data = bytearray().join(target[i:i+4*cols] for i in
                                range(4*(top*tw+left), 4*((top+rows)*tw+left), 4*tw))
        if isinstance(effect, Bloom):
            _bloom(data, cols, rows, blur, effect)
        elif pad and 4096 <= cols*rows <= 131072:
            # Inclui a margem do vidro na chave. Até 4 MiB de entrada e saída.
            data[:] = _glass_blur(bytes(data), cols, rows, pad)
        elif pad:
            _blur(data, cols, rows, pad)
        data[3::4] = b"\xff"*(cols*rows)
        source = bytearray(w*h*4)
        a, b = max(x, 0), min(right, tw)
        for j in range(max(y, 0), min(bottom, th)):
            if isinstance(effect, LiquidGlass):
                v = (2*(j-y)+1)/h-1
                for i in range(a, b):
                    u = (2*(i-x)+1)/w-1
                    # A curvatura cresce perto da borda da lente.
                    bend = min(effect.strength*scale, min(w, h)*.45)*max(abs(u), abs(v))**2
                    sx = max(0, min(cols-1, round(i-left-u*bend)))
                    sy = max(0, min(rows-1, round(j-top-v*bend)))
                    src = (sy*cols+sx)*4
                    dst = ((j-y)*w+i-x)*4
                    source[dst:dst+4] = data[src:src+4]
                continue
            src = ((j-top)*cols+a-left)*4
            dst = ((j-y)*w+a-x)*4
            source[dst:dst+4*(b-a)] = data[src:src+4*(b-a)]
    elif isinstance(effect, Reflection):
        source = bytearray(w*h*4)
        for j in range(min(h, y, th-y)):
            alpha = effect.opacity*(1-(j+.5)/h)
            table = bytes(round(v*alpha) for v in range(256))
            a, b = max(x, 0), min(right, tw)
            src = ((y-1-j)*tw+a)*4
            dst = (j*w+a-x)*4
            row = bytes(target[src:src+4*(b-a)]).translate(table)
            source[dst:dst+len(row)] = row
            source[dst+3:dst+len(row):4] = bytes([table[255]])*(b-a)
    elif isinstance(effect, InnerShadow):
        if not effect.blur:
            return
        sigma = effect.blur*scale*2**.5
        def shade(i, j):
            u = abs(i+.5-w/2)-w/2+radius
            v = abs(j+.5-h/2)-h/2+radius
            d = hypot(max(u, 0), max(v, 0))+min(max(u, v), 0)-radius
            return _pixel(effect.color, effect.opacity*(1+erf(d/sigma))/2)
        source = b"".join(shade(i, j) for j in range(h) for i in range(w))
    else:
        build = _cached_gradient if w*h <= 1024*1024 else _gradient
        source, sw, opaque = build(effect, w, h, os.getenv("PYMTIGER_GPU") == "1")
        if opaque and not radius and sw == w and len(target) == tw*th*4:
            a, b = max(x, 0), min(right, tw)
            count = 4*(b-a)
            for j in range(max(y, 0), min(bottom, th)):
                src = ((j-y)*w+a-x)*4
                dst = (j*tw+a)*4
                target[dst:dst+count] = source[src:src+count]
            return
        return blend(target, size, box, source, (sw, h), radius=radius)
    blend(target, size, box, source, (w, h), radius=radius)
