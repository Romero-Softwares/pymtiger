"""Composição e interação do painel na janela nativa."""
from .controls import Toggle
from .process import Selector, fit
from .drawing import Drawing
from .svg import render


class Desktop:
    def __init__(self, board, *, curves=None):
        self.curves = curves
        self.board = board
        self.focus = None
        self.pressed = None
        self.refresh()

    def refresh(self):
        if self.curves is None:
            base = self.base = self.board.drawing()
        else:
            from .plot import _native_curves
            token = _native_curves.set(self.curves)
            try:
                base = self.base = self.board.drawing()
            finally:
                _native_curves.reset(token)
        theme = self.board.theme
        self.width = base.width
        self.buttons = {}
        x, y = 16, base.height
        for label, action in self.board.actions.items():
            extra = 116 if isinstance(action, Toggle) else 0
            if isinstance(action, Selector):
                extra = 13 * (3 + max(map(len, action.options)))
            width = min(self.width - 32, max(88, 32 + 12 * len(label) + extra))
            if x + width > self.width - 16:
                x, y = 16, y + 48
            self.buttons[label] = (x, y, width)
            x += width + 10
        self.height = y + 54 if self.buttons else base.height
        if self.focus not in self.buttons:
            self.focus = None
        if self.pressed not in self.buttons:
            self.pressed = None
        frame = Drawing(self.width, self.height)
        frame.rect(0, 0, self.width, self.height, theme.background)
        frame.group(0, 0, base)
        self.controls_start = len(frame.commands)
        for label, (x, y, width) in self.buttons.items():
            selected = label == self.focus
            border = self.board.button_borders.get(label)
            if border:
                border = border.resolve(focus=selected, pressed=self.pressed == label)
            frame.effect(x, y, width, 38, self.board.button_effects.get(label),
                         min(border.corners) if border else 8,
                         fill=theme.panel, stroke=None if border else theme.accent if selected else theme.line,
                         thickness=3 if selected else 1)
            frame.border(x, y, width, 38, border)
            action = self.board.actions[label]
            if isinstance(action, Toggle):
                color = theme.accent if action.checked else theme.muted
                frame.segment(x + width - 108, y + 9, x + width - 108, y + 29, theme.line)
                frame.text(x + width - 54, y + 24, action.state_text, color, 15, "middle")
                width -= 108
            caption = fit(label, width - 22, 15)
            if isinstance(action, Selector):
                caption = fit(label, width * 0.4 - 12, 15) + " · " + fit(action.value, width * 0.6 - 34, 15)
            frame.text(x + width / 2, y + 24, caption, theme.text, 15, "middle")
        self.frame = frame

    @property
    def svg(self):
        return render(self.frame, self.board.theme.font).encode()

    def viewport(self, width, height):
        scale = min(width / self.width, height / self.height)
        w, h = scale * self.width, scale * self.height
        return (width - w) / 2, (height - h) / 2, w, h

    def pointer(self, x, y, size, down):
        if min(size) <= 0:
            if self.pressed is not None:
                self.pressed = None
                self.refresh()
            return
        left, top, width, height = self.viewport(*size)
        x = (x - left) * self.width / width
        y = (y - top) * self.height / height
        hit = next((name for name, (bx, by, w) in self.buttons.items()
                    if bx <= x < bx + w and by <= y < by + 38
                    and name in self.board.actions), None)
        if down:
            self.focus = self.pressed = hit
        else:
            pressed, self.pressed = self.pressed, None
            if hit is not None and hit == pressed:
                self.board.actions[hit]()
        self.refresh()

    def key(self, name, shift=False):
        if name not in ("Tab", "Left", "Right", "Home", "End", "Return", "space", "KP_Enter"):
            return
        labels = list(self.board.actions)
        if name in ("Tab", "Left", "Right", "Home", "End") and labels:
            backward = name == "Left" or (name == "Tab" and shift)
            if name in ("Home", "End"):
                self.focus = labels[-1 if name == "End" else 0]
            elif self.focus not in labels:
                self.focus = labels[-1 if backward else 0]
            else:
                index = labels.index(self.focus) + (-1 if backward else 1)
                self.focus = labels[index % len(labels)]
        elif name in ("Return", "space", "KP_Enter") and self.focus in self.board.actions:
            self.board.actions[self.focus]()
        self.pressed = None
        self.refresh()
