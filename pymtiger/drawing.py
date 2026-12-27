"""Lista de desenho em coordenadas locais, sem dependência de janela."""
from dataclasses import dataclass
from functools import cached_property
from math import isfinite
from .borders import check_border
from .colors import mix
from .icons import draw_icon


@dataclass(frozen=True)
class Command:
    operation: str
    args: tuple


class _Polyline(tuple):
    """Pares imutáveis da curva atual, reutilizados entre quadros."""

    y_bounds = None

    def translated(self, dx, dy):
        """Calcule a faixa nativa enquanto aplica o deslocamento do cartão."""
        low = high = self[0][1] + dy
        points = []
        for x, y in self:
            y += dy
            if y < low:
                low = y
            elif y > high:
                high = y
            points.append((x + dx, y))
        line = _Polyline(points)
        line.y_bounds = low, high
        return line

    @cached_property
    def svg_points(self):
        return " ".join("%g,%g" % pair for pair in self)


class Drawing:
    def __init__(self, width, height, *, pixel_font=False):
        self.pixel_font = pixel_font
        self.width = width
        self.height = height
        self.commands = []

    def background_layer(self):
        """Camada desenhada antes do conteúdo, em ordem de inserção."""
        if not hasattr(self, "_background"):
            self._background = Drawing(self.width, self.height, pixel_font=self.pixel_font)
            self.commands.insert(0, Command("group", (0, 0, self._background.commands)))
        return self._background

    def gradient_panel(self, x, y, width, height, top, bottom, radius=15, *,
                       border="#40617e", shadow="#000410", highlight="#547692"):
        if min(width, height) <= 2 or radius < 1:
            raise ValueError("Geometria inválida")
        radius = min(radius, (min(width, height)-1)//2)
        self.shadow(x, y+4, width, height, shadow, .85, radius, 3)
        self.rect(x, y, width, height, border, radius)
        x, y, width, height, radius = x+1, y+1, width-2, height-2, radius-1
        self.rect(x, y, width, height, bottom, radius)
        # Preserva os cantos arredondados acima e abaixo da faixa de transição.
        if radius:
            self.rect(x, y, width, 2*radius, top, radius)
        self.gradient(x, y+radius, width, height-2*radius, top, bottom, steps=None)
        self.rect(x+radius, y, width-2*radius, 1, highlight)

    def shimmer_strip(self, x, y, width, height, radius, effect):
        color = effect.color
        left, right = x + radius + 4, x + width - radius - 4
        base = y + height - 6
        self.segment(left, base, right, base, mix("#0b1422", color, .42), 2)
        center = left - 25 + (right - left + 50) * effect.phase
        for span, intensity in ((24, .62), (16, .8), (9, 1)):
            a, b = max(left, center - span), min(right, center + span)
            if a < b:
                self.segment(a, base, b, base, mix("#0b1422", color, intensity), 2)
        if left + 3 <= center <= right - 3:
            self.segment(center - 3, base, center + 3, base, "#edffff", 2)

    def show_pc(self, title="PyMTiger"):
        """Exibe o desenho em janela local, sem exportar arquivos."""
        from .native_ui import CanvasWindow, show_window
        return show_window(CanvasWindow(self, title))

    def flattened(self, dx=0, dy=0, commands=None):
        """Traduz grupos para coordenadas da janela nativa."""
        for cmd in self.commands if commands is None else commands:
            op, args = cmd.operation, cmd.args
            if op == "clip_end":
                yield cmd
            elif op == "group":
                x, y, children = args
                yield from self.flattened(dx+x, dy+y, children)
            elif op == "raw_svg":
                raise ValueError("Fragmentos SVG exigem o exportador SVG")
            elif op == "title":
                continue
            elif op == "rect" and args[4] in (None, "none"):
                x, y, w, h, _, _, stroke, thickness = args
                if stroke:
                    x, y = x+dx, y+dy
                    points = ((x, y), (x+w, y), (x+w, y+h), (x, y+h), (x, y))
                    yield Command("line", (points, stroke, thickness, False))
            elif op == "arc":
                from math import cos, sin, radians, ceil
                x, y, radius, start, sweep, color, thickness = args
                count = max(1, ceil(abs(sweep)/4))
                angles = (radians(start + sweep*i/count) for i in range(count+1))
                points = tuple((x+dx+radius*cos(a), y+dy+radius*sin(a)) for a in angles)
                yield Command("line", (points, color, thickness, False))
            elif op == "gradient_rect":
                x, y, w, h, radius, top, bottom, key = args
                if round(h) > 0:
                    yield Command("smooth_gradient", (x+dx, round(y+dy), w, round(h),
                                                      top, bottom, 1., 1., False))
            elif not dx and not dy:
                yield cmd
            elif op in ("line", "bezier", "polygon"):
                # Evite metadados para os muitos trechos curtos entre lacunas.
                if isinstance(args[0], _Polyline) and len(args[0]) >= 16:
                    points = args[0].translated(dx, dy)
                else:
                    points = tuple((x+dx, y+dy) for x, y in args[0])
                yield Command(op, (points, *args[1:]))
            elif op == "segment":
                x, y, u, v = args[:4]
                yield Command(op, (x+dx, y+dy, u+dx, v+dy, *args[4:]))
            else:
                yield Command(op, (args[0]+dx, args[1]+dy, *args[2:]))

    def add(self, operation, *args):
        self.commands.append(Command(operation, args))

    def effect(self, x, y, width, height, effects, radius=0, **style):
        from .effects import apply
        apply(self, x, y, width, height, effects, radius, **style)

    def text(self, x, y, value, color, size=14, anchor="start", weight=600):
        if self.pixel_font:
            from .pixel_font import draw
            return draw(self, x, y, value, color, size, anchor)
        self.add("text", x, y, str(value), color, size, anchor, weight)

    def rect(self, x, y, width, height, fill, radius=0, stroke=None, thickness=1):
        self.add("rect", x, y, width, height, fill, radius, stroke, thickness)

    def overlay(self, x, y, width, height, fill, opacity, radius=0):
        """Sobrepõe uma cor às camadas anteriores com opacidade de 0 a 1."""
        if not 0 <= opacity <= 1 or min(width, height, radius) < 0:
            raise ValueError("Opacidade ou dimensões inválidas")
        self.add("overlay", x, y, width, height, fill, radius, float(opacity))

    def shadow(self, x, y, width, height, fill="#000000", opacity=0.18, radius=0, blur=2):
        """Sombra gaussiana com desvio padrão em pixels lógicos."""
        if (any(type(n) is not int for n in (x, y, width, height, radius, blur))
                or min(width, height, radius) < 0 or not 0 <= blur <= 32
                or not 0 <= opacity <= 1):
            raise ValueError("Geometria, desfoque ou opacidade inválidos")
        self.add("shadow", x, y, width, height, fill, radius, float(opacity), blur)

    def gradient(self, x, y, width, height, start, end, *, horizontal=False, steps=64,
                 opacity=1, end_opacity=None):
        """Gradiente linear em faixas inteiras, vertical por padrão."""
        if end_opacity is None:
            end_opacity = opacity
        if not (0 <= opacity <= 1 and 0 <= end_opacity <= 1):
            raise ValueError("Opacidade fora do intervalo [0, 1]")
        if steps is None:
            if any(type(n) is not int or n < 1 for n in (width, height)):
                raise ValueError("Use dimensões positivas")
            mix(start, end, 0)  # Valida as duas cores antes da pintura.
            self.add("smooth_gradient", x, y, width, height, start, end,
                     float(opacity), float(end_opacity), bool(horizontal))
            return
        if any(type(n) is not int or n < 1 for n in (width, height, steps)) or steps > 256:
            raise ValueError("Use dimensões positivas e de 1 a 256 faixas")
        extent = width if horizontal else height
        count = min(steps, extent)
        for i in range(count):
            offset = i * extent // count
            size = (i + 1) * extent // count - offset
            t = i / max(1, count - 1)
            color = mix(start, end, t)
            box = (x + offset, y, size, height) if horizontal else (x, y + offset, width, size)
            if opacity == end_opacity == 1:
                self.rect(*box, color)
            else:
                self.overlay(*box, color, opacity + (end_opacity - opacity) * t)

    def ellipse(self, x, y, rx, ry, fill):
        if not all(map(isfinite, (x, y, rx, ry))) or min(rx, ry) < 0:
            raise ValueError("Centro ou raios inválidos")
        if rx and ry:
            self.add("ellipse", x, y, rx, ry, fill)

    def image(self, x, y, width, height, picture):
        from .picture import Picture
        if not isinstance(picture, Picture):
            picture = Picture(picture)
        picture.draw(self, x, y, width, height)

    def border(self, x, y, width, height, border, *, phase=None):
        if check_border(border):
            if border.style == "animated" and phase is None:
                self.animated_border = True
                if getattr(self, "reduce_motion", False):
                    phase = 0
            border.draw(self, x, y, width, height, phase=phase)

    def icon(self, x, y, name, color, size=20, *, border=None):
        """Desenha um símbolo a partir do canto superior esquerdo."""
        draw_icon(self, x, y, name, color, size)
        self.border(x, y, size, size, border if border is not None else getattr(name, "border", None))

    def circle(self, x, y, radius, fill):
        if not all(map(isfinite, (x, y, radius))) or radius < 0:
            raise ValueError("Centro ou raio inválido")
        if radius:
            self.add("circle", x, y, radius, fill)

    def polygon(self, points, fill, stroke=None, thickness=1):
        points = tuple((x, y) for x, y in points)
        if (len(points) < 3 or not all(isfinite(v) for p in points for v in p)
                or not isfinite(thickness) or thickness <= 0):
            raise ValueError("Polígono ou espessura inválidos")
        self.add("polygon", points, fill or "none", stroke or "none", thickness)

    def bezier(self, points, color, thickness=1, dashed=False):
        points = tuple((x, y) for x, y in points)
        if (len(points) not in (3, 4) or not all(isfinite(v) for p in points for v in p)
                or not isfinite(thickness) or thickness <= 0):
            raise ValueError("Use três ou quatro pontos finitos e espessura positiva")
        self.add("bezier", points, color, thickness, dashed)

    def line(self, points, color, thickness=1, dashed=False):
        if not isinstance(points, _Polyline):
            points = tuple((x, y) for x, y in points)
        self.add("line", points, color, thickness, dashed)

    def segment(self, x1, y1, x2, y2, color, thickness=1, dashed=False):
        self.add("segment", x1, y1, x2, y2, color, thickness, dashed)

    def group(self, x, y, drawing):
        self.add("group", x, y, tuple(drawing.commands))

    def append(self, fragment):
        """Compatibilidade com extensões SVG da versão 0.2."""
        self.add("raw_svg", fragment)

    def extend(self, fragments):
        for fragment in fragments:
            self.append(fragment)

    def replay(self, target):
        """Envia as operações em ordem para uma superfície de desenho."""
        _replay_commands(self.commands, target)


def _replay_commands(commands, target):
    for command in commands:
        if command.operation == "group":
            x, y, children = command.args
            target.push(x, y)
            try:
                _replay_commands(children, target)
            finally:
                target.pop()
        else:
            getattr(target, command.operation)(*command.args)
