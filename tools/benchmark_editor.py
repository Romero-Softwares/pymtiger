"""Execute com python -S -m tools.benchmark_editor na raiz do projeto."""

from statistics import median
from timeit import repeat
import tracemalloc

from pymtiger.native_ui import Window
from pymtiger.ui import App, Page, TextArea


def measure(count):
    field = TextArea("doc", "Documento")
    view = Window(App("Editor", Page("Texto", (field,)), pixel_font=True))
    key = view.focus = ("f", 0)
    text = "Leitura de pressão 123\n" * count
    view.cursor = len(text) - 1

    def viewport():
        return view.area_lines(key, text, 480, 15)

    def cold():
        view._line_cache.clear()
        return viewport()

    def previous():
        start = max(0, text[:view.cursor].count("\n") - 4)
        return start, view.visible_editor(text, 480, 15).split("\n")[start:start+5]

    assert cold() == previous()
    view.session.values["doc"] = text

    tracemalloc.start()
    for _ in range(100):
        view.edit(field, "x", False, True)
    retained, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    print(f"{count:>7} linhas | 100 teclas | retido {retained/1024:.1f} KiB | pico {peak/1024:.1f} KiB")
    for _ in range(100):
        view.edit(field, "Ctrl+z", False, True)
    assert view.session.values["doc"] == text and view.cursor == len(text) - 1

    def typing():
        for action in ("x", "BackSpace"):
            view.edit(field, action, False, True)
            view.area_lines(key, view.session.values["doc"], 480, 15)

    elapsed = median(repeat(typing, number=1, repeat=3))
    assert view.session.values["doc"] == text and view.cursor == len(text) - 1
    print(f"{count:>7} linhas | edição + linhas/tecla | {elapsed * 500:.4f} ms")
    cold()
    for label, operation, iterations in (
        ("anterior", previous, 5), ("com índice novo", cold, 5), ("índice reutilizado", viewport, 200)
    ):
        elapsed = median(repeat(operation, number=iterations, repeat=5))
        print(f"{count:>7} linhas | {label:20} | {elapsed * 1000 / iterations:.4f} ms")


if __name__ == "__main__":
    for count in (1000, 100000):
        measure(count)
