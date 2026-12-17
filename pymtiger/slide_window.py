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


def show_qt(slides, title):
    from PySide6.QtCore import QByteArray, QTimer, Qt
    from PySide6.QtWidgets import QApplication
    from PySide6.QtSvgWidgets import QSvgWidget
    from .svg import render

    class Viewer(QSvgWidget):
        def refresh(self):
            p = self.mapFromGlobal(self.cursor().pos())
            scale = min(self.width()/slides.width, self.height()/slides.height)
            if scale <= 0:
                return
            point = ((p.x()-self.width()/2)/scale + slides.width/2,
                     (p.y()-self.height()/2)/scale + slides.height/2)
            frame = slides.drawing(point if self.underMouse() else None)
            self.load(QByteArray(render(frame, "Arial").encode()))
            self.renderer().setAspectRatioMode(Qt.AspectRatioMode.KeepAspectRatio)

        def mousePressEvent(self, event):
            slides.step(-1 if event.position().x() < self.width()/2 else 1)
            self.refresh()

        def keyPressEvent(self, event):
            for key in ("Left", "Right", "Up", "Down", "Space"):
                if event.key() == getattr(Qt.Key, "Key_" + key):
                    navigate(slides, " " if key == "Space" else key)
                    self.refresh()
                    return
            super().keyPressEvent(event)

    app = QApplication.instance() or QApplication([])
    viewer = Viewer()
    viewer.setWindowTitle(title)
    viewer.resize(slides.width, slides.height)
    timer = QTimer(viewer)
    timer.timeout.connect(viewer.refresh)
    timer.start(16)
    viewer.refresh()
    viewer.show()
    return app.exec()
