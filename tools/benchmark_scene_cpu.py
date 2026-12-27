"""Execute python -m tools.benchmark_scene_cpu [--sessions | --batch | --window | --stream]."""
import argparse
import ctypes
import sys
from hashlib import sha256
from statistics import median
from time import perf_counter

from exemplos.graficos.exemplo_optica import studio
from pymtiger import Mesh, Scene3D


def measure(name, scene, width=128, height=80):
    def render(phase):
        return scene.render_pc(width=width, height=height, driver="cpu", phase=phase)

    _frames(name, width, height, render)


def _frames(name, width, height, render):
    render(0)
    times = []
    digest = sha256()
    for frame in range(7):
        start = perf_counter()
        pixels = render(frame / 10)
        times.append(perf_counter() - start)
        digest.update(pixels)
    elapsed = median(times)
    print(f"{name} {width}x{height} {elapsed*1000:.2f} ms "
          f"{1/elapsed:.2f} FPS (mediana) RGBA SHA256 {digest.hexdigest()}")


def measure_sessions(name, scene, width=128, height=80):
    """Compara sessões já inicializadas, incluindo leitura dos pixels RGBA."""
    from pymtiger.pc import Renderer, View, configuration, shaders
    from pymtiger.software import SoftwareRenderer
    if sys.platform == "win32":
        from pymtiger.wgl import run
    elif sys.platform.startswith("linux"):
        from pymtiger.glx import run
    else:
        raise RuntimeError("Use Windows ou Linux com X11/XWayland")

    cfg = configuration(scene, width, height, 4, True, False)
    cpu = SoftwareRenderer(cfg)
    _frames(name+" CPU", width, height, lambda phase: cpu.render(width, height, phase))

    def session(renderer):
        get_string = renderer.bind("glGetString", ctypes.c_char_p, ctypes.c_uint)
        print("GL_RENDERER", get_string(0x1F01).decode(errors="replace"))

        def render(phase):
            renderer.draw(width, height, phase)
            return renderer.read(width, height)

        _frames(name+" OpenGL", width, height, render)

    run(View(cfg, width, height), name, lambda bind: Renderer(bind, cfg, *shaders(cfg)),
        True, session=session)


def measure_batch(name, scene):
    """Compara capturas OpenGL avulsas e em lote, incluindo abertura e fechamento."""
    phases = tuple(i / 10 for i in range(7))
    for width, height in ((320, 200), (640, 400), (1280, 800)):
        options = dict(width=width, height=height, driver="opengl")
        scene.render_pc(**options)
        single, batch = [], []
        for _ in range(3):
            start = perf_counter()
            expected = [scene.render_pc(phase=p, **options) for p in phases]
            single.append(perf_counter() - start)
            start = perf_counter()
            actual = scene.render_frames_pc(phases, **options)
            batch.append(perf_counter() - start)
            if actual != expected:
                raise AssertionError(f"{name} {width}x{height}: pixels divergentes")
        scale = 1000 / len(phases)
        print(f"{name} {width}x{height} avulso {median(single)*scale:.2f} ms/quadro "
              f"lote {median(batch)*scale:.2f} ms/quadro "
              f"ganho {median(single)/median(batch):.2f}x RGBA OK", flush=True)


def measure_stream(segments, sides, width, height, frames):
    """Compara lotes de sete com uma única sessão, incluindo abertura e fechamento."""
    scene = Scene3D(distance=4)
    scene.add(Mesh.torus(segments=segments, sides=sides), rotation=(35, 10, 0))
    options = dict(width=width, height=height, driver="opengl")
    phases = tuple(i / 60 for i in range(frames))
    expected = scene.render_frames_pc(phases[:7], **options)
    sample = []
    scene.render_frames_pc(phases[:7], on_frame=sample.append, **options)
    if sample != expected:
        raise AssertionError("RGBA divergente")
    del sample, expected
    print(f"Toro {2*segments*sides} triângulos {width}x{height}, {frames} quadros", flush=True)
    for size in (7, frames):
        stamps = []

        def receive(pixels):
            stamps.append(perf_counter())

        start = perf_counter()
        for i in range(0, frames, size):
            scene.render_frames_pc(phases[i:i+size], on_frame=receive, **options)
        elapsed = perf_counter() - start
        if len(stamps) != frames:
            raise AssertionError("Quantidade de quadros divergente")
        gaps = sorted(1000*(b-a) for a, b in zip(stamps, stamps[1:]))
        print(f"Lote {size}: {frames/elapsed:.2f} FPS | mediana {median(gaps):.2f} ms "
              f"| p95 {gaps[int(.95*len(gaps))]:.2f} ms | máximo {max(gaps):.2f} ms", flush=True)


def measure_window(segments, sides, width, height, frames):
    """Mede intervalos entre trocas de buffers na janela 3D após aquecimento."""
    from unittest.mock import patch
    from pymtiger.pc import View

    stamps = []

    class TimedView(View):
        def paint(self, renderer, swap):
            def timed_swap():
                swap()
                stamps.append(perf_counter())
                if len(stamps) == frames + 61:
                    self.running = False

            return super().paint(renderer, timed_swap)

    scene = Scene3D(distance=4)
    scene.add(Mesh.torus(segments=segments, sides=sides), rotation=(35, 10, 0))
    with patch("pymtiger.pc.View", TimedView):
        scene.show_pc(width=width, height=height, animate=True, driver="opengl")
    if len(stamps) != frames + 61:
        raise RuntimeError("Medição interrompida")
    times = sorted(1000 * (b - a) for a, b in zip(stamps[60:], stamps[61:]))
    print(f"Toro {2*segments*sides} triângulos {width}x{height} | {1000 * len(times) / sum(times):.2f} FPS "
          f"| mediana {median(times):.2f} ms | p95 {times[(95*frames-1)//100]:.2f} ms")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--batch", action="store_true", help=measure_batch.__doc__)
    mode.add_argument("--sessions", action="store_true", help=measure_sessions.__doc__)
    mode.add_argument("--window", action="store_true", help=measure_window.__doc__)
    mode.add_argument("--stream", action="store_true", help=measure_stream.__doc__)
    parser.add_argument("--frames", type=int)
    parser.add_argument("--full-hd", action="store_true")
    parser.add_argument("--dense", action="store_true")
    args = parser.parse_args()
    if args.stream or args.window:
        if args.frames is not None and args.frames < 7:
            parser.error("--frames exige pelo menos 7 quadros")
        mesh = (144, 36) if args.dense else (72, 24)
        size = (1920, 1080) if args.full_hd else (1280, 800)
        benchmark = measure_stream if args.stream else measure_window
        benchmark(*mesh, *size, args.frames or (210 if args.stream else 600))
        sys.exit(0)
    if args.frames is not None or args.full_hd or args.dense:
        parser.error("Use --stream ou --window com as opções de cena")
    benchmark = measure_batch if args.batch else measure_sessions if args.sessions else measure
    benchmark("studio", studio())
    scene = Scene3D(distance=4)
    scene.add(Mesh.torus(), rotation=(35, 10, 0))
    benchmark("torus", scene)
