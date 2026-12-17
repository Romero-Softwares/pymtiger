"""Composição de telas em unidades lógicas."""
from itertools import count
from math import isfinite

from .borders import check_border
from .core import DARK
from .dashboard import Dashboard
from .drawing import Drawing
from .process import fit


def _paint(node, frame, theme, x, y, w, h, keys):
    if w <= 0 or h <= 0:
        raise ValueError("Espaço insuficiente para o componente")
    if hasattr(node, "paint"):
        node.paint(frame, theme, x, y, w, h, keys)
    else:
        tile = node.drawing(theme, key=next(keys))
        if tile.width > w or tile.height > h:
            raise ValueError("Reserve espaço para o instrumento de tamanho fixo")
        frame.group(x + (w - tile.width)/2, y + (h - tile.height)/2, tile)


class Row:
    vertical = False

    def __init__(self, *children, weights=None, gap=16):
        self.children = children
        self.weights = (1,) * len(children) if weights is None else tuple(weights)
        if (not children or len(children) != len(self.weights)
                or any(not isfinite(v) or v <= 0 for v in self.weights)
                or not isfinite(gap) or gap < 0):
            raise ValueError("Confira filhos, pesos e espaçamento")
        self.gap = gap

    def paint(self, frame, theme, x, y, w, h, keys):
        unit = ((h if self.vertical else w) - self.gap * (len(self.children)-1)) / sum(self.weights)
        for child, weight in zip(self.children, self.weights):
            size = unit * weight
            if self.vertical:
                _paint(child, frame, theme, x, y, w, size, keys)
                y += size + self.gap
            else:
                _paint(child, frame, theme, x, y, size, h, keys)
                x += size + self.gap


class Column(Row):
    vertical = True


class AdaptiveRow:
    """Empilha os filhos quando a largura lógica fica abaixo do limite."""
    def __init__(self, *children, breakpoint=640, weights=None, stacked_weights=None, gap=16):
        if not isfinite(breakpoint) or breakpoint <= 0:
            raise ValueError("Limite de largura inválido")
        self.breakpoint = breakpoint
        self.row = Row(*children, weights=weights, gap=gap)
        self.column = Column(*children, weights=stacked_weights, gap=gap)

    def paint(self, frame, theme, x, y, w, h, keys):
        layout = self.column if w < self.breakpoint else self.row
        layout.paint(frame, theme, x, y, w, h, keys)


class Grid:
    """Grade uniforme, preenchida por linha, com a última linha alinhada à esquerda."""
    def __init__(self, *children, columns=2, gap=16):
        if (not children or type(columns) is not int or columns < 1
                or not isfinite(gap) or gap < 0):
            raise ValueError("Confira filhos, colunas e espaçamento")
        self.children, self.columns, self.gap = children, columns, gap

    def paint(self, frame, theme, x, y, w, h, keys):
        rows = (len(self.children) + self.columns - 1) // self.columns
        width = (w - self.gap * (self.columns - 1)) / self.columns
        height = (h - self.gap * (rows - 1)) / rows
        for index, child in enumerate(self.children):
            row, col = divmod(index, self.columns)
            _paint(child, frame, theme, x + col * (width + self.gap),
                   y + row * (height + self.gap), width, height, keys)


class Panel:
    def __init__(self, child, *, border=None, padding=12, effects=None):
        self.child = child
        self.border = check_border(border)
        if not isfinite(padding) or padding < 0:
            raise ValueError("Espaçamento inválido")
        self.padding, self.effects = padding, effects

    def paint(self, frame, t, x, y, w, h, keys):
        p = self.padding
        frame.effect(x, y, w, h, self.effects,
                     min(self.border.corners) if self.border else 14, fill=t.panel)
        _paint(self.child, frame, t, x+p, y+p, w-2*p, h-2*p, keys)
        frame.border(x, y, w, h, self.border)


