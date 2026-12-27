"""Checklist offline com uma posição de bit estável por item."""
import csv
from dataclasses import dataclass
from io import StringIO


@dataclass(frozen=True)
class Checklist:
    """Cada par contém o texto do formulário e a coluna correspondente no CSV."""

    items: tuple[tuple[str, str], ...]

    def __post_init__(self):
        if not isinstance(self.items, tuple) or not 1 <= len(self.items) <= 31:
            raise ValueError("Use uma tupla com 1 a 31 itens.")
        for pair in self.items:
            if not isinstance(pair, tuple) or len(pair) != 2 or any(
                not isinstance(s, str) or not s.strip() for s in pair
            ):
                raise ValueError("Cada item requer um rótulo e uma coluna.")
        for values in zip(*self.items):
            if len({s.strip().casefold() for s in values}) != len(values):
                raise ValueError("Rótulo ou coluna repetido.")

    @property
    def mask(self):
        return (1 << len(self.items)) - 1

    def labels(self):
        return [label for label, _ in self.items]

    def progress(self, bits):
        return f"{(bits & self.mask).bit_count()}/{len(self.items)}"

    def csv_columns(self):
        output = StringIO()
        csv.writer(output, delimiter=";").writerow(column for _, column in self.items)
        return output.getvalue().removesuffix("\r\n")
