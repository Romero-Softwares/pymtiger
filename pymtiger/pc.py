"""Renderização local das cenas com OpenGL 3.3."""
from array import array
from math import exp
from time import monotonic

from .optics import FRAGMENT, VERTEX, configuration


class Renderer:
    def __init__(self, ctx, cfg):
        rows = cfg["rows"]
        if len(rows) > ctx.info["GL_MAX_TEXTURE_SIZE"]:
            raise ValueError("Malha excede o limite de textura da GPU")
        version = "#version 330 core\n"
        fragment = FRAGMENT.replace("precision highp float;", "").replace("precision highp int;", "")
        fragment = fragment.replace("highp sampler2D", "sampler2D")
        for name in ("models", "lights", "bounces"):
            fragment = fragment.replace("${cfg." + name + "}", str(cfg[name]))
        fragment = fragment.replace("vec2(${canvas.width}.0,${canvas.height}.0)", "resolution")
        self.program = ctx.program(vertex_shader=version + VERTEX,
                                   fragment_shader=version + "uniform vec2 resolution;\n" + fragment)
        self.vao = ctx.vertex_array(self.program, [])
        self.texture = ctx.texture((4, len(rows)), 4, array("f", (x for row in rows for x in row)), dtype="f4")
        self.ctx = ctx
        self.cfg = cfg

    def draw(self, width, height, phase):
        self.ctx.viewport = (0, 0, width, height)
        self.texture.use(0)
        values = dict(resolution=(width, height), angle=phase, shadows=self.cfg["shadows"],
                      camera=tuple(self.cfg[k] for k in ("yaw", "pitch", "distance")))
        for name, value in values.items():
            # O compilador remove uniformes de cenas sem objetos ou sem luz.
            if name in self.program:
                self.program[name].value = value
        self.vao.render(vertices=3)

    def close(self):
        self.vao.release()
        self.texture.release()
        self.program.release()


def show(scene, width, height, bounces, shadows, animate):
    cfg = configuration(scene, width, height, bounces, shadows, animate)
    try:
        import glfw
        import moderngl
    except ImportError as exc:
        raise RuntimeError('Instale o suporte 3D com python -m pip install "pymtiger[pc]"') from exc
    if not glfw.init():
        raise RuntimeError("Não foi possível iniciar o GLFW na sessão gráfica")
    window = renderer = None
    try:
        glfw.window_hint(glfw.CONTEXT_VERSION_MAJOR, 3)
        glfw.window_hint(glfw.CONTEXT_VERSION_MINOR, 3)
        glfw.window_hint(glfw.OPENGL_PROFILE, glfw.OPENGL_CORE_PROFILE)
        window = glfw.create_window(width, height, scene.title or "PyMTiger 3D", None, None)
        if not window:
            raise RuntimeError("A janela requer OpenGL 3.3")
        glfw.make_context_current(window)
        glfw.swap_interval(1)
        renderer = Renderer(moderngl.create_context(require=330), cfg)
        previous = None

        def button(win, key, action, mods):
            nonlocal previous
            if key == glfw.MOUSE_BUTTON_LEFT:
                previous = glfw.get_cursor_pos(win) if action == glfw.PRESS else None

        def move(win, x, y):
            nonlocal previous
            if previous is not None:
                cfg["yaw"] += (x-previous[0])*.009
                cfg["pitch"] = max(-1.56, min(1.56, cfg["pitch"]+(y-previous[1])*.009))
                previous = x, y

        def zoom(win, dx, dy):
            cfg["distance"] = max(.05, min(10000, cfg["distance"]*exp(-.1*dy)))

        def keypress(win, key, code, action, mods):
            if action == glfw.PRESS:
                if key == glfw.KEY_SPACE:
                    cfg["animate"] = not cfg["animate"]
                elif key == glfw.KEY_ESCAPE:
                    glfw.set_window_should_close(win, True)

        glfw.set_mouse_button_callback(window, button)
        glfw.set_cursor_pos_callback(window, move)
        glfw.set_scroll_callback(window, zoom)
        glfw.set_key_callback(window, keypress)
        phase = 0.
        while not glfw.window_should_close(window):
            start = monotonic()
            w, h = glfw.get_framebuffer_size(window)
            if w and h:
                renderer.draw(w, h, phase)
                glfw.swap_buffers(window)
            if cfg["animate"] and w and h:
                glfw.poll_events()
                phase += .65*(monotonic()-start)
            else:
                glfw.wait_events()
    finally:
        if renderer:
            renderer.close()
        if window:
            glfw.destroy_window(window)
        glfw.terminate()
