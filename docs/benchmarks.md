# LivePlot telemetry benchmark

[English guide](english.md) · [Guias em português](index.md) · [Source](../tools/benchmark_telemetry.py)

From the source root, run the following command with Python 3.10+ and no extra packages.

```sh
python -m tools.benchmark_telemetry
```

## Local results

PyMTiger 3.1.5, Python 3.13.15, Windows AMD64. Each cell reports the median of seven timed runs after one warm-up.

| Samples | Load with `extend` | Extract with `envelope(1024)` |
| ---: | ---: | ---: |
| 65,536 | 7.809 ms | 0.286 ms |
| 1,048,576 | 123.258 ms | 0.393 ms |

Each run starts with an empty plot. The first timer covers ingestion from an iterator over precomputed sine values. The second covers extraction of the full signal's extrema into a Python list at a target width of 1,024 pixels. The warm-up checks the minimum and maximum against the original samples.

Signal generation, plot construction, window rendering, device I/O and network traffic are outside the timers. These numbers describe one machine and workload. To compare revisions, use the same interpreter, hardware and power settings. Measure frame rate separately in the target application.
