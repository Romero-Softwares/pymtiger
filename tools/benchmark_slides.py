"""Mede a pintura Win32 da Galeria e verifica o recorte sem abrir uma janela."""
from pathlib import Path
from statistics import median
from time import perf_counter

from exemplos.mobile.galeria import app
from pymtiger.native_ui import Window
from pymtiger.png import png
from pymtiger.win32_ui import I, P, c, damage, draw_region, gdi, scale_bounds


def measure(dpi=120, vertical=False, output=None):
    view = Window(app)
    view.resize(840, 660)
    deck = view.decks[id(app.pages[0].fields[0])]
    start = now = deck.clock()
    deck.clock = lambda: now
    deck.vertical = vertical
    deck.step()
    w, h = view.width*dpi//96, view.height*dpi//96
    dc = gdi.CreateCompatibleDC(None)
    header = (I * 10)(40, w, -h, (32 << 16) | 1)
    bits = P()
    bitmap = gdi.CreateDIBSection(dc, header, 0, c.byref(bits), None, 0)
    old = gdi.SelectObject(dc, bitmap)
    times = []
    images = []
    previous = None
    try:
        if not old or not bits.value:
            raise c.WinError()
        for i in range(17):
            now = start + deck.duration*i/16 + .00001
            before = perf_counter()
            view.refresh(reuse=True)
            frame = view.frame
            bounds = damage(previous, frame) if previous else (0, 0, view.width, view.height)
            if bounds:
                draw_region(dc, frame, scale_bounds(bounds, 96, dpi), dpi)
            gdi.GdiFlush()
            times.append(1000*(perf_counter()-before))
            previous = frame
            data = c.string_at(bits, w*h*4)
            x, y, rw, rh = next(cmd.args for cmd in frame.commands if cmd.operation == "clip_start")
            a, b, u, v = (round(n*dpi/96) for n in (x, y, x+rw, y+rh))
            outside = bytearray(data)
            rows = []
            for row in range(b, v):
                lo, hi = (row*w+a)*4, (row*w+u)*4
                rows.append(data[lo:hi])
                outside[lo:hi] = bytes(hi-lo)
            if not i:
                reference = outside
            elif outside != reference:
                raise AssertionError(f"Pixels fora do slide no quadro {i}")
            images.append(b"".join(rows))
        if len(set(images)) != len(images):
            raise AssertionError("Quadros repetidos")
        if output:
            Path(output).write_bytes(png(u-a, (v-b)*3, images[0]+images[8]+images[-1], bgr=True))
        print(dpi, "vertical" if vertical else "horizontal", len(images),
              "quadros distintos, mediana %.2f ms, máximo %.2f ms após abertura"
              % (median(times[1:]), max(times[1:])))
    finally:
        gdi.SelectObject(dc, old)
        gdi.DeleteObject(bitmap)
        gdi.DeleteDC(dc)


if __name__ == "__main__":
    for dpi in (96, 120):
        for vertical in (False, True):
            measure(dpi, vertical)
