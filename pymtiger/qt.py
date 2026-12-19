"""Entradas legadas para o painel nativo."""
from time import monotonic

from .desktop import Desktop
from .controls import Toggle
from .drawing import Drawing
from .native_ui import CanvasWindow, show_window
from .process import Selector


class Window(CanvasWindow):
    frame_ms = 100

    def __init__(self, board, tick=None, *, layered_controls=False, surface_factory=None,
                 client_size=False, frame_ms=None, curves=None):
        self.layered_controls = layered_controls
        self.surface_factory = surface_factory
        self.client_size = client_size
        if frame_ms is not None:
            if not isinstance(frame_ms, int) or frame_ms < 1:
                raise ValueError("Intervalo inválido")
            self.frame_ms = frame_ms
        self.panel = Desktop(board, curves=curves)
        self._plot_pixels = {}
        self._last_tiles = ()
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
        base = panel.base
        background = getattr(base, "_background", None)
        if background is None:
            self.frame.commands.extend(panel.frame.flattened(0, -self.offset))
            lengths = getattr(base, "probe_lengths", None)
            if lengths and not panel.board.border and not panel.board.effects:
                self._cache_plots(lengths)
            else:
                self._plot_pixels.clear()
        else:
            from .effects import Shimmer
            frame = self.frame
            frame.rect(0, -self.offset, panel.width, panel.height, panel.board.theme.background)
            frame.commands.extend(background.flattened(0, -self.offset))
            controls = list(panel.frame.flattened(0, -self.offset,
                                                  panel.frame.commands[panel.controls_start:]))
            lights = []
            if self.layered_controls:
                for cmd in controls:
                    if cmd.operation == "effect" and isinstance(cmd.args[-1], Shimmer):
                        lights.append(cmd)
                    else:
                        frame.commands.append(cmd)
            frame.dynamic_start = len(frame.commands)
            frame.static_pixels = self.static_pixels
            frame.commands.extend(base.flattened(0, -self.offset, base.commands[1:]))
            if not self.layered_controls:
                frame.commands.extend(controls)
        board = panel.board
        if hasattr(board, "_color_field"):
            self.frame.rect(0, 0, self.width, 48, board.theme.panel)
            self.frame.text(12, 30, "Hex #" + board._color_input + "   Enter / Esc",
                            board.theme.text, 16)
        if background is not None and self.layered_controls and lights:
            self.frame.commands.extend(lights)
        self.update_effects()
        if background is not None and self.layered_controls and lights:
            animated = self.frame.commands[-len(lights):]
            del self.frame.commands[-len(lights):]
            for cmd in animated:
                self.frame.shimmer_strip(*cmd.args)
        self.shimmer = self.shimmer or bool(self.tick)

    def _cache_plots(self, lengths):
        # Os cartões da grade não se sobrepõem. Durante o deslocamento,
        # preserve o fundo e componha as curvas junto com os cursores.
        frame = self.frame
        starts = []
        for i, cmd in enumerate(frame.commands):
            if cmd.operation == "plot_bgra":
                starts.append(i + 1)
            elif cmd.operation not in ("rect", "text", "line", "segment"):
                self._plot_pixels.clear()
                return
        if len(starts) != len(lengths):
            self._plot_pixels.clear()
            return
        static, probes = [], []
        tiles = tuple(frame.commands[i - 1].args[-1] for i in starts)
        moving = len(tiles) == len(self._last_tiles) and any(
            current is not previous for current, previous in zip(tiles, self._last_tiles))
        self._last_tiles = tiles
        pos = 0
        for start, count in zip(starts, lengths):
            cut = start - 1 if moving else start
            static.extend(frame.commands[pos:cut])
            pos = start + count
            probes.extend(frame.commands[cut:pos])
        static.extend(frame.commands[pos:])
        frame.dynamic_start = len(static)
        frame.static_pixels = self._plot_pixels
        frame.reuse_bitmap = True
        frame.commands[:] = static + probes

    def invalidate(self, bounds=None):
        """Solicita repintura de (esquerda, topo, direita, base) em unidades lógicas."""
        if bounds is not None:
            x, y, right, bottom = bounds
            if not all(type(v) is int for v in bounds) or right <= x or bottom <= y:
                raise ValueError("Região inválida")
        self.static_pixels.clear()
        self.refresh()
        if hasattr(self, "_invalidate"):
            self._invalidate(bounds)

    def wheel(self, delta):
        self.offset += delta * 48
        self.refresh()

    def accessible_label(self, label):
        action = self.panel.board.actions[label]
        if isinstance(action, Toggle):
            return f"{label}, {action.state_text}"
        if isinstance(action, Selector):
            return f"{label}, {action.value}"
        return label

    def accessible_items(self):
        if hasattr(self.panel.board, "_color_field"):
            return
        for label, (x, y, width) in self.panel.buttons.items():
            y -= self.offset
            state = (1 << 8) | (1 << 11)
            if label == self.panel.focus:
                state |= 1 << 12
            if y < self.height and y + 38 > 0 and x < self.width:
                state |= 1 << 25
            action = self.panel.board.actions[label]
            role = "check box" if isinstance(action, Toggle) else "push button"
            yield "panel/" + label, self.accessible_label(label), role, state, (x, y, width, 38), label

    def focus_item(self, label):
        if label in self.panel.buttons:
            self.panel.focus = label
            y = self.panel.buttons[label][1]
            self.offset = min(y, max(self.offset, y + 38 - self.height))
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
    return show_window(Window(board, tick, client_size=True))


def run_gl(board, tick):
    import sys
    if sys.platform != "win32":
        raise RuntimeError("O painel pc-gl requer Windows")
    from .plot_gl import PanelCurves, plot_session
    return plot_session((320, 136), lambda renderer: show_window(
        Window(board, tick, client_size=True, curves=PanelCurves(renderer))))
