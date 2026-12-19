"""Execute com python -m tools.benchmark_plot_gl na raiz do projeto."""
from array import array
from statistics import median
from timeit import repeat

from pymtiger import LivePlot
from pymtiger.plot_gl import plot_session


def benchmark(renderer):
    plot = LivePlot("A", "V", -1, 1, capacity=1048576)
    plot.extend(array("d", [0, .5, -.5, 0]) * 262144)
    renderer.pixels(plot)
    indices = iter(range(0, plot.count, 1024))

    def frame():
        plot.view.probe(next(indices))
        renderer.pixels(plot)

    times = repeat(frame, number=50, repeat=5)
    print(f"Cursor + leitura RGBA 1024x384: {median(times) * 1000 / 50:.3f} ms/quadro")


if __name__ == "__main__":
    plot_session((1024, 384), benchmark)
