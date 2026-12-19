"""Pintura fora da tela com leitura RGBA e cursor em movimento."""
from array import array
import os
from math import sin
from pathlib import Path
from statistics import median
import sys
from timeit import repeat

from pymtiger import LivePlot
from pymtiger.plot_gl import plot_session

W, H, N = 1024, 384, 1048576


def measure(name, render):
    first = render(N // 4)
    if len(first) != W * H * 4 or first == render(N // 2):
        raise RuntimeError(f"Quadro inválido ou cursor imóvel em {name}")
    indices = iter(range(0, N, 3072))
    times = repeat(lambda: render(next(indices)), number=50, repeat=6)
    seconds = median(times[1:]) / 50
    print(f"{name}: {seconds * 1000:.3f} ms, {1 / seconds:.1f} FPS")


def compare(data):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    sys.path.append(str(Path(".test-env/pgbench").resolve()))
    import numpy as np
    import pyqtgraph as pg
    from pyqtgraph.Qt import QtGui

    app = pg.mkQApp()
    widget = pg.PlotWidget()
    widget.resize(W, H)
    widget.hideAxis("left")
    widget.hideAxis("bottom")
    widget.hideButtons()
    widget.setRange(xRange=(0, N - 1), yRange=(-1, 1), padding=0)
    curve = widget.plot(np.frombuffer(data, dtype=np.float64), pen="c")
    curve.setDownsampling(ds=N // W, auto=False, method="peak")
    cursor = pg.InfiniteLine(angle=90, pen="y")
    widget.addItem(cursor)
    widget.show()
    app.processEvents()
    print("Pontos após redução no PyQtGraph:", len(curve.getData()[0]))
    image = QtGui.QImage(W, H, QtGui.QImage.Format.Format_RGBA8888)

    def render(index):
        cursor.setValue(index)
        painter = QtGui.QPainter(image)
        try:
            widget.render(painter)
        finally:
            painter.end()
        return bytes(image.constBits())

    try:
        measure(f"PyQtGraph {pg.__version__} {pg.Qt.QT_LIB}", render)
    finally:
        widget.close()


def main():
    data = array("d", (.7 * sin(i / 8192) + .2 * sin(i / 257) for i in range(N)))
    plot = LivePlot("A", "V", -1, 1, capacity=N)
    plot.extend(data)

    def run(renderer):
        def render(index):
            plot.view.probe(index)
            return renderer.pixels(plot)

        measure("PyMTiger GL", render)

    plot_session((W, H), run)
    if "--compare" in sys.argv:
        compare(data)


if __name__ == "__main__":
    main()
