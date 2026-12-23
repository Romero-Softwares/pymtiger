"""Percurso Win32 da Aurora. Execute python -m tools.benchmark_aurora."""
import ctypes
import json
import platform
import sys
from contextlib import contextmanager
from math import ceil, cos, pi, sin
from time import perf_counter, process_time

from exemplos.cenas.exemplo_primeira_pessoa import Game, add_render_lead_argument
from pymtiger.game import FrameMonitor


def route(camera, seconds):
    # Ida e volta junto ao vidro, olhando para o corredor durante as curvas.
    phase = seconds * (2 * pi / 10)
    camera.x = 3.5 - 2 * cos(phase)
    camera.y = 1.5
    camera.angle = -pi / 2 + (pi / 2) * sin(phase)


class GpuTimer:
    TIME_ELAPSED = 0x88BF
    QUERY_RESULT = 0x8866

    def __init__(self, renderer):
        bind = renderer.bind
        u, p = ctypes.c_uint, ctypes.c_void_p
        self.begin = bind("glBeginQuery", None, u, u)
        self.end = bind("glEndQuery", None, u)
        self.result = bind("glGetQueryObjectui64v", None, u, u, p)
        self.delete = bind("glDeleteQueries", None, ctypes.c_int, p)
        self.query = u()
        self.ns = ctypes.c_uint64()
        bind("glGenQueries", None, ctypes.c_int, p)(1, ctypes.byref(self.query))
        if not self.query.value:
            raise RuntimeError("Temporizador OpenGL indisponível")
        self.active = False

    def start(self):
        self.begin(self.TIME_ELAPSED, self.query)
        self.active = True

    def stop(self):
        if self.active:
            self.end(self.TIME_ELAPSED)
            self.active = False

    def milliseconds(self):
        self.result(self.query, self.QUERY_RESULT, ctypes.byref(self.ns))
        return self.ns.value / 1_000_000

    def close(self):
        self.stop()
        self.delete(1, ctypes.byref(self.query))


@contextmanager
def measure_renderer(renderer, monitor, gpu_time=False):
    pixels, read = renderer.pixels, renderer.read
    timer = GpuTimer(renderer) if gpu_time else None

    def timed_pixels(*args, **kwargs):
        if timer:
            timer.start()
        start = perf_counter()
        try:
            result = pixels(*args, **kwargs)
        finally:
            if timer:
                timer.stop()
        monitor.pixels_time += perf_counter() - start
        if timer:
            # Consultar só depois da leitura síncrona para não antecipar a espera.
            monitor.gpu_ms = (monitor.gpu_ms or 0) + timer.milliseconds()
            if renderer.error():
                raise RuntimeError("Falha na consulta de tempo OpenGL")
        return result

    def timed_read(*args, **kwargs):
        if timer:
            timer.stop()
        start = perf_counter()
        result = read(*args, **kwargs)
        monitor.read_time += perf_counter() - start
        return result

    renderer.pixels, renderer.read = timed_pixels, timed_read
    try:
        yield
    finally:
        renderer.pixels, renderer.read = pixels, read
        if timer:
            timer.close()


class Measurement(FrameMonitor):
    def __init__(self, progress=None):
        super().__init__(capacity=None)
        self.progress = progress
        self.next_report = 10
        self.start = self.origin = None
        self.results = []
        self.preparation = []
        self.paint_start = None
        self.pending_paint = None
        self.paint_ms = []
        self.between_ms = []
        self.pending_timer = None
        self.stages = []
        self.pixels_time = self.read_time = 0.0
        self.gpu_ms = None

    def timer_refresh(self, frame, start, end):
        self.pending_timer = frame, start, end, self.pixels_time, self.read_time, self.gpu_ms

    def before_paint(self, now):
        self.paint_start = now
        self.pending_paint = None

    def paint_stages(self, frame, scale, hud, bitblt):
        self.pending_paint = frame, scale * 1000, hud * 1000, bitblt * 1000

    def summary(self):
        # Evita ordenar o histórico completo em cada pintura do painel.
        return {}

    def present(self, frame, now, playing):
        paint_start, self.paint_start = self.paint_start, None
        paint, self.pending_paint = self.pending_paint, None
        if self.origin is None:
            self.origin = now
        if now - self.origin < 10 or len(self.results) == 3:
            return
        if self.progress and now - self.origin >= self.next_report:
            elapsed = now - self.origin
            remaining = max(0, 60 - (now - self.start)) if self.start is not None else 60
            remaining += (2 - len(self.results)) * 60
            self.progress(f"Percurso {len(self.results)+1}/3 | "
                          f"{elapsed:.0f}s desde a abertura | ~{remaining:.0f}s restantes | "
                          f"{len(self.intervals)} intervalos")
            self.next_report = elapsed + 15
        if self.start is None:
            self.start = now
            self.cpu_start = process_time()
        if (playing and frame is not self.frame and self.last is not None
                and paint_start is not None and self.last <= paint_start <= now
                and now > self.last):
            self.paint_ms.append((now - paint_start) * 1000)
            self.between_ms.append((paint_start - self.last) * 1000)
            if self.pending_timer is not None:
                prepared, start, end, pixels, read, gpu = self.pending_timer
                if prepared is frame and self.last <= start <= end <= paint_start:
                    self.stages.append(((start - self.last) * 1000, (end - start) * 1000,
                                        (paint_start - end) * 1000, self.paint_ms[-1],
                                        (pixels - read) * 1000, read * 1000,
                                        (end - start - pixels) * 1000,
                                        gpu, *(paint[1:] if paint and paint[0] is frame
                                               else (None, None, None)),
                                        (now - start) * 1000, (now - self.last) * 1000))
        if self.pending_timer is not None and frame is self.pending_timer[0]:
            self.pending_timer = None
        super().present(frame, now, playing)
        if self.last == now and now - self.start >= 60 and self.intervals:
            stats = super().summary()
            cpu_end = process_time()
            stats["cpu_ms_per_frame"] = 1000 * (cpu_end - self.cpu_start) / len(self.intervals)
            self.cpu_start = cpu_end
            stats.update(seconds=now - self.start, intervals=len(self.intervals),
                         target_60=stats["p95"] <= 1000 / 60,
                         preparation_ms=sum(self.preparation) / max(1, len(self.preparation)))
            if self.paint_ms:
                count = len(self.paint_ms)
                stats.update(paint_samples=count, paint_ms=sum(self.paint_ms) / count,
                             between_paints_ms=sum(self.between_ms) / count)
            count = len(self.stages)
            stats["timer_samples"] = count
            if count:
                # Compare as mesmas apresentações em todas as etapas.
                slow = [row for row in self.stages if row[-1] >= stats["p95"]]
                stats["slow_samples"] = len(slow)
                names = ("timer_wait", "timer_refresh", "paint_queue", "matched_paint",
                         "render_submit", "readback", "other_refresh", "gpu_render",
                         "gdi_scale", "hud", "bitblt", "update_to_present")
                for i, name in enumerate(names):
                    values = sorted(row[i] for row in self.stages if row[i] is not None)
                    if not values:
                        continue
                    if name == "gpu_render":
                        stats["gpu_samples"] = len(values)
                    if name == "gdi_scale":
                        stats["gdi_samples"] = len(values)
                    stats[name + "_ms"] = sum(values) / len(values)
                    stats[name + "_p95_ms"] = values[ceil(.95 * len(values)) - 1]
                    tail = [row[i] for row in slow if row[i] is not None]
                    if tail:
                        stats[name + "_slow_ms"] = sum(tail) / len(tail)
            self.stages.clear()
            self.pending_timer = None
            self.results.append(stats)
            if self.progress:
                self.progress(f"Percurso {len(self.results)}/3 encerrado | "
                              f"{stats['fps']:.2f} FPS | p95 {stats['p95']:.2f} ms")
                self.progress("Métricas do percurso " + str(len(self.results)) + " | "
                              + json.dumps(stats))
            self.intervals.clear()
            self.preparation.clear()
            self.paint_ms.clear()
            self.between_ms.clear()
            self.start = now


