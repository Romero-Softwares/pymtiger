"""Mede a fila de mensagens até EndPaint em uma janela isolada do editor."""

from statistics import median
from time import monotonic
from unittest.mock import patch

from pymtiger.native_ui import Window
from pymtiger.ui import App, Page, TextArea


def measure():
    from pymtiger import win32_ui as win

    field = TextArea("doc", "Documento")
    view = Window(App("Latência do editor", Page("Texto", (field,)), pixel_font=True))
    original = "Leitura de pressão 123\n" * 1000
    view.session.values["doc"] = original
    view.focus = ("f", 0)
    view.cursor = len(original) - 1
    view.refresh()
    paint = win.paint
    samples = []
    start = None
    warmup = 10
    total = warmup + 100

    def measured(hwnd, frame, destination=None, *args, **kwargs):
        nonlocal start
        paint(hwnd, frame, destination, *args, **kwargs)
        if destination is not None or len(samples) == total:
            return
        now = monotonic()
        if start is not None:
            count = len(samples) + 1
            expected = original[:-1] + "x\n" if count % 2 else original
            if view.session.values["doc"] != expected:
                return
            samples.append((now - start) * 1000)
            if count == 1 or count % 10 == 0:
                print(f"Pinturas confirmadas: {count}/{total}", flush=True)
            if count == total:
                if not win.user.PostMessageW(hwnd, 0x0010, 0, 0):
                    raise RuntimeError("Falha ao fechar o editor")
                return
        else:
            print(f"Primeira pintura, foco={view.focus}", flush=True)
        message, key = (0x0100, 8) if len(samples) % 2 else (0x0102, ord("x"))
        start = monotonic()
        if not win.user.PostMessageW(hwnd, message, key, 0):
            raise RuntimeError("Falha ao enviar a tecla")

    with patch.object(win, "paint", measured):
        win.show(view)
    if len(samples) != total:
        raise RuntimeError(f"Ensaio incompleto: {len(samples)}/{total}")
    values = sorted(samples[warmup:])
    print(f"Inserção e retrocesso até EndPaint | n=100 | mediana={median(values):.3f} ms "
          f"| p95={values[94]:.3f} ms | p99={values[98]:.3f} ms")


if __name__ == "__main__":
    measure()
