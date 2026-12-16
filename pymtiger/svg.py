"""Saída vetorial da PyMTiger."""
from html import escape
from math import cos, radians, sin


class SVG:
    def __init__(self):
        self.parts = []

    def push(self, x, y):
        self.parts.append(f'<g transform="translate({x} {y})">')

    def pop(self):
        self.parts.append("</g>")

    def raw_svg(self, fragment):
        self.parts.append(fragment)

    def title(self, value):
        self.parts.append(f"<title>{escape(value)}</title>")

    def text(self, x, y, value, color, size, anchor, weight):
        self.parts.append(f'<text x="{x}" y="{y}" fill="{escape(color)}" font-size="{size}" '
                          f'text-anchor="{escape(anchor)}" font-weight="{weight}">{escape(value)}</text>')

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
        self.pop()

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
        coords = " ".join(f"{x:g},{y:g}" for x, y in points)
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
    w, h = drawing.width, drawing.height
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" '
            f'width="{w}" height="{h}" font-family="Cantarell, {escape(font)}, sans-serif">'
            f'{body}</svg>')
