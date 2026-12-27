"""Cada janela possui seu contexto, que libera todos os objetos ao fechar."""
import ctypes as c
from sys import byteorder
from math import exp
from time import monotonic

I, U, F, P, S = c.c_int, c.c_uint, c.c_float, c.c_void_p, c.c_char_p


class View:
    def __init__(self, cfg, width, height):
        self.cfg = cfg
        self.width, self.height = width, height
        self.drag = None
        self.phase = 0.
        self.last = monotonic()
        self.preview_until = 0.
        self.next_frame = 0.
        self.running = self.dirty = True

    def move(self, x, y):
        if self.drag is not None:
            a, b = self.drag
            self.cfg["yaw"] += (x-a)*.009
            self.cfg["pitch"] = max(-1.56, min(1.56, self.cfg["pitch"]+(y-b)*.009))
            self.drag = x, y
            self.preview_until = monotonic() + .14
            self.dirty = True

    def zoom(self, delta):
        self.preview_until = monotonic() + .14
        d = self.cfg["distance"] * exp(-.1*delta)
        self.cfg["distance"] = max(.05, min(10000, d))
        self.dirty = True

    def toggle(self):
        self.dirty = True
        self.cfg["animate"] = not self.cfg["animate"]
        self.last = monotonic()

    def frame_delay(self):
        """Desconta desenho e troca de buffers do intervalo de 60 Hz."""
        now = monotonic()
        interval = 1 / 60
        # Preserve a cadência após pequenos atrasos, sem acumular quadros perdidos.
        if not 0 <= self.last - self.next_frame < interval:
            self.next_frame = self.last
        self.next_frame += interval
        return max(0., self.next_frame - now)

    def paint(self, renderer, swap):
        active = self.cfg["animate"] and self.width and self.height
        now = monotonic()
        if active:
            self.phase += .65*(now-self.last)
        self.last = now
        preview = now < self.preview_until
        if self.preview_until and not preview:
            self.preview_until = 0.
            self.dirty = True
        if self.width and self.height and (active or self.dirty):
            renderer.draw(self.width, self.height, self.phase, preview=preview)
            swap()
            self.dirty = False
        return bool(active or preview)


