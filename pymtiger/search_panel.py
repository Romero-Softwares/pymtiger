"""Busca literal em campos nativos, com edição independente do documento."""
from .editing import Editor, _boundary
from .ui import App, Field, Page, TextArea


class SearchPanel(Editor):
    fields = (Field("query", "Buscar"), Field("replacement", "Trocar por"))
    actions = ("Anterior", "Próxima", "Trocar", "Todas", "Fechar")

    def __init__(self, view, field, replace):
        self.init_editor()
        self.target = field
        self.fit = view.fit
        self.session = App("Busca", Page("Busca", self.fields)).session()
        self.system_copy, self.system_paste = view.system_copy, view.system_paste
        self.status = ""
        self.pressed = None
        if view.anchor is not None:
            a, b = sorted((view.anchor, view.cursor))
            if b - a <= 4096:
                selected = view.session.values[field.key][a:b]
                if "\n" not in selected:
                    self.session.values["query"] = selected
        self.select(int(replace and bool(self.session.values["query"])))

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
            self.status = ""
            self.edit(self.fields[self.index], name, shift, False)

    def run(self, view, action):
        if action == 6:
            view.search = None
            return
        query = self.session.values["query"]
        replacement = self.session.values["replacement"]
        if not query:
            self.status = "Informe o texto da busca"
            self.select(0)
            return
        field = self.target
        multiline = isinstance(field, TextArea)
        if action == 5:
            count = view.replace_all(field, query, replacement, multiline=multiline)
            self.status = f"Substituições realizadas: {count}"
            return
        value = view.session.values[field.key]
        a, b = sorted((view.cursor, view.cursor if view.anchor is None else view.anchor))
        if (action == 4 and b - a == len(query) and value[a:b] == query
                and _boundary(value, a) and _boundary(value, b)):
            view.edit(field, "Drop", False, multiline, replacement)
            self.status = "Ocorrência substituída"
            if view.focus and view.control(view.focus) is field:
                view.find_text(field, query)
            return
        if view.find_text(field, query, backwards=action == 2):
            self.status = f"Posição {view.anchor + 1}"
        else:
            self.status = "Nenhuma ocorrência"

    def draw(self, view):
        d, t = view.frame, view.session.theme
        width = min(500, view.width - 16)
        x = (view.width - width) // 2
        top = view.boxes.get(view.focus, (0, 0))[1]
        y = 8 if top >= 164 else max(0, view.height - 164)
        d.rect(x, y, width, 156, t.surface, 10, t.line)
        self.boxes = []
        for i, field in enumerate(self.fields):
            row = y + 8 + i * 36
            d.text(x + 10, row + 20, field.label, t.ink, 14)
            box = (x + 90, row, width - 100, 30)
            self.boxes.append(box)
            active = self.index == i
            d.rect(*box, t.background, 5, t.accent if active else t.line)
            text = self.session.values[field.key]
            if active:
                text = self.visible_editor(text, width - 116, 14)
            d.text(x + 98, row + 20, self.fit(text, width - 116, 14), t.ink, 14)
        step = (width - 16) // 5
        for i, label in enumerate(self.actions):
            box = (x + 8 + i * step, y + 82, step - 3, 30)
            self.boxes.append(box)
            active = self.index == i + 2
            d.rect(*box, t.highlight if active else t.background, 5, t.accent if active else t.line)
            d.text(box[0] + 4, y + 102, self.fit(label, step - 10, 13), t.ink, 13)
        hint = self.status or "Enter busca ou troca · Shift+Enter volta · Esc fecha"
        d.text(x + 10, y + 138, self.fit(hint, width - 20, 13), t.muted, 13)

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
