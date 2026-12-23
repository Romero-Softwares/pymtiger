"""Exportação local do mesmo Drawing de gráficos para PNG e PDF."""
import zlib

from . import pixel_font, raster
from .png import png


class _Pixels:
    def __init__(self, frame):
        w, h = self.size = frame.width, frame.height
        if type(w) is not int or type(h) is not int or min(w, h) < 1 or w*h > 4_000_000:
            raise ValueError("Use dimensões inteiras positivas até 4 MP")
        self.data = bytearray(b"\xff") * (w*h*4)
        for command in frame.flattened():
            op, args = command.operation, command.args
            if op == "rect":
                self.rect(*args)
            elif op == "text":
                pixel_font.draw(self, *args[:6])
            elif op in ("segment", "line", "bezier"):
                if op == "segment":
                    args = ((args[:2], args[2:4]), *args[4:])
                points, color, thickness, dashed = args
                draw = raster.bezier if op == "bezier" else raster.line
                draw(self.data, self.size, points, color, thickness, 5 if dashed else 0)
            elif op in ("circle", "ellipse", "polygon"):
                getattr(raster, op)(self.data, self.size, *args)
            else:
                raise ValueError(f"Operação não suportada em PNG/PDF de gráficos: {op}")

    def rect(self, x, y, width, height, fill, radius=0, stroke=None, thickness=1):
        box = round(x), round(y), round(x+width), round(y+height)
        # Em mapas densos a borda interna não pode apagar o valor da célula.
        if stroke and thickness > 0:
            span = min(box[2] - box[0], box[3] - box[1])
            thickness = min(max(1, round(thickness)), (span-1)//2)
        raster.rect(self.data, self.size, box, fill, round(radius), stroke, thickness)

    def rgb(self):
        # O compositor usa BGRA de cima para baixo. O PDF recebe RGB opaco.
        rgb = bytearray(3 * self.size[0] * self.size[1])
        for channel in range(3):
            rgb[channel::3] = self.data[2-channel::4]
        return rgb


def render_png(frame):
    """Retorna os bytes PNG do quadro sem abrir uma janela."""
    pixels = _Pixels(frame)
    return png(*pixels.size, pixels.data, bgr=True)


def _stream(data, attributes=b""):
    return (b"<< " + attributes + b"/Length %d >>\nstream\n" % len(data)
            + data + b"\nendstream")


def render_pdf(frame):
    """Retorna um PDF de uma página com a imagem RGB do quadro."""
    pixels = _Pixels(frame)
    size = pixels.size
    # Limite de página do PDF 1.4 em pontos, sem reduzir a resolução da imagem.
    scale = min(1, 14400 / max(size))
    page = tuple((b"%.6f" % (n*scale)).rstrip(b"0").rstrip(b".") for n in size)
    content = b"q\n%s 0 0 %s 0 0 cm\n/Im0 Do\nQ" % page
    image = (b"/Type /XObject /Subtype /Image /Width %d /Height %d "
             b"/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /FlateDecode " % size)
    objects = (
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %s %s] "
        b"/Resources << /XObject << /Im0 5 0 R >> >> /Contents 4 0 R >>" % page,
        _stream(content),
        _stream(zlib.compress(pixels.rgb()), image),
    )
    # Os deslocamentos incluem o tamanho real do fluxo binário comprimido.
    pdf = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(len(pdf))
        pdf.extend(b"%d 0 obj\n" % number + body + b"\nendobj\n")
    xref = len(pdf)
    count = len(objects) + 1
    pdf.extend(b"xref\n0 %d\n0000000000 65535 f \n" % count)
    for offset in offsets:
        pdf.extend(b"%010d 00000 n \n" % offset)
    pdf.extend(b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n" % (count, xref))
    return bytes(pdf) + b"%%EOF\n"
