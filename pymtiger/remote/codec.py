"""RGB sem perdas. Cada canal mantém apenas a última referência autorizada."""
import zlib

from .session import Frame

BLOCK = 4096
PROTOCOL = "pymtiger-blocks/1"


def inflate(data, expected):
    decoder = zlib.decompressobj()
    try:
        result = decoder.decompress(data, expected + 1)
    except zlib.error as exc:
        raise ValueError("Compressão inválida") from exc
    if len(result) != expected or not decoder.eof or decoder.unused_data:
        raise ValueError("Compressão inválida")
    return result


def encode(frame, base):
    rgb = frame.rgb
    if base and rgb == base.rgb:
        return b"="
    color = rgb[:3]
    if rgb[:96] == color * min(32, len(rgb) // 3) and rgb == color * (len(rgb) // 3):
        return b"C" + color
    if base:
        view = memoryview(rgb)
        count = (len(rgb) + BLOCK - 1) // BLOCK
        mask = bytearray(count)
        changes = []
        for index in range(count):
            start = index * BLOCK
            block = view[start:start + BLOCK]
            if not base.rgb.startswith(block, start):
                mask[index] = 1
                changes.append(block)
                if len(changes) * 2 > count:
                    break
        else:
            return b"D" + bytes(mask) + zlib.compress(b"".join(changes), 1)
    # Evita comprimir megabytes de ruído quando a amostra já cresce.
    if len(rgb) >= 256 * 1024:
        step = (len(rgb) - 1024) // 15
        sample = b"".join(rgb[i*step:i*step + 1024] for i in range(16))
        if len(zlib.compress(sample, 1)) >= len(sample):
            return b"R" + rgb
    return b"Z" + zlib.compress(rgb, 1)


def decode(data, width, height, base):
    size = width * height * 3
    mode, body = data[:1], memoryview(data)[1:]
    if mode == b"R" and len(body) == size:
        return Frame(width, height, bytes(body))
    if mode == b"Z":
        return Frame(width, height, inflate(body, size))
    if mode == b"C" and len(body) == 3:
        return Frame(width, height, bytes(body) * (width * height))
    if base and data == b"=":
        return base
    if not base or mode != b"D":
        raise ValueError("Quadro sem referência ou formato inválido")
    count = (size + BLOCK - 1) // BLOCK
    # A máscara fica fora do fluxo comprimido para limitar a saída antes de inflar.
    mask = bytes(body[:count])
    changed = mask.count(1)
    if len(mask) != count or mask.count(0) + changed != count or not 0 < changed <= count // 2:
        raise ValueError("Máscara inválida")
    expected = changed * BLOCK - mask[-1] * (count * BLOCK - size)
    changes = inflate(body[count:], expected)
    rgb = bytearray(base.rgb)
    offset = 0
    for index, flag in enumerate(mask):
        if flag:
            start = index * BLOCK
            rgb[start:start + BLOCK] = changes[offset:offset + BLOCK]
            offset += BLOCK
    return Frame(width, height, bytes(rgb))
