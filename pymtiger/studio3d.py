"""Editor de níveis para o Studio. Execute python -m pymtiger.studio3d."""
from dataclasses import fields, replace
from pathlib import Path
import subprocess
import sys
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from .level import (Item, SceneDocument, drag_position, read, save,
                    export, preview, player_script, replace_item)


def demo():
    return [
        Item("Piso", position=(0, 0, -.25), size=(14, 12, .5), color="#405570"),
        Item("Fundo", position=(0, 6, 1.5), size=(14, .25, 3), color="#1e344d"),
        Item("Oeste", position=(-7, 0, 1.5), size=(.25, 12, 3), color="#274360"),
        Item("Leste", position=(7, 0, 1.5), size=(.25, 12, 3), color="#274360"),
        Item("Sul", position=(0, -6, 1.5), size=(14, .25, 3), color="#1e344d"),
        Item("Faixa", position=(0, 5.85, 2), size=(14, .06, .16), color="#46edf5"),
        Item("Baliza", "light", position=(-4, 4, 2), color="#71ebff"),
        Item("Parede", position=(0, 0, 1), size=(1, 5, 2), color="#6997ad"),
        Item("Caixa", position=(-3, 1, 2), mass=2, color="#ef9838"),
        Item("Bola", "sphere", position=(-3, 1, 4), mass=1, bounce=.7),
        Item("Guia", "npc", position=(3, 0, .45), size=(.5, .5, .8), color="#ff8040"),
        Item("Farol", "light", "Guia", (0, 0, .7), color="#ffd394"),
        Item("Jogador", "player", position=(-3, -4, 1), rotation=(-24, 0, 0)),
    ]


