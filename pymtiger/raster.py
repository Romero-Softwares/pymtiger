"""Rasterização em pixels físicos sobre o destino BGRA opaco do compositor."""
from functools import lru_cache
from math import ceil, floor, hypot, sqrt


def _pixel(color):
    red, green, blue = bytes.fromhex(color[1:])
    return bytes((blue, green, red, 255))


def _cover(buf, offset, pixel, alpha):
    if alpha >= 255:
        buf[offset:offset+4] = pixel
    elif alpha > 0:
        for i in range(offset, offset+3):
            buf[i] = (pixel[i-offset]*alpha + buf[i]*(255-alpha) + 127)//255
        buf[offset+3] = 255


@lru_cache(maxsize=2048)
def _corner(radius, row):
    # Integra quatro faixas horizontais por pixel, espelhadas nos quatro cantos.
    cuts = [radius - sqrt(max(0, radius**2 - max(0, radius-row-t)**2))
            for t in (.125, .375, .625, .875)]
    first, end = floor(min(cuts)), ceil(max(cuts))
    return end, tuple((x, round(255 * sum(min(1, max(0, x+1-c)) for c in cuts)/4))
                      for x in range(first, end))


def _fill(buf, size, box, radius, pixel):
    width, height = size
    left, top, right, bottom = box
    if right <= max(0, left) or bottom <= max(0, top) or left >= width:
        return
    radius = max(0, min(radius, (right-left)//2, (bottom-top)//2))
    full = pixel * (min(width, right)-max(0, left))
    for y in range(max(0, top), min(height, bottom)):
        row = min(y-top, bottom-1-y)
        inset = 0
        if row < radius:
            inset, edge = _corner(radius, row)
            for dx, alpha in edge:
                for x in (left+dx, right-1-dx):
                    if 0 <= x < width:
                        _cover(buf, (y*width+x)*4, pixel, alpha)
        start, end = max(0, left+inset), min(width, right-inset)
        if start < end:
            offset = (y*width+start)*4
            count = (end-start)*4
            buf[offset:offset+count] = full[:count]


def rect(buf, size, box, fill, radius=0, stroke=None, thickness=1):
    """Borda interna. O raio é limitado antes de calcular o contorno interno."""
    if stroke and thickness > 0:
        x, y, right, bottom = box
        radius = min(radius, (right-x)//2, (bottom-y)//2)
        _fill(buf, size, box, radius, _pixel(stroke))
        box = x+thickness, y+thickness, right-thickness, bottom-thickness
        radius -= thickness
    _fill(buf, size, box, radius, _pixel(fill))


def _scan(buf, size, top, bottom, spans, fill):
    """Integra intervalos horizontais em quatro alturas dentro de cada linha."""
    width, height = size
    pixel = _pixel(fill)
    for y in range(max(0, floor(top)), min(height, ceil(bottom))):
        events = {}
        for t in (.125, .375, .625, .875):
            for a, b in spans(y+t):
                a, b = max(0, a), min(width, b)
                if b <= a:
                    continue
                # Cada extremo fracionário distribui a mudança entre dois pixels.
                for edge, sign in ((a, 1), (b, -1)):
                    i = floor(edge)
                    f = edge-i
                    events[i] = events.get(i, 0) + sign*(1-f)
                    if f:
                        events[i+1] = events.get(i+1, 0) + sign*f
        start = coverage = 0
        for end in sorted(events):
            # Estabiliza empates em meio nível de alfa após transladar o recorte.
            alpha = round(round(255*coverage/4, 9))
            offset = (y*width+start)*4
            if alpha >= 255:
                buf[offset:offset+4*(end-start)] = pixel*(end-start)
            elif alpha > 0:
                for i in range(end-start):
                    _cover(buf, offset+4*i, pixel, alpha)
            coverage += events[end]
            start = end


def ellipse(buf, size, x, y, rx, ry, fill):
    if min(rx, ry) <= 0 or fill in (None, "none"):
        return

    def spans(row):
        t = (row-y)/ry
        if abs(t) < 1:
            dx = rx*sqrt(1-t*t)
            yield x-dx, x+dx

    _scan(buf, size, y-ry, y+ry, spans, fill)


def circle(buf, size, x, y, radius, fill):
    ellipse(buf, size, x, y, radius, radius, fill)


def polygon(buf, size, points, fill, stroke=None, thickness=1):
    closed = points + points[:1]
    if fill and fill != "none":
        edges = list(zip(points, closed[1:]))

        def spans(row):
            cuts = sorted(x+(row-y)*(u-x)/(v-y) for (x, y), (u, v) in edges
                          if (y > row) != (v > row))
            return zip(cuts[::2], cuts[1::2])

        ys = [y for x, y in points]
        _scan(buf, size, min(ys), max(ys), spans, fill)
    if stroke and stroke != "none":
        line(buf, size, closed, stroke, thickness)


def curve_points(points):
    """Subdivide por De Casteljau até aproximar a curva em pixels físicos."""
    path = [points[0]]

    def split(ctrl, depth):
        x, y = ctrl[0]
        u, v = ctrl[-1]
        n = len(ctrl)-1
        if depth == 14 or all(hypot(a-x-(u-x)*i/n, b-y-(v-y)*i/n) <= .125
                              for i, (a, b) in enumerate(ctrl[1:-1], 1)):
            path.append(ctrl[-1])
            return
        left, right = [ctrl[0]], [ctrl[-1]]
        while len(ctrl) > 1:
            ctrl = [((a+c)/2, (b+d)/2) for (a, b), (c, d) in zip(ctrl, ctrl[1:])]
            left.append(ctrl[0])
            right.append(ctrl[-1])
        split(left, depth+1)
        split(right[::-1], depth+1)

    split(points, 0)
    return path


def bezier(buf, size, points, color, thickness=1, dash=0):
    path = curve_points(points)
    line(buf, size, path, color, thickness, dash)


def line(buf, size, points, color, thickness=1, dash=0):
    """União de segmentos com extremidades redondas e fase contínua."""
    width, height = size
    pixel = _pixel(color)
    reach = thickness/2 + .5
    coverage = {}
    phase = 0
    for (x, y), (u, v) in zip(points, points[1:]):
        length = hypot(u-x, v-y)
        if not length:
            continue
        dx, dy = (u-x)/length, (v-y)/length
        for j in range(max(0, floor(min(y, v)-reach)), min(height, ceil(max(y, v)+reach))):
            # Limita a varredura à faixa do traço, mesmo em diagonais longas.
            lo, hi = min(x, u)-reach, max(x, u)+reach
            if dy:
                center = x + (j+.5-y)*dx/dy
                extent = reach/abs(dy)
                lo, hi = max(lo, center-extent), min(hi, center+extent)
            for i in range(max(0, floor(lo)), min(width, ceil(hi))):
                a, b = i+.5-x, j+.5-y
                t = min(length, max(0, a*dx + b*dy))
                if dash and (phase+t) % (2*dash) >= dash:
                    continue
                alpha = round(255 * min(1, reach-hypot(a-t*dx, b-t*dy)))
                offset = (j*width+i)*4
                if alpha > coverage.get(offset, 0):
                    coverage[offset] = alpha
        phase += length
    for offset, alpha in coverage.items():
        _cover(buf, offset, pixel, alpha)
