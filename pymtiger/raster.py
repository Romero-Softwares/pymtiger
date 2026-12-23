"""Rasterização em pixels físicos sobre o destino BGRA opaco do compositor."""
from functools import lru_cache
from itertools import chain
from math import ceil, floor, hypot, sqrt


def _pixel(color):
    red, green, blue = bytes.fromhex(color[1:])
    return bytes((blue, green, red, 255))


def _cover(buf, offset, pixel, alpha):
    if alpha >= 255:
        buf[offset:offset+4] = pixel
    elif alpha > 0:
        # Três canais BGRA sobre destino opaco, com arredondamento inteiro.
        remaining = 255 - alpha
        buf[offset] = (pixel[0]*alpha + buf[offset]*remaining + 127)//255
        buf[offset+1] = (pixel[1]*alpha + buf[offset+1]*remaining + 127)//255
        buf[offset+2] = (pixel[2]*alpha + buf[offset+2]*remaining + 127)//255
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
    first, last = max(0, top), min(height, bottom)
    middle, stop = max(first, top+radius), min(last, bottom-radius)
    if middle < stop:
        stride = width*4
        offset = middle*stride + max(0, left)*4
        for pos in range(offset, offset+(stop-middle)*stride, stride):
            buf[pos:pos+len(full)] = full
    if not radius:
        return
    for y in chain(range(first, min(last, middle)), range(max(first, stop), last)):
        row = min(y-top, bottom-1-y)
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


def _line_coverage(size, points, thickness, dash):
    width, height = size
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
    return coverage.items()


@lru_cache(maxsize=32)
def _axis_mask(width, x, y, u, v, thickness, dash):
    # Coordenadas relativas permitem reutilizar o traço ao mover o cursor.
    height = ceil(max(y, v) + thickness/2 + .5)
    if x == u and y < v:
        return tuple(_vertical_mask(width, x, y, v, thickness, dash))
    return tuple(_line_coverage((width, height), ((x, y), (u, v)), thickness, dash))


@lru_cache(maxsize=32)
def _vertical_rows(width, y, end, reach, dash):
    # A fase e a distância às extremidades não mudam ao mover só o x.
    rows = []
    for j in range(floor(y-reach), ceil(end+reach)):
        dy = j+.5-y
        t = min(end-y, max(0, dy))
        if not dash or t % (2*dash) < dash:
            rows.append((j*width*4, dy-t))
    return tuple(rows)


def _vertical_mask(width, x, y, end, thickness, dash):
    # Dentro do segmento a cobertura depende apenas da coluna.
    reach = thickness/2 + .5
    columns = [(i, i+.5-x) for i in range(floor(x-reach), ceil(x+reach))]
    def row(distance):
        for i, dx in columns:
            alpha = round(255 * min(1, reach-hypot(dx, distance)))
            if alpha > 0:
                yield i*4, alpha

    body = tuple(row(0))
    for offset, distance in _vertical_rows(width, y, end, reach, dash):
        for delta, alpha in body if not distance else row(distance):
            yield offset+delta, alpha


def line(buf, size, points, color, thickness=1, dash=0):
    """União de segmentos com extremidades redondas e fase contínua."""
    pixel = _pixel(color)
    if len(points) == 2 and 0 < thickness <= 4:
        (x, y), (u, v) = points
        width, height = size
        pad = ceil(thickness/2 + .5)
        if ((x == u or y == v)
                and max(abs(u-x), abs(v-y)) <= 1024
                and pad <= min(x, u) and max(x, u)+pad <= width
                and pad <= min(y, v) and max(y, v)+pad <= height):
            left, top = floor(min(x, u))-pad, floor(min(y, v))-pad
            base = (top*width+left)*4
            mask = _axis_mask(width, x-left, y-top, u-left, v-top, thickness, dash)
            for delta, alpha in mask:
                _cover(buf, base+delta, pixel, alpha)
            return
    for offset, alpha in _line_coverage(size, points, thickness, dash):
        _cover(buf, offset, pixel, alpha)
