"""Jogos 2D com desenho e eventos da janela nativa."""
from collections import deque
from math import ceil
from time import monotonic

from .drawing import Drawing
from .native_ui import CanvasWindow, show_window


class FrameMonitor:
    """Intervalos em ms entre pinturas de quadros distintos durante a partida."""

    def __init__(self, capacity=600):
        self.intervals = deque(maxlen=capacity)
        self.last = self.frame = None

    def present(self, frame, now, playing):
        if not playing:
            self.last = self.frame = None
            return
        if frame is self.frame:
            return
        if self.last is not None and now > self.last:
            self.intervals.append((now-self.last)*1000)
        self.last, self.frame = now, frame

    def summary(self):
        times = sorted(self.intervals)
        if not times:
            return {}
        stats = {f"p{p}": times[ceil(p*len(times)/100)-1] for p in (50, 95, 99)}
        return dict(stats, fps=1000*len(times)/sum(times))


class GameWindow(CanvasWindow):
    """Implemente draw e update. Use playing para suspender o relógio em repouso."""
    frame_ms = 16
    game_loop = True
    client_size = True
    playing = True

    def __init__(self, title, width, height):
        self.last_tick = None
        super().__init__(Drawing(width, height), title)

    def run(self):
        return show_window(self)

    def refresh(self, *, reuse=False):
        if not hasattr(self, "frame"):
            super().refresh()
        now = monotonic()
        if self.playing and self.last_tick is not None and reuse:
            self.update(now - self.last_tick)
        if reuse or self.last_tick is None or not self.playing:
            self.last_tick = now if self.playing else None
        self.shimmer = self.playing
        frame = Drawing(self.width, self.height)
        self.draw(frame)
        frame.commands = list(frame.flattened())
        self.frame = frame

    def update(self, seconds):
        """Avança a simulação pelo tempo decorrido em segundos."""

    def draw(self, frame):
        """Desenha a cena em um Drawing novo."""

    def on_pointer(self, x, y, down):
        """Recebe pressão ou soltura do botão principal."""

    def on_move(self, x, y):
        """Retorne True para redesenhar após mover o ponteiro."""

    def on_key(self, name, shift):
        """Recebe teclas da janela."""

    def pointer(self, x, y, size, down):
        self.on_pointer(x, y, down)
        self.refresh()

    def mouse_move(self, x, y):
        if self.on_move(x, y):
            self.refresh()
            return True
        return False

    def key(self, name, shift=False):
        self.on_key(name, shift)
        self.refresh()
