"""Inspeção de sinais na janela nativa da PyMTiger."""
import csv
import json
from math import isfinite, sqrt

from pathlib import Path
from .drawing import Drawing
from .native_ui import Window, show_window
from .ui import App, Bar, DARK, Page
from .scope import _capture

BG, PANEL, INK, MUTED = "#091523", "#102338", "#edf5ff", "#a4bad1"
COLORS = ("#51ebcc", "#6abaff", "#ffbc68", "#e29bff")


class DesktopScope:
    def __init__(self, *plots, rate, title="Inspeção de sinais", initial=None,
                 bounds=None, details=None, markers=()):
        self.start, self.channels, self.rate, config = _capture(
            *plots, rate=rate, bounds=bounds, details=details, markers=markers)
        if self.rate is None:
            raise ValueError("Informe a taxa de aquisição")
        self.title = title
        self.notes = config["notes"]
        self.records = {i: dict(fields) for i, fields in config["records"]}
        self.n = len(self.channels[0]["values"])
        self.full = (0, self.n - 1, tuple((c["low"], c["high"]) for c in self.channels))
        self.view = self.full
        self.past, self.future = [], []
        self.pins = {}
        self.pos = 0 if initial is None else initial - self.start
        if not 0 <= self.pos < self.n:
            raise ValueError("Amostra inicial fora da captura")
        self.drag = None
        self.window = None

    def select(self, left, right, scales=None, *, remember=True):
        width = min(self.n - 1, max(1, round(right - left)))
        left = max(0, min(round(left), self.n - 1 - width))
        view = (left, left + width, scales or self.view[2])
        if view != self.view:
            if remember:
                self.past = self.past[-99:] + [self.view]
                self.future.clear()
            self.view = view
        self.pos = min(max(self.pos, left), left + width)

    def history(self, redo=False):
        src, dst = (self.future, self.past) if redo else (self.past, self.future)
        if src:
            dst.append(self.view)
            self.select(*src.pop(), remember=False)

    def zoom(self, factor, channel=None, fraction=0.5):
        a, b, scales = self.view
        if channel is None:
            self.select(self.pos + (a - self.pos) * factor,
                        self.pos + (b - self.pos) * factor)
        else:
            lo, hi = scales[channel]
            anchor = lo + fraction * (hi - lo)
            self.vertical(channel, anchor + (lo - anchor) * factor,
                          anchor + (hi - anchor) * factor)

    def vertical(self, channel, low, high, *, remember=True):
        a, b, scales = self.view
        original = self.full[2][channel]
        ratio = (high - low) / (original[1] - original[0])
        if 1e-7 <= ratio <= 1e6:
            updated = list(scales)
            updated[channel] = (low, high)
            self.select(a, b, tuple(updated), remember=remember)

    def jump(self, i):
        radius = max(2, self.n // 10)
        self.select(i - radius, i + radius, self.full[2])
        self.pos = i

    def step(self, delta):
        a, b, _ = self.view
        i = min(self.n - 1, max(0, self.pos + delta))
        shift = min(0, i - a) + max(0, i - b)
        self.select(a + shift, b + shift, remember=False)
        self.pos = i

    def export(self, path):
        fields = list(dict.fromkeys(k for row in self.records.values() for k in row))
        a, b, _ = self.view
        with open(path, "w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["Amostra", "Tempo (s)", *[
                f"{c['name']} ({c['unit']})" for c in self.channels], *fields, "Notas"])
            for i in range(a, b + 1):
                writer.writerow([i + self.start, (i + self.start) / self.rate,
                                 *(c["values"][i] for c in self.channels),
                                 *(self.records.get(i, {}).get(k) for k in fields),
                                 " | ".join(label for j, label in self.notes if i == j)])

    def session(self, path, load=False):
        # A vista só pode ser reaplicada à mesma captura.
        from hashlib import sha256
        data = json.dumps([self.start, self.rate, self.channels, self.records], sort_keys=True)
        identity = sha256(data.encode()).hexdigest()
        if not load:
            with open(path, "w", encoding="utf8") as stream:
                json.dump(dict(capture=identity, view=self.view, pins=self.pins,
                               pos=self.pos, notes=self.notes), stream)
            return
        with open(path, encoding="utf8") as stream:
            state = json.load(stream)
        a, b, scales = state["view"]
        pins, notes, pos = state["pins"], state["notes"], state["pos"]
        if not (state["capture"] == identity and type(a) is type(b) is int
                and 0 <= a <= pos <= b < self.n and type(pos) is int
                and isinstance(pins, dict) and pins.keys() <= {"A", "B"}
                and all(type(i) is int and 0 <= i < self.n for i in pins.values())
                and isinstance(notes, list)
                and all(type(i) is int and 0 <= i < self.n and isinstance(t, str)
                        for i, t in notes)
                and len(scales) == len(self.channels)
                and all(isfinite(l) and isfinite(h) and l < h and isfinite(h - l)
                        for l, h in scales)):
            raise ValueError("Vista inválida ou captura diferente")
        self.select(a, b, tuple(map(tuple, scales)))
        self.pins, self.notes, self.pos = pins, notes, pos

    def action(self, key):
        a, b, _ = self.view
        if key in ("A", "B"):
            self.pins[key] = self.pos
        elif key == "clear":
            self.pins.clear()
        elif key in ("M", "csv", "save", "open"):
            self.window.prompt(key)
        elif key == "Home":
            self.select(*self.full)
        elif key in ("undo", "redo"):
            self.history(key == "redo")
        elif key in ("+", "-"):
            self.zoom(0.5 if key == "+" else 2)
        elif key in ("Left", "Right"):
            self.step(-1 if key == "Left" else 1)
        elif key == "fit" and len(self.pins) == 2:
            self.select(*sorted(self.pins.values()))
        elif key == "Escape":
            if self.drag:
                self.view = self.drag[4]
                self.pins = self.drag[5]
                self.drag = None
        elif isinstance(key, int):
            self.jump(key)
        if self.window:
            self.window.refresh()

    def run(self):
        return show_window(self.build())

    def build(self):
        self.window = ScopeWindow(self)
        return self.window

    def x(self, i):
        a, b, _ = self.view
        return 74 + self.width * (i - a) / max(1, b - a)

    def index(self, x):
        a, b, _ = self.view
        return min(b, max(a, a + round((x - 74) * (b - a) / self.width)))

    def panel(self, y):
        return max(0, min(len(self.channels) - 1, int(y // self.height)))

    def fraction(self, y, k):
        return min(1, max(0, 1 - (y - k * self.height - 28) / self.plot_h))

    def press(self, x, y, alt=False, shift=False):
        mode = "box" if alt else "pan" if shift else "zoom"
        if mode == "zoom":
            candidates = [(abs(self.x(i) - x), name) for name, i in self.pins.items()
                          if self.view[0] <= i <= self.view[1]]
            if candidates and min(candidates)[0] <= 7:
                mode = min(candidates)[1]
                if len(candidates) == 2 and max(candidates)[0] <= 7:
                    mode = "B" if y % self.height > 45 else "A"
        self.drag = (mode, x, y, self.panel(y), self.view, self.pins.copy())
        self.motion(x, y)

    def motion(self, x, y):
        self.pointer_xy = x, y
        if self.drag:
            mode, origin, _, _, view, _ = self.drag
            if mode == "pan":
                a, b, scales = view
                d = round((origin - x) * (b - a) / self.width)
                self.select(a + d, b + d, scales, remember=False)
            elif mode in ("A", "B"):
                self.pins[mode] = self.index(x)
        self.pos = self.index(x)

    def release(self, end_x, end_y):
        if not self.drag:
            return
        self.motion(end_x, end_y)
        mode, x, y, k, view, _ = self.drag
        self.drag = None
        if mode == "pan":
            target = self.view
            self.view = view
            self.select(*target)
        elif mode in ("box", "zoom") and abs(end_x - x) >= 4:
            a, b = sorted((self.index(x), self.pos))
            if a < b:
                self.select(a, b, remember=False)
                if mode == "box" and abs(end_y - y) >= 4:
                    lo, hi = view[2][k]
                    limits = sorted(lo + self.fraction(v, k) * (hi - lo) for v in (y, end_y))
                    self.vertical(k, *limits, remember=False)
                target = self.view
                self.view = view
                self.select(*target)

    def plot(self, c):
        a, b, scales = self.view
        for k, channel in enumerate(self.channels):
            color = COLORS[k % len(COLORS)]
            top = self.height * k + 28
            bottom = top + self.plot_h
            lo, hi = scales[k]
            c.rect(0, top - 27, self.width + 104, self.height - 5, PANEL, 6)
            c.text(12, top - 10, f"{channel['name']}   /   {channel['unit']}", color, 14)
            for j in range(3):
                y = top + j * self.plot_h / 2
                c.segment(74, y, self.width + 74, y, "#28435a")
                c.text(67, y+4, f"{hi - j*(hi-lo)/2:.5g}", MUTED, 12, "end")
            for j in range(9):
                x = 74 + self.width * j / 8
                c.segment(x, top, x, bottom, "#203c54")
                if k == len(self.channels) - 1:
                    t = (self.start + a + (b-a)*j/8) / self.rate
                    c.text(x, bottom + 22, f"{t:.5g} s", MUTED, 12, "middle")
            last = -100
            for i, label in sorted(self.notes):
                if a <= i <= b:
                    x = self.x(i)
                    c.segment(x, top, x, bottom, "#9e835c", dashed=True)
                    if k == 0 and x > last + 75 and x < self.width + 12:
                        c.text(x + 3, top + 12, label[:12], "#ffe0ac", 12)
                        last = x
            points, valid = [], []
            def flush():
                if len(points) >= 4:
                    c.line(zip(points[::2], points[1::2]), color, 2)
                elif points:
                    x, y = points
                    c.circle(x, y, 2, color)
                points.clear()
            previous = None
            for i in range(a, b + 1):
                value = channel["values"][i]
                if value is None:
                    flush()
                    previous = None
                    continue
                valid.append(value)
                y = bottom - (value - lo) * self.plot_h / (hi - lo)
                x = self.x(i)
                # Recorta os segmentos na borda sem unir lacunas do sensor.
                if previous is not None:
                    px, py = previous
                    for edge in ((top, bottom) if py < y else (bottom, top)):
                        if min(py, y) < edge < max(py, y):
                            points.extend((px + (x - px) * (edge - py) / (y - py), edge))
                if top <= y <= bottom:
                    points.extend((x, y))
                else:
                    flush()
                previous = x, y
            flush()
            stats = "Sem leitura"
            if valid:
                n = len(valid)
                stats = (f"mín {min(valid):.5g}     máx {max(valid):.5g}     média {sum(valid)/n:.5g}"
                         f"     RMS {sqrt(sum(v*v for v in valid)/n):.5g}")
            c.text(self.width + 88, top - 10, f"{stats}     •     {b-a+1-len(valid)} ausentes",
                   MUTED, 12, "end")

    def overlay(self, c):
        if self.drag and self.drag[0] in ("zoom", "box"):
            mode, x, y, k, _, _ = self.drag
            u, v = self.pointer_xy
            if mode == "box":
                top = k * self.height + 28
                y, v = [max(top, min(top + self.plot_h, t)) for t in (y, v)]
            else:
                y, v = 0, self.height * len(self.channels)
            c.overlay(min(x, u), min(y, v), abs(u-x), abs(v-y), COLORS[0], .23)
        a, b, scales = self.view
        i = self.pos
        rows = [f"#{self.start+i}    {(self.start+i)/self.rate:.6g} s"]
        for name, j in self.pins.items():
            rows.append(f"{name}  {(self.start+j)/self.rate:.6g} s")
        if len(self.pins) == 2:
            rows.append(f"Δt  {abs(self.pins['B']-self.pins['A'])*1000/self.rate:.6g} ms")
        values = []
        for k, channel in enumerate(self.channels):
            top = k * self.height + 28
            bottom = top + self.plot_h
            for name, j in self.pins.items():
                if a <= j <= b:
                    x = self.x(j)
                    color = "#ffcf79" if name == "A" else "#ed9aff"
                    c.segment(x, top, x, bottom, color, 2)
                    c.text(x-8, top+13 if name == "A" else bottom-5, name, color, 13, "end")
            x = self.x(i)
            c.segment(x, top, x, bottom, INK, dashed=True)
            signal = channel["values"]
            v = signal[i]
            label = "sem leitura" if v is None else f"{v:.6g} {channel['unit']}"
            if len(self.pins) == 2:
                va, vb = (signal[self.pins[key]] for key in ("A", "B"))
                if va is not None and vb is not None:
                    label += f"  Δ {vb-va:+.5g}"
            values.append(f"{channel['name']}  {label}")
            lo, hi = scales[k]
            y = (top + bottom)/2
            if v is not None and lo <= v <= hi:
                y = bottom - (v-lo)*self.plot_h/(hi-lo)
                c.circle(x, y, 4, INK)
            width = 16 + len(label) * 8
            left = x - width - 12 if x + width > self.width + 80 else x + 12
            # A primeira curva também exibe os nomes dos eventos no topo.
            inset = 32 if k == 0 and self.notes else 12
            y = min(bottom-12, max(top+inset, y))
            c.rect(left, y-12, width, 24, BG, 4, COLORS[k % len(COLORS)])
            c.text(left + width/2, y+5, label, INK, 13, "middle")
        fields = [f"{key}  {value}" for key, value in self.records.get(i, {}).items()]
        fields.extend(label for j, label in self.notes if j == i)
        self.info = ("     •     ".join(rows), "      |      ".join(values), "     •     ".join(fields))


class ScopeWindow(Window):
    fit_work_area = True
    cache_key = None
    editing = None
    status = ""
    actions = (("Tudo", "Home"), ("Zoom +", "+"), ("Zoom −", "-"), ("Desfazer", "undo"),
               ("Refazer", "redo"), ("Fixar A", "A"), ("Fixar B", "B"), ("Ver A–B", "fit"),
               ("Limpar A/B", "clear"), ("Nota", "M"), ("CSV", "csv"),
               ("Salvar vista", "save"), ("Abrir vista", "open"))

    def __init__(self, scope):
        self.scope = scope
        self.width, self.height = 1180, 740
        bar = Bar(f"{scope.rate:g} Hz    /    {scope.n} amostras", fill=PANEL, ink=INK)
        super().__init__(App("PyMTiger   •   " + scope.title, Page(scope.title),
                             titlebar=bar, custom_titlebar=True, theme=DARK, hover_ms=0))

    def refresh(self, *, reuse=False):
        if not hasattr(self, "frame"):
            super().refresh()
        s = self.scope
        w, h = self.width, self.height
        c = self.frame = Drawing(w, h)
        c.rect(0, 0, w, h, BG)
        self.boxes.clear()
        self.bottom = h
        self.origin = self.header + 72
        self.buttons = []
        events = [(label, i) for i, label in s.notes[:8]] + [("−1 amostra", "Left"), ("+1 amostra", "Right")]
        for y, row in ((self.header + 6, self.actions), (self.header + 38, events)):
            step = max(1, (w-20) / len(row))
            for j, (label, key) in enumerate(row):
                x = 10 + j*step
                self.buttons.append((x, y, step-4, key))
                active = key in s.pins or key == s.pos
                c.rect(x, y, max(1, step-4), 26, COLORS[0] if active else "#193751", 5)
                c.text(x+step/2-2, y+17, self.fit(label, step-8, 12),
                       BG if active else INK, 12, "middle")
        s.width = max(1, w-129)
        s.height = max(50, (h-self.origin-118)/len(s.channels))
        s.plot_h = s.height-38
        # Reaproveita as curvas enquanto só o cursor se move.
        key = w, h, s.view, tuple(map(tuple, s.notes))
        if key != self.cache_key:
            plot = Drawing(w, h)
            s.plot(plot)
            self.curves = tuple(plot.flattened(12, self.origin))
            self.cache_key = key
        c.commands.extend(self.curves)
        overlay = Drawing(w, h)
        s.overlay(overlay)
        c.commands.extend(overlay.flattened(12, self.origin))
        help_text = "Roda ou arraste para ampliar    •    Alt para escala vertical    •    Shift + arraste para mover    •    ← → amostra    •    A/B cursores    •    Home restaurar"
        c.text(14, h-78, self.fit(self.status or help_text, w-28, 12), MUTED, 12)
        c.rect(0, h-68, w, 68, PANEL)
        for j, line in enumerate(s.info):
            c.text(14, h-50+j*20, self.fit(line, w-28, 13), INK, 13)
        if self.editing:
            c.overlay(0, self.header, w, max(1, h-self.header), BG, .65)
            x, y = max(5, (w-600)//2), max(self.header, h//2-65)
            c.rect(x, y, w-2*x, 130, PANEL, 9, COLORS[0])
            c.text(x+16, y+26, self.caption, INK, 15)
            c.rect(x+16, y+40, w-2*x-32, 34, BG, 5)
            c.text(x+24, y+62, self.fit(self.entry+"│", w-2*x-48, 14), INK)
            c.text(x+16, y+100, self.fit(self.status or "Enter para confirmar    •    Esc para cancelar",
                                         w-2*x-32, 13), COLORS[0], 13)
        self.draw_navigation()

    def prompt(self, mode):
        self.editing = mode
        self.caption = {"M": f"Nota na amostra {self.scope.start+self.scope.pos}",
                        "save": "Salvar vista em", "open": "Abrir vista de", "csv": "Exportar CSV para"}[mode]
        self.entry = "" if mode == "M" else "captura.csv" if mode == "csv" else "vista.json"
        self.status = ""
        self.overwrite = False

    def confirm(self):
        value = self.entry.strip()
        if not value:
            return
        mode = self.editing
        if mode == "M":
            self.scope.notes.append([self.scope.pos, value])
        else:
            path = Path(value)
            try:
                if not path.suffix:
                    path = path.with_suffix(".csv" if mode == "csv" else ".json")
                if mode != "open" and path.exists() and not self.overwrite:
                    self.overwrite = True
                    self.status = "Arquivo existente. Enter para substituir ou Esc para cancelar."
                    return
                if mode == "csv":
                    self.scope.export(path)
                else:
                    self.scope.session(path, mode == "open")
                self.status = f"{self.caption} {path.resolve()}"
            except (OSError, ValueError, TypeError, KeyError, OverflowError) as exc:
                self.status = str(exc)
                return
        self.editing = None

    def key(self, name, shift=False):
        if self.editing:
            if name == "Escape":
                self.editing = None
                self.status = ""
            elif name == "Return":
                self.confirm()
            else:
                self.overwrite = False
                self.status = ""
                if name == "BackSpace":
                    self.entry = self.entry[:-1]
                elif name == "Ctrl+v" and self.system_paste:
                    self.entry = (self.system_paste() or "").strip()
                elif len(name) == 1 and name.isprintable():
                    self.entry += name
            self.refresh()
        else:
            key = {"Ctrl+z": "undo", "Ctrl+y": "redo"}.get(name, name)
            self.scope.action(key.upper() if len(key) == 1 else key)

    def modifiers(self):
        if self._hwnd:
            from .win32_ui import user
            return bool(user.GetKeyState(18) & 0x8000), bool(user.GetKeyState(16) & 0x8000)
        return False, False

    def inside(self, y):
        return self.origin <= y < self.origin + self.scope.height*len(self.scope.channels)

    def mouse_move(self, x, y):
        if not self.scope.drag and (y < self.header or self.hover or self.pressed):
            changed = super().mouse_move(x, y)
            if self.pressed or self.editing or not self.inside(y):
                return changed
        self.mouse_position = x, y
        if self.editing or not (self.scope.drag or self.inside(y)):
            return False
        self.scope.motion(x-12, y-self.origin)
        self.refresh()
        return True

    def pointer(self, x, y, size, down):
        if self.pressed or (y < self.header and not self.scope.drag):
            return super().pointer(x, y, size, down)
        if self.editing:
            return
        self.mouse_position = x, y
        if down:
            for left, top, width, key in self.buttons:
                if left <= x < left+width and top <= y < top+26:
                    self.scope.action(key)
                    return
            if self.inside(y):
                self.scope.press(x-12, y-self.origin, *self.modifiers())
        elif self.scope.drag:
            self.scope.release(x-12, y-self.origin)
        self.refresh()

    def wheel(self, delta):
        if self.editing or not self.mouse_position or self.scope.drag:
            return
        x, y = self.mouse_position
        if self.inside(y):
            s = self.scope
            s.pos = s.index(x-12)
            k = s.panel(y-self.origin)
            s.zoom(.75 if delta < 0 else 4/3, k if self.modifiers()[0] else None,
                   s.fraction(y-self.origin, k))
            self.refresh()

    def context_menu(self, x, y):
        if y >= self.header and not self.editing:
            self.scope.action("undo")
