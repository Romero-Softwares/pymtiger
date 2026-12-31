"""Shared application model for web, desktop and mobile views."""
from collections import deque
from collections.abc import Mapping
from copy import copy, deepcopy
from dataclasses import dataclass, field as data_field
from typing import Callable
from re import fullmatch
from .borders import Border, check_border
from .repaint import CURVES
from .icons import validate_icon
from .colors import mix


CURSORS = ("auto", "default", "pointer", "text", "wait", "crosshair", "not-allowed")


@dataclass(frozen=True, kw_only=True)
class Appearance:
    """Medidas em pixels relativas à célula. A altura exclui o rótulo."""
    x: int = 0
    y: int = 0
    width: int | None = None
    height: int | None = None
    padding: int | None = None
    radius: int | None = None
    font_size: int | None = None
    color: str | None = None
    background: str | None = None
    label_color: str | None = None
    hint_color: str | None = None
    selection: str | None = None
    selection_text: str | None = None
    align: str | None = None

    def __post_init__(self):
        for name in ("x", "y", "width", "height", "padding", "radius", "font_size"):
            value = getattr(self, name)
            minimum = int(name in ("width", "height", "font_size"))
            if value is None and name not in ("x", "y"):
                continue
            if type(value) is not int or value < minimum:
                raise ValueError(f"Medida inválida em {name}")
        for color in (self.color, self.background, self.label_color, self.hint_color,
                      self.selection, self.selection_text):
            if color is not None and not fullmatch(r"#[0-9a-fA-F]{6}", color):
                raise ValueError("Use cores #RRGGBB")
        if self.align not in (None, "left", "center", "right"):
            raise ValueError("Alinhamento inválido")

    def place(self, x, y, width):
        available = max(1, width - self.x)
        return x + self.x, y + self.y, min(self.width or available, available)


@dataclass(frozen=True)
class Tooltip:
    """Dica traduzível. Medidas em pixels, cores em #RRGGBB."""

    text: str
    background: str = "#242429"
    color: str = "#ffffff"
    border: str | None = None
    font_size: int = 14
    padding: int = 10
    radius: int = 8
    max_width: int = 300

    def __post_init__(self):
        if not isinstance(self.text, str):
            raise TypeError("Use texto na dica")
        colors = (self.background, self.color)
        if self.border is not None:
            colors += (self.border,)
        for color in colors:
            if not isinstance(color, str) or not fullmatch(r"#[0-9a-fA-F]{6}", color):
                raise ValueError("Use cores #RRGGBB")
        for name in ("font_size", "padding", "radius", "max_width"):
            value = getattr(self, name)
            if type(value) is not int or value < int(name in ("font_size", "max_width")):
                raise ValueError(f"Medida inválida em {name}")
        if self.max_width < 2 * self.padding + self.font_size + 2:
            raise ValueError("Largura insuficiente para o texto da dica")


@dataclass(frozen=True, kw_only=True)
class Widget:
    appearance: Appearance = Appearance()
    enabled: bool | Callable = data_field(
        default=True,
        metadata={"pymtiger.editor": ("Habilitado", "boolean", ())},
    )
    cursor: str = data_field(
        default="auto",
        metadata={"pymtiger.editor": ("Cursor", "choice", CURSORS)},
    )
    tooltip: str | Tooltip = data_field(
        default="",
        metadata={"pymtiger.editor": ("Dica", "text", ())},
    )

    def __post_init__(self):
        if not isinstance(self.appearance, Appearance):
            raise TypeError("Use Appearance")
        if not isinstance(self.tooltip, (str, Tooltip)):
            raise TypeError("Use str ou Tooltip")
        if self.cursor not in CURSORS:
            raise ValueError("Cursor inválido")


Control = Widget


@dataclass(frozen=True)
class Theme:
    background: str = "#f6f5f4"
    ink: str = "#242429"
    muted: str = "#565660"
    accent: str = "#1c71d8"
    line: str = "#d6d5da"
    surface: str = "#ffffff"
    highlight: str = "#dceaff"
    hover: str = "#edf5ff"
    disabled: str = "#e3e2e6"
    success: str = "#137249"
    error: str = "#b52032"
    field_radius: int = data_field(default=9, kw_only=True)
    field_elevation: int = data_field(default=1, kw_only=True)
    card_radius: int = data_field(default=16, kw_only=True)
    card_elevation: int = data_field(default=3, kw_only=True)

    def __post_init__(self):
        for name, value in vars(self).items():
            if name.endswith(("_radius", "_elevation")):
                limit = 64 if name.endswith("_radius") else 24
                if type(value) is not int or not 0 <= value <= limit:
                    raise ValueError(f"{name} deve ser inteiro entre 0 e {limit}")
            elif not fullmatch(r"#[0-9a-fA-F]{6}", value):
                raise ValueError("Use cores #RRGGBB")


LIGHT = Theme("#f2f5fa", "#152238", "#43546c", "#1555ae", "#78889e",
              "#ffffff", "#d7e7ff", "#e6efff", "#dce2eb", "#08643f", "#a51632")
DARK = Theme("#202024", "#fafafa", "#c5c5cf", "#2268bc", "#53535b",
             "#303036", "#364967", "#424958", "#38383e", "#73d9a0", "#ff8994")


@dataclass(frozen=True)
class Bar:
    sections: tuple
    fill: str | None
    ink: str | None
    line: str | None
    depth: bool

    def __init__(self, *sections, fill=None, ink=None, line=None, depth=True):
        if not sections or any(not isinstance(v, str) and not callable(v) for v in sections):
            raise ValueError("Informe textos ou funções de estado")
        object.__setattr__(self, "sections", sections)
        for name, color in (("fill", fill), ("ink", ink), ("line", line)):
            if color is not None and not fullmatch(r"#[0-9a-fA-F]{6}", color):
                raise ValueError("Use cores #RRGGBB")
            object.__setattr__(self, name, color)
        if not isinstance(depth, bool):
            raise TypeError("depth deve ser booleano")
        object.__setattr__(self, "depth", depth)

    def relief(self, theme):
        fill = self.fill or theme.surface
        return (mix(fill, "#ffffff", .38), mix(fill, "#ffffff", .12),
                mix(fill, "#000000", .10), mix(fill, "#000000", .29))

    def texts(self, state):
        return [str(v(state) if callable(v) else v) for v in self.sections]


