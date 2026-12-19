"""Compare mudanças de resolução sem pintar a janela. Execute como módulo."""
import os
import sys
from pathlib import Path
from statistics import median
from time import perf_counter

from pymtiger import LivePlot


def main():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    sys.path.insert(0, str(Path(".test-env/pgbench").resolve()))
    import numpy as np
    import pyqtgraph as pg

    app = pg.mkQApp()
    print("Python", sys.version.split()[0], "PyQtGraph", pg.__version__,
          pg.Qt.QT_LIB, "NumPy", np.__version__)
    for n in (65536, 1048576):
        x = np.arange(n, dtype=float)
        y = np.sin(x / 31) + np.cos(x / 7)
        start = perf_counter()
        plot = LivePlot("A", "V", -2, 2, capacity=n)
        plot.extend(map(float, y))
        streamed = perf_counter()
        buffered = LivePlot("A", "V", -2, 2, capacity=n)
        buffered.extend(y)
        loaded = perf_counter()
        item = pg.PlotDataItem(x, y, autoDownsample=False, downsampleMethod="peak")
        print(n, "carga ms (PyMTiger iterador, PyMTiger buffer, PyQtGraph)",
              round(1000 * (streamed - start), 2), round(1000 * (loaded - streamed), 2),
              round(1000 * (perf_counter() - loaded), 2))

        def tiger(width):
            return list(plot.envelope(width))

        def qt(width):
            item.setDownsampling(ds=n // width)
            return item.getData()[1]

        for width in (512, 1024):
            assert tiger(width) == list(buffered.envelope(width))
            blocks = y.reshape(width, -1)
            expected = np.column_stack((blocks.min(1), blocks.max(1)))
            for values in ([v for _, v in tiger(width)], qt(width)):
                np.testing.assert_array_equal(np.sort(np.reshape(values, (-1, 2)), axis=1), expected)
        for fn in (tiger, qt):
            samples = []
            for _ in range(31):
                start = perf_counter()
                fn(512)
                fn(1024)
                samples.append((perf_counter() - start) * 500)
            print(fn.__name__, "mediana ms por atualização", round(median(samples), 4))
        app.processEvents()


if __name__ == "__main__":
    main()
