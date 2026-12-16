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

    def rect(self, x, y, width, height, fill, radius, stroke, thickness):
        border = f' stroke="{escape(stroke)}" stroke-width="{thickness}"' if stroke else ""
        self.parts.append(f'<rect x="{x}" y="{y}" width="{width}" height="{height}" '
                          f'rx="{radius}" fill="{escape(fill or "none")}"{border}/>')

    def polygon(self, points, fill, stroke):
        coords = " ".join(f"{x:.2f},{y:.2f}" for x, y in points)
        self.parts.append(f'<polygon points="{coords}" fill="{escape(fill)}" '
                          f'stroke="{escape(stroke)}" stroke-width="0.7" stroke-linejoin="round"/>')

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
