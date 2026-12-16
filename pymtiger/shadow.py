"""Máscara gaussiana de um retângulo arredondado."""
from functools import lru_cache
from math import exp, sqrt
import os


@lru_cache(maxsize=32)
def pixels(width, height, radius, blur, fill):
    """BGRA pré-multiplicado. A opacidade global é aplicada na composição."""
    pad = 3 * blur
    weights = [exp(-0.5 * (i / blur) ** 2) for i in range(-pad, pad + 1)]
    total = sum(weights)
    cdf = [0.0]
    for weight in weights:
        cdf.append(cdf[-1] + weight / total)

    radius = min(radius, width / 2, height / 2)
    stride = width + 2 * pad
    rows = height + 2 * pad
    # Simetria nos dois eixos e uma única amostra para o miolo uniforme.
    count = min((stride + 1) // 2, int(radius) + 2 * pad + 2)
    colors = bytes.fromhex(fill[1:])[::-1]
    if len(colors) != 3:
        raise ValueError("Use uma cor #RRGGBB")
    palette = [bytes([*(round(v * a / 255) for v in colors), a]) for a in range(256)]

    def inset_at(y):
        dy = max(0, radius - min(y + .5, height - y - .5))
        return round(radius - sqrt(radius ** 2 - dy ** 2))

    if blur >= 8 and os.getenv("PYMTIGER_GPU") == "1":
        from .opencl_shadow import render
        data = render(width, height, pad, [w / total for w in weights],
                      cdf, [inset_at(y) for y in range(height)], colors)
        if data is not None:
            return data

    @lru_cache(maxsize=None)
    def horizontal(inset):
        # A convolução de um intervalo é a diferença entre duas somas acumuladas.
        return [cdf[min(len(weights), max(0, x - inset + 1))]
                - cdf[max(0, x - width + inset + 1)] for x in range(count)]

    result = []
    for y in range((rows + 1) // 2):
        if y >= radius + 2 * pad + 1:
            result.append(result[-1])
            continue
        values = [0.0] * count
        for source in range(max(0, y - 2 * pad), min(height, y + 1)):
            factor = weights[y - source] / total
            for x, alpha in enumerate(horizontal(inset_at(source))):
                values[x] += factor * alpha
        left = [palette[round(v * 255)] for v in values]
        right = left[:min(count, stride // 2)]
        result.append(b"".join(left) + left[-1] * (stride - count - len(right))
                      + b"".join(reversed(right)))
    return b"".join(result + result[:rows // 2][::-1])
