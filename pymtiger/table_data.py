"""Modelo de tabela e leitura incremental 1.x, independentes da interface."""
from dataclasses import dataclass
from math import isfinite


def table_names(channels):
    names = tuple(channels)
    if not names or any(not isinstance(n, str) or not n.strip() or n == "index" for n in names):
        raise ValueError("Informe canais nomeados sem usar index")
    if len(set(names)) != len(names):
        raise ValueError("Informe canais distintos")
    return names


def _validate_row(index, values, width, expected, allow_gaps, line):
    if type(index) is not int or index < 0 or (expected is not None and
            (index < expected or (not allow_gaps and index != expected))):
        raise ValueError(f"Índice inválido na linha {line}")
    if len(values) != width:
        raise ValueError(f"Amostra inválida na linha {line}")
    if any(v is not None and (type(v) is not float or not isfinite(v)) for v in values):
        raise ValueError(f"Valor não finito na linha {line}")


def open_csv_table(stream, *, allow_gaps=False):
    """Devolve o cabeçalho e um iterador de linhas sem assumir posse do fluxo."""
    import csv

    def lines():
        source = iter(stream)
        first = next(source, None)
        if first is not None:
            yield first.removeprefix("\ufeff")
            # Interromper o replay não deve fechar o fluxo do chamador.
            for line in source:
                yield line

    rows = csv.reader(lines(), strict=True)

    def read_row():
        try:
            return next(rows, None)
        except csv.Error as exc:
            raise ValueError(f"CSV inválido na linha {rows.line_num}") from exc

    header = read_row()
    if not header or header[0] != "index":
        raise ValueError("Cabeçalho CSV deve começar com index")
    names = table_names(header[1:])

    def samples():
        expected = None
        while (row := read_row()) is not None:
            try:
                if len(row) != len(header):
                    raise ValueError
                index = int(row[0])
                values = tuple(float(raw) if raw else None for raw in row[1:])
            except ValueError as exc:
                raise ValueError(f"Amostra inválida na linha {rows.line_num}") from exc
            _validate_row(index, values, len(names), expected, allow_gaps, rows.line_num)
            yield index, values
            expected = index + 1

    return names, samples()


@dataclass(frozen=True)
class TableDocument:
    """Tabela imutável. Cada linha contém o índice original e os valores por canal."""

    channels: tuple[str, ...]
    rows: tuple[tuple[int, tuple[float | None, ...]], ...]

    def __post_init__(self):
        if not isinstance(self.channels, tuple) or not isinstance(self.rows, tuple):
            raise ValueError("Use tuplas para os canais e as linhas")
        table_names(self.channels)
        expected = None
        for line, row in enumerate(self.rows, 1):
            if not isinstance(row, tuple) or len(row) != 2 or not isinstance(row[1], tuple):
                raise ValueError(f"Amostra inválida na linha {line}")
            index, values = row
            _validate_row(index, values, len(self.channels), expected, True, line)
            expected = index + 1
