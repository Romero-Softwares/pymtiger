from functools import lru_cache
from html import escape
from itertools import chain
from math import isfinite
from re import fullmatch
from .drawing import Drawing, _Polyline
from .svg import render

from .colors import mix
from .core import DARK
from .process import fit

from .icons import ICONS, validate_icon


@lru_cache(maxsize=16)
def _curve_axis(span, left):
    return tuple(340 - offset * (340-left) / span for offset in range(span, -1, -1))


class Instrument:
    """Instrumento extensível. draw recebe a lista de desenho do quadro."""

    def __init__(self, signal, *, icon="pulse", effects=None):
        self.effects = effects
        validate_icon(icon)
        self.signal = signal
        self.icon = icon

    def svg(self, theme=DARK, *, key=0):
        return render(self.drawing(theme, key=key))

    def drawing(self, theme=DARK, *, key=0):
        s = self.signal
        color = {"Normal": theme.accent, "Atenção": theme.warning,
                 "Sem dados": theme.muted}.get(s.state, theme.danger)
        reading = "—" if s.value is None else f"{s.value:.1f}".replace(".", ",")
        name = str(s.name)
        title = fit(name, 163, 15)
        parts = Drawing(360, 250)
        parts.add("title", f"{name} • {reading} {s.unit} • {s.state}")
        parts.effect(1, 1, 358, 248, self.effects, 14, fill=theme.panel, stroke=theme.line)
        icon = Drawing(20, 20)
        icon.icon(0, 0, self.icon, color)
        parts.group(18, 15, icon)
        parts.text(47, 30, title, theme.text, 15)
        parts.text(342, 30, s.state, color, 13, "end")
        self.draw(parts, theme, color, reading, int(key))
        return parts

    def draw(self, parts, theme, color, reading, key):
        raise NotImplementedError

    def curve(self, parts, color, top, bottom, left=20):
        s = self.signal
        segment = []
        count = len(s.history)
        span = s.history.maxlen - 1
        # Limita a memória retida para sinais com históricos muito grandes.
        axis = _curve_axis(span, left) if span < 1024 else None
        start = span + 1 - count
        for i, value in enumerate(chain(s.history, (None,))):
            if value is None:
                if len(segment) == 1:
                    x, y = segment[0]
                    parts.add("circle", x, y, 3, color)
                elif segment:
                    parts.line(_Polyline(segment), color, 2.5)
                segment.clear()
                continue
            x = axis[start+i] if axis else 340 - (count-1-i)*(340-left)/span
            segment.append((x, bottom - s.ratio(value)*(bottom-top)))


def label(x, y, text, color, size=14, anchor="start"):
    return (f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" '
            f'text-anchor="{anchor}" font-weight="600">{escape(str(text))}</text>')


class Metric(Instrument):
    def draw(self, parts, theme, color, reading, key):
        parts.text(20, 102, reading, theme.text, 42)
        parts.text(340, 102, self.signal.unit, theme.muted, 18, "end")
        self.curve(parts, color, 134, 228)


class Sparkline(Instrument):
    """Curva compacta com a última leitura e lacunas de aquisição."""

    def draw(self, parts, theme, color, reading, key):
        parts.text(20, 78, f"{reading} {self.signal.unit}", theme.text, 24)
        self.curve(parts, color, 98, 222)


