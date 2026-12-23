"""Símbolos de processo, seleção de modo e simulação de enchimento."""
from .core import DARK
from .drawing import Drawing
from .telemetry import Telemetry


class FillController:
    """Simula uma bomba de enchimento com histerese e bloqueio até o rearme.

    Entregue cada amostra a update e chame update sem amostra nos ciclos
    sem leitura. A saída é lógica e não envia comandos a equipamentos.
    """

    def __init__(self, level, *, start, stop):
        if not isinstance(level, Telemetry):
            raise TypeError("Use Telemetry para o nível")
        if not level.low <= start < stop <= level.high:
            raise ValueError("Limites de enchimento inválidos")
        if level.alarm is not None and stop >= level.alarm:
            raise ValueError("A parada deve ficar abaixo do alarme")
        self.level = level
        self.start, self.stop = start, stop
        self._running = False
        self._fault = None

    @property
    def running(self):
        return self._running

    @property
    def fault(self):
        """Primeira causa do bloqueio, preservada até o rearme."""
        return self._fault

    def _level_fault(self):
        return None if self.level.state in ("Normal", "Atenção") else self.level.state

    def update(self, sample=None):
        """Atualiza a leitura e devolve o estado lógico da bomba."""
        # Uma leitura nova não deve ocultar a expiração da anterior.
        self.level.expire()
        if sample is not None:
            if self.level.latest is not None:
                self._fault = self._fault or self._level_fault()
            self.level.accept(sample)
        self._fault = self._fault or self._level_fault()
        return self._drive()

    def _drive(self):
        if self._fault is not None or self.level.value >= self.stop:
            self._running = False
        elif self.level.value <= self.start:
            self._running = True
        return self._running

    def reset(self):
        """Rearma somente com leitura atual, dentro da escala e sem alarme."""
        self.update()
        if self._fault is None or self._level_fault() is not None:
            return False
        self._fault = None
        self._drive()
        return True


class Selector:
    def __init__(self, options, on_change=None, *, initial=None):
        self.options = tuple(options)
        if (not self.options or any(not isinstance(x, str) or not x.strip() for x in self.options)
                or len(set(self.options)) != len(self.options)):
            raise ValueError("Use opções de texto distintas")
        if on_change is not None and not callable(on_change):
            raise TypeError("Callback inválido")
        self._change = on_change
        self._value = self.options[0] if initial is None else initial
        if self._value not in self.options:
            raise ValueError("Seleção inicial inválida")

    @property
    def value(self):
        return self._value

    def select(self, value):
        if value not in self.options:
            raise ValueError("Opção inválida")
        if value != self.value:
            self._value = value
            if self._change:
                self._change(value)

    def __call__(self):
        self.select(self.options[(self.options.index(self.value) + 1) % len(self.options)])


class Equipment:
    modes = ("Desconhecido", "Manual", "Automático", "Falha")
    kinds = {"pump": "Bomba", "valve": "Válvula", "motor": "Motor", "pipe": "Tubulação"}

    def __init__(self, name, kind, mode="Desconhecido"):
        if kind not in self.kinds:
            raise ValueError("Símbolo inválido")
        self.name, self.kind = name, kind
        self.mode = mode

    @property
    def mode(self):
        return self._mode

    @mode.setter
    def mode(self, value):
        if value not in self.modes:
            raise ValueError("Modo inválido")
        self._mode = value

    def drawing(self, theme=DARK, *, key=0):
        d = Drawing(360, 250)
        color = (theme.muted, theme.secondary, theme.accent, theme.danger)[self.modes.index(self.mode)]
        d.add("title", f"{self.name} • {self.kinds[self.kind]} • {self.mode}")
        d.rect(1, 1, 358, 248, theme.panel, 14, theme.line)
        d.text(18, 32, fit(self.name, 190, 16), theme.text, 16)
        d.text(342, 32, self.kinds[self.kind], theme.muted, 14, "end")
        d.segment(32, 125, 328, 125, theme.line, 14)
        if self.kind == "valve":
            d.line([(129, 93), (231, 157), (231, 93), (129, 157), (129, 93)], color, 5)
            d.segment(180, 125, 180, 76, color, 4)
            d.segment(157, 76, 203, 76, color, 6)
        elif self.kind == "pipe":
            d.segment(32, 125, 328, 125, color, 4)
            for x in (110, 180, 250):
                d.line([(x-12, 110), (x+4, 125), (x-12, 140)], color, 4)
        else:
            d.add("circle", 180, 125, 51, color)
            d.add("circle", 180, 125, 46, theme.panel)
            if self.kind == "motor":
                d.text(180, 139, "M", color, 40, "middle")
            else:
                d.line([(161, 98), (205, 125), (161, 152), (161, 98)], color, 5)
        d.text(180, 218, self.mode, color, 22, "middle")
        return d


def fit(value, width, size):
    """Estimativa conservadora sem dependência de fontes instaladas."""
    from unicodedata import combining, east_asian_width
    value = str(value)
    used = 0
    cut = 0
    from .editing import boundaries
    stops = boundaries(value)
    for i, end in zip(stops, stops[1:]):
        char = value[i]
        if not combining(char):
            wide = char in "MW@%&" or east_asian_width(char) in ("W", "F")
            used += size * (1.1 if wide else 0.78)
        if used + size <= width:
            cut = end
        if used > width:
            return value[:cut] + "…"
    return value
