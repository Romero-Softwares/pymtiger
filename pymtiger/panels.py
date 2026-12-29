"""Geometria compartilhada entre pintura e interação dos campos."""
from calendar import monthrange
from datetime import date, timedelta
from time import monotonic
from .ui import ImageView, ProgressRing, SceneView, SlidesView
from .ui import ColorPicker, DatePicker, ProgressBar, RadioButton, Slider, Switch, Tabs, TextArea, TreeView


def cells(field, value, width, collapsed=()):
    if isinstance(field, DatePicker):
        current = date.fromisoformat(value)
        offset, count = monthrange(current.year, current.month)
        yield "prev", 0, 0, 36, 32, "‹"
        yield "next", width-36, 0, 36, 32, "›"
        for day in range(1, count+1):
            row, col = divmod(offset + day-1, 7)
            yield current.replace(day=day).isoformat(), col*width//7, 54+28*row, width//7, 28, str(day)
    elif isinstance(field, (ColorPicker, Tabs)):
        for i, option in enumerate(field.options):
            yield option, i*width//len(field.options), 0, width//len(field.options), 38, option
    elif isinstance(field, RadioButton):
        options = field.visible(collapsed) if isinstance(field, TreeView) else field.options
        for i, option in enumerate(options):
            indent = min(width//2, option.count("/")*18) if isinstance(field, TreeView) else 0
            yield option, indent, 32*i, width-indent, 32, option.split("/")[-1] if indent else option


def tree_step(field, value, key, collapsed):
    """Navega pelos nós visíveis e mantém os ramos internos recolhidos."""
    nodes = field.visible(collapsed)
    if key == "Home":
        return nodes[0]
    if key == "End":
        return nodes[-1]
    if value not in nodes:
        return nodes[-1] if key in ("Up", "Left") else nodes[0]
    if key == "Left":
        if value in field.branches and value not in collapsed:
            collapsed.add(value)
        elif "/" in value:
            return value.rsplit("/", 1)[0]
    elif key == "Right":
        if value in collapsed:
            collapsed.remove(value)
        elif value in field.branches:
            # A ordem hierárquica coloca o primeiro filho logo após o pai.
            return nodes[nodes.index(value) + 1]
    elif key in ("Up", "Down"):
        step = 1 if key == "Down" else -1
        return nodes[(nodes.index(value) + step) % len(nodes)]
    return value


def date_step(value, key):
    current = date.fromisoformat(value)
    try:
        if key in ("prev", "next"):
            year, month = divmod(current.year*12 + current.month-1 + (1 if key == "next" else -1), 12)
            return date(year, month+1, min(current.day, monthrange(year, month+1)[1])).isoformat()
        return (current + timedelta(days={"Left": -1, "Right": 1, "Up": -7, "Down": 7}[key])).isoformat()
    except (OverflowError, ValueError):
        return value


def choose(field, value, width, x, y, collapsed=()):
    if isinstance(field, Slider):
        fraction = min(1, max(0, (x-14)/max(1, width-28)))
        return str(field.minimum + round(fraction*(field.maximum-field.minimum)/field.step)*field.step)
    for option, a, b, w, h, _ in cells(field, value, width, collapsed):
        if a <= x < a+w and b <= y < b+h:
            if isinstance(field, DatePicker) and option in ("prev", "next"):
                return date_step(value, option)
            return option
    return value


def paint(view, key, field, label, x, y, w, fit):
    s, d = view.session, view.frame
    t, value = s.theme, s.values[field.key]
    active = view.search is None and key in (view.focus, view.hover) and view.enabled(key)
    if not field.checkbox:
        if isinstance(field, ProgressBar) and not isinstance(field, ProgressRing):
            label += f" · {field.percent(value)}%"
        elif isinstance(field, Slider) and not isinstance(field, ProgressBar):
            label += " · " + value
        if field.show_label:
            d.text(x, y+11, fit(label, w, 14), field.appearance.label_color or t.muted)
        y += field.label_height
    h = field.box_height
    collapsed = view.collapsed.get(id(field), ())
    if isinstance(field, TreeView):
        h = 32 * len(field.visible(collapsed))
    view.boxes[key] = x, y, w, 38 if isinstance(field, Tabs) else h
    border = view.control_border(key)
    radius = view.field_surface(key, x, y, w, h, border)
    if isinstance(field, SlidesView) and not hasattr(d, "dynamic_start"):
        # O foco muda o preenchimento e a borda, mas preserva o fundo e a sombra.
        d.dynamic_start = len(d.commands)
        d.static_pixels = view.static_pixels
    fill = field.appearance.background or (t.hover if active else t.surface)
    if not view.enabled(key):
        fill = t.disabled
    d.rect(x, y, w, h, fill, radius,
           None if border else t.accent if active else t.line, 2 if active else 1)
    if isinstance(field, ProgressRing):
        phase = 0
        if field.indeterminate and not view.reduce_motion:
            d.animated_ring = True
            phase = (monotonic() - view.effect_start) % 1
        field.draw(d, x+w/2, y+h/2, max(1, min(field.size, w-16)), t, value, phase)
    elif isinstance(field, SlidesView):
        from .slide_window import paint_embedded
        paint_embedded(view, field, x+4, y+4, w-8, h-8)
    elif isinstance(field, SceneView) and field.interactive:
        if not hasattr(d, "scene_start"):
            d.scene_start = len(d.commands)
        field.draw(d, x+4, y+4, w-8, h-8, view.scene_angles.get(id(field)))
    elif isinstance(field, ImageView):
        field.draw(d, x+4, y+4, w-8, h-8)
    elif isinstance(field, Switch):
        size = field.appearance.font_size or 15
        d.rect(x+10, y+h//2-12, 44, 24, t.accent if value else t.muted, 12)
        d.circle(x+(42 if value else 22), y+h//2, 9, "#ffffff")
        d.text(x+64, y+h//2+size//3, fit(label, w-72, size), field.appearance.color or t.ink, size)
    elif isinstance(field, Slider):
        length = max(1, w-28)
        amount = round(length*(int(value)-field.minimum)/(field.maximum-field.minimum))
        accent = field.appearance.color or t.accent
        d.rect(x+14, y+h//2-3, length, 6, t.line, 3)
        if amount:
            d.rect(x+14, y+h//2-3, amount, 6, accent, 3)
        if view.enabled(key):
            d.circle(x+14+amount, y+h//2, 9, accent)
    elif isinstance(field, TextArea):
        view.paint_input(key, field, value, x, y, w, h)
    else:
        if isinstance(field, DatePicker):
            d.text(x+w//2, y+21, value[:7], t.ink, 15, "middle")
            weekdays = ("Segunda-feira", "Terça-feira", "Quarta-feira", "Quinta-feira",
                        "Sexta-feira", "Sábado", "Domingo")
            for i, day in enumerate(weekdays):
                d.text(x+(2*i+1)*w//14, y+47, s.translate(day)[0], t.muted, 12, "middle")
        if isinstance(field, Tabs):
            for i, line in enumerate(field.content.get(value, "").splitlines()):
                d.text(x+10, y+54+i*21, fit(line, w-20, 14), t.ink)
        for option, a, b, width, height, text in cells(field, value, w, collapsed):
            left, top = x+a, y+b
            selected = option == value
            if isinstance(field, ColorPicker):
                d.rect(left+4, top+4, max(1, width-8), 30, option, 7)
                if selected:
                    d.icon(left+width//2-9, top+10, "check", "#ffffff", 18)
            elif isinstance(field, (Tabs, DatePicker)):
                if selected:
                    d.rect(left+2, top+2, max(1, width-4), height-4, t.accent, 7)
                d.text(left+width//2, top+height//2+5, fit(text, width-4, 14),
                       "#ffffff" if selected else t.ink, 14, "middle")
            elif isinstance(field, TreeView) and option in field.branches:
                ink = t.accent if selected else t.ink
                d.text(left+16, top+21, "+" if option in collapsed else "-", ink, 15, "middle")
                d.text(left+32, top+21, fit(text, width-40, 14), ink)
            else:
                d.circle(left+16, top+16, 9, t.accent if selected else t.line)
                d.circle(left+16, top+16, 4 if selected else 7, t.surface)
                d.text(left+32, top+21, fit(text, width-40, 14), t.ink)
    d.border(x, y, w, h, border)
    return y+h+13
