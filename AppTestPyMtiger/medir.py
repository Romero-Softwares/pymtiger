"""Executar na raiz com python AppTestPyMtiger/medir.py nome."""
import ctypes as c
import csv
from pathlib import Path
import sys
from time import perf_counter

sys.path.insert(1, str(Path(__file__).resolve().parents[1]))
from bancada import Bancada
from app import JanelaBancada
from pymtiger import win32_ui as win

out = Path("docs") / Path(sys.argv[1]).name
if out.with_suffix(".csv").exists():
    raise FileExistsError(out)
board = Bancada()
view = JanelaBancada(board, board.tick)
paint = win.paint
rows = []
start = None
get_objects = win.bind(c.windll.user32, "GetGuiResources", win.I, win.P, win.I)
caps = win.bind(win.gdi, "GetDeviceCaps", win.I, win.P, win.I)
dc = win.gdi.CreateCompatibleDC(None)
print("monitor", *(caps(dc, i) for i in (118, 117, 116)), flush=True)
win.gdi.DeleteDC(dc)


def measure(hwnd, frame, destination=None, dpi=96, **options):
    global start
    before = perf_counter()
    paint(hwnd, frame, destination, dpi, **options)
    win.gdi.GdiFlush()
    now = perf_counter()
    if start is None:
        start = now + 2
        print("dpi", dpi, win.client_bounds(hwnd), flush=True)
    elapsed = now - start
    if elapsed >= 0:
        rows.append((round(elapsed*1000, 3), round((now-before)*1000, 3),
                     board.tempo, get_objects(-1, 0)))
    if elapsed >= 60:
        win.user.PostMessageW(hwnd, 16, 0, 0)


win.paint = measure
win.show(view)
with out.with_suffix(".csv").open("w", newline="") as f:
    writer = csv.writer(f)
    writer.writerow(("ms", "paint_ms", "sample", "gdi"))
    writer.writerows(rows)
print(len(rows))
