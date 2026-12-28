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


def _validate_format(delimiter, decimal):
    if decimal not in (".", ","):
        raise ValueError("Use ponto ou vírgula como separador decimal")
    if (not isinstance(delimiter, str) or len(delimiter) != 1
            or delimiter in ('"', "\r", "\n", "\0", decimal)):
        raise ValueError("Delimitador CSV inválido ou igual ao separador decimal")


def write_samples(stream, samples, *, delimiter=",", decimal="."):
    """Grava Sample em CSV. Para planilhas brasileiras use delimiter=";" e decimal=","."""
    _validate_format(delimiter, decimal)
    writer = csv.writer(stream, delimiter=delimiter)
    writer.writerow(_FIELDS)
    for sample in samples:
        timestamp = str(sample.timestamp).replace(".", decimal)
        value = "" if sample.value is None else str(sample.value).replace(".", decimal)
        writer.writerow((timestamp, value, sample.source, sample.quality))


def read_samples(stream, *, delimiter=",", decimal="."):
    """Lê CSV sob demanda, com BOM opcional e sem separadores de milhar."""
    _validate_format(delimiter, decimal)

    def lines():
        for index, line in enumerate(stream):
            yield line.removeprefix("\ufeff") if index == 0 else line

    def number(text, field):
        try:
            if decimal == "," and "." in text:
                raise ValueError
            return float(text.replace(decimal, "."))
        except ValueError as exc:
            raise ValueError(f"Número inválido em {field}") from exc

    reader = csv.reader(lines(), delimiter=delimiter, strict=True)
    try:
        if next(reader, None) != list(_FIELDS):
            raise ValueError("Cabeçalho esperado: " + delimiter.join(_FIELDS))
        for row in reader:
            if len(row) != len(_FIELDS):
                raise ValueError(f"Esperadas 4 colunas, recebidas {len(row)}")
            timestamp, value, source, quality = row
            yield Sample(number(timestamp, "timestamp"), number(value, "value") if value else None,
                         source, quality)
    except (ValueError, csv.Error) as exc:
        raise ValueError(f"CSV inválido na linha {reader.line_num}: {exc}") from exc
