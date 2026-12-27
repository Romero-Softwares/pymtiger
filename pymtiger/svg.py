"""Saída vetorial da PyMTiger."""
from html import escape
from functools import lru_cache
from math import cos, radians, sin

from .drawing import _Polyline


@lru_cache(maxsize=1)
def _lens_texture():
    import base64
    import struct
    import zlib

    def chunk(tag, body):
        return struct.pack(">I", len(body)) + tag + body + struct.pack(">I", zlib.crc32(tag+body))

    n = 129
    raw = bytearray()
    for j in range(n):
        raw.append(0)
        v = j/64-1
        for i in range(n):
            u = i/64-1
            bend = max(abs(u), abs(v))**2
            raw.extend((round(127.5*(1-u*bend)), round(127.5*(1-v*bend)), 0))
    png = (bytes.fromhex("89504e470d0a1a0a")
           + chunk(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
    return base64.b64encode(png).decode()


def _lens(x, y, w, h, strength):
    data = _lens_texture()
    scale = 2*min(strength, .45*min(w, h))
    return (f'<feImage x="{x}" y="{y}" width="{w}" height="{h}" preserveAspectRatio="none" '
            f'href="data:image/png;base64,{data}" result="lens"/>'
            f'<feDisplacementMap in="base" in2="lens" scale="{scale}" '
            'xChannelSelector="R" yChannelSelector="G"/>')


class SVG:
    def __init__(self):
        self.parts = []
        self.groups = []
        self.layers = []
        self.layer_start = 0

    def clip_start(self, x, y, width, height):
        key = f"viewport{len(self.parts)}"
        self.parts.append(f'<clipPath id="{key}"><rect x="{x}" y="{y}" '
                          f'width="{width}" height="{height}"/></clipPath>'
                          f'<g clip-path="url(#{key})">')

    def clip_end(self):
        self.parts.append("</g>")

    def push(self, x, y):
        self.groups.append((x, y))
        self.parts.append(f'<g transform="translate({x} {y})">')

    def pop(self):
        self.groups.pop()
        self.parts.append("</g>")

    def raw_svg(self, fragment):
        self.parts.append(fragment)

    def framebuffer(self, width, height, w, h, data, order="RGBA"):
        from base64 import b64encode
        from .png import png
        if order == "BGRA":
            data = bytearray(data)
            data[0::4], data[2::4] = data[2::4], data[0::4]
            data = bytes(data)
        encoded = b64encode(png(w, h, data)).decode("ascii")
        self.parts.append(f'<image xmlns:xlink="http://www.w3.org/1999/xlink" '
                          f'width="{width}" height="{height}" preserveAspectRatio="none" '
                          f'xlink:href="data:image/png;base64,{encoded}"/>')

    def effect(self, x, y, w, h, radius, effect):
        from .effects import Bloom, LiquidGlass, PointerGloss, Glass, Reflection, InnerShadow, Shimmer, axis
        key = f"fx{len(self.parts)}"
        box = f'x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}"'
        if isinstance(effect, InnerShadow):
            self.parts.append(
                f'<defs><filter id="{key}" color-interpolation-filters="sRGB">'
                f'<feGaussianBlur in="SourceAlpha" stdDeviation="{effect.blur}" result="blur"/>'
                '<feComposite in="SourceGraphic" in2="blur" operator="out"/></filter></defs>'
                f'<rect {box} fill="{effect.color}" opacity="{effect.opacity}" filter="url(#{key})"/>')
            return
        if isinstance(effect, (Glass, Reflection, Bloom)):
            # Fecha as translações para referenciar o fundo em coordenadas globais.
            dx = sum(u for u, v in self.groups)
            dy = sum(v for u, v in self.groups)
            self.parts.insert(self.layer_start, f'<g id="{key}src">')
            self.parts.append('</g>'*(1+len(self.groups)))
            self.layers.append((key+"src", None))
            self.parts.append(f'<g id="{key}layer" transform="translate({dx} {dy})">')
            self.parts.append(f'<defs><clipPath id="{key}clip"><rect {box}/></clipPath>')
            transform = f'translate({-dx} {-dy})'
            if isinstance(effect, Reflection):
                region = x+dx, y+dy-h, x+dx+w, y+dy
                self.parts.append(
                    f'<linearGradient id="{key}fade" x2="0%" y2="100%">'
                    f'<stop stop-color="white" stop-opacity="{effect.opacity}"/>'
                    '<stop offset="1" stop-color="white" stop-opacity="0"/></linearGradient>'
                    f'<mask id="{key}"><rect {box} fill="url(#{key}fade)"/></mask>')
                transform = f'translate(0 {2*y}) scale(1 -1) {transform}'
                attr = "mask"
            else:
                if isinstance(effect, Bloom):
                    if effect.threshold == 1 or not effect.intensity:
                        primitives = '<feOffset dx="0" dy="0"/>'
                    else:
                        slope = 1/(1-effect.threshold)
                        primitives = (
                            '<feColorMatrix type="luminanceToAlpha"/>'
                            '<feComponentTransfer result="maskLight">'
                            f'<feFuncA type="linear" slope="{slope}" intercept="{1-slope}"/>'
                            '</feComponentTransfer>'
                            '<feComposite in="SourceGraphic" in2="maskLight" operator="in"/>'
                            f'<feGaussianBlur stdDeviation="{effect.blur}" result="light"/>'
                            '<feComposite in="SourceGraphic" in2="light" operator="arithmetic" '
                            f'k2="1" k3="{float(effect.intensity)}"/>')
                else:
                    primitives = f'<feGaussianBlur stdDeviation="{effect.blur}" result="base"/>'
                    if isinstance(effect, LiquidGlass):
                        primitives += _lens(x, y, w, h, effect.strength)
                pad = effect.blur*3
                region = x+dx-pad, y+dy-pad, x+dx+w+pad, y+dy+h+pad
                self.parts.append(
                    f'<filter id="{key}" filterUnits="userSpaceOnUse" x="{x-pad}" y="{y-pad}" '
                    f'width="{w+2*pad}" height="{h+2*pad}" color-interpolation-filters="sRGB">'
                    f'{primitives}</filter>')
                attr = "filter"
            # Não encadeie filtros de painéis que não atingem a região de leitura.
            left, top, right, bottom = region
            refs = "".join(
                f'<use xlink:href="#{name}"/>' for name, bounds in self.layers
                if bounds is None or (bounds[0] < right and bounds[2] > left
                                      and bounds[1] < bottom and bounds[3] > top))
            self.parts.append(
                f'</defs><g clip-path="url(#{key}clip)"><g {attr}="url(#{key})">'
                f'<g xmlns:xlink="http://www.w3.org/1999/xlink" transform="{transform}">'
                f'{refs}</g></g></g></g>')
            self.layers.append((key+"layer", (x+dx, y+dy, x+dx+w, y+dy+h)))
            self.layer_start = len(self.parts)
            for u, v in self.groups:
                self.parts.append(f'<g transform="translate({u} {v})">')
            return
        tag = "radialGradient" if effect.radial else "linearGradient"
        coords = ""
        if isinstance(effect, PointerGloss):
            cx, cy = effect.center
            coords = f'cx="{cx}" cy="{cy}" data-gloss="1"'
        if not effect.radial:
            u, v = axis(effect.angle, w, h)
            coords = (f'gradientUnits="userSpaceOnUse" x1="{x+(w-u)/2}" y1="{y+(h-v)/2}" '
                      f'x2="{x+(w+u)/2}" y2="{y+(h+v)/2}"')
        stops = "".join(f'<stop offset="{t}" stop-color="{color}" stop-opacity="{a}"/>'
                        for t, color, a in effect.stops())
        if isinstance(effect, Shimmer) and effect.period:
            stops += (f'<animateTransform attributeName="gradientTransform" type="translate" '
                      f'from="{-u} {-v}" to="{u} {v}" dur="{effect.period}s" repeatCount="indefinite"/>')
        self.parts.append(f'<defs><{tag} id="{key}" {coords}>{stops}</{tag}></defs>'
                          f'<rect {box} fill="url(#{key})"/>')

    def title(self, value):
        self.parts.append(f"<title>{escape(value)}</title>")

    def text(self, x, y, value, color, size, anchor, weight, family=None, fallback="sans-serif"):
        font = f' font-family="{escape(family)}, {escape(fallback)}"' if family else ""
        self.parts.append(f'<text x="{x}" y="{y}" fill="{escape(color)}" font-size="{size}" '
                          f'text-anchor="{escape(anchor)}" font-weight="{weight}"{font}>{escape(value)}</text>')

    def overlay(self, x, y, width, height, fill, radius, opacity):
        self.parts.append(f'<rect x="{x}" y="{y}" width="{width}" height="{height}" '
                          f'rx="{radius}" fill="{escape(fill)}" fill-opacity="{opacity}"/>')

    def smooth_gradient(self, x, y, width, height, start, end, a, b, horizontal):
        extent = width if horizontal else height
        if extent == 1:
            return self.overlay(x, y, width, height, start, 0, a)
        key = f"gradient{len(self.parts)}"
        lo, hi = .5 / extent, 1 - .5 / extent
        axis = (lo, 0, hi, 0) if horizontal else (0, lo, 0, hi)
        x1, y1, x2, y2 = axis
        self.parts.append(
            f'<defs><linearGradient id="{key}" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}">'
            f'<stop offset="0" stop-color="{escape(start)}" stop-opacity="{a}"/>'
            f'<stop offset="1" stop-color="{escape(end)}" stop-opacity="{b}"/>'
            f'</linearGradient></defs>')
        self.rect(x, y, width, height, f"url(#{key})", 0, None, 1)

    def shadow(self, x, y, width, height, fill, radius, opacity, blur):
        if not blur:
            return self.overlay(x, y, width, height, fill, radius, opacity)
        key = f"shadow{len(self.parts)}"
        pad = 3 * blur
        self.parts.append(
            f'<defs><filter id="{key}" filterUnits="userSpaceOnUse" '
            f'x="{x-pad}" y="{y-pad}" width="{width+2*pad}" height="{height+2*pad}">'
            f'<feGaussianBlur stdDeviation="{blur}"/></filter></defs>'
            f'<g filter="url(#{key})">')
        self.overlay(x, y, width, height, fill, radius, opacity)
        self.parts.append("</g>")

    def rect(self, x, y, width, height, fill, radius, stroke, thickness):
        border = f' stroke="{escape(stroke)}" stroke-width="{thickness}"' if stroke else ""
        self.parts.append(f'<rect x="{x}" y="{y}" width="{width}" height="{height}" '
                          f'rx="{radius}" fill="{escape(fill or "none")}"{border}/>')

    def ellipse(self, x, y, rx, ry, fill):
        self.parts.append(f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" fill="{escape(fill)}"/>')

    def bezier(self, points, color, thickness, dashed):
        x, y = points[0]
        op = "Q" if len(points) == 3 else "C"
        coords = " ".join(f"{u} {v}" for u, v in points[1:])
        dash = ' stroke-dasharray="5 5"' if dashed else ""
        self.parts.append(f'<path d="M{x} {y} {op}{coords}" fill="none" stroke="{escape(color)}" '
                          f'stroke-width="{thickness}" stroke-linecap="round"{dash}/>')

    def polygon(self, points, fill, stroke, thickness=0.7):
        coords = " ".join(f"{x:.2f},{y:.2f}" for x, y in points)
        self.parts.append(f'<polygon points="{coords}" fill="{escape(fill)}" '
                          f'fill-rule="evenodd" stroke="{escape(stroke)}" stroke-width="{thickness}" '
                          f'stroke-linejoin="round"/>')

    def line(self, points, color, thickness, dashed):
        coords = (points.svg_points if isinstance(points, _Polyline)
                  else " ".join(f"{x:g},{y:g}" for x, y in points))
        dash = ' stroke-dasharray="5 5"' if dashed else ""
        self.parts.append(f'<polyline points="{coords}" fill="none" stroke="{escape(color)}" '
                          f'stroke-width="{thickness}" stroke-linejoin="round"{dash}/>')

    def segment(self, x1, y1, x2, y2, color, thickness, dashed):
        dash = ' stroke-dasharray="5 5"' if dashed else ""
        self.parts.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" '
                          f'stroke="{escape(color)}" stroke-width="{thickness}"{dash}/>')

    def circle(self, x, y, radius, color):
        self.parts.append(f'<circle cx="{x}" cy="{y}" r="{radius}" fill="{escape(color)}"/>')

    def arc(self, x, y, radius, start, sweep, color, thickness):
        def point(angle):
            a = radians(angle)
            return f"{x + radius*cos(a):.4f} {y + radius*sin(a):.4f}"
        self.parts.append(f'<path d="M{point(start)} A{radius} {radius} 0 {int(sweep > 180)} '
                          f'1 {point(start+sweep)}" stroke="{escape(color)}" '
                          f'stroke-width="{thickness}" stroke-linecap="round" fill="none"/>')

    def gradient_rect(self, x, y, width, height, radius, top, bottom, key):
        self.parts.append(f'<linearGradient id="level{int(key)}" x2="0%" y2="100%">'
                          f'<stop stop-color="{escape(top)}"/><stop offset="1" '
                          f'stop-color="{escape(bottom)}"/></linearGradient>')
        self.rect(x, y, width, height, f"url(#level{int(key)})", radius, None, 1)


def render(drawing, font=None):
    target = SVG()
    drawing.replay(target)
    body = "".join(target.parts)
    if font is None:
        return body
    if 'data-gloss="1"' in body:
        body += """<script><![CDATA[
        (() => {
            const svg = document.currentScript?.ownerSVGElement || document.documentElement;
            for (const g of svg.querySelectorAll('[data-gloss]')) {
                const box = g.parentNode.nextElementSibling;
                const origin = [g.getAttribute('cx'), g.getAttribute('cy')];
                function update(e) {
                    let [u,v] = origin;
                    if(e.type === 'pointermove'){
                        const p = new DOMPoint(e.clientX,e.clientY).matrixTransform(box.getScreenCTM().inverse());
                        const b = box.getBBox();
                        const x = (p.x-b.x)/b.width, y = (p.y-b.y)/b.height;
                        if(x>=0 && x<=1 && y>=0 && y<=1) [u,v]=[x,y];
                    }
                    g.setAttribute('cx',u);
                    g.setAttribute('cy',v);
                }
                svg.addEventListener('pointermove',update);
                svg.addEventListener('pointerleave',update);
            }
        })();
        ]]></script>"""
    w, h = drawing.width, drawing.height
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" '
            f'width="{w}" height="{h}" font-family="Cantarell, {escape(font)}, sans-serif">'
            f'{body}</svg>')