class Card:
    def __init__(self, title, value, detail="", *, effects=None, image=None, border=None):
        self.border = check_border(border)
        from .picture import Picture
        self.image = image if image is None or isinstance(image, Picture) else Picture(image)
        self.effects = effects
        self.title, self.value, self.detail = title, value, detail

    def paint(self, frame, t, x, y, w, h, keys):
        if w < 90 or h < 104:
            raise ValueError("Card exige pelo menos 90 × 104")
        frame.effect(x, y, w, h, self.effects, min(self.border.corners) if self.border else 14, fill=t.panel)
        frame.border(x, y, w, h, self.border)
        if self.image is not None:
            size = min(w/3, h-24)
            self.image.draw(frame, x+w-size-12, y+(h-size)/2, size, size)
            w -= size
        for offset, label, size, color in (
            (27, self.title, 14, t.accent), (h/2+10, self.value, 25, t.text),
            (h-16, self.detail, 14, t.muted)
        ):
            value = label() if callable(label) else label
            frame.text(x+18, y+offset, fit(str(value), w-36, size), color, size)


class Progress:
    """Barra de progresso com fração fixa ou calculada a cada desenho."""
    def __init__(self, label, value, *, color=None, effects=None, border=None):
        self.border = check_border(border)
        self.effects = effects
        self.label, self.value, self.color = label, value, color

    def paint(self, frame, t, x, y, w, h, keys):
        value = self.value() if callable(self.value) else self.value
        if not 0 <= value <= 1:
            raise ValueError("Progresso exige uma fração entre 0 e 1")
        if w < 140 or h < 64:
            raise ValueError("Progress exige pelo menos 140 × 64")
        color = self.color or t.accent
        mid = y+h/2
        frame.effect(x, y, w, h, self.effects, min(self.border.corners) if self.border else 14, fill=t.panel)
        frame.border(x, y, w, h, self.border)
        frame.text(x+18, mid-3, fit(self.label, w-96, 15), t.text, 15)
        frame.text(x+w-18, mid-3, f"{value:.0%}", color, 15, anchor="end")
        frame.rect(x+18, mid+9, w-36, 8, t.line, 4)
        if value:
            width = (w-36)*value
            frame.rect(x+18, mid+9, width, 8, color, min(4, width/2))


class Table:
    def __init__(self, headers, rows, *, border=None):
        self.border = check_border(border)
        self.headers = tuple(headers)
        if not self.headers:
            raise ValueError("Tabela sem colunas")
        self.rows = rows if callable(rows) else tuple(rows)

    def paint(self, frame, t, x, y, w, h, keys):
        rows = tuple(self.rows()) if callable(self.rows) else self.rows
        width = w / len(self.headers)
        if width < 55 or h < 32 * (len(rows)+1):
            raise ValueError("Espaço insuficiente para a tabela")
        frame.rect(x, y, w, h, t.panel, min(self.border.corners) if self.border else 14)
        frame.border(x, y, w, h, self.border)
        step = min(52, h / (len(rows)+1))
        for i, row in enumerate((self.headers, *rows)):
            if len(row) != len(self.headers):
                raise ValueError("Linha incompatível com o cabeçalho")
            if i:
                frame.segment(x+14, y, x+w-14, y, t.line)
            for j, cell in enumerate(row):
                frame.text(x+14+j*width, y+step/2+5, fit(str(cell), width-26, 14),
                           t.text if i else t.accent, 14)
            y += step


class Screen(Dashboard):
    """Uma árvore de componentes ou um dicionário de páginas."""
    def __init__(self, title, content, *, width=1000, height=560, theme=DARK, effects=None, border=None):
        super().__init__(title, theme=theme, effects=effects, border=border)
        self.width, self.height = width, height
        self.pages = dict(content) if isinstance(content, dict) else {"Início": content}
        if not self.pages:
            raise ValueError("Informe uma página")
        self.navigation = self.selector("Página", self.pages) if len(self.pages) > 1 else None

    def drawing(self):
        w, h, t = self.width, self.height, self.theme
        frame = Drawing(w, h)
        frame.effect(0, 0, w, h, self.effects, fill=t.background)
        frame.text(20, 34, fit(self.title, w-40, 21), t.text, 21, weight=700)
        frame.text(20, 58, fit(self.status, w-40, 14), t.muted, 14)
        page = self.navigation.value if self.navigation else next(iter(self.pages))
        _paint(self.pages[page], frame, t, 20, 78, w-40, h-98, count())
        frame.border(0, 0, w, h, self.border)
        return frame
