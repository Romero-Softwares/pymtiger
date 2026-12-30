"""Eventos da janela de edição do layout declarativo."""
from .drawing import Drawing
from .native_ui import CanvasWindow, show_window


_DRAG_KEYS = {"Left": "left", "Right": "right", "Up": "top", "Down": "bottom",
              "BackSpace": None}


class DesignerWindow(CanvasWindow):
    """Mantém o gesto transitório separado do histórico de LayoutDesigner."""

    client_size = True

    def __init__(self, designer, width, values, side, theme, title):
        if side is not None:
            designer._check_side(side)
        self.designer = designer
        self._values = None if values is None else dict(values)
        self._default_side = side
        self._theme = theme
        height = designer.geometry(width, self._values).height
        super().__init__(Drawing(width, max(1, height)), title)

    def run(self):
        """Abre a janela nativa e devolve o designer ao fechar."""
        show_window(self)
        return self.designer

    def refresh(self, *, reuse=False):
        if not hasattr(self, "frame"):
            super().refresh()
        if self.pressed is None:
            geometry = self.designer.geometry(self.width, self._values)
            preview = self.designer._draw_preview(geometry, self._theme)
        else:
            x, y = self.mouse_position
            preview = self.designer.drag_preview(
                self.width, self.pressed, (x, y + self.scroll), self._values,
                side=self._drag_side, theme=self._theme)
        self.limit = max(0, preview.height - self.height)
        self.scroll = min(self.scroll, self.limit)
        self.frame = Drawing(self.width, self.height)
        self.frame.rect(0, 0, self.width, self.height, self._theme.background)
        self.frame.commands.extend(preview.flattened(0, -self.scroll))

    def wheel(self, delta):
        # O desenho tem rolagem própria mesmo com os controles da janela ocultos.
        self.scroll = min(self.limit, max(0, self.scroll + delta))
        self.refresh()

    def pointer(self, x, y, size, down):
        if not (0 <= x < self.width and 0 <= y < self.height):
            return self.mouse_leave()
        self.mouse_position = x, y
        point = x, y + self.scroll
        # Os backends também limpam pressed ao perder a captura ou redimensionar.
        if down:
            self._drag_side = self._default_side
            geometry = self.designer.geometry(self.width, self._values)
            origin, _ = self.designer._drag_paths(geometry, point, point, self._drag_side)
            self.pressed = point if origin else None
        elif self.pressed is not None:
            start, self.pressed = self.pressed, None
            self.designer = self.designer.drag(
                self.width, start, point, self._values, side=self._drag_side)
        else:
            return
        self.refresh()

    def mouse_move(self, x, y):
        if self.pressed is None:
            return False
        if not (0 <= x < self.width and 0 <= y < self.height):
            self.mouse_leave()
        else:
            self.mouse_position = x, y
            self.refresh()
        return True

    def release_controls(self):
        """Descarta o gesto ao perder o foco, sem consumir o histórico."""
        if self.pressed is not None:
            self.pressed = None
            self.refresh()

    def mouse_leave(self):
        self.mouse_position = None
        self.release_controls()

    def key(self, name, shift=False):
        if name == "Escape":
            self.release_controls()
        elif self.pressed is not None and name in _DRAG_KEYS:
            side = _DRAG_KEYS[name]
            if side != self._drag_side:
                self._drag_side = side
                self.refresh()