@dataclass(frozen=True)
class ButtonStyle:
    fill: str
    hover: str
    pressed: str
    ink: str = "#ffffff"

    def __post_init__(self):
        if not all(fullmatch(r"#[0-9a-fA-F]{6}", v) for v in vars(self).values()):
            raise ValueError("Use cores #RRGGBB")


@dataclass(frozen=True)
class Label(Widget):
    text: str | Callable


DISPLAY_FONTS = {
    "poster": ("Arial Black", "sans-serif", 900),
    "classic": ("Georgia", "serif", 700),
    "tech": ("Consolas", "monospace", 700),
    "script": ("Segoe Script", "cursive", 600),
}


@dataclass(frozen=True, kw_only=True)
class DisplayText(Label):
    """Título ou slogan com extrusão opcional em pixels."""
    style: str = data_field(
        default="poster",
        metadata={"pymtiger.editor": ("Estilo", "choice", tuple(DISPLAY_FONTS))},
    )
    family: str | None = None
    size: int = data_field(
        default=42,
        metadata={"pymtiger.editor": ("Tamanho", "integer", ())},
    )
    depth: int = data_field(
        default=0,
        metadata={"pymtiger.editor": ("Extrusão", "integer", ())},
    )
    color: str | None = None
    side: str | None = None
    align: str = data_field(
        default="center",
        metadata={"pymtiger.editor": ("Alinhamento", "choice", ("left", "center", "right"))},
    )

    def __post_init__(self):
        super().__post_init__()
        if self.style not in DISPLAY_FONTS or self.align not in ("left", "center", "right"):
            raise ValueError("Estilo ou alinhamento inválido")
        if self.family is not None and not fullmatch(r"[\w][\w .-]{0,30}", self.family):
            raise ValueError("Nome de fonte inválido")
        if type(self.size) is not int or not 10 <= self.size <= 240:
            raise ValueError("size deve estar entre 10 e 240")
        if type(self.depth) is not int or not 0 <= self.depth <= 24:
            raise ValueError("depth deve estar entre 0 e 24")
        for color in (self.color, self.side):
            if color is not None and not fullmatch(r"#[0-9a-fA-F]{6}", color):
                raise ValueError("Use cores #RRGGBB")

    @property
    def height(self):
        return self.size * 3 // 2 + self.depth + 4

    @property
    def font(self):
        family, fallback, weight = DISPLAY_FONTS[self.style]
        return self.family or family, fallback, weight

    def layers(self, theme):
        face = self.color or theme.ink
        side = self.side or mix(face, "#000000", .55)
        for offset in range(self.depth, 0, -1):
            yield offset, mix(side, "#000000", .35 * offset / self.depth)
        yield 0, face


