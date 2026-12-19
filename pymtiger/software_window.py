"""Apresentação do framebuffer 3D nas janelas nativas da PyMTiger."""
from time import monotonic

from .drawing import Command, Drawing
from .native_ui import CanvasWindow


def region(frame, bounds, scale):
    """Recorta e amplia RGBA para o DIB BGRA do Windows."""
    width, height, w, h, data = frame.commands[0].args
    left, top, right, bottom = bounds
    columns = [4*max(0, min(w-1, int(x*w/(width*scale)))) for x in range(left, right)]
    result = bytearray()
    previous = None
    for y in range(top, bottom):
        source = h-1-max(0, min(h-1, int(y*h/(height*scale))))
        if source != previous:
            start = source*w*4
            row = data[start:start+w*4]
            if width*scale == w and 0 <= left < right <= w:
                line = bytearray(row[left*4:right*4])
            else:
                line = bytearray().join(row[x:x+4] for x in columns)
            line[0::4], line[2::4] = line[2::4], line[0::4]
            previous = source
        result.extend(line)
    return bytes(result)


class SoftwareWindow(CanvasWindow):
    frame_ms = 16

    def __init__(self, view, renderer, title):
        self.view = view
        self.renderer = renderer
        self.refining = False
        self.preview_size = 36
        super().__init__(Drawing(view.width, view.height), title)

    def refresh(self, *, reuse=False):
        if not hasattr(self, "frame"):
            super().refresh()
        view = self.view
        now = monotonic()
        animated = view.cfg["animate"] and not self.reduce_motion
        if reuse and self.refining and not animated and self.target == (self.width, self.height):
            if now >= self.resume_at:
                self._refine(now + .012)
            return
        if animated:
            view.phase += .65*(now-view.last)
        view.last = now
        self.target = self.width, self.height
        self.refining = not animated and max(self.target) > 48
        self.shimmer = animated or self.refining
        self.lines = None
        if not self.shimmer:
            self._display(*self.target, self.renderer.render(*self.target, view.phase))
            return
        w, h = self._size(self.preview_size)
        data = b"".join(self.renderer.scanlines(w, h, view.phase, preview=True))
        self._display(w, h, data)
        elapsed = monotonic() - now
        if elapsed > .032:
            self.preview_size = max(16, self.preview_size - 4)
        elif elapsed < .015:
            self.preview_size = min(72, self.preview_size + 4)
        self.resume_at = monotonic() + .12
        self.limit = 72

    def _size(self, limit):
        scale = min(1, limit/max(self.target))
        return tuple(max(1, round(n*scale)) for n in self.target)

    def _refine(self, deadline):
        # A new camera event discards unfinished rows before publication.
        w, h = self._size(self.limit)
        if self.lines is None:
            self.lines = self.renderer.scanlines(w, h, self.view.phase)
            self.pixels = bytearray()
        for line in self.lines:
            self.pixels.extend(line)
            if monotonic() >= deadline:
                return
        self._display(w, h, bytes(self.pixels))
        self.lines = None
        if self.limit == 180 or max(self.target) <= self.limit:
            self.refining = self.shimmer = False
        else:
            self.limit = 180

    def _display(self, w, h, data):
        width, height = self.target
        self.frame = Drawing(width, height)
        self.frame.commands.append(Command("framebuffer", (width, height, w, h, data)))

    def pointer(self, x, y, size, down):
        self.view.drag = (x, y) if down else None

    def mouse_move(self, x, y):
        if self.view.drag is None:
            return False
        self.view.move(x, y)
        self.refresh()
        return True

    def wheel(self, delta):
        self.view.zoom(-delta/60)
        self.refresh()

    def key(self, name, shift=False):
        if name in (" ", "space"):
            self.view.toggle()
            self.refresh()

