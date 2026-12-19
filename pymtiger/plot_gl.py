"""Curvas LivePlot em um contexto OpenGL 3.3 dedicado."""
from array import array
import sys
from types import SimpleNamespace

from weakref import WeakKeyDictionary
from .native_gl import Renderer, I, U, P, F, S, c


_VERTEX = """#version 330 core
layout(location=0) in vec2 pointXY;
void main() {
    gl_Position = vec4(pointXY, 0.0, 1.0);
}
"""
_FRAGMENT = """#version 330 core
out vec4 color;
uniform vec3 ink;
void main() {
    color = vec4(ink, 1.0);
}
"""


def _pack(segments, width, height):
    data = array("f")
    first, counts, singles = [], [], []
    sx = (2 - 2 / width) / 320
    sy = (2 - 2 / height) / 136
    for segment in segments:
        if len(segment) == 1:
            singles.append(segment[0])
            continue
        first.append(len(data) // 2)
        counts.append(len(segment))
        for x, y in segment:
            data.append((x - 180) * sx)
            data.append((128 - y) * sy)
    for x, y in singles:
        data.append((x - 180) * sx)
        data.append((128 - y) * sy)
    return data, (I * len(first))(*first), (I * len(counts))(*counts), len(singles)


class PlotRenderer(Renderer):
    def __init__(self, bind, size):
        self.bind, self.size = bind, size
        self._segments = None
        program = self.compile_program(_VERTEX, _FRAGMENT)
        self.ink = bind("glGetUniformLocation", I, U, S)(program, b"ink")
        self.uniform = bind("glUniform3f", None, I, F, F, F)
        vao, vbo = U(), U()
        bind("glGenVertexArrays", None, I, P)(1, c.byref(vao))
        bind("glBindVertexArray", None, U)(vao)
        bind("glGenBuffers", None, I, P)(1, c.byref(vbo))
        bind("glBindBuffer", None, U, U)(0x8892, vbo)
        bind("glEnableVertexAttribArray", None, U)(0)
        bind("glVertexAttribPointer", None, U, I, U, c.c_ubyte, I, P)(
            0, 2, 0x1406, 0, 0, None)
        bind("glViewport", None, I, I, I, I)(0, 0, *size)
        self.upload = bind("glBufferData", None, U, c.c_ssize_t, P, U)
        self.lines = bind("glMultiDrawArrays", None, U, P, P, I)
        self.points = bind("glDrawArrays", None, U, I, I)
        self.clear_color = bind("glClearColor", None, F, F, F, F)
        self.clear = bind("glClear", None, U)
        self.enable = bind("glEnable", None, U)
        self.disable = bind("glDisable", None, U)
        self.scissor = bind("glScissor", None, I, I, I, I)
        self.error = bind("glGetError", U)

    def draw(self, plot, *, theme=None):
        width, height = self.size
        a, b = plot.interval()
        if theme is None:
            self.uniform(self.ink, 0.12, 0.88, 0.75)
            self.clear_color(0, 0, 0, 0)
            self.clear(0x4000)
        else:
            def rgb(color):
                return tuple(v / 255 for v in bytes.fromhex(color[1:]))
            self.uniform(self.ink, *rgb(theme.secondary))
            self.clear_color(*rgb(theme.panel), 1)
            self.clear(0x4000)
            self.clear_color(*rgb(theme.line), 1)
            self.enable(0x0C11)
            for row in range(5):
                self.scissor(0, round(row * (height - 1) / 4), width, 1)
                self.clear(0x4000)
            self.disable(0x0C11)
        if a < b:
            segments = plot._curve(a, b, width)[1]
            if segments is not self._segments:
                data, first, counts, singles = _pack(segments, width, height)
                if data:
                    self.upload(0x8892, len(data) * data.itemsize, data.buffer_info()[0], 0x88E8)
                    if self.error():
                        raise RuntimeError("Falha ao enviar a curva ao OpenGL")
                self._ranges = first, counts, len(data) // 2 - singles, singles
                self._segments = segments
            first, counts, offset, singles = self._ranges
            if len(first):
                self.lines(3, first, counts, len(first))
            if singles:
                self.points(0, offset, singles)
            cursor = plot.view.cursor
            if theme is None and cursor is not None and a <= cursor < b:
                x = round((cursor - a) * (width - 1) / max(1, b - a - 1))
                self.scissor(x, 0, 1, height)
                self.enable(0x0C11)
                self.clear_color(1, 0.7, 0.2, 1)
                self.clear(0x4000)
                self.disable(0x0C11)
        if self.error():
            raise RuntimeError("Falha ao desenhar a curva OpenGL")

    def pixels(self, plot, *, bgra=False):
        """Quadro RGBA ou BGRA com a linha inferior primeiro."""
        self.draw(plot)
        return self.read(*self.size, bgra=bgra)


class PanelCurves:
    """Uma imagem por instrumento. O painel sobrepõe o cursor em GDI."""
    def __init__(self, renderer):
        self.renderer = renderer
        self.frames = WeakKeyDictionary()

    def __call__(self, plot, segments, theme):
        saved = self.frames.get(plot)
        if saved is None or saved[0] is not segments or saved[1] != theme:
            self.renderer.draw(plot, theme=theme)
            pixels = self.renderer.read(*self.renderer.size, bgra=True)
            self.frames[plot] = segments, theme, pixels
        return self.frames[plot][2]


def plot_session(size, callback):
    """Mantém o contexto corrente durante callback(renderer)."""
    width, height = size
    if any(type(n) is not int or n < 1 for n in (width, height)):
        raise ValueError("Dimensões devem ser inteiros positivos")
    if sys.platform == "win32":
        from .wgl import run
    elif sys.platform.startswith("linux"):
        from .glx import run
    else:
        raise RuntimeError("OpenGL requer WGL ou GLX")
    view = SimpleNamespace(width=width, height=height)
    return run(view, "PyMTiger", lambda bind: PlotRenderer(bind, (width, height)),
               True, session=callback)
