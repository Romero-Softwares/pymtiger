from .native_ui import CanvasWindow
from .drawing import Drawing


def navigate(slides, key):
    if key in ("Left", "Up", "Prior"):
        slides.step(-1)
    elif key in ("Right", "Down", "Next"):
        slides.step()
    elif key in (" ", "space"):
        slides.toggle()
    else:
        return False
    return True


class SlideWindow(CanvasWindow):
    frame_ms = 16

    def __init__(self, slides, title):
        self.slides = slides
        super().__init__(Drawing(slides.width, slides.height), title)

    def refresh(self, *, reuse=False):
        if not hasattr(self, "frame"):
            super().refresh()
        self.frame = Drawing(self.width, self.height)
        slides = self.slides
        reduced = self.reduce_motion or slides.reduced_motion
        dx, dy = (self.width-slides.width)//2, (self.height-slides.height)//2
        pointer = self.mouse_position
        if pointer:
            pointer = pointer[0]-dx, pointer[1]-dy
        frame = slides.drawing(pointer, reduce_motion=reduced)
        self.frame.rect(0, 0, self.width, self.height, slides.background)
        self.frame.commands.extend(frame.flattened(dx, dy))
        self.update_effects()
        self.shimmer = not reduced

    def pointer(self, x, y, size, down):
        if down:
            self.slides.step(-1 if x < self.width/2 else 1)
            self.refresh()

    def wheel(self, delta):
        if delta:
            self.slides.step(1 if delta > 0 else -1)
            self.refresh()

    def key(self, name, shift=False):
        if navigate(self.slides, name):
            self.refresh()
