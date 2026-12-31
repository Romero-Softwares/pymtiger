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


def _solid(rgb):
    # Compara o prefixo já verificado com o trecho seguinte, sem duplicar o quadro.
    view = memoryview(rgb)
    length = 3
    while length < len(rgb):
        if not rgb.startswith(view[length:2 * length]):
            return False
        length *= 2
    return True


def encode(frame, base):
    rgb = frame.rgb
    if base and rgb == base.rgb:
        return b"="
    color = rgb[:3]
    if rgb[:96] == color * min(32, len(rgb) // 3) and _solid(rgb):
        return b"C" + color
    if base:
        view = memoryview(rgb)
        count = (len(rgb) + BLOCK - 1) // BLOCK
        mask = bytearray(count)
        changes = []
        previous = base.rgb
        for first in range(0, count, 32):
            start = first * BLOCK
            if previous.startswith(view[start:start + 32 * BLOCK], start):
                continue
            for index in range(first, min(first + 32, count)):
                start = index * BLOCK
                block = view[start:start + BLOCK]
                if not previous.startswith(block, start):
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
    changes = memoryview(inflate(body[count:], expected))
    previous = memoryview(base.rgb)
    parts = []
    index = offset = 0
    while index < count:
        flag = mask[index]
        end = mask.find(1 - flag, index)
        if end < 0:
            end = count
        if flag:
            length = (end - index) * BLOCK
            parts.append(changes[offset:offset + length])
            offset += length
        else:
            parts.append(previous[index * BLOCK:end * BLOCK])
        index = end
    return Frame(width, height, b"".join(parts))
