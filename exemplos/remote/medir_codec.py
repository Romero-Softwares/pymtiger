"""Compara carga RGB e tempo de codificação e reconstrução sem rede."""
from random import Random
from time import perf_counter
import zlib

from pymtiger.remote import Frame, codec


def measure(name, frames):
    for blocks in (False, True):
        base = frames[0]
        total = 0
        start = perf_counter()
        for index in range(20):
            frame = frames[(index + 1) % len(frames)]
            if blocks:
                data = codec.encode(frame, base)
                base = codec.decode(data, frame.width, frame.height, base)
            else:
                data = zlib.compress(frame.rgb, 1)
                base = Frame(frame.width, frame.height, codec.inflate(data, len(frame.rgb)))
            total += len(data)
            if base != frame:
                raise ValueError("Reconstrução divergente")
        elapsed = perf_counter() - start
        print(name, "blocos" if blocks else "zlib", f"{total/20:.0f} bytes, {elapsed*50:.2f} ms/quadro")


if __name__ == "__main__":
    rng = Random(42)
    size = 1280 * 720 * 3
    rgb = rng.randbytes(size)
    original = Frame(1280, 720, rgb)
    edited = bytearray(rgb)
    for row in range(16):
        start = row * 1280 * 3
        edited[start:start + 48] = bytes(48)
    measure("Estática", [original])
    measure("Área 16x16", [original, Frame(1280, 720, bytes(edited))])
    measure("Ruído integral", [original, Frame(1280, 720, rng.randbytes(size))])
    measure("Cor uniforme", [Frame(1280, 720, bytes([i]) * size) for i in range(2)])
