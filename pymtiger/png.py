"""Decodificação de miniaturas PNG RGB e RGBA de 8 bits, sem entrelaçamento."""
import struct
import zlib


def decode(data, *, rgba=False):
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Assinatura PNG inválida")
    offset = 8
    compressed = bytearray()
    header = None
    while offset + 12 <= len(data):
        size, tag = struct.unpack_from(">I4s", data, offset)
        if header is None and tag != b"IHDR":
            raise ValueError("Cabeçalho PNG ausente")
        end = offset + 8 + size
        if end + 4 > len(data) or zlib.crc32(data[offset+4:end]) != int.from_bytes(data[end:end+4], "big"):
            raise ValueError("Bloco PNG inválido")
        chunk = data[offset+8:end]
        offset = end + 4
        if tag == b"IHDR" and header is None and size == 13:
            header = struct.unpack(">IIBBBBB", chunk)
        elif tag == b"IDAT" and header:
            compressed.extend(chunk)
        elif tag == b"IEND" and header and not size:
            break
        elif not tag[0] & 32 or tag == b"tRNS":
            raise ValueError("Bloco PNG não suportado")
    else:
        raise ValueError("PNG incompleto")
    width, height, depth, mode, compression, filtering, interlace = header
    if (not width or not height or width*height > 4000000 or depth != 8
            or mode not in (2, 6) or compression or filtering or interlace):
        raise ValueError("Esperado PNG RGB ou RGBA 8 bits não entrelaçado até 4 MP")
    channels = 3 if mode == 2 else 4
    stride = width * channels
    expected = (stride + 1) * height
    stream = zlib.decompressobj()
    try:
        raw = stream.decompress(compressed, expected+1)
    except zlib.error as exc:
        raise ValueError("PNG corrompido") from exc
    if len(raw) != expected or not stream.eof or stream.unused_data:
        raise ValueError("Dados PNG inválidos")
    previous = bytearray(stride)
    rgb = bytearray()
    for start in range(0, expected, stride+1):
        kind = raw[start]
        if kind > 4:
            raise ValueError("Filtro PNG inválido")
        row = bytearray(raw[start+1:start+1+stride])
        if kind:
            for i, byte in enumerate(row):
                a = row[i-channels] if i >= channels else 0
                b = previous[i]
                if kind == 4:
                    corner = previous[i-channels] if i >= channels else 0
                    prediction = a + b - corner
                    delta = min((a, b, corner), key=lambda v: abs(prediction-v))
                else:
                    delta = (0, a, b, (a+b)//2)[kind]
                row[i] = (byte + delta) & 255
        if rgba and channels == 3:
            expanded = bytearray(b"\xff" * (4 * width))
            for c in range(3):
                expanded[c::4] = row[c::3]
            rgb.extend(expanded)
        elif rgba or channels == 3:
            rgb.extend(row)
        else:
            for i in range(0, stride, 4):
                alpha = row[i+3]
                rgb.extend(255-((255-v)*alpha+127)//255 for v in row[i:i+3])
        previous = row
    return width, height, rgb


def png(w, h, pixels, *, bgr=False):
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    rows = bytearray()
    # GDI entrega BGRX de cima para baixo e OpenGL entrega RGBA de baixo para cima.
    for y in (range(h) if bgr else reversed(range(h))):
        source = pixels[y*w*4:(y+1)*w*4]
        row = bytearray(w*3)
        for channel in range(3):
            offset = 2-channel if bgr else channel
            row[channel::3] = source[offset::4]
        rows.append(0)
        rows.extend(row)
    header = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b""))
