"""Measure traced allocations of a cold CPU curve, excluding input storage."""

import tracemalloc

from pymtiger import LivePlot


def memory(size, pans=0, *, hold_previous=False):
    plot = LivePlot("A", "V", 0, 5, capacity=1 << (size + 2 * pans - 1).bit_length())
    plot.extend([1, None] * (size // 2 + pans))
    if pans:
        plot.view.select(0, size)
    interval = plot.interval()
    tracemalloc.start()
    try:
        curve = plot._curve(*interval)
        for step in range(1, pans + 1):
            if not hold_previous:
                del curve
            plot.view.pan(2)
            interval = plot.interval()
            if interval != (2 * step, size + 2 * step):
                raise AssertionError(interval)
            curve = plot._curve(*interval)
        retained, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    segments = curve[1]
    if len(segments) != size // 2 or any(len(s) != 1 for s in segments):
        raise AssertionError((interval, len(segments)))
    if plot._curve(*interval) is not curve:
        raise AssertionError("cache miss")
    print(f"{size=} {pans=} {hold_previous=} {retained=} {peak=} bytes")


def alternating_zoom(size):
    plot = LivePlot("A", "V", 0, 5, capacity=size, auto_y=True)
    plot.extend([v for i in range(0, size, 2) for v in (i, None)])
    plot.view.select(0, size)
    tracemalloc.start()
    try:
        for factor in (2, 0.5) * 2:
            plot.view.zoom(factor, center=size // 2)
            margin = size // 4 if factor == 2 else 0
            interval = plot.interval()
            if interval != (margin, size - margin):
                raise AssertionError(interval)
            curve = plot._curve(*interval)
            if curve[0] != (margin, size - margin - 2):
                raise AssertionError(curve[0])
            if len(curve[1]) != (size - 2 * margin) // 2 or any(len(s) != 1 for s in curve[1]):
                raise AssertionError(interval)
            if plot._curve(*interval) is not curve:
                raise AssertionError("cache miss")
            del curve
        retained, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    print(f"zoom auto_y {size=} {retained=} {peak=} bytes")


if __name__ == "__main__":
    for size in (16384, 131072):
        memory(size)
        memory(size, 4)
        memory(size, 4, hold_previous=True)
        alternating_zoom(size)
