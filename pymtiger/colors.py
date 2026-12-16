"""Operações em cores RGB opacas do motor de desenho."""
from functools import lru_cache
from re import fullmatch


@lru_cache(maxsize=512)
def mix(first, last, amount):
    """Combina duas cores #RRGGBB, com peso de 0 a 1 para a segunda."""
    if not 0 <= amount <= 1:
        raise ValueError("Peso fora do intervalo [0, 1]")
    if not all(fullmatch(r"#[0-9a-fA-F]{6}", c) for c in (first, last)):
        raise ValueError("Use cores #RRGGBB")
    channels = zip(bytes.fromhex(first[1:]), bytes.fromhex(last[1:]))
    return "#" + bytes(round(x + (y-x)*amount) for x, y in channels).hex()
