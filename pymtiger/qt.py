"""Entradas legadas para o painel nativo."""
from time import monotonic

from .desktop import Desktop
from .drawing import Drawing
from .native_ui import CanvasWindow, show_window
from .process import Selector


class Window(CanvasWindow):
    frame_ms = 100

    def __init__(self, board, tick=None):
        self.panel = Desktop(board)
        self.tick = tick
        self.deadline = monotonic() + 1
        self.offset = 0
        super().__init__(Drawing(self.panel.width, self.panel.height), board.title)

    def refresh(self, *, reuse=False):
        super().refresh(reuse=reuse)
        now = monotonic()
        if self.tick and now >= self.deadline:
            self.deadline = now + 1
            self.tick()
        panel = self.panel
        panel.refresh()
        self.offset = min(max(0, panel.height - self.height), max(0, self.offset))
        self.frame.commands.extend(panel.frame.flattened(0, -self.offset))
        board = panel.board
        if hasattr(board, "_color_field"):
            self.frame.rect(0, 0, self.width, 48, board.theme.panel)
            self.frame.text(12, 30, "Hex #" + board._color_input + "   Enter / Esc",
                            board.theme.text, 16)
        self.update_effects()
        self.shimmer = self.shimmer or bool(self.tick)

    def wheel(self, delta):
        self.offset += delta * 48
        self.refresh()

    def pointer(self, x, y, size, down):
        panel = self.panel
        if not hasattr(panel.board, "_color_field"):
            panel.pointer(x, y + self.offset, (panel.width, panel.height), down)
            self.refresh()

    def key(self, name, shift=False):
        board = self.panel.board
        if hasattr(board, "_color_field"):
            if name in ("Return", "KP_Enter") and len(board._color_input) == 6:
                board.theme = board.theme.customize(**{board._color_field: "#" + board._color_input})
                name = "Escape"
            if name == "Escape":
                del board._color_field, board._color_input
            elif name == "BackSpace":
                board._color_input = board._color_input[:-1]
            elif len(name) == 1 and name.lower() in "0123456789abcdef":
                board._color_input = (board._color_input + name)[:6]
        else:
            self.panel.key("space" if name == " " else name, shift)
            if self.panel.focus:
                y = self.panel.buttons[self.panel.focus][1]
                self.offset = min(y, max(self.offset, y + 38 - self.height))
        self.refresh()

    def activate(self, name, index=None):
        action = self.panel.board.actions[name]
        if isinstance(action, Selector) and index is not None:
            action.select(action.options[index])
        else:
            action()
        self.refresh()


def edit_color(board, field="accent"):
    if field not in vars(board.theme) or field == "font":
        raise ValueError("Cor desconhecida")
    board._color_field = field
    board._color_input = ""


def run(board, tick):
    return show_window(Window(board, tick))
