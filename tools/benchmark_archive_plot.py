"""Execute python -m tools.benchmark_archive_plot na raiz do projeto."""
from statistics import median
from timeit import repeat
import tracemalloc

from pymtiger import LivePlot, Sample, SampleArchive


def load(archive, mode):
    plot = LivePlot("A", "V", 0, 1000, capacity=65536)
    if mode == "read":
        plot.extend(sample.value for sample in archive.read("A"))
    elif mode == "read_values":
        plot.extend(archive.read_values("A"))
    else:
        for block in archive.read_value_blocks("A"):
            plot.extend(block)
    return plot.count, list(plot.envelope(800, preserve_runs=True))


def main():
    with SampleArchive(":memory:") as archive:
        archive.append(Sample(i, i % 1000 if i % 997 else None, "A")
                       for i in range(100_000))
        reference = load(archive, "read")
        for mode in ("read", "read_values", "read_value_blocks"):
            seconds = median(repeat(lambda: load(archive, mode), number=1, repeat=5))
            tracemalloc.start()
            try:
                result = load(archive, mode)
                peak = tracemalloc.get_traced_memory()[1]
            finally:
                tracemalloc.stop()
            if result != reference:
                raise AssertionError(mode)
            print(f"{mode}: {seconds * 1000:.1f} ms, {peak / 1024:.0f} KiB")


if __name__ == "__main__":
    main()
