"""Bordas compartilhadas entre os desenhos e os controles HTML."""
from dataclasses import dataclass
from math import ceil, cos, isfinite, pi, sin
from time import monotonic

from .colors import mix

STYLES = ("solid", "dashed", "dotted", "double", "rounded", "gradient",
          "neon", "glass", "metallic", "inset", "outset", "groove",
          "ridge", "animated", "none")
STATES = ("hover", "focus", "pressed", "disabled")


def _number(value):
    if type(value) not in (int, float) or not 0 <= value <= 1000000:
        raise ValueError("Medida inválida")
    return value


def _four(value):
    values = value if isinstance(value, tuple) else (value,) * 4
    if len(values) != 4:
        raise ValueError("Use uma medida ou uma tupla de quatro medidas")
    return tuple(map(_number, values))


def check_border(value):
    if value is not None and not isinstance(value, Border):
        raise TypeError("Esperado Border ou None")
    return value


@dataclass(frozen=True)
class Border:
    style: str = "solid"
    color: str = "#38bdf8"
    width: float | tuple = 1
    radius: float | tuple = 0
    glow: float = 0
    opacity: float = 1
    colors: tuple = ()
    speed: float = 1
    hover: "Border | None" = None
    focus: "Border | None" = None
    pressed: "Border | None" = None
    disabled: "Border | None" = None

    def __post_init__(self):
        if type(self.style) is not str or self.style not in STYLES:
            raise ValueError("Estilo de borda inválido")
        _four(self.width)
        _four(self.radius)
        if _number(self.opacity) > 1 or _number(self.glow) > 128 or _number(self.speed) < .001:
            raise ValueError("Confira opacidade, brilho e velocidade")
        if not isinstance(self.colors, tuple) or len(self.colors) == 1:
            raise ValueError("Use uma tupla de duas ou mais cores")
        for color in (self.color, *self.colors):
            if type(color) is not str:
                raise ValueError("Use #RRGGBB")
            mix(color, color, 0)
        for name in STATES:
            check_border(getattr(self, name))

    @property
    def corners(self):
        return _four(12 if self.style == "rounded" and self.radius == 0 else self.radius)

    @property
    def palette(self):
        if self.colors:
            return self.colors
        if self.style == "metallic":
            return ("#475569", "#f8fafc", "#64748b", "#e2e8f0", "#334155")
        return (self.color, "#ffffff")

    def resolve(self, *, disabled=False, pressed=False, focus=False, hover=False):
        for active, variant in ((disabled, self.disabled), (pressed, self.pressed),
                                (focus, self.focus), (hover, self.hover)):
            if active and (variant or disabled):
                return variant or self
        return self

    def draw(self, frame, x, y, w, h, *, phase=None):
        if not all(map(isfinite, (x, y, w, h))) or min(w, h) <= 0:
            raise ValueError("Área de borda inválida")
        if self.style == "none" or not self.opacity:
            return
        if phase is None:
            phase = monotonic() * self.speed
        if not isfinite(phase):
            raise ValueError("Fase inválida")
        limit = min(w, h) / 2
        widths = [min(limit, v) for v in _four(self.width)]
        radii = [min(limit, v) for v in self.corners]
        for side, width in enumerate(widths):
            if not width:
                continue
            length = (w, h)[side % 2]
            start, end = radii[side], radii[(side+1) % 4]
            def point(u, v, side=side):
                return ((x+u, y+v), (x+w-v, y+u), (x+w-u, y+h-v), (x+v, y+h-u))[side]

            glow = self.glow or (6 if self.style == "neon" else 0)
            if glow:
                for k in range(4, 0, -1):
                    spread = glow*k/4
                    self._edge(frame, point, length, start, end, -spread,
                               width+2*spread, self.color, .08*self.opacity, "solid")
            for offset, thickness, color in self._layers(side, width, phase):
                alpha = self.opacity * (.6 if self.style == "glass" else 1)
                self._edge(frame, point, length, start, end, offset,
                           thickness, color, alpha, self.style)

    def css(self, selector):
        """Regras de um controle, incluindo as variantes de estado."""
        rules = []
        variants = [(selector, self), (selector+":hover", self.hover),
                    (selector+":focus-within", self.focus),
                    (selector+":active", self.pressed),
                    (selector+":disabled", self.disabled or self)]
        for target, border in variants:
            if border is None:
                continue
            style = border.style
            kind = style if style in ("none", "double", "dashed", "dotted", "groove",
                                      "ridge", "inset", "outset") else "solid"
            width = " ".join(f"{v:g}px" for v in _four(border.width))
            radius = " ".join(f"{v:g}px" for v in border.corners)
            alpha = round(255*border.opacity*(.6 if style == "glass" else 1))
            color = f"{border.color}{alpha:02x}"
            image = "none"
            if style in ("gradient", "metallic"):
                stops = ",".join(f"{c}{alpha:02x}" for c in border.palette)
                image = f"linear-gradient(90deg,{stops}) 1"
            glow = border.glow or (6 if style == "neon" else 0)
            shadow = ""
            if glow and style != "none":
                shadow = f"box-shadow:0 0 {glow:g}px {color} !important;"
            animation = "none"
            if style == "animated":
                first, last = border.palette[0], border.palette[-1]
                name = f"pulse{first[1:]}{last[1:]}{alpha:02x}"
                rules.append(f"@keyframes {name}{{from{{border-color:{first}{alpha:02x}}}"
                             f"to{{border-color:{last}{alpha:02x}}}}}")
                animation = f"{name} {.5/border.speed:g}s ease-in-out infinite alternate"
            rules.append(f"{target}{{border:{kind} {color};border-width:{width};"
                         f"border-radius:{radius};border-image:{image};"
                         f"{shadow}animation:{animation}}}")
            if style == "animated":
                rules.append(f"@media(prefers-reduced-motion:reduce){{{target}{{animation:none}}}}")
        return "".join(rules)

    def _layers(self, side, width, phase):
        style, color = self.style, self.color
        if style == "double":
            yield 0, width/3, color
            yield 2*width/3, width/3, color
        elif style in ("groove", "ridge", "inset", "outset", "glass"):
            light = (side in (0, 3)) == (style in ("ridge", "outset", "glass"))
            count = 2 if style in ("groove", "ridge") else 1
            for i in range(count):
                shade = "#ffffff" if light != bool(i) else "#000000"
                yield i*width/count, width/count, mix(color, shade, .42)
        else:
            if style == "animated":
                color = mix(self.palette[0], self.palette[-1], .5-.5*cos(2*pi*(phase % 1)))
            yield 0, width, color

    def _edge(self, frame, point, length, start, end, offset, thickness, color, alpha, style):
        # Cada lado inclui metade dos dois arcos adjacentes.
        mid = offset + thickness/2
        a, b = max(start, mid), min(length-end, length-mid)
        r, s = a-mid, length-b-mid
        arc = pi*r/4
        total = arc + b-a + pi*s/4
        if total <= 0:
            if thickness > 0:
                cx, cy = point(length/2, mid)
                frame.overlay(cx-thickness/2, cy-thickness/2, thickness, thickness,
                              color, alpha, min(start, end, thickness/2))
            return

        def position(t):
            if t < arc and r:
                angle = (arc-t)/r
                return point(a-r*sin(angle), a-r*cos(angle))
            if t > arc+b-a and s:
                angle = (t-arc-b+a)/s
                return point(b+s*sin(angle), length-b-s*cos(angle))
            return point(a+t-arc, mid)

        gradient = style in ("gradient", "metallic")
        def tint(t):
            if not gradient:
                return color
            stops = self.palette
            v = min(1, max(0, t/total))*(len(stops)-1)
            i = min(int(v), len(stops)-2)
            return mix(stops[i], stops[i+1], v-i)

        def dot(t):
            cx, cy = position(t)
            frame.overlay(cx-thickness/2, cy-thickness/2, thickness, thickness,
                          tint(t), alpha, thickness/2)

        unit = max(1, thickness, total/2048)
        if style == "dotted":
            n = max(1, round(total/(2*unit)))
            for i in range(n):
                dot(total*(i+.5)/n)
            return
        step = 5*unit if style == "dashed" else total
        for i in range(ceil(total/step)):
            lo = i*step
            hi = min(total, lo + (3*unit if style == "dashed" else step))
            cuts = [lo, *(t for t in (arc, arc+b-a) if lo < t < hi), hi]
            for left, right in zip(cuts, cuts[1:]):
                if right <= left:
                    continue
                curved = left < arc or right > arc+b-a
                n = min(128, max(1, ceil((right-left)/max(.75, thickness/2)))) if curved else 1
                if gradient:
                    n = max(n, ceil(64*(right-left)/total))
                if curved and alpha == 1 and not gradient:
                    points = [position(left+(right-left)*j/n) for j in range(n+1)]
                    frame.line(points, color, thickness)
                    continue
                for j in range(n):
                    u = left+(right-left)*j/n
                    v = left+(right-left)*(j+1)/n
                    if curved:
                        dot((u+v)/2)
                    else:
                        if not r and left == 0 and style != "dashed" and j == 0:
                            u -= thickness/2
                        if not s and right == total and style != "dashed" and j == n-1:
                            v += thickness/2
                        x1, y1 = point(a+u-arc, mid)
                        x2, y2 = point(a+v-arc, mid)
                        frame.overlay(min(x1,x2)-(thickness/2 if x1 == x2 else 0),
                                      min(y1,y2)-(thickness/2 if y1 == y2 else 0),
                                      abs(x2-x1) or thickness, abs(y2-y1) or thickness,
                                      tint((u+v)/2), alpha)
