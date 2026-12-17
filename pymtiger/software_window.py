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
            line = bytearray().join(row[x:x+4] for x in columns)
            line[0::4], line[2::4] = line[2::4], line[0::4]
            previous = source
        result.extend(line)
    return bytes(result)


class SoftwareWindow(CanvasWindow):
    frame_ms = 33

    def __init__(self, view, renderer, title):
        self.view = view
        self.renderer = renderer
        super().__init__(Drawing(view.width, view.height), title)

    def refresh(self, *, reuse=False):
        if not hasattr(self, "frame"):
            super().refresh()
        view = self.view
        self.shimmer = view.cfg["animate"] and not self.reduce_motion
        now = monotonic()
        if self.shimmer:
            view.phase += .65*(now-view.last)
        view.last = now
        width, height = max(1, self.width), max(1, self.height)
        # Limite de amostras apenas para a prévia interativa.
        limit = 72 if self.shimmer or view.drag else 180
        scale = min(1, limit/max(width, height))
        w, h = max(1, round(width*scale)), max(1, round(height*scale))
        data = self.renderer.render(w, h, view.phase)
        self.frame = Drawing(width, height)
        self.frame.commands.append(Command("framebuffer", (width, height, w, h, data)))

    def pointer(self, x, y, size, down):
        self.view.drag = (x, y) if down else None
        if not down:
            self.refresh()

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

