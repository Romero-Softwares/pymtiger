"""Run from the project root with python -m tools.benchmark_plot_gaps."""

from statistics import median
from timeit import repeat

from pymtiger import LivePlot


def measure(size, preserve):
    plot = LivePlot("A", "V", 0, 5, capacity=size)
    plot.extend([1, None] * (size // 2))

    def consume():
        return sum(point is not None for point in plot.envelope(280, preserve_runs=preserve))

    count = consume()
    if preserve and count != size // 2:
        raise AssertionError(count)
    seconds = median(repeat(consume, number=3, repeat=7)) / 3
    print(f"{size=} {preserve=} {count=} {seconds * 1000:.3f} ms")


if __name__ == "__main__":
    for size in (16384, 131072):
        for preserve in (False, True):
            measure(size, preserve)
