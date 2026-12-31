"""Controles da PyMTiger para superfícies nativas."""
import sys
from functools import lru_cache
from .ui import Field, Label, Link, Widget, Slider, Switch, RadioButton, TextArea, DatePicker, Tooltip
from .editing import Editor, boundaries
from . import panels
from .ui import Bar, Button, DisplayText, ImageView, SceneView, SlidesView, TreeView, FilePicker
from time import monotonic

from .drawing import Drawing
from .colors import mix
from .borders import Border
from .process import fit as _fit
from .svg import render

_cached_fit = lru_cache(maxsize=2048)(_fit)


def fit(value, width, size):
    text = str(value)
    if sys.platform == "win32" and len(text) <= 256:
        from .win32_ui import fit_text
        try:
            return fit_text(text, width, size)
        except OSError:
            pass
    return (_cached_fit if len(text) <= 256 else _fit)(text, max(1, width), size)


def draw_title(drawing, item, text, theme, left, top, width):
    family, fallback, weight = item.font
    available = width - item.depth - 4
    if available < item.size:
        return
    if sys.platform == "win32":
        from .win32_ui import fit_text
        try:
            text = fit_text(str(text), available, item.size, weight, family)
        except OSError:
            text = _fit(text, available, item.size)
    else:
        text = _fit(text, available, item.size)
    anchor, delta = {"left": ("start", 0), "center": ("middle", available // 2),
                     "right": ("end", available)}[item.align]
    baseline = top + 2 + item.size * 11 // 10
    for offset, color in item.layers(theme):
        drawing.add("text", left + 2 + delta + offset, baseline + offset, text,
                    color, item.size, anchor, weight, family, fallback)


def dialog_lines(message, width, fit_text):
    from unicodedata import normalize
    for paragraph in normalize("NFC", message).split("\n"):
        rest = paragraph.expandtabs()
        while rest:
            from .editing import boundaries
            sample = rest[:128]
            if len(rest) > 128:
                stop = boundaries(rest[:129])[-2]
                sample = rest[:stop or boundaries(rest)[1]]
            fitted = fit_text(sample, width, 15)
            if fitted == rest:
                break
            count = len(sample) if fitted == sample else max(1, len(fitted)-1)
            stops = boundaries(sample)
            count = max((stop for stop in stops if 0 < stop <= count), default=stops[1])
            space = rest.rfind(" ", 1, count+1)
            end = space if space > 0 else count
            yield rest[:end]
            rest = rest[end:].lstrip()
        yield rest


class Window(Editor):
    width, height = 840, 660
    menu_button = Widget()
    menu_key = ("menu", 0)
    @property
    def background(self):
        return self.session.theme.background

    def __init__(self, app):
        from . import pixel_font
        self.fit = pixel_font.fit if app.pixel_font else fit
        self.session = app.session()
        self.decks = {}
        self.slide_origin = None
        self.scene_angles = {}
        self.init_editor()
        self.search = None
        self.text_drag = None
        self.collapsed = {}
        self.folder = ""
        self.option_index = 0
        self.static_pixels = {}
        self._background_key = None
        self.effect_start = monotonic()
        self.reduce_motion = False
        self.page_start = None
        self.popup = None
        self.palette = None
        self.notice_mode = False
        self.selection = 0
        self.hidden_tip = None
        self.toast_until = None
        self.menu_control = Widget()
        self.pager = (Button("Anterior"), Button("Próxima"))
        self.dialog_buttons = (Widget(), Widget())
        self.dialog_scroll = 0
        self.active_dialog = None
        self._search_return = None
        self.titlebar = self.maximized = False
        self.window_buttons = [Widget() for _ in range(3)]
        self.window_command = None
        self.full = None
        self._hwnd = None
        self.focus = self.pressed = self.open = None
        self.revealed_password = None
        self._prefix = ""
        self._prefix_until = 0.0
        self.hover = self.mouse_position = None
        self.scroll = self.cursor = 0
        self.scroll_grab = None
        self.menu = False
        self.first_page = 0
        self.refresh()

    @property
    def svg(self):
        return render(self.frame, "DejaVu Sans").encode()

    def viewport(self, width, height):
        return 0, 0, width, height

    def fullscreen(self):
        """Alterna tela cheia na janela Win32 aberta. Esc restaura a janela."""
        if not self._hwnd:
            raise RuntimeError("Tela cheia requer uma janela Win32 aberta.")
        from .win32_ui import toggle_fullscreen
        toggle_fullscreen(self)
        self.refresh()

    def clear_frame(self):
        """Substitui a interface por desenho próprio até o próximo refresh."""
        self._controls_hidden = True
        self.boxes.clear()
        self.hover = self.pressed = self.text_drag = self.scroll_grab = None
        self.open = self.popup = self.palette = self.search = None
        self.menu = False
        self.set_focus(None)
        self.frame.commands.clear()

    def resize(self, width, height):
        self.width, self.height = width, height
        self.scroll_grab = None
        self.menu = False
        self.pressed = None
        self.refresh()

    def control(self, key):
        kind, i = key
        if kind == "r":
            return self.session.page.table.row_action
        if kind == "d":
            return self.dialog_buttons[i]
        s = self.session
        if kind == "pager":
            return self.pager[i]
        if kind == "bar":
            return self.menu_control
        if kind == "entry":
            return self.popup[1][i] if self.popup else self.menu_control
        if kind == "window":
            return self.window_buttons[i]
        if kind == "menu":
            return self.menu_button
        if kind == "o":
            return s.page.fields[self.open] if self.open is not None else self.menu_control
        return {"p": s.app.pages, "f": s.page.fields, "a": s.page.actions}[kind][i]

    def enabled(self, key):
        control = self.control(key)
        return (isinstance(control, SlidesView) or
                isinstance(control, SceneView) and control.interactive or
                self.session.is_enabled(control))

    def set_enabled(self, control, enabled):
        self.session.set_enabled(control, enabled)
        self.refresh()

    def set_cursor(self, control, cursor):
        self.session.set_cursor(control, cursor)

    @property
    def mouse_cursor(self):
        return self.session.cursor_for(self.control(self.hover)) if self.hover else "default"

    def hit_test(self, x, y):
        if 0 <= x < self.width and 0 <= y < self.height:
            return next((k for k, (a, b, w, h) in reversed(self.boxes.items())
                         if (not self.session.dialog or k[0] == "d")
                         and (not self.popup or k[0] in ("entry", "bar"))
                         and (not self.menu or k[0] in ("p", "menu", "window"))
                         and (y >= self.header or k[0] in ("menu", "o", "window", "d"))
                         and (y < self.bottom or k[0] in ("o", "d", "entry", "p"))
                         and a <= x < a+w and b <= y < b+h), None)

    def draw_bar(self, bar, top, height):
        t, d = self.session.theme, self.frame
        if bar.depth:
            light, start, end, shade = bar.relief(t)
            d.gradient(0, top, max(1, self.width), height, start, end, steps=None)
            d.rect(0, top, self.width, 1, light)
            d.rect(0, top+height-1, self.width, 1, shade)
        else:
            d.rect(0, top, self.width, height, bar.fill or t.surface)
            d.rect(0, top if top else height-1, self.width, 1, bar.line or t.line)

    def draw_sections(self, bar, texts, left, right, top, height, size):
        t = self.session.theme
        width = right - left
        if width < 24:
            return
        texts = texts[:max(1, width // 88)]
        for i, text in enumerate(texts):
            a = left + i * width // len(texts)
            b = left + (i + 1) * width // len(texts)
            if i:
                self.frame.rect(a, top + 7, 1, height - 14, bar.line or t.line)
                if bar.depth:
                    self.frame.rect(a+1, top + 7, 1, height - 14, bar.relief(t)[0])
            self.frame.text((a+b)//2, top + height//2 + size//3,
                            self.fit(text, b-a-16, size), bar.ink or t.ink, size, "middle")

    def draw_window_buttons(self):
        d, t = self.frame, self.session.theme
        for i in range(3):
            key = ("window", i)
            x = self.width - 26 - (2 - i) * 36
            self.boxes[key] = x - 16, 12, 32, 32
            active = self.hover == key
            fill = t.highlight if active else t.background
            ink = t.ink
            if active and (i == 2 or self.pressed == key):
                fill, ink = ("#c01c28" if i == 2 else t.accent), "#ffffff"
            if self.focus == key:
                d.circle(x, 28, 16, t.accent)
            d.circle(x, 28, 14, fill)
            if i == 0:
                d.line([(x-5, 32), (x+5, 32)], ink, 2)
            elif i == 1:
                if self.maximized:
                    d.rect(x-3, 22, 9, 9, fill, 2, ink, 2)
                    d.rect(x-6, 25, 9, 9, fill, 2, ink, 2)
                else:
                    d.rect(x-5, 23, 10, 10, fill, 2, ink, 2)
            else:
                d.icon(x-10, 18, "close", ink)

    def draw_navigation(self):
        fit = self.fit
        s, d = self.session, self.frame
        t, pages = s.theme, s.app.pages
        self.draw_bar(s.app.titlebar or Bar(""), 0, 56)
        compact = not self.rail and len(pages) > 1 and not s.app.bottom_nav
        if compact:
            self.boxes[self.menu_key] = 10, 9, 38, 38
            active = self.menu or self.hover == self.menu_key
            focused = self.focus == self.menu_key
            d.rect(10, 9, 38, 38, t.highlight if active else t.surface,
                   10, t.accent if focused else t.line, 2 if focused else 1)
            d.icon(19, 18, "close" if self.menu else "menu", t.ink)
        left = 58 if compact else 14
        d.rect(left, 12, 32, 32, t.accent, 9)
        d.icon(left+4, 16, s.app.icon, "#ffffff", 24)
        center = self.width // 2
        available = self.width - 108
        if self.titlebar:
            self.draw_window_buttons()
            center = min(center, self.width - 164)
            available = 2 * min(center - 54, self.width - 122 - center)
        available = min(available, 2 * (center - left - 40))
        if s.app.titlebar:
            self.draw_sections(s.app.titlebar, [s.app.title] + s.app.titlebar.texts(s.state),
                               left+40, self.width-(120 if self.titlebar else 8), 0, 56, 16)
        elif available >= 24:
            d.text(center, 34, fit(s.app.title, available, 17), t.ink, 17, "middle")
        if not self.rail and not self.menu:
            return
        width = self.rail or max(1, min(268, self.width - 16))
        left = 0 if self.rail else 8
        height = min(self.capacity, len(pages)) * 44 + 16
        if self.rail:
            d.rect(0, 56, width, self.height - 56, t.surface)
            d.rect(width - 1, 56, 1, self.height - 56, t.line)
        else:
            d.shadow(left, 64, width, height, "#000000", 0.18, radius=14, blur=5)
            d.rect(left, 60, width, height, t.surface, 14, t.line)
        start = self.first_page if self.menu else 0
        for n, item in enumerate(pages[start:start + self.capacity]):
            i = start + n
            key = ("p", i)
            x, y, w = left + 8, 68 + 44 * n, max(1, width - 16)
            self.boxes[key] = x, y, w, 38
            selected = s.index == i
            enabled = self.enabled(key)
            color = t.muted if not enabled else t.accent if selected else t.ink
            fill = t.hover if enabled and self.hover == key else t.highlight if selected else t.surface
            d.rect(x, y, w, 38, fill, 9, t.accent if self.focus == key else fill, 2)
            offset = 12
            if item.icon:
                d.icon(x + 10, y + 9, item.icon, color)
                offset = 38
            d.text(x + offset, y + 24, fit(s.translate(item.title), w - offset - 10, 15), color, 15)

    def draw_bottom_nav(self):
        s, d = self.session, self.frame
        t, pages = s.theme, s.app.pages
        d.rect(0, self.bottom, self.width, 62, t.surface)
        d.rect(0, self.bottom, self.width, 1, t.line)
        for i, page in enumerate(pages):
            left = i * self.width // len(pages)
            width = (i+1) * self.width // len(pages) - left
            key = ("p", i)
            self.boxes[key] = left, self.bottom, width, 62
            selected = s.index == i
            fill = t.accent if selected else t.hover if key == self.hover else t.surface
            color = t.muted if not self.enabled(key) else "#ffffff" if selected else t.ink
            d.rect(left+3, self.bottom+5, max(1, width-6), 52, fill, 10,
                   t.ink if key == self.focus else fill, 2)
            center = left + width//2
            icon = page.icon if width >= 32 else None
            if icon:
                d.icon(center-10, self.bottom+9, icon, color)
            d.text(center, self.bottom+(48 if icon else 36),
                   self.fit(s.translate(page.title), max(1, width-12), 14), color, 14, "middle")

    def _field_width(self, text, size, weight=400):
        if self.frame.pixel_font:
            from .pixel_font import measure
            return measure(text, size)
        if sys.platform == "win32":
            from .win32_ui import measure
            try:
                return measure(text, size, weight)
            except OSError:
                pass
        from unicodedata import east_asian_width
        return round(sum(size * (1.1 if c in "MW@%&" or east_asian_width(c) in ("W", "F")
                                 else .78) for c in text))

    password_fields = ()

    def _input_text(self, field, value):
        if field.key in self.password_fields and self.revealed_password is not field:
            return "•" * len(value)
        return value

    def paint_input(self, key, field, value, x, y, w, h):
        s, d, style = self.session, self.frame, field.appearance
        if field.key in self.password_fields:
            if self.revealed_password is field and (self.focus != key or not self.enabled(key)):
                self.revealed_password = None
            value = self._input_text(field, value)
            if w >= 48:
                cx, cy = x+w-16, y+h//2
                color = s.theme.accent if self.enabled(key) else s.theme.muted
                d.icon(cx-10, cy-10, "eye", color, 20)
                if self.revealed_password is field:
                    d.line([(cx-8, cy-8), (cx+8, cy+8)], color, 2)
                w -= 28
        area = isinstance(field, TextArea)
        size = min(style.font_size or (15 if area else 16), max(1, h-6))
        pad = style.padding if style.padding is not None else (10 if area else 12)
        pad = min(pad, w//3)
        step = size + 6
        rows = max(1, (h-6)//step) if area else 1
        baseline = y + (min(step, h-3) if area else (h+size)//2-2)
        left, right = x+pad, x+w-pad
        hint = style.hint_color or s.theme.muted
        for text, first in ((field.prefix, True), (field.suffix, False)):
            if not text:
                continue
            limit = max(0, (right-left-8)//2)
            text = self.fit(s.translate(text), limit, size)
            width = self._field_width(text, size)
            if width > limit or not text:
                continue
            d.text(left if first else right-width, baseline, text, hint, size, weight=400)
            if first:
                left += width+6
            else:
                right -= width+6
        width = max(1, right-left)
        focused = self.focus == key
        start, lines = 0, [value]
        if area:
            start, lines = self.area_lines(key, value, width, size, rows, raw=True)
            self.area_start[key] = start
        offsets = self.line_offsets(key, value) if focused and area else (0,)
        origins = []
        self.input_geometry[key] = origins, size, step, rows, baseline-size-y
        ink = style.color or s.theme.ink
        for i, line in enumerate(lines):
            top = baseline + i*step
            dx = 0
            if style.align in ("center", "right"):
                dx = max(0, width-2-self._field_width(line, size))
                if style.align == "center":
                    dx //= 2
            origins.append(left+dx-x)
            if not value and field.placeholder and not (focused and getattr(self, "preedit", "")):
                text = self.fit(s.translate(field.placeholder), width, size)
                gap = max(0, width-self._field_width(text, size))
                shift = gap if style.align == "right" else gap//2 if style.align == "center" else 0
                d.text(left+shift, top, text, hint, size, weight=400)
            if focused:
                self.draw_editor_line(key, line, offsets[start+i], left+dx, top, width-dx, size, ink)
            elif line:
                d.text(left+dx, top, self.fit(line, width-dx, size), ink, size, weight=400)

    def draw_editor_line(self, key, line, offset, x, y, width, size, ink):
        # As posições são do texto original, sem inserir símbolos de seleção.
        d = self.frame
        pos = self.cursor - offset
        active = 0 <= pos <= len(line)
        selected = self.anchor is not None and self.anchor != self.cursor
        if active and not selected and not self.search and getattr(self, "preedit", ""):
            line = line[:pos] + self.preedit + line[pos:]
            pos += len(self.preedit)
        stops = boundaries(line)
        width = max(1, width - 2)
        start = 0
        if active and self.text_drag:
            start = min(pos, self._previous_offsets.get((key, offset), 0))
        if active and self._field_width(line[start:pos], size) > width:
            lo, hi = 0, len(stops)-1
            while lo < hi:
                mid = (lo + hi) // 2
                if self._field_width(line[stops[mid]:pos], size) <= width:
                    hi = mid
                else:
                    lo = mid + 1
            start = stops[lo]
        if start:
            self.visible_offsets[key, offset] = start
        lo, hi = 0, len(stops)
        while lo + 1 < hi:
            mid = (lo + hi) // 2
            if self._field_width(line[start:stops[mid]], size) <= width:
                lo = mid
            else:
                hi = mid
        end = stops[lo]
        visible = line[start:end]
        if selected:
            a, b = sorted((self.anchor - offset, pos))
            left, right = max(start, a), min(end, b)
            newline = end == len(line) and a <= end < b
            if left < right or newline:
                dx = self._field_width(line[start:left], size)
                extent = self._field_width(line[start:right], size)
                if newline:
                    extent = min(width + 2, extent + 6)
                style = self.control(key).appearance
                d.rect(x + dx, y - size, max(2, extent - dx), size + 5, style.selection or "#1559bf")
                if left > start:
                    d.text(x, y, line[start:left], ink, size, weight=400)
                d.text(x + dx, y, line[left:right], style.selection_text or "#ffffff", size, weight=400)
                if right < end:
                    d.text(x + extent, y, line[right:end], ink, size, weight=400)
                return
        d.text(x, y, visible, ink, size, weight=400)
        if active and not selected and not self.search:
            d.rect(x + self._field_width(line[start:pos], size), y-size, 2, size+4, ink)

    def text_position(self, key, x, y):
        field = self.control(key)
        value = self._input_text(field, self.session.values[field.key])
        origins, size, step, rows, top = self.input_geometry[key]
        box_x, box_y, _, _ = self.boxes[key]
        top += box_y
        offset, left = 0, box_x + origins[0]
        if isinstance(self.control(key), TextArea):
            offsets = self.line_offsets(key, value)
            start = (self.text_drag[2] if self.text_drag and self.text_drag[0] == key
                     else self.area_start.get(key, 0))
            row = min(len(offsets)-1, start + max(0, min(rows-1, (y-top)//step)))
            left = box_x + origins[min(len(origins)-1, row-start)]
            offset = offsets[row]
            end = offsets[row+1]-1 if row+1 < len(offsets) else len(value)
            value = value[offset:end]
        available = x-left
        hidden = self.visible_offsets.get((key, offset), 0)
        if hidden:
            if x < left:
                return offset + boundaries(value[:hidden])[-2]
            offset += hidden
            value = value[hidden:]
        stops = boundaries(value)
        lo, hi = 0, len(stops)
        while lo + 1 < hi:
            mid = (lo + hi) // 2
            right = self._field_width(value[:stops[mid]], size)
            left_edge = self._field_width(value[:stops[mid-1]], size)
            if 2 * available >= left_edge + right:
                lo = mid
            else:
                hi = mid
        return offset + stops[lo]

    def rotate_scene(self, field, dx, dy):
        scene = field.scene
        yaw, pitch = self.scene_angles.get(id(field), (scene.yaw, scene.pitch))
        self.scene_angles[id(field)] = (yaw + dx) % 360, max(-89, min(89, pitch + dy))

    def mouse_move(self, x, y):
        previous = self.mouse_position
        self.mouse_position = (x, y)
        if self.scroll_grab is not None:
            travel = self.bottom - self.header - self.thumb_height
            if travel > 0:
                target = round((y-self.header-self.scroll_grab)*self.limit/travel)
                self.wheel(target-self.scroll)
            return True
        hit = self.hit_test(x, y)
        if previous and self.pressed and self.pressed[0] == "f":
            field = self.control(self.pressed)
            if isinstance(field, SceneView) and field.interactive:
                self.rotate_scene(field, (x-previous[0])*.5, (y-previous[1])*.5)
                self.refresh()
                return True
        if self.text_drag and self.pressed == self.focus == self.text_drag[0] and self.focus in self.boxes:
            hit = self.focus
            _, top, _, height = self.boxes[hit]
            field = self.control(hit)
            if isinstance(field, TextArea) and not top <= y < top+height:
                rows = self.line_offsets(hit, self.session.values[field.key])
                start = self.text_drag[2] + (-1 if y < top else 1)
                count = self.input_geometry[hit][3]
                self.text_drag = hit, self.text_drag[1], max(0, min(start, len(rows)-count))
            self.anchor = self.text_drag[1]
            self.cursor = self.text_position(hit, x, y)
            self.refresh(reuse=True)
            return True
        if self.pressed and self.pressed[0] == "f" and isinstance(self.control(self.pressed), Slider):
            self.pick(self.pressed, x, y)
            self.refresh(reuse=not self.session._listeners)
            return True
        if hit == self.hover and self.label_tip_at(previous) == self.label_tip_at((x, y)):
            if self.dynamic_gloss or (hit and isinstance(self.control(hit), SlidesView)
                                      and previous != (x, y)):
                self.refresh(reuse=True)
                return True
            return False
        self.hidden_tip = None
        old, self.hover = self.hover, hit
        changed = old and self.session.emit(self.control(old), "leave")
        if hit:
            changed = self.session.emit(self.control(hit), "enter", (x, y)) or changed
        self.refresh(reuse=not changed)
        return True

    def mouse_leave(self):
        self.hidden_tip = None
        changed = self.hover and self.session.emit(self.control(self.hover), "leave")
        self.mouse_position = self.hover = None
        self.refresh(reuse=not changed)

    def control_border(self, key):
        control = self.control(key)
        border = getattr(control, "border", None)
        if border:
            border = border.resolve(disabled=not self.enabled(key), pressed=self.pressed == key,
                                    focus=self.search is None and self.focus == key,
                                    hover=self.search is None and self.hover == key)
        if key[0] == "f" and self.session.invalid_field == control.key and self.enabled(key):
            t = self.session.theme
            return Border(color=t.error, width=2, radius=border.corners if border else t.field_radius)
        return border

    def field_surface(self, key, x, y, width, height, border):
        t = self.session.theme
        radius = min(border.corners) if border else t.field_radius
        if not border and self.control(key).appearance.radius is not None:
            radius = self.control(key).appearance.radius
        depth = t.field_elevation
        if depth and self.enabled(key):
            self.frame.shadow(x, y + depth, width, height, opacity=.12,
                              radius=round(radius), blur=depth)
        return radius

    def refresh(self, *, reuse=False):
        self._controls_hidden = False
        fit = self.fit
        s = self.session
        page = s.page
        t = s.theme
        BG, INK, MUTED = t.background, t.ink, t.muted
        BLUE, LINE, WHITE = t.accent, t.line, t.surface
        if not reuse:
            self._table_cache = None
        if self.active_dialog is not s.dialog:
            if s.dialog and self.search:
                # A busca se fecha, mas o documento pode receber o foco
                # quando o último diálogo da sequência for dispensado.
                self._search_return = page, self.search.target
            self.palette = None
            self.active_dialog = s.dialog
            self.dialog_scroll = 0
            self.menu = False
            self.open = self.pressed = None
            self.focus = ("d", 0) if s.dialog else None
            if not s.dialog and self._search_return:
                original, target = self._search_return
                self._search_return = None
                if page is original:
                    self.focus = next((("f", i) for i, field in enumerate(page.fields)
                                       if field is target), None)
        if self.focus and not self.enabled(self.focus):
            self.focus = None
        if self.open is not None and not self.enabled(("f", self.open)):
            self.open = None
        if self.pressed and ((self.pressed[0] == "o" and self.open is None)
                             or not self.enabled(self.pressed)):
            self.pressed = None
        if self.open is not None:
            parent = page.parents.get(page.fields[self.open].key)
            if parent and s.values[parent[0].key] != parent[1]:
                self.open = None
        self.boxes = {}
        self.label_tips = {}
        self._previous_offsets = getattr(self, "visible_offsets", {})
        self.visible_offsets = {}
        self.area_start = {}
        self.input_geometry = {}
        d = self.frame = Drawing(self.width, self.height, pixel_font=s.app.pixel_font)
        d.reduce_motion = self.reduce_motion
        from .effects import layers
        key = (self.width, self.height, BG, tuple(layers(s.app.effects)))
        if key != self._background_key:
            d.effect(0, 0, self.width, self.height, s.app.effects, fill=BG)
            self._background_commands = tuple(d.commands)
            self._background_key = key
        else:
            d.commands.extend(self._background_commands)
        self.header = 56 if s.app.sidebar or s.app.titlebar else 0
        status_top = self.height - (34 if s.app.statusbar else 0)
        self.bottom = max(0, status_top - (62 if s.app.bottom_nav else 0))
        self.capacity = max(1, (self.bottom - 84) // 44)
        self.rail = 204 if (self.header and not s.app.bottom_nav and self.width >= 720
                            and 1 < len(s.app.pages) <= self.capacity) else 0
        available = self.width - self.rail - 40
        w = max(140, available if page.layout and page.layout.weights else min(900, available))
        x = (self.width + self.rail - w) // 2
        y = (self.header + 34 if self.header else 18) - self.scroll

        def box(key, left, width, fill=WHITE):
            item = self.control(key)
            look = item.appearance
            h = 38
            if key[0] == "f":
                h = item.box_height
            elif key[0] in ("a", "p"):
                h = look.height or 38
            self.boxes[key] = left, y, width, h
            active = self.search is None and key in (self.focus, self.hover)
            enabled = self.enabled(key)
            if isinstance(item, Link) and key[0] == "a":
                if active and enabled:
                    d.rect(left, y, width, h, t.hover, look.radius or 0)
                elif look.background:
                    d.rect(left, y, width, h, look.background, look.radius or 0)
                return
            fill = look.background or fill
            if not enabled:
                fill, active = t.disabled, False
            elif self.hover == key and look.background:
                fill = mix(fill, INK, .14 if self.pressed == key else .07)
            elif self.hover == key:
                fill = t.highlight if self.pressed == key else "#1559ab" if fill == BLUE else t.hover
            style = self.control(key).style if key[0] == "a" else None
            if style and enabled:
                fill = style.pressed if self.pressed == key else style.hover if self.hover == key else style.fill
            if key[0] == "a" and enabled and width > 4:
                raised = self.hover == key and self.pressed != key
                inset = 0 if raised else 2
                d.shadow(left + inset, y + (4 if raised else 2),
                         width - 2 * inset, h, "#000000", 0.18 if raised else 0.10,
                         radius=9 if look.radius is None else look.radius, blur=2 if raised else 1)
            effects = self.control(key).effects if key[0] == "a" and enabled else None
            border = self.control_border(key)
            radius = (self.field_surface(key, left, y, width, h, border) if key[0] == "f"
                      else min(border.corners) if border else 9 if look.radius is None else look.radius)
            depth = min(h-1, item.depth) if key[0] == "a" and enabled else 0
            top = y + (depth if self.pressed == key else 0)
            if depth:
                d.rect(left, y+depth, width, h-depth, mix(fill, "#000000", .45), radius)
            d.effect(left, top, width, h-depth, effects, radius,
                     fill=fill, stroke=None if border else BLUE if active else LINE,
                     thickness=2 if active else 1)
            d.border(left, top, width, h-depth, border)

        def styled_text(item, text, left, top, width, height, color, align, pad):
            look = item.appearance
            size = min(look.font_size or 15, max(1, height-4))
            pad = pad if look.padding is None else look.padding
            text = fit(text, max(1, width-2*pad), size)
            align = look.align or align
            pos = left+pad
            if align == "center":
                pos = left+width//2
            elif align == "right":
                pos = max(pos, left+width-pad-self._field_width(text, size))
            d.text(pos, top+height//2+size//3, text, color, size,
                   "middle" if align == "center" else "start")

        def caption(key, label, left, width, color):
            label = s.translate(label)
            if key[0] == "a" and self.enabled(key) and self.control(key).style:
                color = self.control(key).style.ink
            item = self.control(key)
            icon = item.icon
            h = self.boxes[key][3]
            if self.enabled(key):
                color = item.appearance.color or (BLUE if isinstance(item, Link) else color)
            depth = self.control(key).depth if key[0] == "a" and self.enabled(key) else 0
            top = y + (depth if self.pressed == key else 0) - depth//2
            if icon and width >= 72:
                d.icon(left + 10, top + h//2-10, icon, color)
                styled_text(item, label, left+28, top, width-28, h, color, "left", 10)
            else:
                styled_text(item, label, left, top, width, h, color, "center", 6)

        def buttons(labels, prefix, top):
            nonlocal y
            count = min(len(labels), max(1, w // 200))
            row = bottom = y
            for i, label in enumerate(labels):
                if i and i % count == 0:
                    row = bottom+8
                width = (w + 8) // count - 8
                left = x + i % count * (width + 8)
                primary = prefix == "a" and i == 0
                selected = prefix == "p" and s.index == i
                key = (prefix, s.toolbar[i] if prefix == "a" else i)
                left, y, width = self.control(key).appearance.place(left, row, width)
                box(key, left, width, BLUE if primary else t.highlight if selected else WHITE)
                bottom = max(bottom, y+self.boxes[key][3])
                color = "#ffffff" if primary and not self.pressed == self.hover == key else INK
                if not self.enabled(key):
                    color = MUTED
                caption(key, label, left, width, color)
            if labels:
                y = bottom + top - 38

        if not self.header:
            d.rect(x, y, 34, 34, BLUE, 10)
            d.icon(x+5, y+5, s.app.icon, "#ffffff", 24)
            d.text(x + 46, y + 25, fit(s.app.title, w - 46, 23), INK, 23)
            y += 52
            if len(s.app.pages) > 1 and not s.app.bottom_nav:
                buttons([p.title for p in s.app.pages], "p", 65)
        if self.page_start is not None:
            elapsed = (monotonic()-self.page_start)*1000
            if elapsed >= s.app.page_ms:
                self.page_start = None
            else:
                y += round(24*(1-elapsed/s.app.page_ms)**3)
        if page.menus:
            width = min(160, w//len(page.menus))
            for i, (title, _) in enumerate(page.menus):
                left = x+i*width
                box(("bar", i), left, width-3)
                d.text(left+10, y+24, fit(s.translate(title), width-20, 14), INK)
            y += 62
        d.text(x, y, fit(s.translate(page.title), w, 19), INK, 19)
        y += 25
        if page.summary:
            d.text(x, y, fit(page.summary(s.state), w, 15), MUTED, 15, weight=400)
            y += 27
        def draw_field(i, field, x, top, w):
            nonlocal y
            y = top
            key = ("f", i)
            value = s.values[field.key]
            look, h = field.appearance, field.box_height
            label = s.translate(field.label) + (" *" if field.required else "")
            if isinstance(field, (Switch, RadioButton, TextArea, Slider, DatePicker, ImageView)):
                return panels.paint(self, key, field, label, x, y, w, fit)
            if field.checkbox:
                box(key, x, w)
                d.rect(x + 12, y + h//2-10, 20, 20, BLUE if value else WHITE, 5, LINE)
                if value:
                    d.icon(x + 13, y + h//2-9, "check", "#ffffff", 18)
                styled_text(field, label, x+34, y, w-34, h, look.color or INK, "left", 10)
            else:
                if field.show_label:
                    d.text(x, y + 11, fit(label, w, 14), look.label_color or MUTED)
                y += field.label_height
                box(key, x, w)
                if field.options:
                    value = value or s.translate(field.placeholder or "Selecione")
                    d.icon(x + w - 30, y + h//2-9, "down", INK, 18)
                    styled_text(field, value, x, y, w-22, h, look.color or INK, "left", 12)
                else:
                    self.paint_input(key, field, value, x, y, w, h)
            return y + h + 13

        if page.layout:
            items = []
            bottom = page.layout.arrange(x, y, w, items, s.values)
            indices = {field.key: i for i, field in enumerate(page.fields)}
            ai = 0
            for item, left, y, width in items:
                if isinstance(item, Field):
                    draw_field(indices[item.key], item, left, y, width)
                elif isinstance(item, Label):
                    if item.tooltip:
                        height = item.height if isinstance(item, DisplayText) else item.appearance.height or 38
                        self.label_tips[left, y, width, height] = item.tooltip
                    text = item.text(s.state) if callable(item.text) else s.translate(item.text)
                    if isinstance(item, DisplayText):
                        draw_title(d, item, text, t, left, y, width)
                    else:
                        look = item.appearance
                        h = look.height or 38
                        if look.background:
                            d.rect(left, y, width, h, look.background, look.radius or 0)
                        styled_text(item, text, left, y, width, h, look.color or INK, "left", 0)
                else:
                    key = ("a", ai)
                    box(key, left, width, BLUE if not ai else WHITE)
                    color = "#ffffff" if not ai and not self.pressed == self.hover == key else INK
                    caption(key, item.label, left, width, color if self.enabled(key) else MUTED)
                    ai += 1
            y = bottom + 14
        else:
            for i, field in enumerate(page.fields):
                parent = page.parents.get(field.key)
                if not parent or s.values[parent[0].key] == parent[1]:
                    y = draw_field(i, field, *field.appearance.place(x, y, w))
            buttons([page.actions[i].label for i in s.toolbar], "a", 52)
        if s.message:
            d.text(x, y + 12, fit(s.message, w, 15), t.error if s.error else t.success, 15)
            y += 29
        previous_rows = getattr(self, "row_commands", {})
        self.row_commands = {}
        if page.table and page.table.columns:
            action = page.table.row_action
            columns = tuple(map(s.translate, page.table.columns))
            paged = page.table.paginate_desktop
            signature = (id(page), id(s.state), x, y, w, self.height, t, columns, s.offset)
            if self._table_cache and self._table_cache[0] == signature:
                _, y, commands, buttons_in_view, more = self._table_cache
                d.commands.extend(commands)
            else:
                start = len(d.commands)
                buttons_in_view = []
                cell = w // (len(columns) + int(action is not None))
                more = False
                if paged:
                    rows, _, more, description = s.table_page()
                    d.text(x, y+16, fit(description, w, 14), MUTED, 14)
                    y += 28
                else:
                    rows = page.table.rows(s.state)
                if not hasattr(rows, "__len__"):
                    rows = tuple(rows)
                total = len(rows) + 1
                first = max(0, -y // 40)
                stop = min(total, (self.height - y + 39) // 40)
                visible = page.table.read_range(rows, max(0, first - 1), stop - 1)
                for n in range(first, stop):
                    top = y + n * 40
                    row = columns
                    if n:
                        row = next(visible, None)
                        if action and row is not None:
                            row = tuple(row)
                            index = n - 1 + (s.offset if paged else 0)
                            buttons_in_view.append((index, top, page.table.row_command(index, row)))
                        if row is None:
                            row = ()
                    d.rect(x, top, w, 40, WHITE if n else t.disabled, 0, LINE)
                    if action and not n:
                        d.text(x + w - cell // 2, top + 25, fit(s.translate("Ação"), cell - 12, 14),
                               MUTED, 14, "middle", weight=600)
                    for j, item in zip(range(len(columns)), row):
                        d.text(x + j * cell + 10, top + 25, fit(item, cell - 20, 14),
                               INK if n else MUTED, 14, weight=400 if n else 600)
                y += total * 40
                self._table_cache = signature, y, d.commands[start:], buttons_in_view, more
            if action:
                end = y
                width = max(1, w // (len(columns) + 1) - 6)
                left = x + w - width - 3
                for index, top, command in buttons_in_view:
                    key = "r", index
                    self.row_commands[index] = command
                    y = top + 1
                    box(key, left, width)
                    caption(key, action.label, left, width, BLUE if self.enabled(key) else MUTED)
                y = end
            if paged and (s.offset or more):
                y += 8
                width = (w-8)//2
                for i, button in enumerate(self.pager):
                    if (s.offset, more)[i]:
                        left = x+i*(width+8)
                        box(("pager", i), left, width)
                        d.text(left+width//2, y+24, fit(s.translate(button.label), width-8, 14),
                               INK, 14, "middle")
                y += 38
        if self.focus and self.focus[0] == "r" and self.focus not in self.boxes:
            self.set_focus(None)
        if self.pressed and self.pressed[0] == "r":
            index = self.pressed[1]
            if previous_rows.get(index) != self.row_commands.get(index):
                self.pressed = None
        self.limit = max(0, y + self.scroll + 20 - self.bottom)
        if self.scroll > self.limit:
            self.scroll = self.limit
            return self.refresh()
        track = self.bottom - self.header
        if self.limit and track > 0:
            self.thumb_height = h = min(track, max(16, track ** 2 // (self.limit + track)))
            self.thumb_top = self.header + self.scroll * (track-h)//self.limit
            d.rect(self.width - 18, self.header, 12, track, t.disabled, 5)
            d.rect(self.width - 16, self.thumb_top, 8, h, t.accent if self.scroll_grab is not None else MUTED, 4)
        else:
            self.scroll_grab = None
        if s.app.statusbar:
            bar = s.app.statusbar
            self.draw_bar(bar, status_top, 34)
            self.draw_sections(bar, bar.texts(s.state), self.rail, self.width, status_top, 34, 14)
        if s.app.bottom_nav:
            self.draw_bottom_nav()
        if self.focus and self.focus[0] == "f" and self.focus not in self.boxes:
            self.set_focus(None)
        if self.header:
            self.draw_navigation()
            if not s.dialog and not self.popup and self.focus and self.focus not in self.boxes:
                self.set_focus(self.menu_key if self.menu_key in self.boxes else None)
        if self.open is not None:
            field = page.fields[self.open]
            x, y, w, field_height = self.boxes["f", self.open]
            browsing = isinstance(field, FilePicker) and field.recursive
            choices = field.entries(self.folder) if browsing else ("", *field.options)
            selected = self.option_index if browsing else choices.index(s.values[field.key])
            visible = max(1, self.height // 38)
            start = max(0, min(len(choices) - visible,
                               selected - visible // 2))
            y = max(0, min(y + field_height + 2, self.height - min(visible, len(choices)) * 38))
            for j, label in enumerate(choices[start:start+visible], start):
                box(("o", j), x, w, t.disabled if j == selected else WHITE)
                if j == selected:
                    d.rect(x + 2, y + 3, 4, 32, t.accent, 2)
                prompt = s.translate(field.placeholder or "Selecione")
                d.text(x + 12, y + 24, fit(label or prompt, w-24, 15), INK, 15)
                y += 38
        if self.popup:
            _, entries, left, top = self.popup
            width = min(226, self.width-8)
            left = max(4, min(left, self.width-width-4))
            y = max(self.header, min(top, self.height-38*len(entries)-6))
            d.rect(left-3, y-3, width+6, len(entries)*38+6, WHITE, 12, LINE)
            for i, action in enumerate(entries):
                box(("entry", i), left, width)
                caption(("entry", i), action.label, left, width, INK if s.is_enabled(action) else MUTED)
                y += 38
        elif s.toast:
            if self.toast_until is None:
                self.toast_until = monotonic()+s.toast_seconds
            width = min(380, self.width-24)
            d.rect((self.width-width)//2, self.bottom-60, width, 42, INK, 18)
            d.text(self.width//2, self.bottom-34, fit(s.toast, width-24, 15), WHITE, 15, "middle")
        elif not s.dialog and self.open is None and not self.menu:
            label = self.label_tip_at(self.mouse_position)
            target = self.hover if self.hover in self.boxes else label or self.focus
            if label and target == label and label != self.hidden_tip:
                self.draw_tooltip(d, self.label_tips[label], *self.mouse_position)
            elif target in self.boxes and target != self.hidden_tip and (tip := self.control(target).tooltip):
                x, y, _, h = self.boxes[target]
                px, py = self.mouse_position if target == self.hover and self.mouse_position else (x, y+h-20)
                self.draw_tooltip(d, tip, px, py)
        if s.dialog:
            self.draw_dialog(s.dialog)
        if self.search:
            if s.dialog or not self.focus or self.control(self.focus) is not self.search.target:
                self.search = None
            else:
                self.search.draw(self)
        if self.palette is not None and not s.dialog:
            rows = self.palette_rows()
            count = max(1, min(8, len(rows), (self.height-100)//32))
            start = max(0, self.selection-count+1)
            width = min(500, self.width-24)
            left = (self.width-width)//2
            d.rect(left, 24, width, 54+32*count, WHITE, 12, BLUE)
            heading = s.translate("Avisos" if self.notice_mode else "Comandos")
            d.text(left+12, 52, fit(f"{heading} · Tab   {self.palette}│", width-24, 15), INK, 15)
            for i, (_, label) in enumerate(rows[start:start+count], start):
                top = 66+(i-start)*32
                if i == self.selection:
                    d.rect(left+6, top, width-12, 30, t.highlight, 6)
                d.text(left+12, top+20, fit(label, width-24, 14), INK, 14)
            if not rows:
                d.text(left+12, 86, fit(s.translate("Nenhum resultado"), width-24, 14), MUTED, 14)
        self.update_effects()
        if not hasattr(d, "dynamic_start") and (s.app.effects or hasattr(d, "scene_start")):
            # A chave do compositor inclui todos os comandos anteriores à cena.
            d.dynamic_start = d.scene_start if hasattr(d, "scene_start") else len(self._background_commands)
            d.static_pixels = self.static_pixels
        hit = self.hit_test(*self.mouse_position) if self.mouse_position else None
        if hit != self.hover:
            self.hover = hit
            self.refresh(reuse=True)

    def update_effects(self):
        from .effects import PointerGloss, Shimmer
        from dataclasses import replace
        d = self.frame
        elapsed = monotonic() - self.effect_start
        self.slide_wait = getattr(d, "slide_wait", 0)
        if getattr(d, "animated_border", False) or getattr(d, "animated_ring", False):
            self.slide_wait = 0
        self.shimmer = not self.reduce_motion and (
            getattr(d, "animated_border", False) or getattr(d, "animated_ring", False)
            or getattr(d, "animated_slides", False))
        self.dynamic_gloss = False
        for index, cmd in enumerate(d.commands):
            if cmd.operation != "effect":
                continue
            effect = cmd.args[-1]
            if isinstance(effect, PointerGloss) or (isinstance(effect, Shimmer) and effect.period):
                if not hasattr(d, "dynamic_start"):
                    d.dynamic_start = index
                    d.static_pixels = self.static_pixels
            if isinstance(effect, PointerGloss):
                self.dynamic_gloss = True
                if self.mouse_position:
                    x, y, w, h, radius, effect = cmd.args
                    u, v = self.mouse_position
                    if x <= u <= x+w and y <= v <= y+h:
                        gloss = replace(effect, center=((u-x)/w, (v-y)/h))
                        d.commands[index] = replace(cmd, args=(*cmd.args[:-1], gloss))
            elif isinstance(effect, Shimmer):
                if effect.period and not self.reduce_motion:
                    self.slide_wait = 0
                    self.shimmer = True
                    phase = (effect.phase + elapsed/effect.period) % 1
                    current = replace(effect, phase=phase, period=None)
                    d.commands[index] = replace(cmd, args=(*cmd.args[:-1], current))

    def label_tip_at(self, position):
        if position:
            x, y = position
            for box in self.label_tips:
                left, top, width, height = box
                if left <= x < left + width and top <= y < top + height:
                    return box

    def draw_tooltip(self, drawing, tip, px, py):
        if isinstance(tip, str):
            theme = self.session.theme
            tip = Tooltip(tip, background=theme.ink, color=theme.surface)
        text = self.session.translate(tip.text)
        pad, size = tip.padding, tip.font_size
        limit = min(tip.max_width, self.width - 8) - 2 * pad
        step = size + 4
        rows = (self.height - 8 - 2 * pad) // step
        if not text or limit < 1 or rows < 1:
            return
        lines = []
        for paragraph in text.splitlines():
            line = ""
            for word in paragraph.split():
                candidate = f"{line} {word}" if line else word
                if line and self._field_width(candidate, size, 600) > limit:
                    lines.append(line)
                    if len(lines) >= rows:
                        break
                    line = word
                else:
                    line = candidate
            lines.append(line)
            if len(lines) > rows:
                lines = lines[:rows]
                lines[-1] += "…"
                break
        width = min(limit, max(self._field_width(line, size, 600) for line in lines) + 4)
        height = len(lines) * step + 2 * pad
        left = max(4, min(px + 8, self.width - width - 2 * pad - 4))
        top = py + 24
        if top + height > self.height - 4:
            top = max(4, min(py - height - 8, self.height - height - 4))
        drawing.rect(left, top, width + 2 * pad, height, tip.background, tip.radius, tip.border)
        for i, line in enumerate(lines):
            drawing.text(left + pad, top + pad + size + i * step,
                         self.fit(line, width, size), tip.color, size)

    def draw_dialog(self, dialog):
        fit = self.fit
        tr = self.session.translate
        d, t = self.frame, self.session.theme
        width = max(100, min(420, self.width - 24))
        lines = list(dialog_lines(dialog.message, width-32, fit))
        visible = max(1, (self.height - 136)//21)
        self.dialog_limit = max(0, len(lines)-visible)
        self.dialog_scroll = min(self.dialog_limit, self.dialog_scroll)
        height = 116 + min(visible, len(lines))*21
        x, y = (self.width-width)//2, (self.height-height)//2
        d.overlay(0, 0, self.width, self.height, "#101018", 0.42)
        radius = min(dialog.border.corners) if dialog.border else t.card_radius
        if t.card_elevation:
            d.shadow(x, y+t.card_elevation, width, height, "#000000", 0.22,
                     radius=round(radius), blur=min(32, 2*t.card_elevation))
        d.rect(x, y, width, height, t.surface, radius, None if dialog.border else t.line)
        d.border(x, y, width, height, dialog.border)
        color = dialog.color(t)
        d.circle(x+32, y+30, 17, color)
        d.icon(x+21, y+19, dialog.icon, "#ffffff", 22)
        d.text(x+60, y+36, fit(tr(dialog.title), width-76, 18), t.ink, 18)
        start = self.dialog_scroll
        for i, line in enumerate(lines[start:start+visible]):
            d.text(x+16, y+67+i*21, fit(line, width-32, 15), t.ink, 15)
        if self.dialog_limit:
            d.rect(x+width-10, y+54+start*(visible*21-14)//self.dialog_limit, 4, 14, t.muted, 2)
        count = len(dialog.buttons)
        w = (width-32-10*(count-1))//count
        for i, label in enumerate(dialog.buttons):
            key = ("d", i)
            a, b = x+16+i*(w+10), y+height-51
            self.boxes[key] = a, b, w, 36
            primary = i == count-1
            if self.focus == key or self.hover == key:
                d.rect(a-3, b-3, w+6, 42, t.surface, 12, color, 2)
            fill = color if primary else t.background
            d.rect(a, b, w, 36, t.highlight if self.pressed == key else fill, 9)
            ink = "#ffffff" if primary and self.pressed != key else t.ink
            d.text(a+w//2, b+24, fit(tr(label), w-12, 15), ink, 15, "middle")

    def wheel(self, delta):
        if self._controls_hidden:
            return
        if self.session.dialog:
            self.dialog_scroll = max(0, self.dialog_scroll + (1 if delta > 0 else -1))
            return self.refresh(reuse=True)
        if self.open is not None:
            field = self.session.page.fields[self.open]
            if isinstance(field, FilePicker) and field.recursive:
                return self.key("Down" if delta > 0 else "Up")
        if self.menu:
            last = max(0, len(self.session.app.pages) - self.capacity)
            self.first_page = min(last, max(0, self.first_page + (1 if delta > 0 else -1)))
            self.refresh(reuse=True)
            return
        self.scroll = min(self.limit, max(0, self.scroll + delta))
        self.open = None
        self.refresh()

    def _reveal_focus(self):
        if (self.focus not in self.boxes or (self.header and self.focus[0] in ("p", "menu", "window"))
                or (self.session.app.bottom_nav and self.focus[0] == "p")):
            return self.refresh()
        _, y, _, height = self.boxes[self.focus]
        if self.focus[0] == "f":
            field = self.control(self.focus)
            if isinstance(field, TreeView):
                nodes = field.visible(self.collapsed.get(id(field), ()))
                value = self.session.values[field.key]
                height = 32
                if value in nodes:
                    y += nodes.index(value) * height
        visible = min(height, max(1, self.bottom-self.header-16))
        self.wheel(min(0, y-8-self.header) + max(0, y+visible+8-self.bottom))

    def set_focus(self, key):
        if self.focus == key:
            return
        self.revealed_password = None
        self.anchor = None
        self.hidden_tip = None
        previous, self.focus = self.focus, key
        self._prefix = ""
        if previous:
            self.session.emit(self.control(previous), "blur")
        if key:
            self.session.emit(self.control(key), "focus")

    def expire(self):
        if self.text_drag and self.mouse_position and self.pressed == self.focus and self.focus in self.boxes:
            x, y = self.mouse_position
            left, top, width, height = self.boxes[self.focus]
            if not (left <= x < left+width and top <= y < top+height):
                if monotonic() >= getattr(self, "_drag_tick", 0):
                    self._drag_tick = monotonic()+0.06
                    self.mouse_move(x, y)
                    return True
        if self.toast_until and monotonic() >= self.toast_until:
            self.session.toast = ""
            self.toast_until = None
            self.refresh(reuse=True)
            return True
        if self.page_start is not None or self.shimmer:
            self.refresh(reuse=True)
            return True
        return False

    def context_menu(self, x, y):
        if self._controls_hidden or self.search:
            return
        if self.session.page.context and not self.session.dialog:
            self.open = self.pressed = None
            self.menu = False
            self.set_focus(None)
            self.popup = ("c", self.session.page.context, x, y)
            self.refresh()

    def pick(self, key, x, y):
        field = self.control(key)
        s = self.session
        left, top, width, _ = self.boxes[key]
        collapsed = self.collapsed.setdefault(id(field), set())
        value = panels.choose(field, s.values[field.key], width, x-left, y-top, collapsed)
        if isinstance(field, TreeView) and value in field.branches:
            indent = min(width//2, value.count("/")*18)
            visible = field.visible(collapsed)
            if (value in visible and indent <= x-left < indent+32
                    and (y-top)//32 == visible.index(value)):
                collapsed.symmetric_difference_update({value})
        if value != s.values[field.key]:
            s.values[field.key] = value
            s.emit(field, "change", value)

    def pointer(self, x, y, size, down):
        if self._controls_hidden:
            return
        if self.palette is not None:
            if down:
                self.palette = None
                self.pressed = None
                self.refresh()
            return
        if self.search:
            self.search.pointer(self, x, y, down)
            return self.refresh()
        last_position = self.mouse_position
        self.mouse_position = (x, y)
        drag, self.text_drag = self.text_drag, None
        origin, self.slide_origin = self.slide_origin, None
        if self.scroll_grab is not None and not down:
            self.scroll_grab = None
            return self.refresh(reuse=True)
        if (down and self.limit and self.width-19 <= x < self.width
                and self.header <= y < self.bottom and not self.session.dialog
                and not self.popup and not self.menu and self.open is None):
            self.pressed = None
            if self.thumb_top <= y < self.thumb_top + self.thumb_height:
                self.scroll_grab = y - self.thumb_top
                return self.refresh(reuse=True)
            self.wheel((self.bottom-self.header) * (-1 if y < self.thumb_top else 1))
            return
        self.hover = hit = self.hit_test(x, y)
        if self.popup and down and not hit:
            self.popup = self.pressed = None
            self.set_focus(None)
            return self.refresh()
        if self.session.dialog and not hit:
            self.pressed = None
            return self.refresh(reuse=True)
        if down and self.menu and hit is None:
            self.menu = False
            self.pressed = None
            self.set_focus(self.menu_key)
            return self.refresh()
        if hit and not self.enabled(hit):
            hit = None
        if down and hit and hit[0] == "f" and self.password_fields:
            field = self.control(hit)
            left, _, width, _ = self.boxes[hit]
            if field.key in self.password_fields and width >= 48 and x >= left+width-32:
                if self.focus != hit:
                    self.set_focus(hit)
                    self.cursor = len(self.session.values[field.key])
                self.open = self.pressed = None
                self.revealed_password = None if self.revealed_password is field else field
                return self.refresh()
        if down:
            self.pressed = hit
            if hit:
                if isinstance(self.control(hit), SlidesView):
                    self.slide_origin = (x, y)
                self.session.emit(self.control(hit), "press", (x, y))
            if hit is None or hit[0] != "o":
                self.set_focus(hit)
                if hit and hit[0] == "f":
                    field = self.control(hit)
                    if type(field) in (Field, TextArea) and not field.checkbox and not field.options:
                        self.anchor = None
                        self.cursor = self.text_position(hit, x, y)
                        self.text_drag = hit, self.cursor, self.area_start.get(hit, 0)
                if self.open is not None and hit != ("f", self.open):
                    self.open = None
        else:
            pressed, self.pressed = self.pressed, None
            if pressed:
                self.session.emit(self.control(pressed), "release", (x, y))
            if pressed and isinstance(self.control(pressed), SlidesView):
                deck = self.decks.get(id(self.control(pressed)))
                if deck is not None and origin and self.enabled(pressed):
                    # Mesmo limiar e eixo do gesto em slide_web, em pixels lógicos.
                    delta = y - origin[1] if deck.vertical else x - origin[0]
                    if abs(delta) > 24:
                        deck.step(1 if delta < 0 else -1)
                    elif hit == pressed:
                        left, _, width, _ = self.boxes[hit]
                        deck.step(-1 if x < left + width/2 else 1)
                return self.refresh()
            # Soltar uma seleção sobre outro campo não deve substituir seu conteúdo.
            if pressed and isinstance(self.control(pressed), SceneView) and pressed != hit:
                return self.refresh()
            if (pressed and hit and hit != pressed and pressed[0] == hit[0] == "f"
                    and not (drag and self.anchor is not None)
                    and self.enabled(pressed)):
                source, target = self.control(pressed), self.control(hit)
                value = self.session.values[source.key]
                if (type(target) in (Field, TextArea) and not target.options
                        and not target.checkbox and isinstance(value, str)):
                    self.set_focus(hit)
                    self.anchor = 0
                    self.cursor = len(self.session.values[target.key])
                    self.edit(target, "Drop", False, isinstance(target, TextArea), value)
                    self.session.emit(target, "drop", value)
            elif hit and hit == pressed:
                if drag and drag[0] == hit:
                    position = self.cursor if last_position == (x, y) else self.text_position(hit, x, y)
                    self.activate(*hit)
                    self.cursor = position
                    self.anchor = drag[1] if drag[1] != self.cursor else None
                elif isinstance(self.control(hit), SceneView):
                    return self.refresh()
                elif hit[0] == "f" and isinstance(self.control(hit), (RadioButton, Slider, DatePicker)):
                    self.pick(hit, x, y)
                else:
                    self.activate(*hit)
        self.refresh(reuse=down and not self.session._listeners)

    def activate(self, kind, i):
        if self.session.dialog:
            if kind == "d":
                self.session.submit(f"d{i}", {})
            return
        if not self.enabled((kind, i)):
            return
        if kind == "window":
            self.window_command = ("minimize", "restore" if self.maximized else "maximize", "close")[i]
            return
        s = self.session
        if kind == "pager":
            self.set_focus(None)
            s.submit(("prev", "next")[i], s.values)
            self.scroll = 0
            return
        if kind == "r":
            command = self.row_commands.get(i)
            if command:
                self.set_focus(None)
                self.toast_until = None
                s._submit_row(i, command, s.values)
                self.init_editor()
                self.scroll = 0
            return
        if kind == "bar":
            x, y, _, h = self.boxes[kind, i]
            self.open = None
            self.popup = None if self.popup and self.popup[0] == f"m{i}_" else (
                f"m{i}_", s.page.menus[i][1], x, y+h)
            return
        if kind == "entry":
            command = self.popup[0]+str(i)
            self.set_focus(None)
            self.popup = None
            self.toast_until = None
            s.submit(command, s.values)
            self.init_editor()
            return
        if kind == "menu":
            self.menu = not self.menu
            self.open = None
            if self.menu:
                self.focus_page(s.index)
            return
        if kind == "p" and self.menu:
            self.menu = False
            self.set_focus(self.menu_key)
        if kind == "o":
            field = s.page.fields[self.open]
            if isinstance(field, FilePicker) and field.recursive:
                entry = field.entries(self.folder)[i]
                if entry.endswith("/"):
                    if entry == "../":
                        self.folder = self.folder.rstrip("/").rpartition("/")[0]
                        if self.folder:
                            self.folder += "/"
                    else:
                        self.folder += entry
                    self.option_index = 0
                    return
                s.values[field.key] = self.folder + entry
            else:
                s.values[field.key] = ("", *field.options)[i]
            self.open = None
            s.emit(field, "change", s.values[field.key])
        elif kind == "f":
            field = s.page.fields[i]
            if field.checkbox:
                s.values[field.key] = not s.values[field.key]
                s.emit(field, "change", s.values[field.key])
            elif field.options:
                self.folder = ""
                self.option_index = 0
                self.open = None if self.open == i else i
            else:
                self.cursor = len(s.values[field.key])
        elif kind != "p" or i != s.index:
            self.set_focus(None)
            self.toast_until = None
            s.submit(f"{kind}{i}", s.values)
            self.init_editor()
            self.open = self.focus = None
            if kind == "p":
                self.scroll = 0
                if s.app.page_ms and not self.reduce_motion:
                    self.page_start = monotonic()

    def focus_page(self, index):
        self.first_page = max(0, min(index, len(self.session.app.pages) - self.capacity))
        key = ("p", index)
        self.set_focus(key if self.enabled(key) else self.menu_key)

    def _choice_key(self, field, name, value):
        choices = ("", *field.options)
        pos = choices.index(value)
        if name in ("Home", "End", "Up", "Down"):
            self._prefix = ""
            if name in ("Home", "End"):
                pos = 1 if name == "Home" else len(choices) - 1
            else:
                pos = (pos + (1 if name == "Down" else -1)) % len(choices)
        elif len(name) == 1 and name.isprintable() and name != " ":
            now = monotonic()
            prefix = self._prefix if now < self._prefix_until else ""
            char = name.casefold()
            if prefix == char:
                prefix = ""
            self._prefix = prefix + char
            self._prefix_until = now + 0.8
            start = pos if prefix else pos + 1
            for offset in range(len(choices)):
                index = (start + offset) % len(choices)
                if choices[index].casefold().startswith(self._prefix):
                    pos = index
                    break
        else:
            return
        if choices[pos] != value:
            self.session.values[field.key] = choices[pos]
            self.session.emit(field, "change", choices[pos])

    def palette_rows(self):
        if self.notice_mode:
            return [(None, text) for text in reversed(self.session.notifications)
                    if self.palette.casefold() in text.casefold()]
        return [(cmd, self.session.translate(a.label) + ("   " + a.shortcut if a.shortcut else ""))
                for cmd, a in self.session.commands(self.palette)]

    def palette_key(self, name):
        rows = self.palette_rows()
        if name in ("Up", "Down") and rows:
            self.selection = (self.selection + (1 if name == "Down" else -1)) % len(rows)
            return
        if name == "Return" and self.selection < len(rows) and not self.notice_mode:
            command = rows[self.selection][0]
            self.palette = None
            self.activate("a", int(command[1:]))
        elif name == "Escape":
            self.palette = None
        elif name == "Tab":
            self.notice_mode = not self.notice_mode
            self.palette = ""
        elif name == "BackSpace":
            self.palette = self.palette[:-1]
        elif len(name) == 1 and name.isprintable():
            self.palette += name
        self.selection = 0

    def key(self, name, shift=False):
        if name == "Escape" and self.full:
            return self.fullscreen()
        if self._controls_hidden:
            return
        s = self.session
        if self.search and not s.dialog:
            self.search.key(self, name, shift)
            return self.refresh()
        if s.dialog:
            if name in ("Tab", "Left", "Right"):
                self.focus = ("d", (self.focus[1]+1) % len(s.dialog.buttons))
            elif name in ("Up", "Down"):
                return self.wheel(1 if name == "Down" else -1)
            elif name in ("Return", " ", "Escape"):
                self.activate("d", 0 if name == "Escape" else self.focus[1])
            return self.refresh()
        if self.popup:
            keys = [k for k in self.boxes if k[0] == "entry" and self.enabled(k)]
            if name == "Escape":
                self.set_focus(None)
                self.popup = None
            elif keys and name in ("Tab", "Up", "Down"):
                step = -1 if shift or name == "Up" else 1
                pos = keys.index(self.focus) if self.focus in keys else (-1 if step > 0 else 0)
                self.set_focus(keys[(pos+step) % len(keys)])
            elif name in ("Return", " ") and self.focus in keys:
                self.activate(*self.focus)
            return self.refresh()
        if self.menu:
            if name == "Escape":
                self.menu = False
                self.set_focus(self.menu_key)
            elif name in ("Up", "Down", "Tab"):
                step = -1 if name == "Up" or (name == "Tab" and shift) else 1
                index = self.focus[1] if self.focus and self.focus[0] == "p" else s.index
                for _ in s.app.pages:
                    index = (index + step) % len(s.app.pages)
                    if self.enabled(("p", index)):
                        self.focus_page(index)
                        break
            elif name in ("Return", " ") and self.focus:
                self.activate(*self.focus)
            return self.refresh()
        if self.palette is not None:
            self.palette_key(name)
            return self.refresh()
        if self.open is None and name == "Ctrl+k":
            self.palette = ""
            self.notice_mode = False
            self.selection = 0
            return self.refresh()
        if self.open is None and name.startswith("Ctrl+"):
            for command, action in s.commands():
                if action.shortcut == name:
                    self.activate("a", int(command[1:]))
                    return self.refresh()
        if name == "Escape" and self.open is None:
            self.hidden_tip = self.hover or self.label_tip_at(self.mouse_position) or self.focus
            self.toast_until = None
            s.toast = ""
            return self.refresh()
        if name == "Tab":
            keys = [k for k in self.boxes if k[0] != "o" and self.enabled(k)]
            if self.header:
                keys.sort(key=lambda k: k[0] not in ("p", "menu"))
            if not keys:
                return
            pos = keys.index(self.focus) if self.focus in keys else (0 if shift else -1)
            self.set_focus(keys[(pos + (-1 if shift else 1)) % len(keys)])
            self.open = None
            if self.focus[0] == "f":
                self.cursor = len(str(s.values[s.page.fields[self.focus[1]].key]))
            return self._reveal_focus()
        elif name in ("Prior", "Next"):
            self.wheel((-1 if name == "Prior" else 1) * self.height//2)
            return
        elif name == "Escape":
            self.open = None
        elif self.focus and self.enabled(self.focus):
            kind, i = self.focus
            if kind == "r" and name in ("Up", "Down"):
                target = ("r", i + (1 if name == "Down" else -1))
                if target not in self.boxes and target[1] >= 0:
                    self.wheel(40 if name == "Down" else -40)
                if target in self.boxes:
                    self.set_focus(target)
                return self._reveal_focus()
            if kind != "f":
                if name in ("Return", " "):
                    self.activate(kind, i)
            else:
                f = s.page.fields[i]
                v = s.values[f.key]
                if isinstance(f, SceneView) and f.interactive:
                    if name == "Home":
                        self.scene_angles.pop(id(f), None)
                    elif name in ("Left", "Right", "Up", "Down"):
                        self.rotate_scene(f, {"Left": -10, "Right": 10}.get(name, 0),
                                          {"Up": -10, "Down": 10}.get(name, 0))
                elif isinstance(f, SlidesView):
                    from .slide_window import navigate
                    navigate(self.decks[id(f)], name)
                elif isinstance(f, Slider) and name in ("Home", "End"):
                    limit = str(f.minimum if name == "Home" else f.maximum)
                    if limit != v:
                        s.values[f.key] = limit
                        s.emit(f, "change", limit)
                elif isinstance(f, TreeView):
                    if name not in ("Left", "Up", "Right", "Down", "Home", "End"):
                        return
                    closed = self.collapsed.setdefault(id(f), set())
                    selected = panels.tree_step(f, v, name, closed)
                    if selected != v:
                        s.values[f.key] = selected
                        s.emit(f, "change", selected)
                    return self._reveal_focus()
                elif isinstance(f, (Slider, RadioButton, DatePicker)):
                    if name not in ("Left", "Up", "Right", "Down"):
                        return
                    step = 1 if name in ("Down", "Right") else -1
                    if isinstance(f, Slider):
                        v = str(max(f.minimum, min(f.maximum, int(v)+step*f.step)))
                    elif isinstance(f, DatePicker):
                        v = panels.date_step(v, name)
                    else:
                        options = f.options
                        pos = options.index(v) if v in options else (-1 if step > 0 else 0)
                        v = options[(pos+step) % len(options)]
                    s.values[f.key] = v
                    s.emit(f, "change", v)
                elif isinstance(f, FilePicker) and f.recursive and self.open == i:
                    if name in ("Up", "Down"):
                        count = len(f.entries(self.folder))
                        self.option_index = (self.option_index + (1 if name == "Down" else -1)) % count
                    elif name in ("Return", " "):
                        self.activate("o", self.option_index)
                elif f.checkbox or f.options:
                    if name in ("Return", " "):
                        self._prefix = ""
                        self.activate(kind, i)
                    elif f.options:
                        self._choice_key(f, name, v)
                elif name in ("Ctrl+f", "Ctrl+h") and type(f) in (Field, TextArea):
                    from .search_panel import SearchPanel
                    self.text_drag = self.pressed = None
                    self.search = SearchPanel(self, f, name == "Ctrl+h")
                elif name == "Return" and s.page.actions and not isinstance(f, TextArea):
                    self.activate("a", 0)
                else:
                    self.edit(f, name, shift, isinstance(f, TextArea))
                    return self.refresh(reuse=not s._listeners)
        self.refresh()


class CanvasWindow(Window):
    def __init__(self, drawing, title):
        from .ui import App, Page
        self.width, self.height = drawing.width, drawing.height
        self.content = tuple(drawing.flattened())
        super().__init__(App(title, Page(title), hover_ms=0))

    def refresh(self, *, reuse=False):
        super().refresh(reuse=reuse)
        self.clear_frame()
        self.frame.rect(0, 0, self.width, self.height, self.background)
        self.frame.commands.extend(self.content)
        self.update_effects()


def run(app):
    return show_window(Window(app))


def show_window(view):
    app = view.session.app
    if sys.platform == "win32":
        from .win32_ui import show
        return show(view)
    if sys.platform.startswith("linux"):
        import os
        if os.getenv("WAYLAND_DISPLAY") and not os.getenv("DISPLAY"):
            from .wayland import show
            return show(view)
        from .x11 import run
        return run(app, view=view)
    raise RuntimeError("Desktop disponível em Windows e Linux X11. Use target='web' neste sistema.")
