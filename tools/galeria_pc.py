"""Windows com OpenGL 3.3. Execute python -m tools.galeria_pc."""
from pathlib import Path
from pymtiger.png import png

from exemplos.graficos.exemplo_efeitos import desenho
from exemplos.graficos.exemplo_optica import glass_drawing, studio
from pymtiger.native_ui import CanvasWindow
from pymtiger.pc import show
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
        return png(w, h, pixels, bgr=True)
    finally:
        gdi.SelectObject(dc, old)
        gdi.DeleteObject(bitmap)
        gdi.DeleteDC(dc)


def estudio():
    w, h = 960, 600
    return png(w, h, show(studio(), w, h, 4, True, False, capture=True))


def exemplos():
    from app import Demo
    from exemplos.graficos.exemplo_acabamento import PRATA, PAPEL, acabamento
    from exemplos.cenas import exemplo_orbita
    from exemplos.cenas import exemplo_studio
    from exemplos.cenas import exemplo_xadrez

    board = Demo().board
    acabamento(board, PRATA, "#006d58", "#253639")
    for widget in board.widgets:
        widget.effects = PAPEL
    gallery = Path("docs/galeria")
    gallery.mkdir(parents=True, exist_ok=True)
    board.save(str(gallery / "preview.svg"))
    (gallery / "preview.png").write_bytes(painel(board.drawing()))
    folder = Path("docs/3d")
    folder.mkdir(parents=True, exist_ok=True)
    for module in (exemplo_orbita, exemplo_studio, exemplo_xadrez):
        name = module.__name__.split(".")[-1].removeprefix("exemplo_")
        (folder / f"{name}.png").write_bytes(painel(module.criar_tela().drawing()))


if __name__ == "__main__":
    exemplos()
    folder = Path("docs/pc")
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "materiais.png").write_bytes(painel(desenho()))
    (folder / "vidro.png").write_bytes(painel(glass_drawing()))
    (folder / "estudio.png").write_bytes(estudio())
