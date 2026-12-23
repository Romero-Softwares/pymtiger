"""Busca literal em campos nativos, com edição independente do documento."""
from .editing import Editor, _boundary
from .ui import App, Field, Page, TextArea


class SearchPanel(Editor):
    actions = ("Anterior", "Próxima", "Trocar", "Todas", "Fechar")

    def __init__(self, view, field, replace):
        self.init_editor()
        self.target = field
        self.fit = view.fit
        # O IME identifica o destinatário pela instância do campo.
        self.fields = (Field("query", "Buscar"), Field("replacement", "Trocar por"))
        self.session = App("Busca", Page("Busca", self.fields)).session()
        self.system_copy, self.system_paste = view.system_copy, view.system_paste
        self.translate = view.session.translate
        self._message = ""
        self._number = None
        self.pressed = None
        if view.anchor is not None:
            a, b = sorted((view.anchor, view.cursor))
            if b - a <= 4096:
                selected = view.session.values[field.key][a:b]
                if "\n" not in selected:
                    self.session.values["query"] = selected
        self.select(int(replace and bool(self.session.values["query"])))

    @property
    def status(self):
        text = self.translate(self._message)
        if self._number is not None:
            text = text.replace("{n}", str(self._number))
        return text

    def _set_status(self, message, number=None):
        self._message, self._number = message, number

    def _clipboard_error(self, message):
        self._set_status(message)

    def accessible_label(self, index):
        if index < len(self.fields):
            return self.translate(self.fields[index].label)
        return self.translate(self.actions[index - len(self.fields)])

    def select(self, index):
        self.index = index
        self.anchor = None
        self.cursor = 0
        if index < 2:
            self.cursor = len(self.session.values[self.fields[index].key])
            if self.cursor:
                self.anchor = 0

    def key(self, view, name, shift):
        if name == "Escape":
            view.search = None
        elif name in ("Ctrl+f", "Ctrl+h"):
            self.select(int(name == "Ctrl+h"))
        elif name == "Tab":
            self.select((self.index + (-1 if shift else 1)) % 7)
        elif name == "Return" or (name == " " and self.index >= 2):
            action = self.index
            if action < 2:
                action = 2 if shift else 3 + action
            self.run(view, action)
        elif self.index < 2:
            self._set_status("")
            self.edit(self.fields[self.index], name, shift, False)

    def run(self, view, action):
        if action == 6:
            view.search = None
            return
        query = self.session.values["query"]
        replacement = self.session.values["replacement"]
        if not query:
            self._set_status("Informe o texto da busca")
            self.select(0)
            return
        field = self.target
        multiline = isinstance(field, TextArea)
        if action == 5:
            count = view.replace_all(field, query, replacement, multiline=multiline)
            self._set_status("Substituições realizadas: {n}", count)
            return
        value = view.session.values[field.key]
        a, b = sorted((view.cursor, view.cursor if view.anchor is None else view.anchor))
        if (action == 4 and b - a == len(query) and value[a:b] == query
                and _boundary(value, a) and _boundary(value, b)):
            view.edit(field, "Drop", False, multiline, replacement)
            self._set_status("Ocorrência substituída")
            if view.focus and view.control(view.focus) is field:
                view.find_text(field, query)
            return
        if view.find_text(field, query, backwards=action == 2):
            self._set_status("Posição {n}", view.anchor + 1)
        else:
            self._set_status("Nenhuma ocorrência")

    def draw(self, view):
        d, t = view.frame, view.session.theme
        width = min(500, view.width - 16)
        x = (view.width - width) // 2
        top = view.boxes.get(view.focus, (0, 0))[1]
        labels = [self.translate(field.label) for field in self.fields]
        actions = [self.translate(label) for label in self.actions]
        # Reserve pelo menos metade da área útil para os campos de edição.
        limit = max(1, (width - 26) // 2)
        label_width = min(100, limit)
        if any(self.fit(label, label_width, 14) != label for label in labels):
            label_width = min(160, limit)
        button_width = (width - 16) // len(actions) - 10
        narrow = view.height >= 216 and (
            width < 400 or any(self.fit(label, button_width, 13) != label for label in actions)
        )
        height = 208 if narrow else 156
        y = 8 if top >= height + 8 else max(0, view.height - height - 8)
        d.rect(x, y, width, height, t.surface, 10, t.line)
        self.boxes = []
        for i, field in enumerate(self.fields):
            row = y + 8 + i * 36
            d.text(x + 10, row + 20, self.fit(labels[i], label_width, 14), t.ink, 14)
            box = (x + 16 + label_width, row, width - 26 - label_width, 30)
            self.boxes.append(box)
            active = self.index == i
            d.rect(*box, t.background, 5, t.accent if active else t.line)
            text = self.session.values[field.key]
            if active:
                text = self.visible_editor(text, box[2] - 16, 14)
            d.text(box[0] + 8, row + 20, self.fit(text, box[2] - 16, 14), t.ink, 14)
        for i, label in enumerate(actions):
            second = narrow and i >= 3
            columns = (2 if second else 3) if narrow else 5
            step = (width - 16) // columns
            column = i - 3 if second else i
            box = (x + 8 + column * step, y + (118 if second else 82), step - 3, 30)
            self.boxes.append(box)
            active = self.index == i + 2
            d.rect(*box, t.highlight if active else t.background, 5, t.accent if active else t.line)
            d.text(box[0] + 4, box[1] + 20, self.fit(label, step - 10, 13), t.ink, 13)
        hint = self.status or self.translate("Enter busca ou troca · Shift+Enter volta · Esc fecha")
        # Quebre a dica entre atalhos antes de separar palavras.
        lines = []
        for _ in range(2 if narrow else 1):
            first = self.fit(hint, width - 20, 13)
            if first == hint:
                break
            separator = " · " if " · " in first else " "
            split = first.rfind(separator)
            if split <= 0:
                break
            lines.append(hint[:split])
            hint = hint[split + len(separator):]
        lines.append(self.fit(hint, width - 20, 13))
        baseline = y + height - (18 if len(lines) == 1 else 10 + 17 * (len(lines) - 1))
        for line in lines:
            d.text(x + 10, baseline, line, t.muted, 13)
            baseline += 17

    def pointer(self, view, x, y, down):
        hit = next((i for i, (a, b, w, h) in enumerate(self.boxes)
                    if a <= x < a + w and b <= y < b + h), None)
        if down:
            self.pressed = hit
            if hit is not None:
                self.select(hit)
        else:
            if hit is not None and hit == self.pressed and hit >= 2:
                self.run(view, hit)
            self.pressed = None
