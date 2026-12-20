from functools import lru_cache
from html import escape
from itertools import chain
from .drawing import Drawing, _Polyline
from .svg import render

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

    def draw(self, parts, theme, color, reading, key):
        s = self.signal
        counts = [0] * self.bins
        for value in s.history:
            if value is not None and s.low <= value <= s.high:
                counts[min(self.bins-1, int(s.ratio(value)*self.bins))] += 1
        peak = max(counts)
        step = 320 / self.bins
        for i, count in enumerate(counts):
            if count:
                height = max(1, round(128 * count / peak))
                parts.rect(round(20+i*step), 202-height, round(step)-2, height, color)
        parts.text(20, 62, f"n = {sum(counts)}", theme.secondary, 13)
        parts.text(20, 225, f"{s.low:g}", theme.muted, 13)
        parts.text(340, 225, f"{s.high:g} {s.unit}", theme.muted, 13, "end")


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
