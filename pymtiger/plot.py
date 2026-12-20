"""Séries equidistantes com índice incremental de extremos."""
import sys
from array import array
from cmath import exp
from contextvars import ContextVar
from functools import lru_cache
from itertools import islice
from math import fsum, isfinite, pi, sin, sqrt

from .core import Signal
from .drawing import _Polyline
from .widgets import Instrument

_native_curves = ContextVar("native_curves", default=None)


@lru_cache(maxsize=12)
def _roots(size):
    return tuple(exp(-2j * pi * i / size) for i in range(size // 2))


@lru_cache(maxsize=4)
def _hann(n):
    return tuple(2 * sin(pi * i / n) ** 2 for i in range(n))


class PlotRange:
    """Intervalo absoluto [start, stop) compartilhável entre gráficos."""
    def __init__(self):
        self.bounds = None
        self.cursor = None
        self._listeners = []

    def connect(self, callback):
        if callback not in self._listeners:
            self._listeners.append(callback)
        return lambda: self._listeners.remove(callback)

    def _notify(self):
        for callback in tuple(self._listeners):
            callback(self)

    def follow(self):
        self.bounds = None
        self._notify()

    def select(self, start, stop):
        if type(start) != int or type(stop) != int or start >= stop:
            raise ValueError("Intervalo inválido")
        self.bounds = start, stop
        self._notify()

    def pan(self, delta):
        if self.bounds is None:
            raise ValueError("Selecione um intervalo antes de deslocar")
        a, b = self.bounds
        self.select(a + delta, b + delta)

    def zoom(self, factor, center=None):
        if self.bounds is None or not isfinite(factor) or factor <= 0:
            raise ValueError("Verifique escala e intervalo")
        a, b = self.bounds
        c = (a + b) / 2 if center is None else center
        start = round(c + (a - c) / factor)
        self.select(start, start + max(1, round((b - a) / factor)))

    def probe(self, index):
        self.cursor = index
        self._notify()


class LivePlot(Instrument):
    """Buffer circular com blocos binários completos. Use push para alimentar."""
    def __init__(self, name, unit, low, high, *, capacity=65536, view=None, auto_y=False):
        if type(capacity) != int or capacity < 2 or capacity & (capacity - 1):
            raise ValueError("Use capacidade potência de dois a partir de 2")
        super().__init__(Signal(name, unit, low, high, capacity=2))
        self.view = view if view is not None else PlotRange()
        self.auto_y = auto_y
        self.capacity = capacity
        self.count = 0
        self._data = array("d", [0]) * capacity
        self._summaries = {}
        self._curve_cache = None
        # Lotes completos dispensam os cinco níveis de maior resolução.
        self._levels = [None if k < 6 else [None] * (capacity >> k)
                        for k in range(1, capacity.bit_length())]

    def _level(self, k):
        level = self._levels[k - 1]
        if level is None:
            level = self._levels[k - 1] = [None] * (self.capacity >> k)
        return level

    def sample(self, index):
        if not max(0, self.count - self.capacity) <= index < self.count:
            raise IndexError(index)
        value = self._data[index % self.capacity]
        return value if isfinite(value) else None

    def push(self, value):
        self.signal.push(value)
        v = self.signal.value
        i = self.count
        data = self._data
        mask = self.capacity - 1
        data[i & mask] = v if v is not None else float("nan")
        self.count += 1
        if not i & 1:
            return
        # Cada nível é atualizado apenas ao fechar o par de blocos.
        block = (i, i, v is None)
        for k, level in enumerate(self._levels):
            if not i & 1:
                break
            if level is None:
                level = self._level(k + 1)
            if k:
                prev = self._levels[k - 1]
                left = prev[(i - 1) % len(prev)]
                if left is None:
                    left = self._scan_block((i - 1) << k, k)
            else:
                left = (i - 1, i - 1, not isfinite(data[(i - 1) & mask]))
            a, b, gap = left
            c, d, missing = block
            # Os dois blocos completos ainda estão no anel.
            low = data[a & mask]
            if not isfinite(low):
                a, b = c, d
            else:
                # NaN nunca vence uma comparação de extremos.
                if data[c & mask] < low:
                    a = c
                if data[d & mask] > data[b & mask]:
                    b = d
            block = a, b, gap or missing
            i >>= 1
            level[i % len(level)] = block

    def extend(self, values):
        """Indexa lotes de doubles contíguos em blocos, inclusive após a volta do anel."""
        if self.capacity >= 64:
            try:
                source = memoryview(values)
            except TypeError:
                source = None
            if (source is not None and source.ndim == 1 and source.c_contiguous
                    and source.format == "d"):
                # Retome no início físico de uma volta completa. Assim nenhum
                # bloco novo depende dos índices do trecho descartado.
                if len(source) > self.capacity:
                    last = self.count + len(source) - self.capacity
                    resume = last - last % self.capacity
                    if resume > self.count:
                        source = source[resume - self.count:]
                        self.count = resume
                prefix = min(len(source), -self.count % 64)
                for value in source[:prefix]:
                    self.push(value)
                pos = prefix
                while len(source) - pos >= 64:
                    offset = self.count % self.capacity
                    size = min(self.capacity - offset, (len(source) - pos) // 64 * 64)
                    memoryview(self._data)[offset:offset + size] = source[pos:pos + size]
                    if self.count + size > self.capacity:
                        # Descarte os índices finos calculados em voltas anteriores.
                        for k in range(1, 6):
                            level = self._levels[k - 1]
                            if level is not None:
                                level[offset >> k:(offset + size) >> k] = [None] * (size >> k)
                    self._index_batch(size)
                    pos += size
                values = source[pos:]
            elif not self.count:
                values = iter(values)
                n = 0
                for v in islice(values, self.capacity):
                    self._data[n] = float(v) if v is not None and isfinite(v) else float("nan")
                    n += 1
                self._index_batch(n)
        for value in values:
            self.push(value)

    def _index_batch(self, size):
        # Intervalo físico contíguo. Os extremos guardam índices absolutos.
        data = self._data
        mask = self.capacity - 1
        start = self.count & mask
        stop = start + size
        base = self.count - start
        first = start >> 6
        # Aproveite NumPy já carregado pelo aplicativo, sem custo de importação.
        np = sys.modules.get("numpy")
        if size >= 16384 and hasattr(np, "frombuffer") and hasattr(np, "isfinite"):
            end = stop >> 6
            rows = np.frombuffer(data, dtype="d", offset=start * data.itemsize,
                                 count=(end - first) * 64).reshape(-1, 64)
            valid = np.isfinite(rows).all(axis=1)
            lows = rows.argmin(axis=1).tolist()
            highs = rows.argmax(axis=1).tolist()
            level = self._levels[5]
            for j, (lo, hi, ok) in enumerate(zip(lows, highs, valid.tolist()), first):
                origin = base + (j << 6)
                if ok:
                    level[j] = origin + lo, origin + hi, False
                else:
                    self._scan_block(origin, 6, normalize=True)
            first = end
        for j in range(first, stop >> 6):
            self._scan_block(base + (j << 6), 6, normalize=True)
        for k in range(7, stop.bit_length()):
            if start >> k == stop >> k:
                break
            level = self._levels[k - 1]
            prev = self._levels[k - 2]
            for j in range(start >> k, stop >> k):
                a, b, gap = prev[2 * j]
                c, d, missing = prev[2 * j + 1]
                if not isfinite(data[a & mask]):
                    a, b = c, d
                else:
                    if data[c & mask] < data[a & mask]:
                        a = c
                    if data[d & mask] > data[b & mask]:
                        b = d
                level[j] = a, b, gap or missing
        self.count += size
        for i in range(max(start, stop - 2), stop):
            self.signal.push(data[i])

    def _scan_block(self, start, k, *, normalize=False):
        # Um bloco alinhado não atravessa a extremidade física do anel.
        offset = start % self.capacity
        values = self._data[offset:offset + (1 << k)].tolist()
        # Soma finita exclui NaN e infinitos. Se houver estouro, confira
        # cada amostra para não marcar valores finitos como lacunas.
        gap = not isfinite(sum(values)) and not all(map(isfinite, values))
        if gap and normalize:
            # Infinidades não podem vencer comparações com blocos vizinhos.
            for i, value in enumerate(values, offset):
                if not isfinite(value):
                    self._data[i] = float("nan")
        valid = list(filter(isfinite, values)) if gap else values
        if valid:
            a = start + values.index(min(valid))
            b = start + values.index(max(valid))
        else:
            a = b = start
        block = a, b, gap
        self._level(k)[offset >> k] = block
        return block

    def interval(self):
        first = max(0, self.count - self.capacity)
        a, b = self.view.bounds or (first, self.count)
        return min(self.count, max(first, a)), max(first, min(self.count, b))

    def focus_samples(self, width, center=None):
        """Centraliza faixa e cursor nos dados retidos, com uma só notificação."""
        if type(width) != int or width < 1 or not self.count:
            raise ValueError("Informe uma largura positiva e um sinal com dados")
        if center is None:
            center = sum(self.interval()) // 2
        if type(center) != int:
            raise ValueError("Centro inválido")
        first = max(0, self.count - self.capacity)
        width = min(width, self.count - first)
        start = max(first, min(self.count - width, center - width // 2))
        self.view.cursor = start + width // 2
        self.view.select(start, start + width)
        return start, start + width

    def envelope(self, pixels=280):
        """Extremos em ordem de aquisição. None interrompe a polilinha."""
        if type(pixels) != int or pixels < 1:
            raise ValueError("Largura inválida")
        i, end = self.interval()
        limit = ((end - i - 1) // pixels).bit_length() if end > i else 0
        data = self._data
        mask = self.capacity - 1
        while i < end:
            k = min(limit, (end - i).bit_length() - 1,
                    (i & -i).bit_length() - 1 if i else limit)
            # Agrupe blocos completos do mesmo nível. Nas bordas,
            # recalcule o alinhamento após cada bloco menor.
            first = i >> k
            stop = end >> k if k == limit else first + 1
            if not k:
                for j in range(first, stop):
                    v = data[j & mask]
                    yield (j, v) if isfinite(v) else None
            else:
                blocks = self._level(k)
                block_mask = len(blocks) - 1
                for index in range(first, stop):
                    block = blocks[index & block_mask]
                    a, b, gap = block or self._scan_block(index << k, k)
                    if a > b:
                        a, b = b, a
                    if gap:
                        yield None
                        if not isfinite(data[a & mask]):
                            continue
                    yield a, data[a & mask]
                    if gap:
                        yield None
                    if a != b:
                        yield b, data[b & mask]
                        if gap:
                            yield None
            i = stop << k

    def extrema_points(self):
        """Primeiro mínimo e máximo visíveis como pares (índice, valor)."""
        points = (p for p in self.envelope(1) if p is not None)
        low = high = next(points, None)
        if low is None:
            return None
        for point in points:
            if point[1] < low[1]:
                low = point
            if point[1] > high[1]:
                high = point
        return low, high

    def extrema(self):
        """Retorna (mínimo, máximo) da vista ou None se não há valores."""
        points = self.extrema_points()
        return None if points is None else (points[0][1], points[1][1])

    def crossing(self, level, *, after=None, rising=True):
        """Índice após cruzar o nível entre vizinhos válidos da vista."""
        if not isfinite(level) or (after is not None and type(after) is not int):
            raise ValueError("Nível ou índice inválido")
        start, stop = self.interval()
        i = max(start, after) if after is not None else start
        if i >= stop:
            return None
        previous = self.sample(i)
        i += 1
        while i < stop:
            # Pule blocos inteiros do mesmo lado, preservando a última amostra.
            k = min((stop - i).bit_length(), (i & -i).bit_length()) - 1
            while k:
                blocks = self._level(k)
                block = blocks[(i >> k) % len(blocks)]
                lo, hi, _ = block or self._scan_block(i, k)
                minimum = self.sample(lo)
                if minimum is None or (minimum >= level if rising else minimum > level):
                    break
                maximum = self.sample(hi)
                if maximum < level if rising else maximum <= level:
                    break
                k -= 1
            current = self.sample(i)
            if previous is not None and current is not None:
                if (previous < level <= current if rising else previous > level >= current):
                    return i
            i += 1 << k
            previous = self.sample(i - 1) if k else current
        return None

    def _summary(self, start, size):
        """Resumo normalizado de um bloco alinhado ainda presente no anel."""
        mask = self.capacity - 1
        key = (start & mask, size)
        cached = self._summaries.get(key)
        # O índice absoluto distingue voltas. Um bloco completo é imutável
        # enquanto todas as suas amostras permanecem no intervalo disponível.
        if cached is not None and cached[0] == start:
            return cached[1]
        if size <= 256:
            offset = start & mask
            values = list(filter(isfinite, self._data[offset:offset + size]))
            scale = max(map(abs, values), default=0.0)
            scaled = [v / scale for v in values] if scale else []
            result = len(values), scale, fsum(scaled), fsum(v * v for v in scaled)
        else:
            half = size // 2
            left = self._summary(start, half)
            right = self._summary(start + half, half)
            result = self._merge_summaries((left, right))
        if size >= 256:
            self._summaries[key] = start, result
        return result

    @staticmethod
    def _merge_summaries(blocks):
        count = sum(b[0] for b in blocks)
        scale = max(b[1] for b in blocks)
        if not scale:
            return count, 0.0, 0.0, 0.0
        total = fsum(s * (unit / scale) for n, unit, s, _ in blocks if n)
        power = fsum(q * (unit / scale) ** 2 for n, unit, _, q in blocks if n)
        return count, scale, total, power

    def statistics(self):
        """Medições das amostras visíveis originais, ignorando lacunas."""
        start, stop = self.interval()
        bounds = self.extrema()
        if bounds is None:
            return None
        low, high = bounds
        blocks = []
        i = start
        while i < stop:
            size = 1 << ((stop - i).bit_length() - 1)
            if i:
                size = min(size, i & -i)
            blocks.append(self._summary(i, size))
            i += size
        count, scale, total, power = self._merge_summaries(blocks)
        return dict(count=count, missing=stop - start - count, minimum=low,
                    maximum=high, mean=scale * (total / count),
                    rms=scale * sqrt(power / count))

    def spectrum(self, rate, *, window="rectangular", detrend=False):
        """FFT unilateral com remoção opcional da média antes da janela."""
        if window not in ("rectangular", "hann"):
            raise ValueError("Use rectangular ou hann")
        a, b = self.interval()
        n = b - a
        if n < 2 or n & (n - 1) or not isfinite(rate) or rate <= 0:
            raise ValueError("Use taxa positiva e 2^k amostras disponíveis")
        data = [self.sample(i) for i in range(a, b)]
        if None in data:
            raise ValueError("Intervalo com lacunas")
        return [(i * rate / n, value) for i, value in
                enumerate(self._amplitudes(data, window, detrend))]

    def spectrogram(self, rate, *, size=256, hop=None, window="hann", detrend=True):
        """Gera (índice inicial absoluto, amplitudes ou None) por janela completa."""
        if type(size) is not int or size < 2 or size & (size - 1):
            raise ValueError("Use tamanho potência de dois a partir de 2")
        if hop is None:
            hop = size // 2
        if type(hop) is not int or not 1 <= hop <= size:
            raise ValueError("Passo deve estar entre 1 e o tamanho da janela")
        if not isfinite(rate) or rate <= 0 or window not in ("hann", "rectangular"):
            raise ValueError("Use taxa positiva e janela hann ou rectangular")
        a, b = self.interval()
        for start in range(a, b - size + 1, hop):
            data = [self.sample(i) for i in range(start, start + size)]
            yield start, None if None in data else self._amplitudes(data, window, detrend)

    @staticmethod
    def _amplitudes(data, window, detrend):
        n = len(data)
        if detrend:
            mean = fsum(data) / n
            data = [v - mean for v in data]
        if window == "hann":
            # Hann periódica com ganho coerente compensado.
            if n <= 4096:
                data = [v * w for v, w in zip(data, _hann(n))]
            else:
                data = [v * (2 * sin(pi * i / n) ** 2) for i, v in enumerate(data)]
        j = 0
        for i in range(1, n):
            bit = n >> 1
            while j & bit:
                j ^= bit
                bit >>= 1
            j ^= bit
            if i < j:
                data[i], data[j] = data[j], data[i]
        size = 2
        while size <= n:
            half = size // 2
            roots = _roots(size) if size <= 4096 else None
            for offset in range(half):
                weight = roots[offset] if roots else exp(-2j * pi * offset / size)
                for i in range(offset, n, size):
                    u, v = data[i], data[i + half] * weight
                    data[i], data[i + half] = u + v, u - v
            size *= 2
        return [abs(data[i]) * (1 if i in (0, n // 2) else 2) / n
                for i in range(n // 2 + 1)]

    def spectral_peak(self, rate, *, window="hann", interpolate=False):
        """Pico não DC, com estimativa opcional para tons isolados em janela Hann."""
        if interpolate and window != "hann":
            raise ValueError("A interpolação exige janela hann")
        bins = self.spectrum(rate, window=window, detrend=True)
        k = max(range(1, len(bins)), key=lambda i: bins[i][1])
        hz, amplitude = bins[k]
        if not amplitude:
            return None
        # Um tom em Nyquist com Hann empata com o vizinho de ganho dobrado.
        if interpolate and k == len(bins) - 2 and bins[-1][1] == amplitude:
            return bins[-1]
        # DC e Nyquist têm ganho diferente dos bins internos.
        if not interpolate or k < 2 or k >= len(bins) - 2:
            return bins[k]
        left = bins[k - 1][1] / amplitude
        right = bins[k + 1][1] / amplitude
        # Interpolação de três bins e compensação da resposta da Hann.
        delta = 2 * (right - left) / (left + 2 + right)
        if abs(delta) < 1e-12 or abs(delta) > 0.5:
            return bins[k]
        gain = (1 - delta * delta) * pi * delta / sin(pi * delta)
        return hz + delta * bins[1][0], amplitude * gain

    def _curve(self, a, b, pixels=320):
        # Índices absolutos retidos são imutáveis, mesmo durante a aquisição.
        key = a, b, self.auto_y, self.signal.low, self.signal.high, pixels
        if self._curve_cache is not None and self._curve_cache[0] == key:
            return self._curve_cache[1]
        bounds = self.extrema() if self.auto_y else None
        if bounds:
            low, high = bounds
        span = max(1, b - a - 1)
        segments = []
        points = []
        for point in self.envelope(pixels):
            if point is None:
                if points:
                    segments.append(_Polyline(points))
                    points = []
                continue
            i, value = point
            if bounds:
                ratio = 0.5 if high == low else 0.05 + 0.9 * (value - low) / (high - low)
            else:
                ratio = self.signal.ratio(value)
            points.append((20 + 320 * (i - a) / span, 196 - 136 * ratio))
        if points:
            segments.append(_Polyline(points))
        result = bounds, tuple(segments)
        self._curve_cache = key, result
        return result

    def draw(self, parts, theme, color, reading, key):
        a, b = self.interval()
        if a >= b:
            parts.text(180, 130, "Sem amostras no intervalo", theme.muted, 14, "middle")
            return
        def x(i):
            return 20 + 320 * (i - a) / max(1, b - a - 1)

        bounds, segments = self._curve(a, b)
        if bounds:
            low, high = bounds
            parts.text(180, 211, f"{low:.5g} a {high:.5g}", theme.muted, 12, "middle")
        curves = _native_curves.get()
        pixels = curves(self, segments, theme) if curves is not None else None
        if pixels is not None:
            parts.add("plot_bgra", 20, 60, 320, 136, pixels)
            parts.probe_start = len(parts.commands)
        else:
            for y in range(60, 197, 34):
                parts.segment(20, y, 340, y, theme.line)
            for points in segments:
                if len(points) > 1:
                    parts.line(points, theme.secondary, 1.5)
                else:
                    parts.add("circle", *points[0], 2, theme.secondary)
        i = self.view.cursor
        if i is not None and a <= i < b:
            parts.segment(x(i), 60, x(i), 196, theme.accent, dashed=True)
            v = self.sample(i)
            reading = "—" if v is None else f"{v:g}"
            parts.text(20, 229, f"#{i}", theme.muted)
        else:
            parts.text(20, 229, f"{a} – {b - 1}", theme.muted)
            v = self.sample(b - 1)
            reading = "—" if v is None else f"{v:g}"
        parts.text(340, 229, f"{reading} {self.signal.unit}", color, 15, "end")
