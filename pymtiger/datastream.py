"""Aquisição concorrente com consumo no quadro da interface."""
from collections import deque
from dataclasses import dataclass
from itertools import islice
from math import isfinite
from threading import Lock
from time import monotonic


@dataclass(frozen=True)
class StreamStats:
    state: str
    pending: int
    received: int
    delivered: int
    dropped: int
    peak_pending: int
    samples_per_second: float
    last_latency_ms: float
    retries: int


class DataStream:
    """Fila FIFO limitada. O consumidor chama drain ou tick na própria thread."""

    def __init__(self, capacity=100_000, *, overflow="drop_oldest",
                 refresh_rate=60, max_per_frame=2048, clock=monotonic):
        for size in (capacity, max_per_frame):
            if type(size) is not int or size < 1:
                raise ValueError("Capacidade e limite por quadro devem ser inteiros positivos")
        if overflow not in ("drop_oldest", "drop_newest"):
            raise ValueError("Política de sobrecarga inválida")
        if not isfinite(refresh_rate) or refresh_rate <= 0:
            raise ValueError("Frequência inválida")
        self._capacity = capacity
        self._overflow = overflow
        self._limit = max_per_frame
        self._interval = 1 / refresh_rate
        self._clock = clock
        self._lock = Lock()
        self._queue = deque()
        self._state = "new"
        self._started = self._ended = None
        self._due = self._latency = 0.0
        self._pending = self._received = self._delivered = 0
        self._peak = self._dropped = self._retries = 0

    def start(self):
        with self._lock:
            if self._state != "new":
                raise RuntimeError("Fluxo já iniciado ou encerrado")
            self._started = self._due = self._clock()
            self._state = "running"
        return self

    def pause(self):
        with self._lock:
            if self._state == "running":
                self._state = "paused"

    def resume(self):
        with self._lock:
            if self._state == "paused":
                self._due = self._clock()
                self._state = "running"

    def stop(self):
        """Fecha a entrada e permite esvaziar a fila restante."""
        with self._lock:
            if self._state != "stopped":
                self._ended = self._clock()
                self._state = "stopped"

    def push(self, value):
        return bool(self._enqueue([value]))

    def push_many(self, values):
        """Retorna quantas entradas foram admitidas, inclusive as expulsas depois."""
        return self._push_many(values, False)

    def _push_many(self, values, allow_stop):
        source = iter(values)
        total = 0
        while batch := list(islice(source, min(self._capacity, 16384))):
            accepted = self._enqueue(batch, allow_stop)
            if accepted is None:
                break
            total += accepted
        return total

    def _enqueue(self, batch, allow_stop=False):
        # Retenha referências até soltar o lock para evitar finalizadores sob o lock.
        discarded = []
        with self._lock:
            if allow_stop and self._state == "stopped":
                return None
            if self._state not in ("running", "paused"):
                raise RuntimeError("Entrada fechada")
            now = self._clock()
            count = len(batch)
            excess = max(0, self._pending + count - self._capacity)
            self._received += count
            self._dropped += excess
            if excess and self._overflow == "drop_newest":
                count -= excess
                batch = batch[:count]
            elif excess:
                self._take(excess, discarded, discard=True)
            if count:
                self._queue.append((now, batch, 0))
                self._pending += count
                self._peak = max(self._peak, self._pending)
            return count

    def _take(self, count, output, *, discard=False):
        self._pending -= count
        while count:
            timestamp, batch, pos = self._queue.popleft()
            end = min(len(batch), pos + count)
            if pos == 0 and end == len(batch):
                if discard:
                    output.append(batch)
                else:
                    output.extend(batch)
            else:
                output.extend(batch[pos:end])
            count -= end - pos
            if end < len(batch):
                batch[pos:end] = [None] * (end - pos)
                self._queue.appendleft((timestamp, batch, end))

    def drain(self):
        """Retira até max_per_frame itens sem esperar pelo próximo quadro."""
        return self._read(False)

    def tick(self):
        """Retira um quadro se o intervalo de atualização já passou."""
        return self._read(True)

    def _read(self, paced):
        with self._lock:
            if not self._pending or self._state == "paused":
                return []
            now = self._clock()
            if paced and now < self._due:
                return []
            if paced:
                self._due = now + self._interval
            self._latency = (now - self._queue[0][0]) * 1000
            count = min(self._pending, self._limit)
            _, batch, pos = self._queue[0]
            if pos == 0 and len(batch) <= count:
                # O lote interno pertence exclusivamente à fila até esta retirada.
                self._queue.popleft()
                self._pending -= len(batch)
                result = batch
                if len(batch) < count:
                    self._take(count - len(batch), result)
            else:
                result = []
                self._take(count, result)
            self._delivered += len(result)
            return result

    def stats(self):
        with self._lock:
            end = self._clock() if self._ended is None else self._ended
            elapsed = 0 if self._started is None else end - self._started
            return StreamStats(self._state, self._pending, self._received,
                               self._delivered, self._dropped, self._peak,
                               self._received / elapsed if elapsed > 0 else 0.0,
                               self._latency, self._retries)

    async def acquire(self, connect, *, retries=3, delay=0.25):
        """Consome uma fábrica de iteradores assíncronos de lotes e reconecta em OSError."""
        import asyncio

        if type(retries) is not int or retries < 0 or not isfinite(delay) or delay < 0:
            raise ValueError("Parâmetros de reconexão inválidos")
        for attempt in range(retries + 1):
            if self.stats().state == "stopped":
                return
            try:
                async for batch in connect():
                    if self.stats().state == "stopped":
                        return
                    self._push_many(batch, True)
                    await asyncio.sleep(0)
                return
            except OSError:
                if attempt == retries:
                    raise
                with self._lock:
                    self._retries += 1
                await asyncio.sleep(delay)
