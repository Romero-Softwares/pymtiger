"""Faixa BGRA pré-multiplicada para composição de gradientes lineares."""
from functools import lru_cache
import os


@lru_cache(maxsize=64)
def strip(extent, start, end, opacity, end_opacity):
    first = (*bytes.fromhex(start[1:])[::-1], round(255 * opacity))
    last = (*bytes.fromhex(end[1:])[::-1], round(255 * end_opacity))
    if 512 <= extent <= 8_000_000 and os.getenv("PYMTIGER_GPU") == "1":
        from .opencl_shadow import render
        data = render(extent, first, last, gradient=True)
        if data is not None:
            return data

    n = max(1, extent - 1)
    data = bytearray()
    channels = tuple(zip(first, last))
    for i in range(extent):
        b, g, r, a = ((x * (n-i) + y * i + n//2) // n for x, y in channels)
        data.extend(((b*a + 127)//255, (g*a + 127)//255, (r*a + 127)//255, a))
    return bytes(data)
