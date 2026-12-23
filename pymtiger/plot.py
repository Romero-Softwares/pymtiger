"""Séries equidistantes com índice incremental de extremos."""
import sys
from array import array
from cmath import exp
from contextvars import ContextVar
from functools import lru_cache
from fractions import Fraction
from itertools import islice
from math import fsum, isfinite, pi, sin, sqrt

from .core import Signal, _scale_fraction
from .drawing import _Polyline
from .table_data import open_csv_table, table_names
from .widgets import Histogram, Instrument

_native_curves = ContextVar("native_curves", default=None)


@lru_cache(maxsize=12)
def _roots(size):
    return tuple(exp(-2j * pi * i / size) for i in range(size // 2))


@lru_cache(maxsize=4)
def _hann(n):
    return tuple(2 * sin(pi * i / n) ** 2 for i in range(n))


class StartUnavailableError(ValueError):
    """O início solicitado precede a janela disponível para exportação."""

    def __init__(self, requested, available):
        self.requested = requested
        self.available = available
        super().__init__(f"Início {requested} indisponível, intervalo começa em {available}")


    def retry_start(self, stop=None):
        """Retorna o início local para nova tentativa ou None se a faixa expirou."""
        LivePlot._validate_range(self.requested, stop)
        return self.available if stop is None or self.available < stop else None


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
        if type(delta) is not int:
            raise ValueError("Deslocamento deve ser um número inteiro de amostras")
        if self.bounds is None:
            raise ValueError("Selecione um intervalo antes de deslocar")
        a, b = self.bounds
        self.select(a + delta, b + delta)

    def zoom(self, factor, center=None):
        if self.bounds is None or isinstance(factor, (bool, str)) or isinstance(center, (bool, str)):
            raise ValueError("Verifique escala e intervalo")
        a, b = self.bounds
        # Preserve integer coordinates and round ties only at the final index.
        if type(factor) is int and factor > 0 and (center is None or type(center) is int):
            c = center
            if c is None:
                start = round(Fraction((a + b) * factor - (b - a), 2 * factor))
            else:
                start = round(Fraction(a + c * (factor - 1), factor))
            width = max(1, round(Fraction(b - a, factor)))
        else:
            try:
                factor = Fraction(factor)
                c = Fraction(a + b, 2) if center is None else Fraction(center)
            except (TypeError, ValueError, OverflowError) as exc:
                raise ValueError("Verifique escala e centro") from exc
            if factor <= 0:
                raise ValueError("Verifique escala e intervalo")
            start = round(c + (a - c) / factor)
            width = max(1, round((b - a) / factor))
        # Rounding can put the selected sample at the exclusive right edge.
        if center is not None and factor > 1 and c.denominator == 1 and a <= c < b:
            start = max(start, int(c) - width + 1)
        self.select(start, start + width)

    def probe(self, index):
        self.cursor = index
        self._notify()

    def probe_replay(self, batch, csv_index):
        """Move o cursor se o índice CSV pertencer ao lote de replay_csv ou replay_session.

        Retorna False sem notificar quando o alvo está fora do lote.
        """
        origin, local, size = batch
        if any(type(n) is not int or n < 0 for n in (origin, local, size, csv_index)) or not size:
            raise ValueError("Coordenadas de replay inválidas")
        if not origin <= csv_index < origin + size:
            return False
        self.probe(local + csv_index - origin)
        return True

    def probe_original(self, index, batches):
        """Localiza um índice de captura nos lotes já reproduzidos.

        Retorna o índice local ou None sem mover o cursor se faltar a linha.
        Use lotes materializados para não avançar a reprodução.
        """
        if type(index) is not int or index < 0:
            raise ValueError("Coordenadas de replay inválidas")
        for batch in batches:
            original, local, size = batch
            if self.probe_replay((original, local, size), index):
                return local + index - original
            if index < original:
                break
        return None

    @staticmethod
    def _checked_batches(batches):
        origin_end = local_end = 0
        for batch in batches:
            try:
                origin, local, size = batch
            except (TypeError, ValueError) as exc:
                raise ValueError("Lote de replay deve conter origem, índice local e tamanho") from exc
            if any(type(n) is not int for n in (origin, local, size)) or (
                    origin < origin_end or local < local_end or size <= 0):
                raise ValueError("Lotes de replay inválidos ou fora de ordem")
            origin_end, local_end = origin + size, local + size
            yield origin, local, size

    def cursor_csv(self, channels, *, batches=None):
        """Exporta o cursor por nome de canal, inclusive fora da vista."""
        import csv
        from io import StringIO

        stream = StringIO(newline="")
        writer = csv.writer(stream)
        writer.writerow(("index", "channel", "state", "value"))
        index = self.cursor
        if batches is not None:
            if any(plot.view is not self for plot in channels.values()):
                raise ValueError("Os canais devem compartilhar o cursor")
            index = None
            for origin, local, size in self._checked_batches(batches):
                if self.cursor is not None and local <= self.cursor < local + size:
                    index = origin + (self.cursor - local)
            if self.cursor is not None and index is None:
                raise ValueError("Cursor fora dos lotes de replay")
        readings = self.cursor_readings(channels.values())
        for name, (state, value) in zip(channels, readings):
            writer.writerow((index, name, state, value))
        return stream.getvalue()

    def cursor_readings(self, channels):
        """Retorna (estado, valor) por canal na ordem recebida, sem mover o cursor.

        Estados: unset (sem cursor), expired (descartado), unavailable
        (índice negativo ou futuro), gap (lacuna) e value (valor finito).
        """
        return self._readings_at(channels, self.cursor)

    def measurement_csv(self, channels, start, end, *, batches=None):
        """Com batches, mede nos índices originais do CSV e preserva seus rótulos."""
        import csv
        from io import StringIO

        readings = self.measurement_readings(channels, start, end, batches=batches)
        stream = StringIO(newline="")
        writer = csv.writer(stream)
        writer.writerow(("channel", "start", "start_state", "start_value",
                         "end", "end_state", "end_value", "delta"))
        for name, ((s, a), (t, b), delta) in readings.items():
            writer.writerow((name, start, s, a, end, t, b, delta))
        return stream.getvalue()

    def measurement_readings(self, channels, start, end, *, batches=None):
        """Mapeia canal para ((estado, valor) inicial, (estado, valor) final, delta).

        Delta é final menos inicial ou None se faltar um valor. Com batches,
        consome o replay uma vez e interpreta os índices na origem.
        """
        if any(type(i) is not int or i < 0 for i in (start, end)):
            raise ValueError("Índice de medição inválido")
        left, right = start, end
        if batches is not None:
            # Iterar o replay já altera o histórico dos gráficos.
            if any(plot.view is not self for plot in channels.values()):
                raise ValueError("Os canais devem compartilhar o cursor")
            left = right = -1
            for origin, local, size in self._checked_batches(batches):
                origin_end = origin + size
                if origin <= start < origin_end:
                    left = local + start - origin
                if origin <= end < origin_end:
                    right = local + end - origin
        first = self._readings_at(channels.values(), left)
        last = self._readings_at(channels.values(), right)
        readings = {}
        for name, (s, a), (t, b) in zip(channels, first, last):
            delta = b - a if s == t == "value" else None
            if delta is not None and not isfinite(delta):
                # No estouro de binary64, ambas as amostras já são inteiras.
                delta = int(b) - int(a)
            readings[name] = ((s, a), (t, b), delta)
        return readings

    def _readings_at(self, channels, index):
        result = []
        for plot in channels:
            if plot.view is not self:
                raise ValueError("Os canais devem compartilhar o cursor")
            if index is None:
                result.append(("unset", None))
            elif index < 0 or index >= plot.count:
                result.append(("unavailable", None))
            elif index < plot.count - plot.capacity:
                result.append(("expired", None))
            else:
                value = plot.sample(index)
                result.append(("gap" if value is None else "value", value))
        return tuple(result)


class _CSVOutput:
    def __init__(self, stream, label="CSV"):
        self.stream = stream
        self.label = label

    def write(self, line):
        written = self.stream.write(line)
        if written is not None and written != len(line):
            raise OSError(f"Escrita incompleta no {self.label}")
        return written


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

    def extend(self, values, *, missing=None):
        """Acrescenta um lote. A sentinela missing marca lacunas por identidade."""
        if missing is not None:
            # Uma sentinela como pandas.NA não permite comparação booleana.
            values = (None if v is missing else v for v in values)
        if self.capacity >= 64:
            # Reutilize a indexação por blocos para listas vindas de drain().
            # Limite a conversão temporária mesmo em séries de milhões de itens.
            if type(values) in (list, tuple) and len(values) >= 128:
                for start in range(0, len(values), 16384):
                    chunk = values[start:start + 16384]
                    if all(type(v) in (float, int) for v in chunk):
                        self.extend(array("d", chunk))
                    else:
                        for v in chunk:
                            self.push(v)
                return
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

    @staticmethod
    def read_csv(stream, *, allow_gaps=False):
        """Itera (índice, valor ou None). allow_gaps aceita saltos sem preencher índices."""
        for index, values in LivePlot.read_table(stream, ("value",), allow_gaps=allow_gaps):
            yield index, values[0]

    @staticmethod
    def validate_table_parts(parts, names, *, by_name=False, subset=False,
                             expected_start=None, expected_stop=None, allow_gaps=False):
        """Consome pares (identificador, fluxo CSV) e retorna perdas [início, fim).

        Os fluxos pertencem ao chamador. Limites omitidos seguem os dados.
        O início é inclusivo e o fim exclusivo. Amostras externas geram erro.
        """
        return list(LivePlot.iter_table_gaps(
            parts, names, by_name=by_name, subset=subset, expected_start=expected_start,
            expected_stop=expected_stop, allow_gaps=allow_gaps))

    @staticmethod
    def write_table_gaps(stream, parts, names, **options):
        """Escreve intervalos CSV em fluxo e retorna o total de amostras perdidas."""
        write_line = _CSVOutput(stream, "CSV de perdas").write

        write_line("start,stop,count\n")
        total = 0
        for start, stop in LivePlot.iter_table_gaps(parts, names, **options):
            write_line(f"{start},{stop},{stop - start}\n")
            total += stop - start
        return total

    @staticmethod
    def iter_table_gaps(parts, names, *, by_name=False, subset=False,
                        expected_start=None, expected_stop=None, allow_gaps=False):
        """Produz perdas [início, fim). Esgote o iterador para validar todas as partes."""
        names = LivePlot._table_names(names)

        def indices(label, stream):
            try:
                for index, _ in LivePlot.read_table(stream, names, by_name=by_name,
                                                   subset=subset, allow_gaps=allow_gaps):
                    yield index
            except ValueError as exc:
                raise ValueError(f"Parte {label}: {exc}") from exc

        for bound in (expected_start, expected_stop):
            if bound is not None and (type(bound) is not int or bound < 0):
                raise ValueError("Limite esperado deve ser inteiro não negativo")
        if expected_start is not None and expected_stop is not None and expected_stop < expected_start:
            raise ValueError("Intervalo esperado invertido")
        expected = expected_start
        for label, stream in parts:
            for index in indices(label, stream):
                if ((expected_start is not None and index < expected_start) or
                        (expected_stop is not None and index >= expected_stop)):
                    raise ValueError(f"Parte {label} fora do intervalo esperado")
                if expected is not None:
                    if index < expected:
                        raise ValueError(f"Parte {label} fora de ordem ou sobreposta")
                    if index > expected:
                        yield expected, index
                expected = index + 1
        if expected_stop is not None and expected is not None and expected < expected_stop:
            yield expected, expected_stop

    @staticmethod
    def read_table(stream, names, *, by_name=False, subset=False, allow_gaps=False):
        """by_name aceita permutações. subset seleciona por nome e valida a linha inteira."""
        names = LivePlot._table_names(names)
        available, rows = open_csv_table(stream, allow_gaps=allow_gaps)
        if available == names:
            yield from rows
            return
        if not (by_name or subset):
            raise ValueError("Cabeçalho esperado: index," + ",".join(names))
        positions = {name: i for i, name in enumerate(available)}
        if not positions.keys() >= set(names) or (not subset and len(available) != len(names)):
            raise ValueError("Canais CSV incompatíveis")
        columns = tuple(positions[name] for name in names)
        for index, values in rows:
            yield index, tuple(values[i] for i in columns)

    def retained_batches(self, batches):
        """Recorta lotes já reproduzidos ao histórico atual deste canal."""
        end = self.count
        first = max(0, end - self.capacity)
        for origin, local, size in batches:
            if any(type(n) is not int or n < 0 for n in (origin, local, size)) or not size:
                raise ValueError("Coordenadas de replay inválidas")
            left = max(first, local)
            right = min(end, local + size)
            if left < right:
                yield origin + (left - local), left, right - left

    def replay_csv(self, stream, batch_size=256, *, start=0, stop=None, allow_gaps=False):
        """Acrescenta um lote por avanço e devolve (início original, início local, tamanho).

        Seleciona índices originais em [start, stop). Lotes já aplicados
        permanecem se a leitura falhar ou for interrompida.
        """
        if allow_gaps:
            yield from self.replay_table({"value": self}, stream, batch_size,
                                         start=start, stop=stop, allow_gaps=True)
            return
        yield from self.replay_session([(self, stream)], batch_size, start=start, stop=stop)

    @staticmethod
    def _validate_range(start, stop):
        if (type(start) is not int or start < 0 or
                (stop is not None and (type(stop) is not int or stop < start))):
            raise ValueError("Intervalo de índices inválido")

    @staticmethod
    def _replay_range(rows, start, stop):
        LivePlot._validate_range(start, stop)
        if start == stop:
            return
        for index, values in rows:
            if stop is not None and index >= stop:
                break
            if index >= start:
                yield index, values
            if index + 1 == stop:
                break

    @staticmethod
    def _table_targets(channels, batch_size, check_history):
        if type(batch_size) is not int or batch_size < 1:
            raise ValueError("Tamanho do lote deve ser inteiro positivo")
        names = LivePlot._table_names(channels)
        plots = [channels[n] for n in names]
        if len(set(map(id, plots))) != len(plots):
            raise ValueError("Informe gráficos distintos")
        if check_history:
            LivePlot._aligned_count(plots)
        return names, plots

    @staticmethod
    def _aligned_count(plots):
        local = plots[0].count
        if any(plot.count != local for plot in plots):
            raise ValueError("Contagens locais diferentes")
        return local

    @staticmethod
    def replay_table(channels, stream, batch_size=256, *, subset=False,
                     start=0, stop=None, check_history=False, allow_gaps=False):
        """Reproduz índices originais [start, stop). subset=True permite canais extras.

        Se a leitura falhar, o lote em formação é descartado. Reabra o CSV
        corrigido e use start no primeiro índice ainda não entregue.
        """
        names, plots = LivePlot._table_targets(channels, batch_size, check_history)
        rows = LivePlot.read_table(stream, names, by_name=True, subset=subset, allow_gaps=allow_gaps)
        rows = LivePlot._replay_range(rows, start, stop)
        yield from LivePlot._replay_runs(plots, rows, batch_size, allow_gaps)

    @staticmethod
    def _replay_runs(plots, rows, batch_size, allow_gaps):
        if allow_gaps:
            from itertools import groupby
            for _, run in groupby(enumerate(rows), lambda item: item[1][0] - item[0]):
                yield from LivePlot._table_batches(plots, (row for _, row in run), batch_size)
            return
        yield from LivePlot._table_batches(plots, rows, batch_size)

    @staticmethod
    def replay_table_parts(channels, parts, batch_size=256, *, subset=False,
                           start=0, stop=None, check_history=False, allow_gaps=False):
        """Reproduz pares (identificador, fluxo) sem juntar lotes entre partes.

        Cada lote mantém (índice original, índice local, quantidade).
        Valide antes com validate_table_parts para evitar aplicação parcial.
        """
        LivePlot._validate_range(start, stop)
        names, plots = LivePlot._table_targets(channels, batch_size, check_history)
        if start == stop:
            return
        previous = -1

        def selected(stream):
            nonlocal previous
            for index, values in LivePlot.read_table(stream, names, by_name=True,
                                                    subset=subset, allow_gaps=allow_gaps):
                if index <= previous:
                    raise ValueError("fora de ordem ou sobreposta")
                previous = index
                if stop is not None and index >= stop:
                    return
                if index >= start:
                    yield index, values
                if index + 1 == stop:
                    return

        for label, stream in parts:
            try:
                yield from LivePlot._replay_runs(plots, selected(stream), batch_size, allow_gaps)
            except ValueError as exc:
                raise ValueError(f"Parte {label}: {exc}") from exc
            if stop is not None and previous >= stop - 1:
                return

    @staticmethod
    def _table_batches(plots, rows, batch_size):
        while batch := list(islice(rows, batch_size)):
            local = LivePlot._aligned_count(plots)
            for j, plot in enumerate(plots):
                plot.extend([values[j] for _, values in batch])
            yield batch[0][0], local, len(batch)

    @staticmethod
    def replay_session(channels, batch_size=256, *, start=0, stop=None, check_history=False,
                       allow_gaps=False):
        """Recebe pares (gráfico, CSV) e valida o alinhamento antes de cada lote.

        Devolve as mesmas coordenadas de replay_csv para todos os canais.
        Com allow_gaps=True, saltos comuns iniciam um novo lote.
        """
        if type(batch_size) is not int or batch_size < 1:
            raise ValueError("Tamanho do lote deve ser inteiro positivo")
        channels = tuple(channels)
        plots = [plot for plot, _ in channels]
        if not plots or len(set(map(id, plots))) != len(plots):
            raise ValueError("Informe gráficos distintos")
        if check_history:
            LivePlot._aligned_count(plots)

        def aligned():
            sources = (plot.read_csv(stream, allow_gaps=allow_gaps) for plot, stream in channels)
            for row in zip(*sources, strict=True):
                origin = row[0][0]
                if any(index != origin for index, _ in row):
                    raise ValueError("Origens CSV diferentes")
                yield origin, tuple(value for _, value in row)

        rows = LivePlot._replay_range(aligned(), start, stop)
        yield from LivePlot._replay_runs(plots, rows, batch_size, allow_gaps)

    @staticmethod
    def write_session(channels, *, index_offset=0, zero_based=False, start=0, stop=None,
                      header=True, require_start=False):
        """Grava a interseção e devolve [início, fim) nas coordenadas locais.

        Para reexportar uma sessão, use index_offset=origem - início_local
        do lote reproduzido e selecione apenas dados dessa sessão.
        Use zero_based=True sem deslocamento para iniciar o CSV em zero.
        Com require_start=True, falha antes de gravar se algum intervalo
        visível já começa depois de start.
        """
        channels = tuple(channels)
        if not channels or len({id(s) for _, s in channels}) != len(channels):
            raise ValueError("Informe destinos distintos")
        start, stop, index_offset = LivePlot._session_range(
            (plot for plot, _ in channels), index_offset, zero_based, start, stop, require_start)
        for plot, stream in channels:
            plot._write_interval(stream, start, stop, index_offset, header=header)
        return start, stop

    @staticmethod
    def _session_range(plots, index_offset, zero_based, start=0, stop=None, require_start=False):
        LivePlot._validate_range(start, stop)
        first, end = LivePlot._common_interval(plots)
        if require_start and first > start:
            raise StartUnavailableError(start, first)
        start = max(start, first)
        stop = max(start, end if stop is None else min(stop, end))
        if type(zero_based) is not bool or (zero_based and index_offset != 0):
            raise ValueError("Origem zero exige deslocamento zero e opção booleana")
        if type(index_offset) is not int or (start < stop and start + index_offset < 0):
            raise ValueError("Deslocamento de índice inválido")
        if zero_based:
            index_offset = -start
        return start, stop, index_offset

    @staticmethod
    def _table_names(channels):
        return table_names(channels)

    @staticmethod
    def write_table(channels, stream, *, index_offset=0, zero_based=False, columns=None,
                    start=0, stop=None, header=True, require_start=False, shared_view=False):
        """Continue com colunas e deslocamento fixos, header=False e
        require_start=True para detectar avanço além do início solicitado."""
        import csv
        if isinstance(columns, str):
            columns = (columns,)
        names = LivePlot._table_names(channels if columns is None else columns)
        if any(name not in channels for name in names):
            raise ValueError("Canal desconhecido na seleção de colunas")
        plots = [channels[n] for n in names]
        if shared_view and any(plot.view is not plots[0].view for plot in plots):
            raise ValueError("Os canais devem compartilhar a mesma vista")
        start, stop, offset = LivePlot._session_range(
            plots, index_offset, zero_based, start, stop, require_start)
        writer = csv.writer(_CSVOutput(stream))
        if header:
            writer.writerow(("index", *names))
        for i in range(start, stop):
            writer.writerow((i + offset, *(plot.sample(i) for plot in plots)))
        return start, stop

    @staticmethod
    def table_csv(channels, *, index_offset=0, zero_based=False, columns=None,
                  start=0, stop=None, shared_view=False, require_start=False):
        """Retorna CSV de [start, stop). require_start exige o início nas colunas escolhidas."""
        from io import StringIO
        stream = StringIO(newline="")
        LivePlot.write_table(channels, stream, index_offset=index_offset,
                             zero_based=zero_based, columns=columns, start=start, stop=stop,
                             shared_view=shared_view, require_start=require_start)
        return stream.getvalue()

    @staticmethod
    def session_csv(plots, *, index_offset=0, zero_based=False, start=0, stop=None,
                    require_start=False):
        """Retorna uma tupla de CSVs do intervalo comum, na ordem dos gráficos.

        Use zero_based=True para iniciar no índice zero, sem index_offset.
        Para grandes volumes, use write_session com arquivos de destino.
        require_start=True exige o início solicitado em todos os gráficos.
        """
        from io import StringIO
        channels = [(plot, StringIO(newline="")) for plot in plots]
        LivePlot.write_session(channels, index_offset=index_offset, zero_based=zero_based,
                               start=start, stop=stop, require_start=require_start)
        return tuple(stream.getvalue() for _, stream in channels)

    def write_csv(self, stream, *, index_offset=0, zero_based=False, start=0, stop=None,
                  header=True, require_start=False):
        """Use newline='' e header=False nas janelas seguintes com deslocamento fixo.
        require_start=True rejeita início anterior à janela disponível."""
        bounds = self._session_range([self], index_offset, zero_based, start, stop, require_start)
        self._write_interval(stream, *bounds, header=header)

    def _write_interval(self, stream, start, stop, index_offset=0, *, header=True):
        import csv
        writer = csv.writer(_CSVOutput(stream))
        if header:
            writer.writerow(("index", "value"))
        writer.writerows((i + index_offset, self.sample(i)) for i in range(start, stop))

    def probe_extreme(self, kind):
        """Move o cursor ao primeiro mínimo ou máximo. Preserva-o sem dados."""
        if kind not in ("min", "max"):
            raise ValueError("Use 'min' ou 'max'")
        minimum = kind == "min"
        best = index = None
        for i in range(*self.interval()):
            value = self.sample(i)
            if value is None:
                continue
            if best is None or (value < best if minimum else value > best):
                best = value
                index = i
        if index is not None:
            self.view.probe(index)
        return index

    def selection_session_csv(self, others=(), *, index_offset=0, zero_based=False):
        """Exporta um CSV por canal na vista comum, começando por este canal."""
        plots = (self, *others)
        start, stop = self._common_interval(plots, shared_view=True)
        return self.session_csv(plots, start=start, stop=max(start, stop),
                                index_offset=index_offset, zero_based=zero_based)

    def selection_csv(self, *, common_with=()):
        """Exporta a seleção comum com índices absolutos e lacunas em branco."""
        from io import StringIO
        stream = StringIO(newline="")
        self.write_selection_csv(stream, common_with=common_with)
        return stream.getvalue()

    def write_selection_csv(self, stream, *, common_with=(), header=True):
        """Grava a seleção linha a linha em fluxo de texto aberto com newline=''."""
        interval = self._selection_range(common_with)
        self._write_interval(stream, interval.start, interval.stop, header=header)

    def _histogram_values(self, common_with):
        indices = self._selection_range(common_with)
        if not indices:
            return ()
        if type(self) is not LivePlot:
            return (self.sample(i) for i in indices)
        # O intervalo já está limitado ao anel. A comparação de escala
        # do histograma exclui as lacunas NaN sem convertê-las para None.
        data = memoryview(self._data)
        start = indices.start % self.capacity
        end = start + len(indices)
        if end <= self.capacity:
            return data[start:end]
        from itertools import chain
        return chain(data[start:], data[:end - self.capacity])

    def selection_histogram(self, bins=10, *, common_with=()):
        """Conta a seleção na escala do sinal, ignorando lacunas e valores fora dela."""
        histogram = Histogram(self.signal, bins=bins)
        return histogram.counts(values=self._histogram_values(common_with))

    def selection_histogram_csv(self, bins=10, *, common_with=()):
        """Exporta limites e frequências das classes da seleção visível."""
        histogram = Histogram(self.signal, bins=bins)
        return histogram.csv(values=self._histogram_values(common_with))

    def write_selection_histogram_csv(self, stream, bins=10, *, common_with=(), header=True):
        """Grava as classes visíveis em fluxo de texto aberto com newline=''."""
        histogram = Histogram(self.signal, bins=bins)
        histogram.write_csv(stream, values=self._histogram_values(common_with), header=header)

    def probe_selection_start(self, *, common_with=()):
        """Marca o primeiro índice visível comum, inclusive lacunas, ou preserva o cursor."""
        indices = self._selection_range(common_with)
        if not indices:
            return None
        self.view.probe(indices.start)
        return indices.start

    def selection_bounds(self, *, common_with=()):
        """Retorna (início, fim exclusivo) da seleção retida ou None se vazia."""
        indices = self._selection_range(common_with)
        return (indices.start, indices.stop) if indices else None

    @staticmethod
    def _common_interval(plots, *, shared_view=False):
        channels = iter(plots)
        first = next(channels)
        start, stop = first.interval()
        for channel in channels:
            if shared_view and channel.view is not first.view:
                raise ValueError("Os canais devem compartilhar a mesma vista")
            left, right = channel.interval()
            start, stop = max(start, left), min(stop, right)
        return start, stop

    def _selection_range(self, common_with):
        from itertools import chain
        return range(*self._common_interval(chain((self,), common_with), shared_view=True))

    def selection_stats(self, *, include_indices=False, common_with=()):
        """Inclui opcionalmente os índices absolutos dos primeiros extremos.

        Sem valores finitos, medidas e índices são None.
        """
        indices = self._selection_range(common_with)
        return self._stats(((i, i) for i in indices), include_indices)

    def probe_retained(self, index, batches, *, common_with=()):
        """Move o cursor pelo índice original retido em todos os canais indicados."""
        if type(index) is not int or index < 0:
            raise ValueError("Índice de replay inválido")
        indices = self._replay_indices(batches, index, index + 1, common_with, prevalidate=True)
        for _, local in indices:
            self.view.probe(local)
            return local
        return None

    def _replay_values(self, batches, start, stop, common_with, visible_only):
        indices = self._replay_indices(batches, start, stop, common_with, visible_only=visible_only)
        return (self.sample(local) for _, local in indices)

    def replay_histogram(self, batches, start, stop, bins=10, *, common_with=(),
                         visible_only=False):
        """Conta as classes no intervalo original [start, stop) ainda retido."""
        histogram = Histogram(self.signal, bins=bins)
        values = self._replay_values(batches, start, stop, common_with, visible_only)
        return histogram.counts(values=values)

    def replay_histogram_csv(self, batches, start, stop, bins=10, *, common_with=(),
                             visible_only=False):
        """Retorna limites e frequências do histograma da sessão em CSV."""
        histogram = Histogram(self.signal, bins=bins)
        values = self._replay_values(batches, start, stop, common_with, visible_only)
        return histogram.csv(values=values)

    def write_replay_histogram_csv(self, stream, batches, start, stop, bins=10, *,
                                   common_with=(), visible_only=False, header=True):
        """Grava as classes após conferir os lotes, sem alterar a vista."""
        histogram = Histogram(self.signal, bins=bins)
        values = self._replay_values(batches, start, stop, common_with, visible_only)
        histogram.write_csv(_CSVOutput(stream), values=values, header=header)

    def replay_stats(self, batches, start, stop, *, include_indices=False, common_with=(),
                     visible_only=False):
        """Mede [start, stop) nos índices originais retidos, sem alterar a vista."""
        indices = self._replay_indices(batches, start, stop, common_with, visible_only=visible_only)
        return self._stats(indices, include_indices)

    @staticmethod
    def replay_table_stats(channels, batches, start, stop, *, include_indices=False,
                           visible_only=False, include_missing=False):
        """Mede cada canal no intervalo retido por todos, ignorando lacunas por coluna."""
        names = LivePlot._table_names(channels)
        plots = [channels[name] for name in names]
        retained = tuple(plots[0]._replay_spans(batches, start, stop, plots[1:], visible_only))
        result = {name: plot._stats(LivePlot._span_indices(retained, start, stop), include_indices)
                  for name, plot in zip(names, plots)}
        if include_missing:
            rows = sum(min(stop, origin + size) - max(start, origin)
                       for origin, _, size in retained)
            for stats in result.values():
                stats["missing"] = rows - stats["count"]
        return result

    @staticmethod
    def write_replay_table(channels, stream, batches, start, stop, *, header=True, visible_only=False):
        """Exporta os índices originais retidos por todos os canais da vista."""
        import csv
        names = LivePlot._table_names(channels)
        plots = [channels[name] for name in names]
        spans = tuple(plots[0]._replay_spans(batches, start, stop, plots[1:], visible_only))
        indices = LivePlot._span_indices(spans, start, stop)
        writer = csv.writer(_CSVOutput(stream))
        if header:
            writer.writerow(("index", *names))
        for index, local in indices:
            writer.writerow((index, *(plot.sample(local) for plot in plots)))

    def write_replay_csv(self, stream, batches, start, stop, *, common_with=(), header=True,
                         visible_only=False):
        """Exporta o intervalo medido nos índices originais, incluindo lacunas."""
        import csv
        indices = self._replay_indices(batches, start, stop, common_with, prevalidate=True,
                                       visible_only=visible_only)
        writer = csv.writer(_CSVOutput(stream))
        if header:
            writer.writerow(("index", "value"))
        writer.writerows((i, self.sample(local)) for i, local in indices)

    def _replay_indices(self, batches, start, stop, common_with, *, prevalidate=False,
                        visible_only=False):
        spans = self._replay_spans(batches, start, stop, common_with, visible_only)
        return self._span_indices(tuple(spans) if prevalidate else spans, start, stop)

    def _replay_spans(self, batches, start, stop, common_with, visible_only=False):
        if type(start) is not int or type(stop) is not int or not 0 <= start <= stop:
            raise ValueError("Intervalo de replay inválido")

        retained = self.retained_batches(batches)
        for channel in common_with:
            if channel.view is not self.view:
                raise ValueError("Os canais devem compartilhar a mesma vista")
            retained = channel.retained_batches(retained)

        bounds = self.view.bounds if visible_only else None

        def validated():
            external_end = local_end = 0
            for origin, local, size in retained:
                if origin < external_end or local < local_end:
                    raise ValueError("Lotes retidos sobrepostos ou fora de ordem")
                external_end, local_end = origin + size, local + size
                if bounds is not None:
                    left = max(local, bounds[0])
                    size = min(local_end, bounds[1]) - left
                    if size <= 0:
                        continue
                    origin += left - local
                    local = left
                if origin < stop and origin + size > start:
                    yield origin, local, size

        return validated()

    @staticmethod
    def _span_indices(spans, start, stop):
        return ((i, local + (i - origin)) for origin, local, size in spans
                for i in range(max(start, origin), min(stop, origin + size)))

    def _stats(self, indices, include_indices):
        from statistics import mean
        count = 0
        low = high = None
        low_index = high_index = None

        def values():
            nonlocal count, low, high, low_index, high_index
            for i, local in indices:
                value = self.sample(local)
                if value is None:
                    continue
                count += 1
                if low is None or value < low:
                    low = value
                    low_index = i
                if high is None or value > high:
                    high = value
                    high_index = i
                yield value

        from itertools import chain
        samples = values()
        first = next(samples, None)
        average = mean(chain((first,), samples)) if first is not None else None
        result = {"count": count, "min": low, "max": high, "mean": average}
        if include_indices:
            result.update(min_index=low_index, max_index=high_index)
        return result

    def csv(self, *, index_offset=0, zero_based=False, start=0, stop=None,
            require_start=False):
        """Exporta índices absolutos por padrão. Use index_offset=origem-local
        do lote de replay ou zero_based=True para numerar a partir de zero.
        require_start=True rejeita início anterior à janela disponível.
        """
        from io import StringIO
        stream = StringIO(newline="")
        self.write_csv(stream, index_offset=index_offset, zero_based=zero_based,
                       start=start, stop=stop, require_start=require_start)
        return stream.getvalue()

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

    def _gap_points(self, start, stop):
        """Reduz cada trecho contínuo separadamente dentro do bloco misto."""
        low = high = None
        data, mask = self._data, self.capacity - 1
        for i in range(start, stop + 1):
            if i < stop and isfinite(value := data[i & mask]):
                if low is None:
                    low = high = i, value
                elif value < low[1]:
                    low = i, value
                elif value > high[1]:
                    high = i, value
                continue
            if low is not None:
                if low is high:
                    yield low
                elif low[0] < high[0]:
                    yield low
                    yield high
                else:
                    yield high
                    yield low
                low = high = None
            elif i != start:
                continue
            if i < stop:
                yield None

    def envelope(self, pixels=280, *, preserve_runs=False):
        """Extremos em ordem de aquisição. None interrompe a polilinha.

        preserve_runs mantém extremos por trecho contínuo em blocos com
        lacunas. O custo nesses blocos é linear no número de amostras.
        """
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
            elif k == 1 and preserve_runs:
                # Em pares alinhados os extremos já estão na ordem temporal.
                # Um empate ou duas lacunas produzem uma só entrada.
                for j in range(i, stop << 1, 2):
                    offset = j & mask
                    left, right = data[offset], data[offset + 1]
                    if isfinite(left):
                        yield j, left
                        if right != left:
                            yield (j + 1, right) if isfinite(right) else None
                    else:
                        yield None
                        if isfinite(right):
                            yield j + 1, right
            else:
                blocks = self._level(k)
                block_mask = len(blocks) - 1
                for index in range(first, stop):
                    block = blocks[index & block_mask]
                    a, b, gap = block or self._scan_block(index << k, k)
                    if a > b:
                        a, b = b, a
                    if gap:
                        if preserve_runs and isfinite(data[a & mask]):
                            yield from self._gap_points(index << k, (index + 1) << k)
                            continue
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

    def spectrum(self, rate, *, window="rectangular", detrend=False, rfft=None):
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
        amplitudes = self._amplitudes(data, window, detrend, rfft)
        if isinstance(rate, float):
            # A frequência não excede Nyquist, mas i * rate pode transbordar.
            return [(i / n * rate, v) for i, v in enumerate(amplitudes)]
        return [(i * rate / n, v) for i, v in enumerate(amplitudes)]

    def spectrogram(self, rate, *, size=256, hop=None, window="hann", detrend=True,
                    rfft=None):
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
            yield start, None if None in data else self._amplitudes(data, window, detrend, rfft)

    @staticmethod
    def _amplitudes(data, window, detrend, rfft):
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
        if rfft is None:
            LivePlot._fft_inplace(data)
        else:
            # Mesmo contrato de numpy.fft.rfft e scipy.fft.rfft sem normalização.
            data = rfft(data)
            if len(data) != n // 2 + 1:
                raise ValueError("rfft deve retornar N/2 + 1 coeficientes")
        amplitudes = [float(abs(data[i])) * (1 if i in (0, n // 2) else 2) / n
                      for i in range(n // 2 + 1)]
        if rfft is not None and not all(map(isfinite, amplitudes)):
            raise ValueError("rfft retornou amplitude não finita")
        return amplitudes

    @staticmethod
    def _fft_inplace(data):
        n = len(data)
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

    def spectral_peak(self, rate, *, window="hann", interpolate=False, rfft=None):
        """Pico não DC, com estimativa opcional para tons isolados em janela Hann."""
        if interpolate and window != "hann":
            raise ValueError("A interpolação exige janela hann")
        bins = self.spectrum(rate, window=window, detrend=True, rfft=rfft)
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
        # Libera os segmentos anteriores antes de alocar os da nova janela.
        self._curve_cache = None
        bounds = self.extrema() if self.auto_y else None
        fixed_span = None
        if bounds:
            low, high = bounds
        elif type(self.signal) is Signal and "ratio" not in vars(self.signal):
            # Reuse a escala do quadro. Preserve Signal.ratio para escalas
            # que transbordam e para projeções personalizadas.
            low, high = self.signal.low, self.signal.high
            if type(low) in (int, float) and type(high) in (int, float):
                delta = high - low
                if delta <= sys.float_info.max:
                    low, fixed_span = float(low), float(delta)
        span = max(1, b - a - 1)
        segments = []
        points = []
        for point in self.envelope(pixels, preserve_runs=True):
            if point is None:
                if points:
                    # Pontos isolados viram círculos, sem cache de linha SVG.
                    segments.append(tuple(points) if len(points) == 1 else _Polyline(points))
                    points = []
                continue
            i, value = point
            if bounds:
                ratio = 0.5 if high == low else 0.05 + 0.9 * _scale_fraction(value, low, high)
            elif fixed_span is not None:
                ratio = (value - low) / fixed_span
                if ratio <= 0.0:
                    ratio = 0
                elif ratio >= 1.0:
                    ratio = 1
            else:
                ratio = self.signal.ratio(value)
            points.append((20 + 320 * (i - a) / span, 196 - 136 * ratio))
        if points:
            segments.append(tuple(points) if len(points) == 1 else _Polyline(points))
        result = bounds, tuple(segments)
        self._curve_cache = key, result
        return result

    def draw(self, parts, theme, color, reading, key):
        a, b = self.interval()
        if a >= b:
            self._curve_cache = None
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
            parts.cpu_interval = (a, b)
            parts.cpu_curve_start = len(parts.commands)
            for points in segments:
                if len(points) > 1:
                    parts.line(points, theme.secondary, 1.5)
                else:
                    parts.add("circle", *points[0], 2, theme.secondary)
            parts.cpu_probe_start = len(parts.commands)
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