class Run(Game):
    capture_mouse = False

    def __init__(self, render_scale=100, gpu_time=False):
        self.gpu_time = gpu_time
        super().__init__(pbr=True, render_scale=render_scale)
        self.resize(1280, 720)
        self.frame_monitor = Measurement(lambda line: print(line, file=sys.stderr, flush=True))
        self.focus_losses = 0
        self.playing = True

    def run(self):
        if self.renderer is None:
            raise RuntimeError("A medição exige OpenGL.")
        query = ctypes.windll.opengl32.glGetString
        query.restype = ctypes.c_char_p
        self.info = dict(cpu=platform.processor(), gpu=query(0x1F01).decode(),
                         driver=query(0x1F02).decode(), vsync="GDI, não controlado",
                         size=self.renderer.size, effects=["PBR", "reflexos", "sol dinâmico"])
        with measure_renderer(self.renderer, self.frame_monitor, self.gpu_time):
            super().run()
        self.info["focus_losses"] = self.focus_losses
        if self.renderer is None:
            raise RuntimeError("OpenGL perdido durante a medição.")
        if (self.width, self.height) != (1280, 720):
            raise RuntimeError(f"Janela redimensionada para {self.width}x{self.height}.")
        if len(self.frame_monitor.results) != 3:
            raise RuntimeError(f"Janela encerrada após {len(self.frame_monitor.results)} percursos.")

    def update(self, seconds):
        monitor = self.frame_monitor
        if len(monitor.results) == 3 or self.renderer is None or (
                self.width, self.height) != (1280, 720):
            self.window_command = "close"
            return
        if monitor.origin is not None:
            elapsed = self.last_tick + seconds - monitor.origin
            self.sun_phase = (elapsed % 60) * pi / 30
            route(self.camera, elapsed)

    def refresh(self, *, reuse=False):
        if self.frame_monitor:
            self.frame_monitor.pixels_time = self.frame_monitor.read_time = 0.0
            self.frame_monitor.gpu_ms = None
        start = perf_counter()
        super().refresh(reuse=reuse)
        if self.frame_monitor and self.frame_monitor.start is not None:
            self.frame_monitor.preparation.append((perf_counter() - start) * 1000)

    def release_controls(self):
        if not self.playing:
            return super().release_controls()
        # A rota é automática e não depende de entrada ou captura do mouse.
        self.held.clear()
        self.focus_losses += 1
        print("Janela sem foco, percurso automático mantido.", file=sys.stderr, flush=True)


if __name__ == "__main__":
    if sys.platform != "win32":
        sys.exit("O monitor de apresentações exige Win32.")
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--render-scale", type=int, choices=(50, 75, 100), default=100)
    add_render_lead_argument(parser)
    parser.add_argument("--gpu-time", action="store_true", help="Medir a cena com GL_TIME_ELAPSED")
    args = parser.parse_args()
    game = Run(args.render_scale, args.gpu_time)
    game.render_lead_ms = args.render_lead_ms
    game.target_fps = args.target_fps
    game.run_gl()
    game.info["target_fps"] = game.target_fps
    game.info["render_lead_ms"] = args.render_lead_ms
    print(json.dumps(dict(game.info, runs=game.frame_monitor.results), indent=2))
