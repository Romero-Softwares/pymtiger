"""Portable editing and in-memory preview of declarative UI layouts."""
from dataclasses import dataclass, field
from math import isfinite

from .ui import Column, Grid, Label, Row, Theme


@dataclass(frozen=True)
class LayoutGeometry:
    """Measured child boxes for a layout preview at one logical width."""

    width: int
    height: int
    boxes: tuple

    def hit_test(self, x, y):
        """Componente sob o ponto lógico, ou None nas margens e nos intervalos."""
        if any(type(v) not in (int, float) or not isfinite(v) for v in (x, y)):
            raise ValueError("Coordenadas inválidas na prévia.")
        for item, left, top, width in self.boxes:
            if left <= x < left + width and top <= y < top + Grid._item_height(item):
                return item
        return None


@dataclass(frozen=True)
class LayoutDesigner:
    """Edit grid children by path and preview through existing renderers."""

    layout: Grid
    _undo: tuple = field(default=(), repr=False, compare=False)
    _redo: tuple = field(default=(), repr=False, compare=False)

    def __post_init__(self):
        if not isinstance(self._undo, tuple) or not isinstance(self._redo, tuple):
            raise TypeError("O histórico do designer deve usar tuplas.")
        for layout in (self.layout, *self._undo, *self._redo):
            self._validate_layout(layout)

    @staticmethod
    def _validate_layout(layout):
        if not isinstance(layout, Grid):
            raise TypeError("O designer exige uma grade.")
        leaves = tuple(layout.leaves())
        if len({id(item) for item in leaves}) != len(leaves):
            raise ValueError("Componente repetido no layout")

    @property
    def can_undo(self):
        return bool(self._undo)

    @property
    def can_redo(self):
        return bool(self._redo)

    def undo(self):
        """Return the preceding immutable layout snapshot, when available."""
        if not self._undo:
            return self
        return LayoutDesigner(self._undo[-1], self._undo[:-1],
                              self._redo + (self.layout,))

    def redo(self):
        """Reapply the most recently undone immutable layout snapshot."""
        if not self._redo:
            return self
        return LayoutDesigner(self._redo[-1], self._undo + (self.layout,),
                              self._redo[:-1])

    def _record(self, layout):
        return LayoutDesigner(layout, self._undo + (self.layout,), ())

    @staticmethod
    def _copy_grid(current, children, weights):
        if isinstance(current, Row):
            return Row(*children, gap=current.gap, min_width=current.min_width,
                       weights=weights)
        if isinstance(current, Column):
            return Column(*children, gap=current.gap)
        return Grid(
            tuple(children), current.columns, current.gap, current.min_width,
            enabled=current.enabled, cursor=current.cursor, tooltip=current.tooltip,
            weights=tuple(weights),
        )

    @staticmethod
    def _index(grid, index):
        if type(index) is not int or not 0 <= index < len(grid.children):
            raise ValueError("Índice de componente inválido.")

    def _grid_at(self, path):
        if not isinstance(path, tuple):
            raise TypeError("O caminho deve ser uma tupla de índices.")
        current = self.layout
        for index in path:
            self._index(current, index)
            current = current.children[index]
            if not isinstance(current, Grid):
                raise ValueError("O caminho precisa apontar para uma grade.")
        return current

    @classmethod
    def _replace_grid_at(cls, root, path, replacement):
        if not path:
            return replacement
        index = path[0]
        cls._index(root, index)
        children = list(root.children)
        child = children[index]
        if not isinstance(child, Grid):
            raise ValueError("O caminho precisa apontar para uma grade.")
        children[index] = cls._replace_grid_at(child, path[1:], replacement)
        return cls._copy_grid(root, children, root.weights)

    def move(self, source, destination, *, path=()):
        """Move a criança para uma posição final na grade indicada pelo path."""
        current = self._grid_at(path)
        self._index(current, source)
        self._index(current, destination)
        if source == destination:
            return self
        children = list(current.children)
        item = children.pop(source)
        children.insert(destination, item)
        weights = list(current.weights)
        if weights:
            weight = weights.pop(source)
            weights.insert(destination, weight)
        changed = self._copy_grid(current, children, weights)
        return self._record(self._replace_grid_at(self.layout, path, changed))

    def _item_at(self, path):
        if not isinstance(path, tuple):
            raise TypeError("O caminho deve ser uma tupla de índices.")
        if not path:
            raise ValueError("Escolha um componente abaixo da raiz.")
        parent = self._grid_at(path[:-1])
        self._index(parent, path[-1])
        return parent.children[path[-1]]

    @staticmethod
    def _check_side(side):
        if side not in ("left", "right", "top", "bottom"):
            raise ValueError("Lado de acoplamento inválido.")

    def dock(self, source, target, *, side="right"):
        """Acopla um componente ou painel ao lado de outro em uma só edição."""
        self._check_side(side)
        panel, anchor = self._item_at(source), self._item_at(target)
        if source == target:
            return self
        if source[:len(target)] == target or target[:len(source)] == source:
            raise ValueError("Um painel não pode ser acoplado ao próprio conteúdo.")
        pair = (panel, anchor) if side in ("left", "top") else (anchor, panel)
        group = Row(*pair) if side in ("left", "right") else Column(*pair)

        # Leia ambos os caminhos na árvore original, antes de remover a origem.
        # Assim, a retirada de um irmão anterior não desloca o destino.
        def rebuild(grid, path):
            children, weights = [], []
            for index, item in enumerate(grid.children):
                here = path + (index,)
                if here == source:
                    continue
                if here == target:
                    item = group
                elif source[:len(here)] == here or target[:len(here)] == here:
                    item = rebuild(item, here)
                    if not item.children:
                        continue
                children.append(item)
                if grid.weights:
                    weights.append(grid.weights[index])
            return self._copy_grid(grid, children, weights)

        return self._record(rebuild(self.layout, ()))

    def replace(self, index, component, *, path=()):
        """Replace one child in the selected grid, preserving other branches."""
        current = self._grid_at(path)
        self._index(current, index)
        children = list(current.children)
        if component == children[index]:
            return self
        children[index] = component
        changed = self._copy_grid(current, children, current.weights)
        return self._record(self._replace_grid_at(self.layout, path, changed))

    def page(self, title):
        """Build a regular Page from the current layout for either surface."""
        from .ui import Page

        return Page(title, layout=self.layout)

    def geometry(self, width, values=None):
        """Return measured item boxes for a positive logical preview width."""
        if type(width) is not int or width < 1:
            raise ValueError("A largura da prévia deve ser um inteiro positivo.")
        boxes = []
        height = self.layout.arrange(0, 0, width, boxes, values)
        return LayoutGeometry(width, height, tuple(boxes))

    def _drag_paths(self, geometry, start, end, side):
        """Resolva os mesmos alvos para a indicação visual e para a soltura."""
        source = geometry.hit_test(*start)
        target = geometry.hit_test(*end)
        if source is None:
            return None, None

        def locate(grid, item):
            for index, child in enumerate(grid.children):
                if child is item:
                    return (index,)
                if isinstance(child, Grid):
                    path = locate(child, item)
                    if path:
                        return (index, *path)
            return None

        origin = locate(self.layout, source)
        # Campos internos de abas não são filhos diretos de uma grade.
        if not origin or target is None or source is target:
            return origin, None
        destination = locate(self.layout, target)
        if not destination or (side is None and origin[:-1] != destination[:-1]):
            return origin, None
        if side is not None:
            self._check_side(side)
        return origin, destination

    def drag_preview(self, width, start, end, values=None, *, side=None, theme=Theme()):
        """Desenha a origem e o destino válido do arraste sem registrar edição."""
        geometry = self.geometry(width, values)
        origin, destination = self._drag_paths(geometry, start, end, side)
        return self._draw_preview(geometry, theme, origin, destination, side)

    def _draw_preview(self, geometry, theme, origin=None, destination=None, side=None):
        from .drawing import Drawing
        from .process import fit

        width = geometry.width
        source = self._item_at(origin) if origin else None
        target = self._item_at(destination) if destination else None
        frame = Drawing(width, max(1, geometry.height))
        frame.rect(0, 0, width, frame.height, theme.background)
        for item, x, y, w in geometry.boxes:
            h = Grid._item_height(item)
            color = theme.line
            if item is source:
                color = theme.accent
            elif item is target:
                color = theme.success
            border = 2 if item is source or item is target else 1
            frame.rect(x, y, w, h, color, min(6, w // 2))
            if w > 2 * border:
                fill = theme.highlight if item is source else theme.surface
                frame.rect(x + border, y + border, w - 2 * border, h - 2 * border,
                           fill, min(6, w // 2) - border)
            if w >= 40:
                caption = item.text if isinstance(item, Label) else item.label
                if callable(caption):
                    caption = type(item).__name__
                frame.text(x + 12, y + h // 2 + 5, fit(caption, w - 24, 14), theme.ink)
            if item is target and side is not None:
                thickness = min(5, w, h)
                left = x + w - thickness if side == "right" else x
                top = y + h - thickness if side == "bottom" else y
                if side in ("left", "right"):
                    frame.rect(left, top, thickness, h, color)
                else:
                    frame.rect(left, top, w, thickness, color)
        return frame

    def drag(self, width, start, end, values=None, *, side=None):
        """Reordena irmãos ou acopla ao lado indicado na prévia medida."""
        geometry = self.geometry(width, values)
        origin, destination = self._drag_paths(geometry, start, end, side)
        if destination is None:
            return self
        if side is not None:
            return self.dock(origin, destination, side=side)
        return self.move(origin[-1], destination[-1], path=origin[:-1])

    def editor(self, width, values=None, *, side=None, theme=Theme(), title="Designer"):
        """Cria a vista interativa. A edição atual fica em vista.designer.

        Cada arraste começa com o lado indicado por side. Durante o gesto,
        as setas escolhem a borda e Backspace volta a reordenar irmãos.
        """
        from .designer_window import DesignerWindow

        return DesignerWindow(self, width, values, side, theme, title)

    def preview(self, title="Prévia"):
        """Return the native in-memory view; it does not open a system window."""
        from .native_ui import Window
        from .ui import App

        return Window(App(title, self.page(title)))

    def html(self, title="Prévia", token="designer"):
        """Render the same layout as Web HTML in memory."""
        from .ui import App
        from .web import render

        return render(App(title, self.page(title)).session(), token)
