"""Mede o painel Win32 em memória, sem compositor nem janela."""
import argparse
import ctypes as c
from time import perf_counter, sleep

from pymtiger.win32_ui import draw_region, gdi
from tools.benchmark_panel_fps import PanelMonitor, Window, demo, report


def fragmented_panel(*, isolated=False, mixed=False):
    """Repete um padrão de leituras e lacunas nos dois canais."""
    from math import sin
    from pymtiger import Dashboard, LivePlot

    a = LivePlot("Entrada", "V", -1, 1, capacity=512)
    b = LivePlot("Saída", "V", -1, 1, capacity=512, view=a.view)
    if isolated:
        gaps = (1, 3, 5, 7)
    else:
        gaps = (1, 7) if mixed else (7,)
    for offset, plot in ((0, a), (4, b)):
        plot.extend(None if i % 8 in gaps
                    else sin((i - offset) / 10) for i in range(512))
    a.focus_samples(128)
    return Dashboard("Sinais fragmentados", a, b, columns=2)


def sharp_panel():
    """Oscilações largas mesmo nos recortes com menos de 16 amostras."""
    from math import sin
    from pymtiger import Dashboard, LivePlot

    a = LivePlot("Entrada", "V", -1, 1, capacity=32)
    b = LivePlot("Saída", "V", -1, 1, capacity=32, view=a.view)
    for shift, plot in ((0, a), (2, b)):
        plot.extend((-1)**i * (.6 + .4 * sin(i + shift)) for i in range(32))
    a.focus_samples(12)
    return Dashboard("Sinais de grande amplitude", a, b, columns=2)


def _board(pattern):
    if pattern in ("fragmented", "isolated", "mixed"):
        return fragmented_panel(isolated=pattern == "isolated", mixed=pattern == "mixed")
    return sharp_panel() if pattern == "sharp" else demo()


def run(zoom, reference, capture=None, *, fragmented=False, dpi=120, pattern=None):
    if fragmented and pattern not in ("isolated", "mixed"):
        pattern = "fragmented"
    window = Window(_board(pattern), client_size=True)
    _measure(window, zoom, reference, dpi, pattern, capture)


class FrameBudget:
    """Cadência de 60 Hz sem rajada para compensar atrasos."""
    period = 1 / 60

    def __init__(self):
        self.due = None
        self.work = []
        self.phases = []
        self.missed = 0

    def begin(self):
        now = perf_counter()
        if self.due is None:
            self.due = now
        if now < self.due:
            sleep(self.due - now)
            now = perf_counter()
        self.start = now

    def end(self, measured, paint_start):
        now = perf_counter()
        deadline = self.due + self.period
        if measured:
            self.work.append(now - self.start)
            self.phases.append((paint_start - self.start, now - paint_start))
            self.missed += now > deadline
        self.due = max(now, deadline)


def _bands(dpi, damage):
    """Cada DIB novo precisa de um primeiro quadro inteiro."""
    from pymtiger.win32_ui import scale_bounds

    previous = None

    def repaint(dc, frame, full, index):
        nonlocal previous
        area = full
        if previous is not None:
            logical = damage(previous, frame)
            area = scale_bounds(logical, 96, dpi) if logical else None
        if area:
            draw_region(dc, frame, area, dpi)
        gdi.GdiFlush()
        previous = frame

    return repaint


