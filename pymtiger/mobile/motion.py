"""Leituras do acelerômetro em m/s², incluindo gravidade."""
from math import hypot, isfinite


class Accelerometer:
    def __init__(self):
        self.reset()

    def reset(self):
        self.peak = None

    def sample(self, x, y, z):
        value = hypot(x, y, z)
        if not isfinite(value):
            raise ValueError("Amostra inválida")
        self.peak = value if self.peak is None else max(self.peak, value)
        return value
