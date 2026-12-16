"""Windows com OpenGL 3.3, extra pc e Pillow. Execute python -m tools.galeria_pc."""
from pathlib import Path

import moderngl
from PIL import Image

from exemplo_efeitos import desenho
from exemplo_optica import glass_drawing, studio
from pymtiger.native_ui import CanvasWindow
from pymtiger.pc import Renderer, configuration
from pymtiger.win32_ui import I, P, c, draw_region, gdi


def painel(drawing):
    view = CanvasWindow(drawing, "Galeria")
    w, h = view.width, view.height
    dc = gdi.CreateCompatibleDC(None)
    header = (I * 10)(40, w, -h, (32 << 16) | 1)
    bits = P()
    bitmap = gdi.CreateDIBSection(dc, header, 0, c.byref(bits), None, 0)
    if not bitmap:
        gdi.DeleteDC(dc)
        raise OSError("Falha ao criar a superfície GDI")
    old = gdi.SelectObject(dc, bitmap)
    try:
        draw_region(dc, view.frame, (0, 0, w, h))
        gdi.GdiFlush()
        pixels = c.string_at(bits, w * h * 4)
        return Image.frombytes("RGB", (w, h), pixels, "raw", "BGRX")
    finally:
        gdi.SelectObject(dc, old)
        gdi.DeleteObject(bitmap)
        gdi.DeleteDC(dc)


def estudio():
    w, h = 960, 600
    ctx = moderngl.create_standalone_context(require=330)
    try:
        frame = ctx.simple_framebuffer((w, h))
        frame.use()
        renderer = Renderer(ctx, configuration(studio(), w, h, 4, True, False))
        renderer.draw(w, h, 0)
        image = Image.frombytes("RGB", (w, h), frame.read())
        return image.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    finally:
        ctx.release()


if __name__ == "__main__":
    folder = Path("docs/pc")
    folder.mkdir(parents=True, exist_ok=True)
    painel(desenho()).save(folder / "materiais.png")
    painel(glass_drawing()).save(folder / "vidro.png")
    estudio().save(folder / "estudio.png")