def paced(dpi, zoom, series=6, *, bands=False):
    from statistics import median
    from pymtiger.win32_ui import damage

    window = Window(demo(), client_size=True)
    for i in range(series):
        budget = FrameBudget()
        repaint = _bands(dpi, damage) if bands else None
        _measure(window, zoom, False, dpi, None, budget=budget, repaint=repaint)
        n = len(budget.work)
        p95 = sorted(budget.work)[(95 * n - 1) // 100]
        over = [pair for t, pair in zip(budget.work, budget.phases) if t > budget.period]
        print(f"Série {i+1}, trabalho p95 {p95*1000:.3f} ms, "
              f"{len(over)}/{n} acima do orçamento, "
              f"{budget.missed}/{n} fora do prazo incluindo atraso ao acordar")
        for label, rows in (("todos", budget.phases), ("acima", over)):
            if rows:
                generation, paint = zip(*rows)
                print(f"  {label}, medianas geração/pintura em ms "
                      f"{median(generation)*1000:.3f}/{median(paint)*1000:.3f}, "
                      f"pintura mais longa em {sum(p > g for g, p in rows)}/{len(rows)}")


def clips(dpi, zoom):
    """Cronometra a recomposição de cada metade após a criação do quadro."""
    from statistics import median

    window = Window(demo(), client_size=True)
    names = ("inteiro", "esquerda", "direita")
    rows = {name: [] for name in names}

    def repaint(dc, frame, bounds, index):
        _, _, w, h = bounds
        regions = (bounds, (0, 0, w // 2, h), (w // 2, 0, w, h))
        # Aqueça o DIB inteiro antes de alternar a ordem das três medições.
        for offset in range(3):
            i = (offset + max(0, index)) % 3
            start = perf_counter()
            draw_region(dc, frame, regions[i], dpi=dpi)
            gdi.GdiFlush()
            elapsed = perf_counter() - start
            if index > 0:
                rows[names[i]].append(elapsed * 1000)

    _measure(window, zoom, False, dpi, None, repaint=repaint)
    for name, times in rows.items():
        p95 = sorted(times)[(95 * len(times) - 1) // 100]
        print(f"{name}, {len(times)} repinturas, mediana/p95 {median(times):.3f}/{p95:.3f} ms")
    return rows


def _measure(window, zoom, reference, dpi, pattern, capture=None, *, sample=None, budget=None,
             repaint=None):
    monitor = PanelMonitor(window, lambda: None, lambda: None, pan=not zoom, zoom=zoom)
    width, height = window.width * dpi // 96, window.height * dpi // 96
    dc = gdi.CreateCompatibleDC(None)
    header = (c.c_int * 10)(40, width, -height, (32 << 16) | 1)
    bits = c.c_void_p()
    bitmap = gdi.CreateDIBSection(dc, header, 0, c.byref(bits), None, 0)
    old = gdi.SelectObject(dc, bitmap)
    try:
        if not old:
            raise c.WinError()
        while monitor.index <= monitor.frames:
            if budget is not None:
                budget.begin()
            monitor.advance()
            if monitor.index > monitor.frames:
                break
            if reference:
                window._last_cpu_curves = ()
            window.invalidate()
            if reference:
                window.frame.cpu_curves = set()
            if budget is not None:
                paint_start = perf_counter()
            if repaint is None:
                draw_region(dc, window.frame, (0, 0, width, height), dpi=dpi)
                gdi.GdiFlush()
            else:
                repaint(dc, window.frame, (0, 0, width, height), monitor.index)
            if budget is not None:
                budget.end(monitor.index > 0, paint_start)
            if sample is not None:
                sample(monitor)
        if repaint is None:
            report(monitor, f"{width}x{height} {'zoom' if zoom else 'pan'}", False)
        if capture:
            from pathlib import Path
            from pymtiger.png import png
            a, b = monitor.plot.interval()
            if pattern in (None, "sharp"):
                window.panel.board.status = f"Intervalo de amostras [{a}, {b})"
            monitor.plot.view.probe((a + b) // 2)
            window.invalidate()
            if reference:
                window.frame.cpu_curves = set()
            draw_region(dc, window.frame, (0, 0, width, height), dpi=dpi)
            gdi.GdiFlush()
            data = c.string_at(bits, width * height * 4)
            Path(capture).write_bytes(png(width, height, data, bgr=True))
    finally:
        gdi.SelectObject(dc, old)
        gdi.DeleteObject(bitmap)
        gdi.DeleteDC(dc)


def profile(dpi, zoom, series=6):
    """Mede o envelope, o dano e as linhas GDI+ dos dois canais por quadro."""
    from time import perf_counter_ns
    from unittest.mock import patch
    from pymtiger import LivePlot
    from pymtiger import win32_ui as win

    lib = win._plot_gdiplus()
    if lib is None:
        raise RuntimeError("O perfil de linhas requer GDI+")
    lines = lib.GdipDrawLines
    envelope = LivePlot.envelope
    window = Window(demo(), client_size=True)
    convert = win._gdiplus_vertices
    draw_ns = envelope_ns = vertex_ns = damage_ns = 0
    rows = []

    def vertices(*args):
        nonlocal vertex_ns
        start = perf_counter_ns()
        data = convert(*args)
        vertex_ns += perf_counter_ns() - start
        return data

    def damage(previous, frame):
        nonlocal damage_ns
        start = perf_counter_ns()
        area = win.damage(previous, frame)
        damage_ns = perf_counter_ns() - start
        return area

    def draw(*args):
        nonlocal draw_ns
        start = perf_counter_ns()
        status = lines(*args)
        draw_ns += perf_counter_ns() - start
        if status:
            raise RuntimeError(f"GdipDrawLines falhou ({status})")
        return status

    def collect(plot, *args, **kwargs):
        nonlocal envelope_ns
        start = perf_counter_ns()
        # Consumir aqui separa o gerador da projeção dos pontos pelo chamador.
        points = tuple(envelope(plot, *args, **kwargs))
        envelope_ns += perf_counter_ns() - start
        return iter(points)

    def sample(monitor):
        nonlocal draw_ns, envelope_ns, vertex_ns, damage_ns
        if monitor.index > 0:
            a, b = monitor.plot.interval()
            rows.append((b - a, draw_ns / 1e6, envelope_ns / 1e6,
                         damage_ns / 1e6, vertex_ns / 1e6))
        draw_ns = envelope_ns = vertex_ns = damage_ns = 0

    with patch.object(lib, "GdipDrawLines", draw), patch.object(LivePlot, "envelope", collect), \
            patch.object(win, "_gdiplus_vertices", vertices):
        for i in range(series):
            first = len(rows)
            _measure(window, zoom, False, dpi, None, sample=sample, repaint=_bands(dpi, damage))
            _profile_summary(f"Série {i+1}", rows[first:])
    for width in sorted({min(r[0] for r in rows), max(r[0] for r in rows)}):
        _profile_summary(f"{width} amostras", [r for r in rows if r[0] == width])
    return rows


def _profile_summary(label, rows):
    from statistics import median

    def stats(column):
        times = sorted(row[column] for row in rows)
        return f"{median(times):.3f}/{times[(95 * len(times) - 1) // 100]:.3f}"

    if not any(row[1] for row in rows):
        raise RuntimeError("Percurso sem linhas GDI+")
    print(f"{label}, {len(rows)} quadros, mediana/p95 em ms, "
          f"GdipDrawLines {stats(1)}, envelope com coleta {stats(2)}, "
          f"faixa {stats(3)}, vértices {stats(4)}")


def sequence(dpi, *, reverse=False):
    """Troca de painel no mesmo espaço cliente, sem fechar a janela lógica."""
    from weakref import ref
    from pymtiger import Dashboard
    from pymtiger.win32_ui import bind, user

    process = bind(c.WinDLL("kernel32"), "GetCurrentProcess", c.c_void_p)()
    resources = bind(user, "GetGuiResources", c.c_ulong, c.c_void_p, c.c_ulong)

    def count():
        gdi.GdiFlush()
        c.set_last_error(0)
        objects = resources(process, 0)
        if not objects and c.get_last_error():
            raise c.WinError(c.get_last_error())
        return objects

    cases = [(pattern, zoom)
             for pattern in (None, "fragmented", "isolated", "mixed", "sharp")
             for zoom in (False, True)]
    window = Window(demo(), client_size=True)
    if reverse:
        # Conserve a área cliente do painel normal nas duas ordens.
        cases.reverse()
        window.panel.board = _board(cases[0][0])
        window.invalidate()
    baseline = None
    for i, (pattern, zoom) in enumerate(cases, 1):
        print(pattern or "normal", end=" ")
        _measure(window, zoom, False, dpi, pattern)
        bitmap = ref(window.frame.static_pixels["bitmap"])
        fonts = len(bitmap().fonts)
        active = count()
        window.panel.board = _board(cases[i][0]) if i < len(cases) else Dashboard("Vazio")
        window.invalidate()
        released = count()
        print(f"GDI com camada {active} ({fonts} fontes), sem camada {released}")
        if baseline is None:
            baseline = released
        if bitmap() is not None or active != baseline + 1 + fonts or released != baseline:
            raise RuntimeError("Contagem GDI instável ou camada retida após a troca")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", action="store_true")
    parser.add_argument("--bands", action="store_true",
                        help="usar a faixa automática de repintura com --paced")
    signals = parser.add_mutually_exclusive_group()
    signals.add_argument("--clips", choices=("pan", "zoom"),
                         help="comparar repintura inteira e de cada canal em memória")
    signals.add_argument("--paced", choices=("pan", "zoom"),
                         help="seis séries a 60 Hz, separando desenho e espera")
    signals.add_argument("--profile", choices=("pan", "zoom"),
                         help="seis séries com tempos de GdipDrawLines, envelope, faixa e vértices")
    signals.add_argument("--sequence", action="store_true",
                         help="medir cinco cenários e conferir liberação GDI a cada troca")
    parser.add_argument("--reverse", action="store_true",
                        help="inverter a ordem dos dez percursos de --sequence")
    for name, description in (
        ("fragmented", "dois sinais com lacunas periódicas"),
        ("isolated", "dois sinais alternando pontos e lacunas"),
        ("mixed", "pontos isolados alternados com linhas curtas"),
        ("sharp", "grandes oscilações em uma janela de 12 a 32 amostras"),
    ):
        signals.add_argument("--" + name, dest="pattern", action="store_const",
                             const=name, help=description)
    parser.add_argument("--dpi", type=int, default=120, choices=(96, 120, 144, 168, 192))
    parser.add_argument("--capture-pan", help="salvar PNG com cursor após o pan")
    parser.add_argument("--capture", help="salvar PNG com cursor após o zoom")
    args = parser.parse_args()
    if args.bands and not args.paced:
        parser.error("--bands requer --paced")
    if args.reverse and not args.sequence:
        parser.error("--reverse requer --sequence")
    if args.clips:
        if args.reference or args.capture or args.capture_pan:
            parser.error("--clips mede apenas o painel otimizado sem capturas")
        clips(args.dpi, args.clips == "zoom")
        raise SystemExit
    if args.paced:
        if args.reference or args.capture or args.capture_pan:
            parser.error("--paced mede apenas o painel otimizado sem capturas")
        paced(args.dpi, args.paced == "zoom", bands=args.bands)
        raise SystemExit
    if args.profile:
        if args.reference or args.capture or args.capture_pan:
            parser.error("--profile mede apenas o painel otimizado sem capturas")
        profile(args.dpi, args.profile == "zoom")
        raise SystemExit
    if args.sequence:
        if args.reference or args.capture or args.capture_pan:
            parser.error("--sequence mede apenas o painel otimizado sem capturas")
        sequence(args.dpi, reverse=args.reverse)
        raise SystemExit
    for zoom in (False, True):
        run(zoom, args.reference, args.capture if zoom else args.capture_pan,
            pattern=args.pattern, dpi=args.dpi)
