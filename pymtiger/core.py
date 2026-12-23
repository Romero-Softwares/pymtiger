from collections import deque
from dataclasses import dataclass, replace
from math import inf, isfinite
from re import fullmatch


@dataclass(frozen=True)
class Theme:
    background: str = "#10151e"
    panel: str = "#1b2330"
    line: str = "#334155"
    text: str = "#f1f5fc"
    muted: str = "#afbed2"
    accent: str = "#51dfc3"
    secondary: str = "#81acff"
    warning: str = "#ffc568"
    danger: str = "#ff8293"
    font: str = "Segoe UI"

    def __post_init__(self):
        for key, value in vars(self).items():
            if key != "font" and not fullmatch(r"#[a-fA-F0-9]{6}", value):
                raise ValueError(f"{key} exige #RRGGBB")

    def customize(self, **options):
        return replace(self, **options)


DARK = Theme()
LIGHT = Theme("#eef2f7", "#ffffff", "#d6dfeb", "#152035", "#485971",
              "#007463", "#305cbd", "#945100", "#bd2444")
VIOLET = DARK.customize(background="#181426", panel="#251f39", line="#473c60",
                         accent="#c6a4ff", secondary="#68d6ef")


def gradient(start, end, steps):
    if steps < 2:
        raise ValueError("Use ao menos duas cores")
    for color in (start, end):
        if not fullmatch(r"#[a-fA-F0-9]{6}", color):
            raise ValueError("Use #RRGGBB")
    pairs = tuple(zip(bytes.fromhex(start[1:]), bytes.fromhex(end[1:])))
    return ["#" + bytes(round(a + (b - a) * i / (steps - 1))
                        for a, b in pairs).hex() for i in range(steps)]


def _scale_fraction(value, low, high):
    """Posição relativa entre limites finitos distintos."""
    span = high - low
    if span == inf:
        # Extremos de sinais opostos podem exceder a faixa de um double.
        return (value / 2 - low / 2) / (high / 2 - low / 2)
    return (value - low) / span


class Signal:
    """Série de amostras equidistantes. None representa perda de leitura."""

    def __init__(self, name, unit, low, high, *, warning=None, alarm=None, capacity=120):
        if not (isfinite(low) and isfinite(high) and low < high) or capacity < 2:
            raise ValueError("Escala ou capacidade inválida")
        limits = [v for v in (warning, alarm) if v is not None]
        if any(not low <= v <= high for v in limits) or (len(limits) == 2 and warning >= alarm):
            raise ValueError("Verifique os limites de atenção e alarme")
        self.name, self.unit = name, unit
        self.low, self.high = low, high
        self.warning, self.alarm = warning, alarm
        self.history = deque(maxlen=capacity)

    def push(self, value):
        self.history.append(float(value) if value is not None and isfinite(value) else None)

    @property
    def value(self):
        return self.history[-1] if self.history else None

    @property
    def state(self):
        v = self.value
        if v is None:
            return "Sem dados"
        if not self.low <= v <= self.high:
            return "Fora da escala"
        if self.alarm is not None and v >= self.alarm:
            return "Alarme"
        if self.warning is not None and v >= self.warning:
            return "Atenção"
        return "Normal"

    def ratio(self, value):
        return min(1, max(0, _scale_fraction(value, self.low, self.high)))