class Renderer:
    def __init__(self, bind, cfg, vertex, fragment):
        self.bind, self.cfg = bind, cfg
        limit = I()
        bind("glGetIntegerv", None, U, P)(0x0D33, c.byref(limit))
        rows = cfg["rows"]
        if len(rows) > limit.value:
            raise RuntimeError("Malha excede o limite de textura da GPU")
        program = self.compile_program(vertex, fragment)
        location = bind("glGetUniformLocation", I, U, S)
        self.setup_scene(program, location, cfg, rows)

    def compile_program(self, vertex, fragment):
        bind = self.bind
        program = bind("glCreateProgram", U)()
        for kind, source in ((0x8B31, vertex), (0x8B30, fragment)):
            shader = bind("glCreateShader", U, U)(kind)
            code = S(source.encode())
            bind("glShaderSource", None, U, I, P, P)(shader, 1, c.byref(code), None)
            bind("glCompileShader", None, U)(shader)
            self.check("Shader", shader, 0x8B81)
            bind("glAttachShader", None, U, U)(program, shader)
            bind("glDeleteShader", None, U)(shader)
        bind("glLinkProgram", None, U)(program)
        self.check("Program", program, 0x8B82)
        bind("glUseProgram", None, U)(program)
        return program

    def setup_scene(self, program, location, cfg, rows):
        bind = self.bind
        if "eye" in cfg:
            bind("glUniform4f", None, I, F, F, F, F)(
                location(program, b"eyeFocal"), *cfg["eye"], cfg["focal"])
        self.loc = {k: location(program, k.encode()) for k in ("resolution", "camera", "angle", "shadows", "preview")}
        vao, tex = U(), U()
        bind("glGenVertexArrays", None, I, P)(1, c.byref(vao))
        bind("glBindVertexArray", None, U)(vao)
        bind("glGenTextures", None, I, P)(1, c.byref(tex))
        target = 0x0DE1
        bind("glBindTexture", None, U, U)(target, tex)
        for param in (0x2800, 0x2801):
            bind("glTexParameteri", None, U, U, I)(target, param, 0x2600)
        data = (F * (16*len(rows)))(*(v for row in rows for v in row))
        bind("glTexImage2D", None, U, I, I, I, I, I, U, U, P)(
            target, 0, 0x8814, 4, len(rows), 0, 0x1908, 0x1406, data)
        self.viewport = bind("glViewport", None, I, I, I, I)
        self.resolution = bind("glUniform2f", None, I, F, F)
        self.camera = bind("glUniform3f", None, I, F, F, F)
        self.angle = bind("glUniform1f", None, I, F)
        self.shadows = bind("glUniform1i", None, I, I)
        self.render = bind("glDrawArrays", None, U, I, I)
        self.error = bind("glGetError", U)

    def check(self, kind, obj, param):
        ok = I()
        self.bind("glGet"+kind+"iv", None, U, U, P)(obj, param, c.byref(ok))
        if not ok.value:
            log = c.create_string_buffer(4096)
            self.bind("glGet"+kind+"InfoLog", None, U, I, P, P)(obj, len(log), None, log)
            raise RuntimeError("OpenGL 3.3: " + log.value.decode(errors="replace"))

    def draw(self, width, height, phase, *, preview=False):
        self.viewport(0, 0, width, height)
        self.resolution(self.loc["resolution"], width, height)
        self.camera(self.loc["camera"], *(self.cfg[k] for k in ("yaw", "pitch", "distance")))
        self.angle(self.loc["angle"], phase)
        self.shadows(self.loc["shadows"], self.cfg["shadows"])
        self.shadows(self.loc["preview"], preview)
        self.render(4, 0, 3)
        error = self.error()
        if error:
            raise RuntimeError(f"OpenGL: erro {error:#x}")

    _read_pixels = None
    _read_buffer = None

    def read(self, width, height, *, bgra=False):
        if self._read_pixels is None:
            self._read_pixels = self.bind("glReadPixels", None, I, I, I, I, U, U, P)
        size = width * height * 4
        buf = self._read_buffer
        if buf is None or len(buf) != size:
            self._read_buffer = buf = c.create_string_buffer(size)
        # GL_UNSIGNED_INT_8_8_8_8_REV mantém B,G,R,A em memória little-endian.
        kind = 0x8367 if bgra and byteorder == "little" else 0x1401
        self._read_pixels(
            0, 0, width, height, 0x80E1 if bgra else 0x1908, kind, buf)
        if self.error():
            raise RuntimeError("Falha ao ler pixels OpenGL")
        return buf.raw  # Cópia imutável para quadros ainda em apresentação.

    def capture_batch(self, width, height, phases, on_frame=None):
        frames = [] if on_frame is None else None
        emit = frames.append if on_frame is None else on_frame
        delivered = 0
        if len(phases) >= 3:
            stream = self._capture_buffered(width, height, phases)
            try:
                while True:
                    try:
                        pixels = next(stream)
                    except StopIteration:
                        return frames
                    except RuntimeError:
                        # Retome na primeira fase ainda não entregue.
                        self.error()
                        break
                    emit(pixels)
                    delivered += 1
            finally:
                stream.close()
        for phase in phases[delivered:]:
            self.draw(width, height, phase)
            emit(self.read(width, height))
        return frames

    def _capture_buffered(self, width, height, phases):
        """Alterna dois buffers para desenhar enquanto a CPU copia o quadro anterior."""
        target = 0x88EB  # GL_PIXEL_PACK_BUFFER
        size = width * height * 4
        offset = c.c_ssize_t
        generate = self.bind("glGenBuffers", None, I, P)
        bind = self.bind("glBindBuffer", None, U, U)
        allocate = self.bind("glBufferData", None, U, offset, P, U)
        read = self.bind("glReadPixels", None, I, I, I, I, U, U, P)
        map_range = self.bind("glMapBufferRange", P, U, offset, offset, U)
        unmap = self.bind("glUnmapBuffer", c.c_ubyte, U)
        delete = self.bind("glDeleteBuffers", None, I, P)
        buffers = (U * 2)()

        def collect(buffer):
            bind(target, buffer)
            data = map_range(target, 0, size, 1)  # GL_MAP_READ_BIT
            if not data:
                raise RuntimeError("Falha ao mapear pixels OpenGL")
            try:
                return c.string_at(data, size)
            finally:
                if not unmap(target):
                    raise RuntimeError("Buffer OpenGL inválido")

        generate(2, buffers)
        try:
            for buffer in buffers:
                bind(target, buffer)
                allocate(target, size, None, 0x88E1)  # GL_STREAM_READ
                if self.error():
                    raise RuntimeError("Falha ao alocar pixels OpenGL")
            previous = None
            for index, phase in enumerate(phases):
                self.draw(width, height, phase)
                current = buffers[index % 2]
                bind(target, current)
                read(0, 0, width, height, 0x1908, 0x1401, None)
                if self.error():
                    raise RuntimeError("Falha ao ler pixels OpenGL")
                if previous is not None:
                    yield collect(previous)
                previous = current
            if previous is not None:
                yield collect(previous)
        finally:
            bind(target, 0)
            delete(2, buffers)
