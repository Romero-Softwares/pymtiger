"""Análise de séries e relatórios de Sample."""
from itertools import groupby
from math import isfinite
from statistics import correlation, fmean, linear_regression
from time import time


def _valid(samples):
    return {s.timestamp: s.value for s in samples if s.quality == "good" and s.value is not None}


def forecast(samples, timestamp):
    """Extrapolação linear por horário Unix."""
    values = _valid(samples)
    if len(values) < 2 or not isfinite(timestamp):
        raise ValueError("Use dois horários distintos e um destino finito")
    slope, intercept = linear_regression(list(values), list(values.values()))
    return slope * timestamp + intercept


def correlate(left, right):
    """Pearson em horários coincidentes com qualidade boa."""
    a, b = _valid(left), _valid(right)
    times = sorted(a.keys() & b.keys())
    return correlation([a[t] for t in times], [b[t] for t in times])


def filter_signal(values, alpha=.25, *, highpass=False):
    """Filtro IIR de primeira ordem. Retorna a banda baixa ou residual."""
    if not 0 < alpha <= 1:
        raise ValueError("alpha fora de (0, 1]")
    low = None
    for x in values:
        if not isfinite(x):
            raise ValueError("Entrada não finita")
        low = x if low is None else low + alpha * (x - low)
        yield x - low if highpass else low


def dataframe(samples, pandas):
    """DataFrame com as quatro colunas de Sample."""
    return pandas.DataFrame.from_records([vars(s) for s in samples],
                                         columns=["timestamp", "value", "source", "quality"])


def array(samples, numpy):
    """Matriz N × 2 de horários e valores válidos em ordem temporal."""
    return numpy.asarray(sorted(_valid(samples).items()), dtype=float).reshape(-1, 2)


def summary(samples):
    """Uma linha por origem, incluindo contagens de perdas."""
    rows = [("Origem", "Total", "Válidas", "Mínimo", "Média", "Máximo")]
    def source(s):
        return s.source

    for name, group in groupby(sorted(samples, key=source), source):
        batch = list(group)
        valid = [s.value for s in batch if s.quality == "good" and s.value is not None]
        stats = (min(valid), fmean(valid), max(valid)) if valid else (None,) * 3
        rows.append((name, len(batch), len(valid), *stats))
    return rows


def schedule(archive, export, stop, *, seconds=3600):
    """Chama export(início, fim, amostras) por janela fechada à esquerda."""
    if not isfinite(seconds) or seconds <= 0:
        raise ValueError("Intervalo inválido")
    start = time()
    while not stop.wait(max(0, start + seconds - time())):
        end = start + seconds
        samples = [sample for key in archive.sources()
                   for sample in archive.read(key, start=start, end=end)]
        export(start, end, samples)
        start = end


def report(samples, *, workbook=None, canvas=None):
    """Preenche um Workbook openpyxl e/ou Canvas ReportLab e finaliza o PDF."""
    rows = summary(samples)
    if workbook is not None:
        sheet = workbook.active
        for row in rows:
            sheet.append(row)
            sheet.cell(sheet.max_row, 1).data_type = "s"
    if canvas is not None:
        for i, row in enumerate(rows[1:]):
            if i and i % 36 == 0:
                canvas.showPage()
            if i % 36 == 0:
                canvas.setFont("Helvetica-Bold", 16)
                canvas.drawString(32, 790, "PyMTiger   /   Resumo de sensores")
                canvas.setFont("Helvetica-Bold", 10)
                for x, label in zip((32, 190, 250, 320, 405, 490), rows[0]):
                    canvas.drawString(x, 752, label)
                canvas.setFont("Helvetica", 9)
            for x, value in zip((32, 190, 250, 320, 405, 490), row):
                text = format(value, ".6g") if isinstance(value, float) else str(value)
                canvas.drawString(x, 730 - 19 * (i % 36), text[:26] if value is not None else "-")
        canvas.save()
    return rows