class Editor:
    def __init__(self, window):
        self.window = window
        self.path = None
        self.document = SceneDocument(demo())
        window.title("PyMTiger Studio  •  Cena 3D")
        bar = ttk.Frame(window)
        bar.pack(fill="x", pady=8)
        for title, action in (("Abrir", self.open), ("Salvar", self.save),
                              ("Desfazer", self.undo), ("Excluir", self.delete),
                              ("Prévia 3D", self.play), ("WebGL", self.web), ("Exportar ZIP", self.pack)):
            ttk.Button(bar, text=title, command=lambda fn=action: self.guard(fn)).pack(side="left")
        self.kind = ttk.Combobox(bar, width=10, state="readonly",
                                 values="box sphere group light npc player music")
        self.kind.current(0)
        self.kind.pack(side="left", padx=6)
        ttk.Button(bar, text="+ Criar", command=self.add).pack(side="left")
        self.tree = ttk.Treeview(window, show="tree", selectmode="browse")
        self.tree.pack(side="left", fill="y")
        self.tree.bind("<<TreeviewSelect>>", self.inspect)
        panel = ttk.Frame(window, padding=12)
        panel.pack(side="right", fill="y")
        self.entries = {}
        labels = ("Nome", "Tipo", "Pai", "Posição XYZ", "Rotação HPR", "Tamanho XYZ",
                  "Cor", "Massa", "Atrito", "Restituição", "Modelo", "Textura", "Clipe", "Áudio")
        for i, (field, label) in enumerate(zip(fields(Item), labels)):
            ttk.Label(panel, text=label).grid(row=i, column=0, sticky="w", pady=4)
            entry = ttk.Entry(panel, width=24)
            entry.grid(row=i, column=1)
            self.entries[field.name] = entry
        ttk.Button(panel, text="Aplicar", command=lambda: self.guard(self.apply)).grid(row=15, column=1)
        self.canvas = tk.Canvas(window, width=580, height=530, bg="#101c2c")
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Button-1>", self.pick)
        self.canvas.bind("<ButtonRelease-1>", self.drop)
        self.refresh("Jogador")

    def guard(self, fn):
        try:
            return fn()
        except Exception as error:
            messagebox.showerror("Studio", str(error))

    def refresh(self, name=""):
        self.drag = None
        self.tree.delete(*self.tree.get_children())
        self.canvas.delete("all")
        self.shapes = {}
        self.highlight = None
        for i in range(-10, 11):
            self.canvas.create_line(290+i*26, 0, 290+i*26, 530, fill="#263748")
            self.canvas.create_line(0, 265+i*26, 580, 265+i*26, fill="#263748")
        for obj in self.items:
            self.tree.insert(obj.parent, "end", iid=obj.name, text=obj.name, open=True)
            if obj.parent:
                continue
            x, y, z = obj.position
            x, y = 290+x*26, 265-y*26
            w, h = obj.size[0]*13, obj.size[1]*13
            draw = self.canvas.create_rectangle if obj.kind == "box" else self.canvas.create_oval
            self.shapes[obj.name] = draw(x-w, y-h, x+w, y+h, fill=obj.color,
                                         outline="#172636", width=2, tags=(obj.name,))
            self.canvas.create_text(x, y, text=obj.name, fill="white", tags=(obj.name,))
        if self.items:
            if not name or not self.tree.exists(name):
                name = self.items[0].name
            self.tree.selection_set(name)
            self.tree.see(name)
        self.inspect()

    def current(self):
        selection = self.tree.selection()
        return next((o for o in self.items if o.name in selection), None)

    def inspect(self, event=None):
        obj = self.current()
        if self.highlight is not None:
            self.canvas.itemconfigure(self.highlight, outline="#172636")
        self.highlight = self.shapes.get(obj.name) if obj else None
        if self.highlight is not None:
            self.canvas.itemconfigure(self.highlight, outline="white")
        for key, entry in self.entries.items():
            entry.delete(0, "end")
            if obj:
                value = getattr(obj, key)
                entry.insert(0, " ".join(map(str, value)) if isinstance(value, tuple) else str(value))

    def commit(self, items, name=""):
        self.document.commit(items)
        self.refresh(name)

    @property
    def items(self):
        return self.document.items

    def add(self):
        i = 1
        while any(o.name == f"Item{i}" for o in self.items):
            i += 1
        obj = Item(f"Item{i}", self.kind.get())
        self.commit(self.items+[obj], obj.name)

    def apply(self):
        old = self.current()
        if old is None:
            return
        data = {key: entry.get().strip() for key, entry in self.entries.items()}
        for key in ("position", "rotation", "size"):
            data[key] = tuple(map(float, data[key].split()))
        for key in ("mass", "friction", "bounce"):
            data[key] = float(data[key])
        new = Item(**data)
        self.commit(replace_item(self.items, old, new), new.name)

    def pick(self, event):
        tags = self.canvas.gettags("current")
        self.drag = None
        if tags:
            self.tree.selection_set(tags[0])
            self.drag = tags[0], (event.x, event.y)

    def drop(self, event):
        if self.drag:
            obj = self.current()
            name, start = self.drag
            self.drag = None
            if obj is None or obj.name != name:
                return
            pos = drag_position(obj.position, start, (event.x, event.y))
            if pos != obj.position:
                self.commit([replace(o, position=pos) if o == obj else o for o in self.items], obj.name)

    def delete(self):
        old = self.current()
        if old is None:
            return
        self.commit([replace(o, parent="") if o.parent == old.name else o
                     for o in self.items if o != old], old.parent)

    def undo(self):
        selected = self.current()
        if self.document.undo():
            self.refresh(selected.name if selected else "")

    def open(self):
        path = filedialog.askopenfilename(filetypes=[("Cena", "*.json")])
        if path:
            self.document.load(read(path))
            self.path = Path(path)
            self.refresh()

    def save(self):
        path = self.path or filedialog.asksaveasfilename(defaultextension=".json")
        if path:
            save(path, self.items)
            self.path = Path(path)
            return True

    def play(self):
        from importlib.util import find_spec
        if not find_spec("gltf"):
            raise RuntimeError("Instale panda3d-gltf para a prévia interativa")
        if self.save():
            subprocess.Popen([sys.executable, str(player_script()), str(self.path)])

    def web(self):
        page = preview(self.items).html()
        path = filedialog.asksaveasfilename(defaultextension=".html")
        if path:
            Path(path).write_text(page, encoding="utf8")

    def pack(self):
        if self.save():
            path = filedialog.asksaveasfilename(defaultextension=".zip")
            if path:
                export(self.path, path)


def launch():
    window = tk.Tk()
    Editor(window)
    window.mainloop()


if __name__ == "__main__":
    launch()
