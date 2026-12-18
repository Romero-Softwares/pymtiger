"""Análise e intercâmbio de séries de telemetria."""
import csv
from math import isfinite

from .analytics import MovingAverage, RunningStats
from .core import Signal
from .telemetry import Sample, Telemetry


class AnalyzedTelemetry(Telemetry):
    """Estatísticas cumulativas e média móvel reiniciada após lacunas."""

    def __init__(self, name, unit, low, high, *, window=8, sigma=3, **options):
        super().__init__(name, unit, low, high, **options)
        if not isfinite(sigma) or sigma <= 0:
            raise ValueError("sigma deve ser finito e positivo")
        self._sigma = sigma
        self._window = window
        self._average = MovingAverage(window)
        self.smoothed = Signal(f"Média móvel · {name}", unit, low, high,
                               capacity=self.history.maxlen)
        self.stats = RunningStats()
        self.is_outlier = False
        self.outlier_count = 0

    def _push_reading(self, value):
        if value is None:
            self._average = MovingAverage(self._window)
            mean = None
            outlier = False
        else:
            outlier = self.stats.is_outlier(value, self._sigma)
            self.stats.add(value)
            mean = self._average.add(value)
        super()._push_reading(value)
        self.smoothed.push(mean)
        self.is_outlier = outlier
        self.outlier_count += outlier


_FIELDS = ("timestamp", "value", "source", "quality")


def write_samples(stream, samples):
    """Grava um iterável de Sample em um fluxo de texto CSV aberto."""
    writer = csv.writer(stream)
    writer.writerow(_FIELDS)
    for sample in samples:
        writer.writerow((sample.timestamp, sample.value, sample.source, sample.quality))


def read_samples(stream):
    """Lê CSV sob demanda, preservando a ordem e as perdas de leitura."""
    reader = csv.reader(stream, strict=True)
    try:
        if next(reader, None) != list(_FIELDS):
            raise ValueError("Cabeçalho esperado: " + ",".join(_FIELDS))
        for row in reader:
            timestamp, value, source, quality = row
            yield Sample(float(timestamp), float(value) if value else None, source, quality)
    except (ValueError, csv.Error) as exc:
        raise ValueError(f"CSV inválido na linha {reader.line_num}: {exc}") from exc