@dataclass(frozen=True)
class Grid(Widget):
    children: tuple
    columns: int = data_field(
        default=2,
        metadata={"pymtiger.editor": ("Colunas", "integer", ())},
    )
    gap: int = data_field(
        default=12,
        metadata={"pymtiger.editor": ("Intervalo", "integer", ())},
    )
    min_width: int = data_field(
        default=160,
        metadata={"pymtiger.editor": ("Largura mínima", "integer", ())},
    )
    weights: tuple = data_field(default=(), kw_only=True)

    def __post_init__(self):
        super().__post_init__()
        object.__setattr__(self, "children", tuple(self.children))
        object.__setattr__(self, "weights", tuple(self.weights))
        if self.weights and (len(self.weights) != len(self.children) or
                             any(type(n) is not int or n < 1 for n in self.weights)):
            raise ValueError("Use um peso inteiro positivo por componente")
        if (any(type(n) is not int for n in (self.columns, self.gap, self.min_width))
                or self.columns < 1 or self.gap < 0 or self.min_width < 1):
            raise ValueError("Dimensões de grade inválidas")

    def leaves(self):
        for item in self.children:
            if isinstance(item, Grid):
                yield from item.leaves()
            elif isinstance(item, (Field, Action, Label)):
                yield item
            else:
                raise TypeError("Componente inválido no layout")

    @staticmethod
    def _item_height(item):
        if isinstance(item, Field):
            return item.label_height + item.box_height
        return item.height if isinstance(item, DisplayText) else item.appearance.height or 38

    def iter_rows(self, width):
        """Distribui as colunas da grade antes da medição vertical dos controles."""
        count = min(self.columns, max(1, (width + self.gap) // (self.min_width + self.gap)))
        for start in range(0, len(self.children), count):
            cells = []
            weights = self.weights[start:start + count]
            spare = width + self.gap - len(weights) * (self.min_width + self.gap)
            used = 0
            for col, item in enumerate(self.children[start:start + count]):
                left = col * (width + self.gap) // count
                right = (col + 1) * (width + self.gap) // count - self.gap
                if weights:
                    unit = self.min_width + self.gap
                    left = col * unit + spare * used // sum(weights)
                    used += weights[col]
                    right = (col + 1) * unit + spare * used // sum(weights) - self.gap
                cells.append((item, left, right))
            yield cells

    def arrange(self, x, y, width, boxes, values=None):
        for index, cells in enumerate(self.iter_rows(width)):
            if index:
                y += self.gap
            bottom = y
            for item, left, right in cells:
                if isinstance(item, Grid):
                    end = item.arrange(x + left, y, right - left, boxes, values)
                else:
                    a, b, w = item.appearance.place(x + left, y, right - left)
                    boxes.append((item, a, b, w))
                    end = b + self._item_height(item)
                    if isinstance(item, Tabs) and values is not None:
                        for child in item.children.get(values[item.key], ()):
                            end += self.gap
                            a, b, w = child.appearance.place(x+left, end, right-left)
                            boxes.append((child, a, b, w))
                            end = b + self._item_height(child)
                bottom = max(bottom, end)
            y = bottom
        return y


class Row(Grid):
    def __init__(self, *items, gap=12, min_width=160, weights=()):
        super().__init__(items, max(1, len(items)), gap, min_width, weights=weights)


class Column(Grid):
    def __init__(self, *items, gap=12):
        super().__init__(items, 1, gap)


class _FieldError(ValueError):
    """Só mensagens geradas pelos controles passam pelo catálogo."""

    def __init__(self, template, label=""):
        self.template, self.label = template, label
        super().__init__(template.replace("{label}", label))

    def translated(self, translate):
        return translate(self.template).replace("{label}", translate(self.label))


@dataclass(frozen=True)
class Field(Control):
    placeholder: str = data_field(default="", kw_only=True, metadata={"pymtiger.editor": ("Placeholder", "text", ())})
    prefix: str = data_field(default="", kw_only=True, metadata={"pymtiger.editor": ("Prefixo", "text", ())})
    suffix: str = data_field(default="", kw_only=True, metadata={"pymtiger.editor": ("Sufixo", "text", ())})
    show_label: bool = data_field(default=True, kw_only=True)
    key: str
    label: str = data_field(
        metadata={"pymtiger.editor": ("Rótulo", "text", ())},
    )
    options: tuple[str, ...] = ()
    required: bool = data_field(
        default=False,
        metadata={"pymtiger.editor": ("Obrigatório", "boolean", ())},
    )
    checkbox: bool = False
    default: str | bool = ""
    remember: bool = False
    border: Border | None = data_field(default=None, kw_only=True)

    @property
    def height(self):
        return 38 if self.checkbox else 58

    @property
    def label_height(self):
        return 20 if self.show_label and not self.checkbox else 0

    @property
    def box_height(self):
        natural = self.height - (0 if self.checkbox else 20)
        return self.appearance.height or natural

    def validate(self, value):
        if self.options and value and value not in self.options:
            raise _FieldError("Opção inválida em {label}.", self.label)

    def __post_init__(self):
        super().__post_init__()
        check_border(self.border)
        if not all(isinstance(v, str) for v in (self.placeholder, self.prefix, self.suffix)):
            raise TypeError("Placeholder, prefixo e sufixo devem ser textos")
        if not self.key.isidentifier() or self.key.startswith("_"):
            raise ValueError("Chave de campo inválida")
        if self.checkbox and self.options:
            raise ValueError("Escolha entre opções e caixa de seleção")
        if self.options and self.default and self.default not in self.options:
            raise ValueError("Opção inicial inválida")
        if self.checkbox and self.default != "" and not isinstance(self.default, bool):
            raise ValueError("Valor inicial deve ser booleano")


@dataclass(frozen=True)
class Slider(Field):
    minimum: int = 0
    maximum: int = 100
    step: int = 1

    def __post_init__(self):
        super().__post_init__()
        if self.minimum >= self.maximum or self.step <= 0 or (self.maximum-self.minimum) % self.step:
            raise ValueError("Intervalo ou passo inválido")
        if self.default == "":
            object.__setattr__(self, "default", str(self.minimum))
        self.validate(str(self.default))

    def validate(self, value):
        if not fullmatch(r"-?[0-9]{1,16}", value) or not (
                self.minimum <= int(value) <= self.maximum and
                (int(value)-self.minimum) % self.step == 0):
            raise _FieldError("Valor inválido em {label}.", self.label)


class ProgressBar(Slider):
    def __init__(self, key, label, **kwargs):
        super().__init__(key, label, enabled=False, **kwargs)

    def percent(self, value):
        return round(100 * (int(value) - self.minimum) / (self.maximum - self.minimum))


@dataclass(frozen=True, kw_only=True)
class ProgressRing(ProgressBar):
    """Indicador circular somente leitura, com rotação no modo indeterminado."""
    enabled: bool = data_field(default=False, init=False)
    size: int = 96
    thickness: int = 8
    gradient: tuple[str, str] | None = None
    show_percent: bool = True
    indeterminate: bool = False

    def __post_init__(self):
        super().__post_init__()
        if type(self.size) is not int or not 24 <= self.size <= 1024:
            raise ValueError("Diâmetro deve estar entre 24 e 1024")
        if type(self.thickness) is not int or not 1 <= self.thickness <= self.size // 4:
            raise ValueError("Espessura deve ser positiva e no máximo 1/4 do diâmetro")
        if self.gradient is not None and (
                not isinstance(self.gradient, tuple) or len(self.gradient) != 2 or
                not all(isinstance(c, str) and fullmatch(r"#[0-9a-fA-F]{6}", c)
                        for c in self.gradient)):
            raise ValueError("Gradiente exige duas cores #RRGGBB")

    @property
    def height(self):
        return self.size + 36

    def draw(self, drawing, cx, cy, diameter, theme, value, phase=0):
        from math import ceil, cos, sin, tau
        from .colors import mix

        width = self.thickness * diameter / self.size
        radius = (diameter - width) / 2

        def point(turn):
            return cx + radius * sin(tau * turn), cy - radius * cos(tau * turn)

        steps = max(64, ceil(diameter / 2))
        drawing.line((point(i / steps) for i in range(steps + 1)), theme.line, width)
        fraction = 0.28 if self.indeterminate else (
            (int(value) - self.minimum) / (self.maximum - self.minimum))
        if fraction:
            count = ceil(steps * fraction)
            points = [point(phase + fraction * i / count) for i in range(count + 1)]
            if self.gradient:
                for i in range(count):
                    color = mix(*self.gradient, i / max(1, count - 1))
                    drawing.line(points[i:i+2], color, width)
            else:
                drawing.line(points, theme.accent, width)
        if self.show_percent and not self.indeterminate:
            font = max(1, min(32, int((diameter - 2 * width) / 3.3)))
            drawing.text(cx, cy + font * 0.34, f"{self.percent(value)}%",
                         theme.ink, font, "middle")


class Switch(Field):
    def __init__(self, key, label, **kwargs):
        super().__init__(key, label, checkbox=True, **kwargs)


class TextArea(Field):
    height = 138


class RadioButton(Field):
    def __init__(self, key, label, options, **kwargs):
        if not options or len(set(options)) != len(options):
            raise ValueError("Informe opções distintas")
        super().__init__(key, label, tuple(options), **kwargs)

    @property
    def height(self):
        return 20 + 32 * len(self.options)


class Tabs(RadioButton):
    def __init__(self, key, label, options, *, content=None, **kwargs):
        super().__init__(key, label, options, **kwargs)
        items = dict(content or {})
        if not items.keys() <= set(self.options):
            raise ValueError("Conteúdo inválido para as abas")
        children = {}
        for option, group in tuple(items.items()):
            if isinstance(group, str):
                continue
            if isinstance(group, Field):
                group = (group,)
            if not isinstance(group, (list, tuple)) or any(
                    not isinstance(f, Field) or isinstance(f, Tabs) for f in group):
                raise ValueError("Use campos ou texto nas abas")
            children[option] = tuple(group)
            items[option] = ""
        object.__setattr__(self, "children", children)
        if children and not self.default:
            object.__setattr__(self, "default", self.options[0])
        object.__setattr__(self, "content", items)
        object.__setattr__(self, "_height", 58 + 21 * max(
            (len(v.splitlines()) for v in items.values()), default=0))

    @property
    def height(self):
        return self._height


class TreeView(RadioButton):
    """Caminhos hierárquicos separados por /."""
    def __init__(self, key, label, paths, **kwargs):
        nodes = {}
        for path in paths:
            parts = path.split("/")
            for i in range(len(parts)):
                nodes["/".join(parts[:i+1])] = None
        super().__init__(key, label, sorted(nodes, key=lambda p: p.split("/")), **kwargs)
        object.__setattr__(self, "branches", frozenset(
            path.rsplit("/", 1)[0] for path in nodes if "/" in path))

    def visible(self, collapsed):
        return tuple(path for path in self.options
                     if not any(path.startswith(parent + "/") for parent in collapsed))


class FilePicker(Field):
    """Lista somente arquivos regulares da pasta definida pela aplicação."""
    def __init__(self, key, label, directory, *, recursive=False, **kwargs):
        from pathlib import Path
        root = Path(directory)
        paths = root.rglob("*") if recursive else root.iterdir()
        files = sorted(p.relative_to(root).as_posix() for p in paths
                       if not p.is_symlink() and p.is_file() and p.resolve().is_relative_to(root.resolve()))
        if not files:
            raise ValueError("Pasta sem arquivos")
        super().__init__(key, label, tuple(files), **kwargs)
        object.__setattr__(self, "recursive", recursive)

    def entries(self, folder):
        """Recortes do catálogo inicial, sem abrir caminhos fornecidos pelo usuário."""
        result = {"../" if folder else ""}
        for path in self.options:
            if path.startswith(folder):
                head, slash, _ = path[len(folder):].partition("/")
                result.add(head + slash)
        return tuple(sorted(result, key=lambda entry: (entry != "../", entry != "", not entry.endswith("/"), entry)))


class ColorPicker(RadioButton):
    height = 58

    def __init__(self, key, label, options=("#1c71d8", "#26a269", "#e5a50a",
                                          "#c01c28", "#813d9c", "#241f31"), **kwargs):
        if not all(fullmatch("#[a-fA-F0-9]{6}", c) for c in options):
            raise ValueError("Cor inválida")
        super().__init__(key, label, options, **kwargs)


class DatePicker(Field):
    height = 248

    def __init__(self, key, label, **kwargs):
        from datetime import date
        kwargs.setdefault("default", date.today().isoformat())
        super().__init__(key, label, **kwargs)
        self.validate(self.default)

    def validate(self, value):
        from datetime import date
        try:
            if date.fromisoformat(value).isoformat() == value:
                return
        except ValueError:
            pass
        raise _FieldError("Data inválida")


Calendar = DatePicker


class ImageView(Field):
    """Miniatura RGB em formato PPM P3 ou PNG."""
    height = 180

    def __init__(self, key, label, path, *, border=None, **kwargs):
        from .picture import Picture
        picture = path if isinstance(path, Picture) else Picture(path, resolution=96)
        object.__setattr__(self, "picture", picture)
        super().__init__(key, label, enabled=False, border=border, **kwargs)

    @property
    def pixels(self):
        w, h = self.picture.width, self.picture.height
        scale = min(1, 96/max(w, h))
        rows = self.picture._rows(max(1, round(w*scale)), max(1, round(h*scale)), w, h)
        return tuple(tuple("#"+pixel[:3].hex() for pixel in row) for row in rows)

    def draw(self, drawing, x, y, w, h):
        self.picture.draw(drawing, x, y, w, h)


class VectorView(ImageView):
    """Desenho próprio com origem e dimensões do conteúdo."""
    def __init__(self, key, label, painter, *, border=None, **kwargs):
        object.__setattr__(self, "draw", painter)
        Field.__init__(self, key, label, enabled=False, border=border, **kwargs)


class SceneView(VectorView):
    """Cena vetorial com rotação opcional por arraste e teclado."""
    height = 278

    def __init__(self, key, label, scene, *, border=None, interactive=False, **kwargs):
        from .scene import Scene3D, DARK
        if not isinstance(scene, Scene3D):
            raise TypeError("Use Scene3D")
        object.__setattr__(self, "scene", scene)
        object.__setattr__(self, "interactive", bool(interactive))

        def paint(frame, x, y, w, h, angles=None):
            if w >= 80 and h >= 100:
                camera = scene if angles is None else scene._orbit(*angles)
                camera.paint(frame, DARK, x, y, w, h, None)

        super().__init__(key, label, paint, border=border, **kwargs)


class SlidesView(ImageView):
    """Apresentação interativa. Cada janela controla sua própria reprodução."""
    height = 278

    def __init__(self, key, label, slides, *, border=None, **kwargs):
        from .slides import Slides
        if not isinstance(slides, Slides) or not slides._pages:
            raise ValueError("Use Slides com pelo menos um slide")
        object.__setattr__(self, "slides", slides)
        Field.__init__(self, key, label, enabled=False, border=border, **kwargs)


def MenuBar(**groups):
    return tuple((label, tuple(actions)) for label, actions in groups.items())


def ContextMenu(*actions):
    return actions


@dataclass(frozen=True)
class Toast:
    message: str
    seconds: int = 3

    def __post_init__(self):
        if type(self.seconds) is not int or not 1 <= self.seconds <= 3600:
            raise ValueError("Duração inválida")


@dataclass(frozen=True)
class Action(Control):
    depth: int = data_field(default=0, kw_only=True)
    shortcut: str | None = data_field(default=None, kw_only=True)
    reversible: bool = data_field(default=False, kw_only=True)
    style: ButtonStyle | None = data_field(default=None, kw_only=True)
    label: str = data_field(
        metadata={"pymtiger.editor": ("Rótulo", "text", ())},
    )
    callback: Callable
    border: Border | None = data_field(default=None, kw_only=True)
    validate: bool = True
    icon: str | None = None
    effects: object = None

    def __post_init__(self):
        check_border(self.border)
        super().__post_init__()
        if type(self.depth) is not int or not 0 <= self.depth <= 8:
            raise ValueError("depth do botão deve ser um inteiro entre 0 e 8")
        if self.icon is not None:
            validate_icon(self.icon)
        if self.style is not None and not isinstance(self.style, ButtonStyle):
            raise TypeError("Use ButtonStyle")


class Button(Action):
    def __init__(self, label, callback=None, **kwargs):
        if callback is None:
            callback = lambda state, values: None
        super().__init__(label, callback, **kwargs)


class Link(Button):
    """Ação textual com o mesmo contrato de callback de Button."""
    def __init__(self, label, callback, **kwargs):
        kwargs.setdefault("cursor", "pointer")
        kwargs.setdefault("validate", False)
        super().__init__(label, callback, **kwargs)


@dataclass(frozen=True)
class DataTable:
    """Fontes com len podem oferecer rows_in_range(start, stop), fim exclusivo.

    O callback de row_action recebe (estado, campos, linha). Inclua uma
    chave estável na linha para distinguir registros com conteúdo igual.
    """

    columns: tuple[str, ...]
    rows: Callable
    page_size: int = 100
    row_action: Action | None = data_field(default=None, kw_only=True)
    paginate_desktop: bool = data_field(default=False, kw_only=True)

    @staticmethod
    def row_command(index, row):
        # Detecta alterações entre exibição e clique, inclusive reordenação.
        # Não é um mecanismo de autorização. A fonte deve filtrar por usuário.
        from hashlib import sha256
        from json import dumps
        payload = dumps(list(map(str, row)), ensure_ascii=True).encode("ascii")
        return f"row{index}-{sha256(payload).hexdigest()}"

    def row_label(self, session, index):
        return f"{session.translate(self.row_action.label)} · {session.translate('Linha')} {index + 1}"

    @staticmethod
    def read_range(rows, start, stop):
        from itertools import islice
        if hasattr(rows, "__len__"):
            stop = min(stop, len(rows))
            if start >= stop:
                return iter(())
            fetch = getattr(rows, "rows_in_range", None)
            if callable(fetch):
                return islice(fetch(start, stop), stop - start)
            if hasattr(rows, "__getitem__"):
                return (rows[i] for i in range(start, stop))
        return islice(rows, start, stop)

    def __post_init__(self):
        if type(self.page_size) is not int or self.page_size < 1:
            raise ValueError("Tamanho de página inválido")
        if self.row_action is not None:
            if not isinstance(self.row_action, Action):
                raise TypeError("Use Action em row_action")
            if self.row_action.shortcut or not self.columns:
                raise ValueError("Ação de linha exige colunas e não aceita atalho global")


@dataclass(frozen=True)
class PullToRefresh:
    on_refresh: Callable
    color: str = "#00A86B"
    threshold: int = 72
    animation_ms: int = 160

    def __post_init__(self):
        if not callable(self.on_refresh):
            raise TypeError("Informe uma função de atualização")
        if not isinstance(self.color, str) or not fullmatch("#[0-9a-fA-F]{6}", self.color):
            raise ValueError("Use cor #RRGGBB")
        if type(self.threshold) is not int or not 24 <= self.threshold <= 300:
            raise ValueError("Distância entre 24 e 300 dp")
        if type(self.animation_ms) is not int or not 0 <= self.animation_ms <= 2000:
            raise ValueError("Duração entre 0 e 2000 ms")


@dataclass(frozen=True)
class Page(Control):
    title: str
    fields: tuple[Field, ...] = ()
    actions: tuple[Action, ...] = ()
    table: DataTable | None = None
    summary: Callable | None = None
    layout: Grid | None = None
    icon: str | None = None
    menus: tuple = ()
    context: tuple[Action, ...] = ()
    refresh: PullToRefresh | None = data_field(default=None, kw_only=True)

    def pull_to_refresh(self, on_refresh, **options):
        """Retorna uma nova página com atualização por gesto no Android."""
        page = copy(self)
        object.__setattr__(page, "refresh", PullToRefresh(on_refresh, **options))
        return page

    def __post_init__(self):
        super().__post_init__()
        if self.refresh is not None and not isinstance(self.refresh, PullToRefresh):
            raise TypeError("Use PullToRefresh em refresh")
        if self.icon is not None:
            validate_icon(self.icon)
        if self.layout is not None:
            if self.fields or self.actions:
                raise ValueError("Declare campos e ações dentro do layout")
            items = tuple(self.layout.leaves())
            if len(set(map(id, items))) != len(items):
                raise ValueError("Componente repetido no layout")
            object.__setattr__(self, "fields", tuple(i for i in items if isinstance(i, Field)))
            object.__setattr__(self, "actions", tuple(i for i in items if isinstance(i, Action)))
        used = set()
        for action in self.actions:
            key = action.shortcut
            if key is not None:
                if not fullmatch(r"Ctrl\+[a-z]", key) or key[-1] in "acxvzydliufhk" or key in used:
                    raise ValueError("Atalho reservado, duplicado ou inválido")
                used.add(key)
        parents = {}
        fields = []
        for field in self.fields:
            fields.append(field)
            if isinstance(field, Tabs):
                for option, children in field.children.items():
                    fields.extend(children)
                    parents.update({child.key: (field, option) for child in children})
        object.__setattr__(self, "parents", parents)
        object.__setattr__(self, "fields", tuple(fields))
        if len({f.key for f in self.fields}) != len(self.fields):
            raise ValueError("Campos repetidos na página")


@dataclass(frozen=True)
class Dialog:
    title: str
    message: str
    buttons: tuple[str, ...] = ("Cancelar", "Confirmar")
    on_confirm: Callable | None = None
    icon: str = "question"
    border: Border | None = data_field(default=None, kw_only=True)

    def __post_init__(self):
        check_border(self.border)
        validate_icon(self.icon)
        if not isinstance(self.buttons, tuple) or len(self.buttons) not in (1, 2):
            raise ValueError("Use um ou dois botões")
        if any(not label.strip() for label in self.buttons):
            raise ValueError("Informe o texto dos botões")


    def color(self, theme):
        return {"error": theme.error, "success": theme.success,
                "warning": "#a65a00"}.get(self.icon, theme.accent)


class MessageBox(Dialog):
    def __init__(self, title, message, kind="info", *, border=None):
        if kind not in ("info", "warning", "error", "success"):
            raise ValueError("Tipo de mensagem inválido")
        super().__init__(title, message, ("OK",), icon=kind, border=border)


class Session:
    def __init__(self, app):
        self.app = app
        self._save_state = app.save if app.storage else None
        self.save_error = False
        self.dialog = None
        self._pending = None
        self.toast = ""
        self.toast_seconds = 3
        self.notifications = deque(maxlen=50)
        self._undo_states = deque(maxlen=30)
        self._redo_states = deque(maxlen=30)
        self._history = deque(maxlen=32)
        self._observers = []
        self._orders = {}
        self._language = "pt-BR"
        self._translations = {}
        self.state = deepcopy(app.initial)
        self._enabled = {}
        self._cursors = {}
        self._listeners = {}
        self.theme = app.theme
        self.offset = 0
        self.index = 0
        self.message = ""
        self.error = False
        self.reset()

    @property
    def page(self):
        return self.app.pages[self.index]

    @property
    def language(self):
        return self._language

    def set_language(self, language, translations=None):
        """Substitui o catálogo local da sessão sem modificar os componentes."""
        if not isinstance(language, str) or not fullmatch(
                r"[a-zA-Z]{2,8}(?:-[a-zA-Z0-9]{1,8})*", language):
            raise ValueError("Informe o idioma, por exemplo pt-BR")
        if translations is not None and not isinstance(translations, Mapping):
            raise TypeError("Use um mapeamento de textos")
        catalog = dict(translations) if translations is not None else {}
        if any(not isinstance(text, str) or not text.strip()
               for pair in catalog.items() for text in pair):
            raise ValueError("Os textos do catálogo não podem ser vazios")
        self._language, self._translations = language, catalog

    def translate(self, text):
        """Retorna a tradução exata ou o próprio texto quando não há entrada."""
        return self._translations.get(text, text)

    def on(self, widget, event, callback):
        listeners = self._listeners.setdefault((id(widget), event), [])
        listeners.append(callback)
        return lambda: listeners.remove(callback)

    def emit(self, widget, event, value=None):
        listeners = tuple(self._listeners.get((id(widget), event), ()))
        for callback in listeners:
            callback(self, widget, value)
        return bool(listeners)

    def set_enabled(self, control, enabled):
        """Use None para restaurar a regra declarada no controle."""
        if enabled is None:
            self._enabled.pop(id(control), None)
        else:
            self._enabled[id(control)] = bool(enabled)

    def is_enabled(self, control):
        rule = self._enabled.get(id(control), control.enabled)
        return bool(rule(self.state) if callable(rule) else rule)

    def set_cursor(self, control, cursor):
        if cursor is None:
            self._cursors.pop(id(control), None)
        elif cursor in CURSORS:
            self._cursors[id(control)] = cursor
        else:
            raise ValueError("Cursor inválido")

    def cursor_for(self, control):
        if isinstance(control, SlidesView):
            return "pointer"
        if not self.is_enabled(control):
            return "not-allowed"
        cursor = self._cursors.get(id(control), control.cursor)
        if cursor != "auto":
            return cursor
        if isinstance(control, (Slider, DatePicker)):
            return "pointer"
        if isinstance(control, Field) and not (control.options or control.checkbox):
            return "text"
        return "pointer"

    def reset(self):
        self.invalid_field = None
        self.offset = 0
        self.values = {}
        for f in self.page.fields:
            value = bool(f.default) if f.checkbox else str(f.default)
            if f.remember and f.key in self.state:
                saved = self.state[f.key]
                if isinstance(f, ProgressBar) and type(saved) is int:
                    saved = str(saved)
                if isinstance(saved, type(value)):
                    try:
                        f.validate(saved)
                    except ValueError:
                        pass
                    else:
                        value = saved
            self.values[f.key] = value

    @property
    def toolbar(self):
        return self._orders.get(self.index, tuple(range(len(self.page.actions))))

    def reorder(self, *indices):
        if (self.page.layout or any(type(i) is not int for i in indices)
                or sorted(indices) != list(range(len(self.page.actions)))):
            raise ValueError("Informe uma permutação da barra sem layout")
        self._orders[self.index] = indices

    def commands(self, query=""):
        query = query.casefold()
        return [(f"a{i}", self.page.actions[i]) for i in self.toolbar
                if self.is_enabled(self.page.actions[i])
                and query in self.translate(self.page.actions[i].label).casefold()]

    def notify(self, toast):
        self.toast = toast.message
        self.toast_seconds = toast.seconds
        self.notifications.append(toast.message)

    def observe_state(self, callback):
        """Observa commits da sessão. Retorna uma função para cancelar."""
        if not callable(callback):
            raise TypeError("Informe uma função")
        subscription = (callback,)
        self._observers.append(subscription)

        def cancel():
            self._observers[:] = [item for item in self._observers if item is not subscription]

        return cancel

    def _notify_state(self):
        for (callback,) in tuple(self._observers):
            try:
                callback(deepcopy(self.state))
            except Exception:
                import logging
                logging.getLogger(__name__).exception("Falha em observador de estado")

    def back(self):
        """Volta à última página habilitada sem confirmar diálogos."""
        if self.dialog:
            return False
        while self._history:
            index = self._history.pop()
            if index != self.index and self.is_enabled(self.app.pages[index]):
                self._select_page(index)
                return True
        return False

    def _select_page(self, index):
        self.toast = self.message = ""
        self.error = False
        self.index = index
        self.reset()
        self.emit(self.page, "select")

    def restore_action(self, redo=False):
        source, target = self._undo_states, self._redo_states
        if redo:
            source, target = target, source
        if self.dialog or not source:
            return False
        state = deepcopy(source[-1])
        if self._save_state:
            self._save_state(state)
        target.append(deepcopy(self.state))
        source.pop()
        self.state = state
        self.reset()
        self.message = self.toast = ""
        self.error = False
        self._notify_state()
        return True

    def _accept(self, state, result, reversible=False):
        if self._save_state and (not isinstance(result, Dialog) or isinstance(result, MessageBox)):
            try:
                self._save_state(state)
            except (TypeError, ValueError, OSError) as exc:
                self.save_error = True
                self.error = True
                self.message = f"Falha ao salvar dados: {exc}"
                return
        self.dialog = result if isinstance(result, Dialog) else None
        self.toast = ""
        if isinstance(result, Toast):
            self.notify(result)
        self.message = "" if self.dialog or self.toast else str(result or "")
        self.error = False
        if self.dialog and not isinstance(result, MessageBox):
            self._pending = state
        else:
            self._redo_states.clear()
            if reversible:
                self._undo_states.append(deepcopy(self.state))
            else:
                self._undo_states.clear()
            self.state = state
            self.reset()
            self._notify_state()

    def table_page(self):
        """Retorna linhas, total conhecido, indicação de próxima página e descrição."""
        table = self.page.table
        rows = table.rows(self.state)
        start, size = self.offset, table.page_size
        total = len(rows) if hasattr(rows, "__len__") else None
        if total is not None and start:
            last = max(0, total - 1) // size * size
            self.offset = start = min(start, last)
        batch = list(table.read_range(rows, start, start + size + 1))
        more = len(batch) > size
        end = start + min(size, len(batch))
        if total is None and not more and (batch or not start):
            total = end
        if not batch:
            description = self.translate("Nenhuma linha nesta página")
        else:
            template = ("Linhas {first} a {last}" if total is None
                        else "Linhas {first} a {last} de {total}")
            description = self.translate(template).replace("{first}", str(start + 1)).replace("{last}", str(end))
            if total is not None:
                description = description.replace("{total}", str(total))
        return batch[:size], total, more, description

    def submit(self, command, data):
        self.save_error = False
        if self.dialog:
            dialog = self.dialog
            if command not in {f"d{i}" for i in range(len(dialog.buttons))}:
                raise ValueError("Responda ao diálogo aberto")
            self.dialog = None
            state, self._pending = self._pending, None
            if command == "d0" and len(dialog.buttons) == 2:
                return
            if isinstance(dialog, MessageBox):
                return
            if dialog.on_confirm:
                try:
                    result = dialog.on_confirm(state, self.values.copy())
                except ValueError as exc:
                    self.dialog = MessageBox("Erro", str(exc), "error")
                    return
                self._accept(state, result)
            else:
                self._accept(state, "")
            return
        if command in ("prev", "next") and self.page.table:
            size = self.page.table.page_size
            if command == "next":
                from itertools import islice
                rows = self.page.table.rows(self.state)
                target = self.offset + size
                if hasattr(rows, "__len__"):
                    valid = target < len(rows)
                else:
                    valid = next(islice(rows, target, target + 1), None) is not None
                if not valid:
                    raise ValueError("Página inválida")
            for f in self.page.fields:
                if self.is_enabled(f):
                    value = data.get(f.key, False if f.checkbox else "")
                    try:
                        f.validate(value)
                    except ValueError:
                        continue
                    self.values[f.key] = value
            self.offset = max(0, self.offset + (size if command == "next" else -size))
            return
        self.toast = self.message = ""
        self.error = False
        self.invalid_field = None
        if command in {f"p{i}" for i in range(len(self.app.pages))}:
            if not self.is_enabled(self.app.pages[int(command[1:])]):
                raise ValueError("Aba desabilitada")
            index = int(command[1:])
            if index != self.index:
                self._history.append(self.index)
            self._select_page(index)
            return
        if command.startswith("row"):
            match = fullmatch(r"row([0-9]{1,19})-[0-9a-f]{64}", command)
            table = self.page.table
            if not match or not table or not table.row_action:
                raise ValueError("Ação de linha inválida")
            index = int(match[1])
            if not self.offset <= index < self.offset + table.page_size:
                raise ValueError("Linha fora da página atual")
            return self._submit_row(index, command, data)
        actions = {f"a{i}": a for i, a in enumerate(self.page.actions)}
        for i, (_, entries) in enumerate(self.page.menus):
            actions.update({f"m{i}_{j}": a for j, a in enumerate(entries)})
        actions.update({f"c{j}": a for j, a in enumerate(self.page.context)})
        if command not in actions:
            raise ValueError("Ação inválida")
        self._invoke(actions[command], data)

    def _submit_row(self, index, command, data):
        # No desktop o intervalo visível é determinado pela rolagem da janela.
        table = self.page.table
        if self.dialog or not self.is_enabled(table.row_action):
            raise ValueError("Ação de linha indisponível")
        self.save_error = False
        self.toast = self.message = ""
        self.error = False
        self.invalid_field = None
        rows = table.rows(self.state)
        item = next(table.read_range(rows, index, index + 1), None)
        row = tuple(item) if item is not None else None
        if row is None or table.row_command(index, row) != command:
            self.message = self.translate("A tabela mudou. Selecione a linha novamente.")
            self.error = True
            return
        self._invoke(table.row_action, data, row)

    def _invoke(self, action, data, row=None):
        if not self.is_enabled(action):
            raise ValueError("Ação desabilitada")
        incoming = self.values.copy()
        for f in self.page.fields:
            if self.is_enabled(f):
                raw = data.get(f.key, "")
                incoming[f.key] = (raw is True if f.checkbox else
                                   str(raw).replace("\r\n", "\n") if isinstance(f, TextArea)
                                   else str(raw).strip())
        try:
            for field in self.page.fields:
                if not self.is_enabled(field):
                    continue
                value = incoming[field.key]
                parent = self.page.parents.get(field.key)
                active = not parent or incoming[parent[0].key] == parent[1]
                if action.validate and active and field.required and not value:
                    raise _FieldError("Preencha {label}.", field.label)
                field.validate(value)
        except _FieldError as exc:
            self.invalid_field = field.key
            self.message = exc.translated(self.translate)
            self.error = True
            return
        except ValueError as exc:
            self.invalid_field = field.key
            self.message = str(exc)
            self.error = True
            return
        try:
            self.values = incoming
            state = deepcopy(self.state)
            args = () if row is None else (deepcopy(row),)
            message = action.callback(state, self.values.copy(), *args)
        except ValueError as exc:
            self.message = str(exc)
            self.error = True
            return
        self._accept(state, message, action.reversible)
        self.emit(action, "submit", self.message)


class App:
    def __init__(self, title, *pages, initial=None, theme=Theme(), setup=None,
                 hover_ms=120, hover_curve="ease-out", sidebar=False, custom_titlebar=True, icon="pymtiger",
                 storage=None, pixel_font=False, page_ms=160, effects=None,
                 titlebar=None, statusbar=None, bottom_nav=False):
        if bottom_nav and sidebar:
            raise ValueError("Escolha bottom_nav ou sidebar para a navegação")
        self.bottom_nav = bool(bottom_nav and len(pages) > 1)
        for bar in (titlebar, statusbar):
            if bar is not None and not isinstance(bar, Bar):
                raise TypeError("Use Bar")
        self.titlebar = titlebar
        self.statusbar = statusbar
        self.effects = effects
        if type(page_ms) is not int or page_ms < 0:
            raise ValueError("page_ms deve ser inteiro não negativo")
        self.page_ms = page_ms
        self.pixel_font = pixel_font
        from pathlib import Path
        self.storage = Path(storage) if storage else None
        validate_icon(icon)
        self.icon = icon
        self.sidebar = sidebar
        self.custom_titlebar = custom_titlebar
        if hover_curve not in CURVES:
            raise ValueError("hover_curve deve ser uma de " + ", ".join(CURVES))
        self.hover_curve = hover_curve
        if type(hover_ms) is not int or hover_ms < 0:
            raise ValueError("hover_ms deve ser um inteiro não negativo")
        self.hover_ms = hover_ms
        if not pages:
            raise ValueError("Informe pelo menos uma página")
        self.title = title
        self.pages = pages
        self.initial = initial or {}
        self.theme = theme
        self.setup = setup

    def save(self, state):
        import json
        from tempfile import NamedTemporaryFile
        payload = json.dumps(state, ensure_ascii=False, allow_nan=False)
        from pathlib import Path
        with NamedTemporaryFile("w", encoding="utf8", dir=self.storage.parent, delete=False) as tmp:
            path = Path(tmp.name)
        try:
            path.write_text(payload, encoding="utf8")
            path.replace(self.storage)
        finally:
            path.unlink(missing_ok=True)

    def session(self, *, user_state=None, user=None):
        import json
        session = Session(self)
        if user_state is not None:
            if self.storage or not isinstance(user, str) or not user.strip():
                raise ValueError("Persistência por conta exige uma identidade e banco exclusivo.")
            user_state.bind(session, user)
        if self.storage and self.storage.exists():
            session.state = json.loads(self.storage.read_text(encoding="utf8"))
            session.reset()
        if self.setup:
            self.setup(session)
        return session

    def wsgi(self, *, max_sessions=256, idle_timeout=3600, require_user=False, user_db=None,
             accounts=None, rotate_after=900, session_db=None):
        from .web import Web
        return Web(self, max_sessions=max_sessions, idle_timeout=idle_timeout,
                   require_user=require_user, user_db=user_db, accounts=accounts,
                   rotate_after=rotate_after, session_db=session_db)

    def open_window(self):
        """Inicia uma sessão desktop independente."""
        import sys
        if sys.platform == "win32":
            from threading import Thread
            worker = Thread(target=self.run, daemon=False)
        else:
            from multiprocessing import get_context
            worker = get_context("spawn").Process(target=self.run)
        worker.start()
        return worker

    def run(self, target="desktop", *, port=8000):
        if target == "desktop":
            from .native_ui import run
            return run(self)
        if target == "wayland-direct":
            from .native_ui import Window
            from .wayland_direct import show
            return show(Window(self))
        if target == "wayland":
            from .native_ui import Window
            from .wayland import show
            return show(Window(self))
        if target != "web":
            raise ValueError("Use desktop, wayland-direct, wayland ou web")
        from wsgiref.simple_server import make_server
        with make_server("127.0.0.1", port, self.wsgi()) as server:
            print(f"http://127.0.0.1:{server.server_port}/", flush=True)
            server.serve_forever()
