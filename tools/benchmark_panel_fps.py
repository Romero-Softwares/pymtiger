"""Mede repinturas completas do exemplo de sinais em uma janela Win32."""
import argparse
import ctypes as c
from pathlib import Path
from statistics import median
import sys
from time import perf_counter

from exemplos.dados.exemplo_sinais import demo
from pymtiger.native_ui import show_window
from pymtiger.plot_gl import PanelCurves, plot_session
from pymtiger.qt import Window


class PanelMonitor:
    def __init__(self, window, sync, close, frames=150, warmup=20, pan=False, zoom=False):
        self.window = window
        self.plot = window.panel.board.widgets[0]
        self.sync = sync
        self.close = close
        self.frames = frames
        self.index = -warmup
        self.times = []
        self.last = None
        self.pan = pan
        self.zoom = zoom
        if pan or zoom:
            start, stop = self.plot.interval()
            self.width = stop - start
            self.origin = max(0, self.plot.count - self.plot.capacity)
            self.travel = self.plot.count - self.origin - self.width
            if self.travel <= 0 or self.width < 2:
                raise ValueError("Intervalo insuficiente para deslocamento")

    def present(self, frame, now, playing):
        index = self.advance()
        if index is not None:
            if not (self.pan or self.zoom):
                self.plot.view.probe(index)
            self.window.invalidate()

    def advance(self):
        if self.index > self.frames:
            return
        self.sync()
        stamp = perf_counter()
        if self.index > 0:
            self.times.append(stamp - self.last)
        self.last = stamp
        self.index += 1
        if self.index > self.frames:
            self.close()
            return
        if self.pan or self.zoom:
            # Ida e volta, com a mesma trajetória nos dois backends.
            step = self.index % self.frames
            offset = min(step, self.frames - step) * 2 * self.travel // self.frames
            if self.zoom:
                self.plot.focus_samples(self.width + offset, self.origin + (self.width + self.travel) // 2)
            else:
                self.plot.focus_samples(self.width, self.origin + offset + self.width // 2)
            return self.plot.view.cursor
        start, stop = self.plot.interval()
        return start + (self.index * 73) % (stop - start)


def synchronizer(dwm):
    flush = c.WinDLL("dwmapi").DwmFlush if dwm else c.WinDLL("gdi32").GdiFlush

    def sync():
        result = flush()
        if (dwm and result < 0) or (not dwm and not result):
            raise RuntimeError(f"Falha na sincronização ({result})")
    return sync


def mark_initial_range(board):
    start, stop = board.widgets[0].interval()
    board.status = f"Intervalo inicial de amostras [{start}, {stop})"


def run(board, curves, dwm, pan=False, zoom=False):
    from pymtiger.win32_ui import user, client_bounds

    if pan or zoom:
        mark_initial_range(board)
    window = Window(board, client_size=True, curves=curves)
    window.playing = True
    find = user.FindWindowW
    find.argtypes = (c.c_wchar_p, c.c_wchar_p)
    find.restype = c.c_void_p

    def close():
        hwnd = find(f"PyMTiger_{id(window)}", None)
        if not hwnd:
            raise RuntimeError("Janela de teste indisponível")
        _, _, width, height = client_bounds(hwnd)
        print(f"Área cliente {width} x {height} px")
        if not user.PostMessageW(hwnd, 0x10, 0, 0):
            raise c.WinError()

    monitor = PanelMonitor(window, synchronizer(dwm), close, pan=pan, zoom=zoom)
    window.frame_monitor = monitor
    show_window(window)
    report(monitor, "pc-gl" if curves else "pc", dwm)


def report(monitor, name, dwm):
    times = monitor.times
    if len(times) != monitor.frames:
        raise RuntimeError("Medição interrompida")
    p95 = sorted(times)[(95 * len(times) - 1) // 100]
    print(f"{name} {'DWM' if dwm else 'GDI'} "
          f"{len(times)} quadros, {len(times)/sum(times):.1f} FPS, "
          f"mediana {median(times)*1000:.3f} ms, p95 {p95*1000:.3f} ms")


def run_qt(board, dwm, pan=False, zoom=False):
    dynamic = pan or zoom
    if dynamic:
        mark_initial_range(board)
    sys.path.append(str(Path(".test-env/pgbench").resolve()))
    import numpy as np
    import pyqtgraph as pg
    from pyqtgraph.Qt import QtCore, QtWidgets

    class Chart(pg.PlotWidget):
        paints = 0

        def paintEvent(self, event):
            super().paintEvent(event)
            self.paints += 1

    app = pg.mkQApp()
    if app.platformName() != "windows":
        raise RuntimeError("A comparação requer janelas nativas do Windows")
    model = Window(board, client_size=True)
    panel = QtWidgets.QWidget()
    panel.setWindowTitle(board.title)
    panel.setFixedSize(model.width, model.height)
    layout = QtWidgets.QVBoxLayout(panel)
    layout.addWidget(QtWidgets.QLabel(board.title))
    grid = QtWidgets.QGridLayout()
    layout.addLayout(grid)
    for i, caption in enumerate(board.actions):
        control = (QtWidgets.QCheckBox if caption == "Ajuste vertical"
                   else QtWidgets.QPushButton)
        grid.addWidget(control(caption), i // 5, i % 5)
    layout.addWidget(QtWidgets.QLabel(board.status))
    plots = QtWidgets.QGridLayout()
    layout.addLayout(plots)
    cursors = []
    for col, signal in enumerate(board.widgets):
        start, stop = signal.interval()
        origin = max(0, signal.count - signal.capacity) if dynamic else start
        end = signal.count if dynamic else stop
        data = np.array([signal.sample(i) for i in range(origin, end)], dtype=float)
        chart = Chart()
        chart.setFixedSize(320, 136)
        chart.hideAxis("left")
        chart.hideAxis("bottom")
        chart.setRange(xRange=(start, stop - 1), yRange=(-2, 2), padding=0)
        # Reduce each continuous segment separately to preserve missing samples.
        valid = np.isfinite(data)
        edges = np.flatnonzero(np.diff(valid, prepend=False, append=False))
        for lo, hi in edges.reshape(-1, 2):
            curve = chart.plot(np.arange(origin + lo, origin + hi), data[lo:hi], pen="c")
            if dynamic:
                curve.setClipToView(True)
            curve.setDownsampling(ds=(stop - start) // 320, method="peak")
        cursor = pg.InfiniteLine(angle=90, pen="y")
        chart.addItem(cursor)
        label = QtWidgets.QLabel(signal.signal.name)
        plots.addWidget(label, 0, col)
        plots.addWidget(chart, 1, col)
        cursors.append((signal, cursor, label, chart))
    layout.addStretch()
    panel.show()
    try:
        app.processEvents()
        size = panel.size() * panel.devicePixelRatioF()
        print(f"Área cliente {size.width()} x {size.height()} px")
        monitor = PanelMonitor(model, synchronizer(dwm), panel.close, pan=pan, zoom=zoom)
        extra = 0
        while panel.isVisible() and not panel.isMinimized():
            before = [chart.paints for _, _, _, chart in cursors]
            panel.update()
            app.processEvents()
            if all(chart.paints == count for count, (_, _, _, chart) in zip(before, cursors)):
                app.sendPostedEvents(None, QtCore.QEvent.Type.UpdateRequest)
            if monitor.index > 0:
                paints = [chart.paints - count for count, (_, _, _, chart) in zip(before, cursors)]
                if min(paints) < 1 or (not dynamic and max(paints) > 1):
                    raise RuntimeError(f"Quadro {monitor.index}, pinturas por gráfico {paints}")
                extra += sum(paints) - len(paints)
            index = monitor.advance()
            if index is None:
                break
            for signal, cursor, label, chart in cursors:
                if dynamic:
                    start, stop = signal.interval()
                    if zoom:
                        for curve in chart.listDataItems():
                            curve.setDownsampling(ds=max(1, (stop - start) // 320), method="peak")
                    chart.setXRange(start, stop - 1, padding=0)
                cursor.setValue(index)
                value = signal.sample(index)
                reading = "sem dados" if value is None else f"{value:.4f} V"
                label.setText(f"{signal.signal.name} · #{index} · {reading}")
        report(monitor, f"PyQtGraph {pg.__version__} {pg.Qt.QT_LIB}", dwm)
        if dynamic:
            print(f"Pinturas adicionais dos gráficos no Qt {extra}")
    finally:
        panel.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    motion = parser.add_mutually_exclusive_group()
    motion.add_argument("--pan", action="store_true", help="percorrer os sinais sincronizados")
    motion.add_argument("--zoom", action="store_true", help="variar a escala horizontal")
    parser.add_argument("--dwm", action="store_true", help="aguardar o compositor")
    backend = parser.add_mutually_exclusive_group()
    backend.add_argument("--cpu", action="store_true", help="usar o painel pc")
    backend.add_argument("--qt", action="store_true", help="medir PyQtGraph")
    args = parser.parse_args()
    if sys.platform != "win32":
        parser.error("Requer Windows")
    board = demo()
    if args.qt:
        run_qt(board, args.dwm, args.pan, args.zoom)
    elif args.cpu:
        run(board, None, args.dwm, args.pan, args.zoom)
    else:
        plot_session((320, 136), lambda renderer: run(board, PanelCurves(renderer), args.dwm, args.pan, args.zoom))


if __name__ == "__main__":
    main()
