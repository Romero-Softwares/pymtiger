"""Análise incremental de dados."""

import math
from collections import deque
from itertools import chain, islice
from hashlib import shake_256
from typing import Iterable, Iterator


class BloomFilter:
    """Filtro particionado para chaves str, bytes ou int, distintas por tipo.

    capacity é a quantidade prevista de chaves distintas. Excedê-la aumenta
    a probabilidade de falsos positivos sem remover chaves anteriores.
    """

    def __init__(self, capacity: int, false_positive_rate: float = 0.01):
        if type(capacity) is not int or capacity <= 0:
            raise ValueError("capacity deve ser um inteiro positivo")
        if not 0 < false_positive_rate < 1:
            raise ValueError("false_positive_rate deve estar entre 0 e 1")
        self._k = math.ceil(-math.log2(false_positive_rate))
        # Em cada partição, P(bit ocupado) = 1 - (1 - 1/largura)**capacity.
        target = false_positive_rate ** (1 / self._k)
        self._width = math.ceil(-1 / math.expm1(math.log1p(-target) / capacity))
        self._bits = bytearray((self._width * self._k + 7) // 8)
        self._occupied = [0] * self._k

    def _positions(self, key: str | bytes | int) -> Iterator[tuple[int, int]]:
        if isinstance(key, str):
            data = b"s" + key.encode("utf-8")
        elif isinstance(key, bytes):
            data = b"b" + key
        elif type(key) is int:
            data = b"i" + key.to_bytes(key.bit_length() // 8 + 1, "big", signed=True)
        else:
            raise TypeError("A chave deve ser str, bytes ou int")
        digest = shake_256(data).digest(8 * self._k)
        for i in range(self._k):
            offset = int.from_bytes(digest[8 * i:8 * i + 8], "big") % self._width
            byte, bit = divmod(i * self._width + offset, 8)
            yield byte, 1 << bit

    def __contains__(self, key: str | bytes | int) -> bool:
        return all(self._bits[byte] & mask for byte, mask in self._positions(key))

    def add(self, key: str | bytes | int) -> bool:
        """Retorna True se a chave era certamente nova, False se talvez repetida."""
        changed = False
        for i, (byte, mask) in enumerate(self._positions(key)):
            if not self._bits[byte] & mask:
                self._bits[byte] |= mask
                self._occupied[i] += 1
                changed = True
        return changed

    def update(self, keys: Iterable[str | bytes | int]) -> None:
        """Insere um fluxo de chaves sem materializar o lote."""
        for key in keys:
            self.add(key)

    @property
    def estimated_false_positive_rate(self) -> float:
        """Probabilidade estimada de uma chave ausente passar na consulta."""
        return math.prod(count / self._width for count in self._occupied)

    @property
    def size_bytes(self):
        """Bytes do vetor de bits, sem o custo dos objetos Python."""
        return len(self._bits)

    def clear(self):
        """Esquece todas as chaves sem mudar o dimensionamento."""
        self._bits = bytearray(self.size_bytes)
        self._occupied = [0] * self._k


def _number(value):
    value = float(value)
    if not math.isfinite(value):
        raise ValueError("A amostra deve ser finita")
    return value


class RunningStats:
    """Estatísticas populacionais pelo algoritmo de Welford, em espaço constante."""

    def __init__(self):
        self.count = 0
        self.minimum = self.maximum = self.mean = None
        self._m2 = 0.0

    def add(self, value):
        """Incorpora uma amostra finita."""
        x = _number(value)
        if self.count == 0:
            self.minimum = self.maximum = self.mean = x
        else:
            delta = x - self.mean
            mean = self.mean + delta / (self.count + 1)
            m2 = self._m2 + delta * (x - mean)
            if not math.isfinite(m2):
                raise OverflowError("Variância fora do intervalo numérico")
            self.mean, self._m2 = mean, m2
            self.minimum = min(self.minimum, x)
            self.maximum = max(self.maximum, x)
        self.count += 1

    def update(self, values):
        """Consome um iterável em uma passagem."""
        for value in values:
            self.add(value)

    @property
    def variance(self):
        return self._m2 / self.count if self.count else None

    @property
    def stddev(self):
        return math.sqrt(self.variance) if self.count else None

    def is_outlier(self, value, sigma=3):
        """Compara com o histórico anterior sem incorporar o valor."""
        x, sigma = _number(value), _number(sigma)
        if sigma <= 0:
            raise ValueError("sigma deve ser positivo")
        return self.count >= 2 and abs(x - self.mean) > sigma * self.stddev


class MovingAverage:
    """Média das últimas N amostras, incluindo janelas incompletas."""

    def __init__(self, window):
        if type(window) is not int or window <= 0:
            raise ValueError("window deve ser um inteiro positivo")
        self._values = deque(maxlen=window)
        self._total = 0.0
        self._steps = 0

    def add(self, value):
        """Atualiza a janela e retorna a média atual."""
        x = _number(value)
        values = self._values
        full = len(values) == values.maxlen
        total = self._total - (values[0] if full else 0.0) + x
        # Recalcula a cada volta para limitar o erro de arredondamento.
        if self._steps + 1 == values.maxlen or not math.isfinite(total):
            total = math.fsum(chain(islice(values, int(full), None), (x,)))
            self._steps = 0
        else:
            self._steps += 1
        values.append(x)
        self._total = total
        return total / len(values)