class Histogram(Instrument):
    """Distribuição das leituras dentro da escala do sinal."""

    def __init__(self, signal, *, bins=10, icon="pulse", effects=None):
        super().__init__(signal, icon=icon, effects=effects)
        if type(bins) is not int or not 1 <= bins <= 80:
            raise ValueError("Use de 1 a 80 classes")
        self.bins = bins

    def _cuts(self):
        s = self.signal
        return self._scale_cuts(s.low, s.high, self.bins)

    @staticmethod
    @lru_cache(maxsize=64, typed=True)
    def _scale_cuts(low, high, bins):
        # Round only the final edge so exact boundary samples stay in their bin.
        if type(low) in (int, float) and type(high) in (int, float):
            denominator = bins
            if type(low) is float or type(high) is float:
                # Binary float denominators are powers of two, so the larger
                # one is a common denominator even for mixed int/float scales.
                a, b = low.as_integer_ratio()
                c, d = high.as_integer_ratio()
                common = max(b, d)
                low, high = a * (common // b), c * (common // d)
                denominator *= common
            base, span = low * bins, high - low
            return tuple((base + span * i) / denominator for i in range(1, bins))
        from fractions import Fraction
        low = Fraction(low)
        step = (Fraction(high) - low) / bins
        return tuple(float(low + step * i) for i in range(1, bins))

    def counts(self, *, values=None):
        """Frequências por classe, incluindo o máximo na última classe."""
        return self._counts(self._cuts(), values)

    def _counts(self, cuts, values):
        from bisect import bisect_right
        s = self.signal
        counts = [0] * self.bins
        for value in (s.history if values is None else values):
            if value is not None and s.low <= value <= s.high:
                counts[bisect_right(cuts, value)] += 1
        return tuple(counts)

    def csv(self, *, values=None):
        """CSV das classes [low, high), com limite final inclusivo."""
        from io import StringIO
        out = StringIO(newline="")
        self.write_csv(out, values=values)
        return out.getvalue()

    def write_csv(self, stream, *, values=None, header=True):
        import csv
        cuts = self._cuts()
        counts = self._counts(cuts, values)
        writer = csv.writer(stream)
        if header:
            writer.writerow(("low", "high", "count"))
        s = self.signal
        left = s.low
        for right, count in zip((*cuts, s.high), counts):
            writer.writerow((left, right, count))
            left = right

    def draw(self, parts, theme, color, reading, key):
        s = self.signal
        counts = self.counts()
        peak = max(counts)
        step = 320 / self.bins
        for i, count in enumerate(counts):
            if count:
                height = max(1, round(128 * count / peak))
                left = round(20 + i * step)
                right = round(20 + (i + 1) * step)
                parts.rect(left, 202-height, right-left-2, height, color)
        parts.text(20, 62, f"n = {sum(counts)}", theme.secondary, 13)
        parts.text(20, 225, f"{s.low:g}", theme.muted, 13)
        parts.text(340, 225, f"{s.high:g} {s.unit}", theme.muted, 13, "end")


class Heatmap(Instrument):
    """Matriz rolante de amostras com lacunas preservadas como células vazias."""

    def __init__(self, signal, rows, columns, *, low_color="#1c71d8",
                 high_color="#ff8994", icon="pulse", effects=None):
        from .plot import LivePlot

        self._live_plot = signal if isinstance(signal, LivePlot) else None
        if self._live_plot is not None:
            signal = self._live_plot.signal
        super().__init__(signal, icon=icon, effects=effects)
        if (type(rows) is not int or type(columns) is not int or
                not 1 <= rows <= 64 or not 1 <= columns <= 64):
            raise ValueError("Use de 1 a 64 linhas e colunas")
        if any(not isinstance(color, str) or not fullmatch(r"#[0-9a-fA-F]{6}", color)
               for color in (low_color, high_color)):
            raise ValueError("Use cores #RRGGBB")
        self.rows, self.columns = rows, columns
        self.low_color, self.high_color = low_color, high_color

    def matrix(self):
        """Retorna as amostras mais recentes em ordem de linha, com padding vazio."""
        count = self.rows * self.columns
        if self._live_plot is None:
            values = tuple(self.signal.history)[-count:]
        else:
            stop = self._live_plot.count
            start = max(0, stop - count, stop - self._live_plot.capacity)
            values = tuple(self._live_plot.sample(index)
                           for index in range(start, stop))
        values = (None,) * (count - len(values)) + values
        return tuple(tuple(values[start:start + self.columns])
                     for start in range(0, count, self.columns))

    def mesh(self, height_scale=1.0):
        """Create an upward-facing 3D surface, leaving faces around gaps open.

        Return ``None`` when the matrix has no complete rectangular patch.
        """
        if (isinstance(height_scale, bool) or not isinstance(height_scale, (int, float)) or
                not isfinite(height_scale) or height_scale <= 0):
            raise ValueError("A escala de altura deve ser positiva e finita")
        if self.rows < 2 or self.columns < 2:
            return None
        from .scene import Mesh

        matrix = self.matrix()
        vertices, indices = [], []
        for row, values in enumerate(matrix):
            line = []
            z = 2 * row / (self.rows - 1) - 1
            for column, value in enumerate(values):
                if value is None:
                    line.append(None)
                    continue
                x = 2 * column / (self.columns - 1) - 1
                line.append(len(vertices))
                vertices.append((x, self.signal.ratio(value) * height_scale, z))
            indices.append(line)
        faces = []
        for row in range(self.rows - 1):
            for column in range(self.columns - 1):
                a = indices[row][column]
                b = indices[row][column + 1]
                c = indices[row + 1][column + 1]
                d = indices[row + 1][column]
                if None not in (a, b, c, d):
                    faces.append((a, d, c, b))
        return Mesh(vertices, faces) if faces else None

    def csv(self, *, header=True):
        """Return the current matrix as rectangular CSV with empty gap cells."""
        from io import StringIO

        stream = StringIO(newline="")
        self.write_csv(stream, header=header)
        return stream.getvalue()

    def write_csv(self, stream, *, header=True):
        """Write matrix rows to a text stream without filling acquisition gaps."""
        import csv

        writer = csv.writer(stream)
        if header:
            writer.writerow(("row", *range(self.columns)))
        for index, row in enumerate(self.matrix()):
            writer.writerow((index, *row))

    def draw(self, parts, theme, color, reading, key):
        left, top, width, height = 20, 58, 320, 140
        matrix = self.matrix()
        available = 0
        for row, values in enumerate(matrix):
            y0 = top + row * height // self.rows
            y1 = top + (row + 1) * height // self.rows
            for column, value in enumerate(values):
                x0 = left + column * width // self.columns
                x1 = left + (column + 1) * width // self.columns
                fill = None
                if value is not None:
                    fill = mix(self.low_color, self.high_color,
                               self.signal.ratio(value))
                    available += 1
                parts.rect(x0, y0, x1 - x0 - 1, y1 - y0 - 1,
                           fill, 0, theme.line, .5)
        parts.text(left, 222, f"{self.signal.low:g}", theme.muted, 12)
        parts.text(left + width, 222, f"{self.signal.high:g} {self.signal.unit}",
                   theme.muted, 12, "end")
        parts.text(left, 242, f"{available}/{self.rows * self.columns} amostras",
                   theme.text, 12)


class Trend(Instrument):
    def draw(self, parts, theme, color, reading, key):
        s = self.signal
        for i in range(5):
            y = 196 - 34*i
            parts.text(50, y+4, f"{s.low+i*(s.high-s.low)/4:g}", theme.muted, 12, "end")
            parts.segment(60, y, 340, y, theme.line)
        for limit, tint in ((s.warning, theme.warning), (s.alarm, theme.danger)):
            if limit is not None:
                y = 196 - 136*s.ratio(limit)
                parts.segment(60, y, 340, y, tint, dashed=True)
        self.curve(parts, theme.secondary, 60, 196, 60)
        parts.text(20, 230, f"{s.history.maxlen} amostras", theme.muted)
        parts.text(340, 230, f"{reading} {s.unit}", color, 16, "end")


class Gauge(Instrument):
    def draw(self, parts, theme, color, reading, key):
        s = self.signal
        ratio = 0 if s.value is None else s.ratio(s.value)
        for fraction, tint in ((1, theme.line), (ratio, color)):
            if fraction:
                parts.add("arc", 180, 143, 85, 140, 260*fraction, tint, 12)
        parts.text(180, 145, reading, theme.text, 30, "middle")
        parts.text(180, 171, s.unit, theme.muted, 15, "middle")
        for x, value in ((115, s.low), (245, s.high)):
            parts.text(x, 225, f"{value:g}", theme.muted, 13, "middle")


class Tank(Instrument):
    def draw(self, parts, theme, color, reading, key):
        s = self.signal
        height = 0 if s.value is None else 156*s.ratio(s.value)
        parts.rect(32, 54, 122, 168, None, 9, theme.muted, 2)
        parts.add("gradient_rect", 38, 216-height, 110, height, 4, color, theme.secondary, key)
        for i in range(1, 10):
            y = 216 - i*15.6
            parts.segment(33, y, 55 if i == 5 else 44, y, theme.panel, 3)
        parts.text(185, 140, reading, theme.text, 32)
        parts.text(185, 170, s.unit, theme.muted, 16)
