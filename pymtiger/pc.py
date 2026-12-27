"""Seleção do driver 3D nativo ou por software."""
import sys
import warnings

from .optics import FRAGMENT, VERTEX, configuration
from .native_gl import Renderer, View


def shaders(cfg):
    version = "#version 330 core\n"
    fragment = FRAGMENT.replace("precision highp float;", "").replace("precision highp int;", "")
    fragment = fragment.replace("highp sampler2D", "sampler2D")
    for name in ("models", "lights", "bounces"):
        fragment = fragment.replace("${cfg." + name + "}", str(cfg[name]))
    fragment = fragment.replace("vec2(${canvas.width}.0,${canvas.height}.0)", "resolution")
    return version + VERTEX, version + "uniform vec2 resolution;\n" + fragment


def show(scene, width, height, bounces, shadows, animate, *, capture=False, phase=0.,
         driver="auto", camera=None, phases=None, on_frame=None):
    if driver not in ("auto", "opengl", "cpu"):
        raise ValueError("driver deve ser auto, opengl ou cpu")
    cfg = configuration(scene, width, height, bounces, shadows, animate)
    if camera is not None:
        from math import pi
        from .first_person import Camera
        from .scene import _vector
        if not capture or not isinstance(camera, Camera):
            raise TypeError("Use first_person.Camera com render_pc")
        # O mapa cresce em +X e +Z. O eixo vertical da cena é +Y.
        yaw, pitch, distance = _vector((camera.angle + pi / 2, -camera.pitch, 0))
        cfg.update(eye=_vector((camera.x, .5, camera.y)), yaw=yaw, pitch=pitch,
                   distance=distance, focal=1.3 * max(width, height) / height)
    if phases is not None:
        phases = tuple(phases)
        if not phases:
            return [] if on_frame is None else None
    started = False

    def emit(pixels):
        nonlocal started
        started = True
        on_frame(pixels)

    view = View(cfg, width, height)
    view.phase = phase
    title = scene.title or "PyMTiger 3D"
    if driver != "cpu":
        try:
            return _opengl(view, title, capture, phases, emit if on_frame is not None else None)
        except (OSError, RuntimeError) as error:
            if driver == "opengl" or started:
                raise
            warnings.warn(f"OpenGL indisponível ({error}). Usando CPU.", RuntimeWarning, stacklevel=2)
    from .software import SoftwareRenderer
    renderer = SoftwareRenderer(cfg)
    if phases is not None:
        if on_frame is not None:
            for angle in phases:
                on_frame(renderer.render(width, height, angle))
            return None
        return [renderer.render(width, height, angle) for angle in phases]
    if capture:
        return renderer.render(width, height, phase)
    from .software_window import SoftwareWindow
    from .native_ui import show_window
    return show_window(SoftwareWindow(view, renderer, title))


def _opengl(view, title, capture, phases=None, on_frame=None):
    cfg = view.cfg
    if sys.platform == "win32":
        from .wgl import run
    elif sys.platform.startswith("linux"):
        from .glx import run
    else:
        raise RuntimeError("OpenGL nativo requer Windows ou Linux com X11/XWayland")
    def batch(renderer):
        return renderer.capture_batch(view.width, view.height, phases, on_frame)

    return run(view, title, lambda bind: Renderer(bind, cfg, *shaders(cfg)),
               capture, session=batch if phases is not None else None)
