"""Measure LivePlot ingestion and envelope extraction without a window."""
import platform
from math import sin
from statistics import median
from time import perf_counter_ns

from pymtiger import LivePlot


def main():
    print(platform.python_version(), platform.system(), platform.machine())
    for size in (65536, 1048576):
        samples = [sin(i / 31) for i in range(size)]
        timings = []
        for run in range(8):
            plot = LivePlot("Signal", "V", -1, 1, capacity=size)
            start = perf_counter_ns()
            plot.extend(iter(samples))
            loaded = perf_counter_ns()
            points = list(plot.envelope(1024))
            end = perf_counter_ns()
            if not run:
                values = [v for _, v in points]
                if (min(values), max(values)) != (min(samples), max(samples)):
                    raise ValueError("Envelope lost a signal extreme")
                continue
            timings.append((loaded - start, end - loaded))
        load, envelope = (median(column) / 1e6 for column in zip(*timings))
        print(f"{size} samples: extend {load:.3f} ms, envelope {envelope:.3f} ms")


if __name__ == "__main__":
    main()
