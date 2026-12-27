"""Painel de intervalos entre apresentações, atualizado pela aplicação."""
from .core import Signal
from .dashboard import Dashboard
from .game import FrameMonitor
from .widgets import Metric


class DesktopMonitor(FrameMonitor):
    """Mede o tempo de pintura Win32 e os intervalos entre apresentações."""

    def __init__(self, capacity=600):
        from collections import deque
        super().__init__(capacity)
        self.paint_ms = deque(maxlen=capacity)
        self._start = None

    def before_paint(self, now):
        self._start = now

    def present(self, frame, now, playing):
        if self._start is not None:
            self.paint_ms.append((now-self._start)*1000)
            self._start = None
        super().present(frame, now, playing)

    def summary(self):
        stats = super().summary()
        if self.paint_ms:
            stats["paint_ms"] = sum(self.paint_ms)/len(self.paint_ms)
        return stats


class FrameDiagnostics:
    """Conecte a frame_monitor e chame refresh na thread da janela."""

    def __init__(self, monitor=None):
        self.monitor = FrameMonitor() if monitor is None else monitor
        self.signals = {
            "fps": Signal("Frequência média", "FPS", 0, 500),
            "p50": Signal("Mediana", "ms", 0, 100),
            "p95": Signal("Percentil 95", "ms", 0, 100),
            "p99": Signal("Percentil 99", "ms", 0, 100),
        }
        self.board = Dashboard("Desempenho", *(Metric(s) for s in self.signals.values()), columns=2)
        self.board.status = "Aguardando quadros"

    def present(self, frame, now, playing):
        self.monitor.present(frame, now, playing)

    def refresh(self):
        """Atualiza uma amostra do painel sem ordenar dados a cada pintura."""
        stats = self.monitor.summary()
        if stats:
            for key, signal in self.signals.items():
                signal.push(stats[key])
            ok = stats["fps"] >= 60 and stats["p95"] <= 16.67
            result = "Meta atingida" if ok else "Abaixo da meta"
            self.board.status = f"{len(self.monitor.intervals)} intervalos · {result} (60 FPS e p95 até 16,67 ms)"
        return stats

    def reset(self):
        self.monitor.intervals.clear()
        self.monitor.last = self.monitor.frame = None
        for signal in self.signals.values():
            signal.history.clear()
        self.board.status = "Aguardando quadros"
