"""Execute com --medir para medir sem abrir a interface."""
import math
import argparse
from pathlib import Path
from time import perf_counter
from timeit import repeat

from pymtiger import Dashboard, LivePlot, PlotRange
from pymtiger.scope import scope_html, spectrogram_html


def measure():
    n = 1 << 20
    plot = LivePlot("Teste", "V", -1, 1, capacity=n)
    start = perf_counter()
    plot.extend(math.sin(i / 80) for i in range(n))
    print(f"{n} amostras em {perf_counter() - start:.3f} s")
    for size in (4096, n):
        plot.view.select(n - size, n)
        for label, action in (("busca sem cruzamento", lambda: plot.crossing(2)),
                              ("estatísticas em cache", plot.statistics),
                              ("envelope", lambda: list(plot.envelope(320))),
                              ("SVG", plot.svg)):
            times = repeat(action, number=20, repeat=5)
            print(f"{size} {label}: {sorted(times)[2] * 50:.3f} ms (mediana)")


def demo(*, export=None, spectrogram=None):
    view = PlotRange()
    a = LivePlot("Entrada", "V", -2, 2, view=view)
    b = LivePlot("Saída", "V", -2, 2, view=view)
    for i in range(65536):
        a.push(math.sin(i / 400) + 0.2 * math.sin(i / 12))
        b.push(None if 32000 <= i < 32500 else 0.8 * math.sin((i - 200) / 400))
    board = Dashboard("Sinais sincronizados", a, b, columns=2)

    def select(width, delta=0):
        start, stop = a.focus_samples(width, sum(a.interval()) // 2 + delta)
        board.status = f"Intervalo de amostras [{start}, {stop})"

    def change(factor, direction=0):
        start, stop = a.interval()
        width = max(16, min(a.count, int((stop - start) * factor)))
        select(width, direction * width // 4)

    board.button("Ampliar", lambda: change(0.5))
    board.button("Reduzir", lambda: change(2))
    board.button("Anterior", lambda: change(1, -1))
    board.button("Próximo", lambda: change(1, 1))
    board.button("Tudo", lambda: select(a.count))

    def scale(enabled):
        a.auto_y = b.auto_y = enabled

    board.toggle("Ajuste vertical", scale)

    def measure_view():
        labels = []
        for plot in (a, b):
            stats = plot.statistics()
            label = ("sem dados" if stats is None else
                     f"{stats['rms']:.4f} V" + (f" ({stats['missing']} lacunas)" if stats["missing"] else ""))
            labels.append(f"{plot.signal.name} {label}")
        board.status = "RMS · " + " | ".join(labels)

    board.button("Medir trecho", measure_view)

    def peak():
        index, value = a.extrema_points()[1]
        view.probe(index)
        board.status = f"Máximo da entrada · #{index} · {value:.4f} V"

    def trigger():
        index = a.crossing(0, after=view.cursor)
        if index is None:
            index = a.crossing(0)
        if index is None:
            board.status = "Sem subida por zero neste intervalo"
            return
        view.probe(index)
        board.status = f"Entrada · subida por zero · #{index}"

    board.button("Pico da entrada", peak)
    board.button("Subida por zero", trigger)

    def frequency():
        peak = a.spectral_peak(10000, interpolate=True)
        if peak is None:
            board.status = "Sem componente alternada"
        else:
            hz, amplitude = peak
            board.status = f"Pico FFT · {hz:.3f} Hz · {amplitude:.4f} V · taxa 10 kHz"

    board.button("Pico FFT", frequency)
    select(8192)
    if spectrogram is not None:
        Path(spectrogram).write_text(spectrogram_html(b, 10000, size=1024, hop=32), encoding="utf-8")
    if export is not None:
        Path(export).write_text(scope_html(a, b, rate=10000), encoding="utf-8")
    return board


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--medir", action="store_true")
    parser.add_argument("--pc-gl", action="store_true")
    parser.add_argument("--exportar", metavar="ARQUIVO.html")
    parser.add_argument("--espectrograma", metavar="ARQUIVO.html")
    parser.add_argument("--porta", type=int, default=0)
    parser.add_argument("--sem-navegador", action="store_true")
    args = parser.parse_args()
    if not 0 <= args.porta <= 65535:
        parser.error("Porta fora do intervalo 0 a 65535")
    if args.medir:
        measure()
    elif args.exportar or args.espectrograma:
        demo(export=args.exportar, spectrogram=args.espectrograma)
    elif args.pc_gl:
        demo().run(backend="pc-gl")
    else:
        demo().run(port=args.porta, open_browser=not args.sem_navegador)
