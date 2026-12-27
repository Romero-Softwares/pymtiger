from .native_ui import CanvasWindow
from .drawing import Drawing
from copy import copy


def _fit_commands(target, source, left, top, scale):
    """Transforma os comandos planos para as coordenadas do formulário."""
    def point(x, y):
        return round(left + x*scale), round(top + y*scale)

    def size(n):
        return max(1, round(n*scale)) if n else 0

    for cmd in source.flattened():
        op, a = cmd.operation, cmd.args
        if op in ("polygon", "line", "bezier"):
            points = tuple(point(*pair) for pair in a[0])
            if op == "polygon":
                target.add(op, points, a[1], a[2], size(a[3] if len(a)>3 else 1))
            else:
                target.add(op, points, a[1], size(a[2]), *a[3:])
            continue
        x, y = point(*a[:2])
        if op == "segment":
            target.add(op, x, y, *point(*a[2:4]), a[4], size(a[5]), *a[6:])
        elif op == "text":
            target.add(op, x, y, a[2], a[3], size(a[4]), *a[5:])
        elif op == "circle":
            target.circle(x, y, size(a[2]), a[3])
        elif op == "ellipse":
            target.ellipse(x, y, size(a[2]), size(a[3]), a[4])
        elif op in ("rect", "overlay", "shadow", "smooth_gradient", "effect"):
            right, bottom = point(a[0]+a[2], a[1]+a[3])
            if right <= x or bottom <= y:
                continue
            args = list(a[4:])
            if op != "smooth_gradient":
                i = 0 if op == "effect" else 1
                args[i] = size(args[i])
            if op == "rect":
                args[3] = size(args[3])
            target.add(op, x, y, right-x, bottom-y, *args)


def paint_embedded(view, field, x, y, width, height):
    if id(field) not in view.decks:
        view.decks[id(field)] = copy(field.slides)
    deck = view.decks[id(field)]
    if min(width, height) <= 0 or y >= view.bottom or y+height <= view.header:
        return
    margin = max(abs(depth) for page in deck._pages for _, depth in page)
    scale = min(width/(deck.width+2*margin), height/(deck.height+2*margin))
    left, top = x+(width-deck.width*scale)/2, y+(height-deck.height*scale)/2
    pointer = None
    if view.mouse_position:
        u, v = view.mouse_position
        if x <= u < x+width and y <= v < y+height:
            pointer = ((u-left)/scale, (v-top)/scale)
    frame = deck.drawing(pointer, reduce_motion=view.reduce_motion)
    # Recorte fixo mesmo quando a página anterior ultrapassa o formulário.
    x0, y0 = round(left), max(view.header, round(top))
    x1 = round(left + deck.width*scale)
    y1 = min(view.bottom, round(top + deck.height*scale))
    if x1 <= x0 or y1 <= y0:
        return
    first = len(view.frame.commands)
    view.frame.add("clip_start", x0, y0, x1-x0, y1-y0)
    key = (left, top, scale, tuple(frame.commands))
    if getattr(deck, "_fitted_key", None) != key:
        start = len(view.frame.commands)
        _fit_commands(view.frame, frame, left, top, scale)
        deck._fitted_commands = tuple(view.frame.commands[start:])
        deck._fitted_key = key
    else:
        view.frame.commands.extend(deck._fitted_commands)
    view.frame.add("clip_end")
    view.frame.slide_region = first, len(view.frame.commands), (x0, y0, x1, y1)
    if frame.animated_slides:
        view.frame.animated_slides = True
        view.frame.slide_wait = min(getattr(view.frame, "slide_wait", frame.slide_wait),
                                    frame.slide_wait)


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
        self.frame.animated_slides = frame.animated_slides
        self.frame.slide_wait = frame.slide_wait
        self.update_effects()
        self.shimmer = not reduced and self.shimmer

    def mouse_move(self, x, y):
        if self.mouse_position == (x, y):
            return False
        self.mouse_position = (x, y)
        self.refresh(reuse=True)
        return True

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
