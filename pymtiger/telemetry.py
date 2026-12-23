"""Aquisição concorrente, consumo na thread do painel. Horários Unix em segundos."""
from collections import deque
from dataclasses import dataclass
from math import isfinite
from threading import Lock
from time import time

from .core import Signal


@dataclass(frozen=True)
class Sample:
    timestamp: float
    value: float | None
    source: str = ""
    quality: str = "good"

    def __post_init__(self):
        if not isfinite(self.timestamp) or self.quality not in ("good", "uncertain", "bad"):
            raise ValueError("Horário ou qualidade inválida")
        if self.value is not None and not isfinite(self.value):
            raise ValueError("Use None para perda de leitura")


@dataclass(frozen=True)
class Transition:
    timestamp: float
    before: str
    after: str
    acknowledged: bool
    sample: Sample


class Telemetry(Signal):
    """Um fluxo ordenado por sinal. Chame expire no ciclo de atualização."""

    def __init__(self, name, unit, low, high, *, ttl=5, hysteresis=0, clock=time,
                 plot=None, **options):
        super().__init__(name, unit, low, high, **options)
        if plot is not None:
            from .plot import LivePlot
            if not isinstance(plot, LivePlot):
                raise TypeError("O destino de telemetria deve ser um LivePlot")
        self._plot = plot
        if not isfinite(ttl) or ttl <= 0 or not isfinite(hysteresis) or hysteresis < 0:
            raise ValueError("Expiração ou histerese inválida")
        self.ttl, self.hysteresis, self.clock = ttl, hysteresis, clock
        self.events = deque(maxlen=self.history.maxlen)
        self.latest = None
        self._state = "Sem dados"
        self.acknowledged = False

    @property
    def state(self):
        return self._state

    def _record(self, now, state, acknowledged=False):
        self.events.append(Transition(now, self.state, state, acknowledged, self.latest))
        self._state = state
        self.acknowledged = acknowledged

    def acknowledge(self):
        now = self.clock()
        self._expire_at(now)
        if self.state != "Alarme" or self.acknowledged:
            return False
        self._record(now, self.state, True)
        return True

    def expire(self):
        return self._expire_at(self.clock())

    def _expire_at(self, now):
        if self.value is not None and now - self.latest.timestamp >= self.ttl:
            self._push_reading(None)
            self._record(now, "Sem dados")
            return True
        return False

    def push(self, value):
        return self.accept(Sample(self.clock(), value))

    def _push_reading(self, value):
        super().push(value)
        # Espelhe a leitura efetiva, inclusive na expiração sem nova chegada.
        if self._plot is not None:
            self._plot.push(self.value)

    def accept(self, sample):
        now = self.clock()
        self._expire_at(now)
        if sample.timestamp > now or (self.latest and sample.timestamp <= self.latest.timestamp):
            return False
        valid = sample.quality == "good" and now - sample.timestamp < self.ttl
        self._push_reading(sample.value if valid else None)
        self.latest = sample
        state = super().state
        if state in ("Normal", "Atenção"):
            if self.state == "Alarme" and self.value >= self.alarm - self.hysteresis:
                state = "Alarme"
            elif (self.state in ("Atenção", "Alarme") and self.warning is not None
                  and self.value >= self.warning - self.hysteresis):
                state = "Atenção"
        if state != self.state:
            self._record(now, state)
        return True


@dataclass(frozen=True)
class InboxStats:
    pending: int
    in_flight: int
    accepted: int
    rejected: int
    dropped: int
    peak_pending: int


class Inbox:
    """Fila limitada para um sinal. Em sobrecarga descarta a chegada mais antiga."""

    def __init__(self, signal, capacity=128):
        if type(capacity) is not int or capacity < 1:
            raise ValueError("Capacidade inválida")
        self.signal = signal
        self.dropped = 0
        self._accepted = self._rejected = 0
        self._in_flight = self._peak_pending = 0
        self._pending = deque(maxlen=capacity)
        self._lock = Lock()

    def stats(self):
        """Captura os contadores sem interromper o processamento do lote."""
        with self._lock:
            return InboxStats(len(self._pending), self._in_flight, self._accepted,
                              self._rejected, self.dropped, self._peak_pending)

    def put(self, sample):
        if not isinstance(sample, Sample):
            raise TypeError("Esperado Sample")
        with self._lock:
            if len(self._pending) == self._pending.maxlen:
                self.dropped += 1
            self._pending.append(sample)
            self._peak_pending = max(self._peak_pending, len(self._pending))

    def drain(self):
        with self._lock:
            batch = self._pending
            self._pending = deque(maxlen=batch.maxlen)
            self._in_flight += len(batch)
        count = 0
        processed = 0
        try:
            for item in batch:
                count += self.signal.accept(item)
                processed += 1
        finally:
            with self._lock:
                self._in_flight -= len(batch)
                self._accepted += count
                self._rejected += processed - count
                self.dropped += len(batch) - processed
        self.signal.expire()
        return count
