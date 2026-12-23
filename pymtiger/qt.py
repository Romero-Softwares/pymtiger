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
        self._plot_board = board
        self._plot_backend = None
        self._last_tiles = ()
        self._last_cpu_curves = ()
        self._moving_probes = None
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
        lengths = getattr(base, "probe_lengths", None)
        probes = getattr(base, "cpu_probes", None)
        backend = None
        if background is None and not panel.board.border and not panel.board.effects:
            if lengths:
                backend = "gl"
            elif probes:
                backend = "cpu"
        if panel.board is not self._plot_board or backend != self._plot_backend:
            # A chave do bitmap também guarda comandos do quadro anterior.
            self._plot_pixels.clear()
            self._last_tiles = ()
            self._last_cpu_curves = ()
            self._moving_probes = None
            self._plot_board = panel.board
            self._plot_backend = backend
        if background is None:
            if backend == "cpu":
                self._cpu_plots(panel, probes)
            else:
                self.frame.commands.extend(panel.frame.flattened(0, -self.offset))
                if backend == "gl":
                    self._cache_plots(lengths)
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

    def _cpu_plots(self, panel, probes):
        # Os cartões são disjuntos. Separe o cursor antes da expansão dos
        # grupos, pois um comando pode gerar várias primitivas nativas.
        frame = self.frame
        dy = -self.offset
        dynamic = []
        frame.cpu_curves = set()
        parts = []
        spans = []
        vertices = 0
        for cmd in panel.frame.commands[:panel.controls_start]:
            if cmd.operation != "group":
                frame.commands.extend(frame.flattened(0, dy, (cmd,)))
                continue
            dx, top, children = cmd.args
            for index, child in enumerate(children):
                cut = probes.get(index)
                if cut is None:
                    frame.commands.extend(frame.flattened(dx, dy + top, (child,)))
                    continue
                x, y, tile = child.args
                start, cut = cut
                frame.commands.extend(frame.flattened(dx + x, dy + top + y, tile[:start]))
                # Mantenha o traço e os pontos no mesmo lote em todo zoom.
                begin = len(frame.commands)
                for part in frame.flattened(dx + x, dy + top + y, tile[start:cut]):
                    frame.commands.append(part)
                    parts.append(part)
                    if part.operation == "line" and not part.args[-1]:
                        vertices += len(part.args[0])
                        frame.cpu_curves.add(id(part))
                    elif part.operation == "circle":
                        vertices += 1
                        frame.cpu_curves.add(id(part))
                spans.append((begin, len(frame.commands)))
                dynamic.extend(frame.flattened(dx + x, dy + top + y, tile[cut:]))
        frame.commands.extend(frame.flattened(0, dy, panel.frame.commands[panel.controls_start:]))
        # Durante o movimento, mantenha a grade e os controles no bitmap.
        # Ao avançar um período, a curva pode ser idêntica. Só um novo
        # cursor no mesmo intervalo deve encerrar o movimento nesse caso.
        curves = tuple(parts)
        intervals = getattr(panel.base, "cpu_intervals", None)
        moving = self._moving_probes
        continuing = moving is not None and (intervals != moving[0] or dynamic == moving[1])
        # O limite só inicia a camada. Durante o zoom ela pode passar
        # por um único ponto ou por uma faixa sem nenhuma leitura.
        if continuing or (vertices >= 16 and self._last_cpu_curves
                          and curves != self._last_cpu_curves):
            # Cada cartão já tem um intervalo contíguo de curvas. Copie
            # somente as fatias fixas, sem procurar cada ponto por id.
            fixed = []
            previous = 0
            for begin, end in spans:
                fixed.extend(frame.commands[previous:begin])
                previous = end
            fixed.extend(frame.commands[previous:])
            self._moving_probes = intervals, dynamic
            frame.dynamic_start = len(fixed)
            fixed.extend(curves)
            frame.commands = fixed
        else:
            self._moving_probes = None
            frame.dynamic_start = len(frame.commands)
        self._last_cpu_curves = curves
        frame.static_pixels = self._plot_pixels
        frame.reuse_bitmap = True
        frame.commands.extend(dynamic)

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
                self._last_tiles = ()
                return
        if len(starts) != len(lengths):
            self._plot_pixels.clear()
            self._last_tiles = ()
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
