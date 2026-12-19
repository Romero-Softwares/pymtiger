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
         driver="auto", camera=None):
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
    view = View(cfg, width, height)
    view.phase = phase
    title = scene.title or "PyMTiger 3D"
    if driver != "cpu":
        try:
            return _opengl(view, title, capture)
        except (OSError, RuntimeError) as error:
            if driver == "opengl":
                raise
            warnings.warn(f"OpenGL indisponível ({error}). Usando CPU.", RuntimeWarning, stacklevel=2)
    from .software import SoftwareRenderer
    renderer = SoftwareRenderer(cfg)
    if capture:
        return renderer.render(width, height, phase)
    from .software_window import SoftwareWindow
    from .native_ui import show_window
    return show_window(SoftwareWindow(view, renderer, title))


def _opengl(view, title, capture):
    cfg = view.cfg
    if sys.platform == "win32":
        from .wgl import run
    elif sys.platform.startswith("linux"):
        from .glx import run
    else:
        raise RuntimeError("OpenGL nativo requer Windows ou Linux com X11/XWayland")
    return run(view, title,
               lambda bind: Renderer(bind, cfg, *shaders(cfg)), capture)
