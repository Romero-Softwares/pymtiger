"""Anúncios do foco sem expor o conteúdo de campos de texto."""
from .ui import Slider, FilePicker, Tabs, TreeView


def announcement(view):
    s = view.session
    if hasattr(view, "accessible_items") and view.panel.focus is not None:
        return view.accessible_label(view.panel.focus)
    if s.dialog:
        button = s.dialog.buttons[view.focus[1]] if view.focus and view.focus[0] == "d" else ""
        return " ".join((s.dialog.title, s.dialog.message, button))
    if not view.focus:
        return s.page.title
    kind, i = view.focus
    if kind == "window":
        return ("Minimizar", "Restaurar" if view.maximized else "Maximizar", "Fechar")[i]
    if kind == "menu":
        return "Páginas"
    if kind == "bar":
        return s.page.menus[i][0]
    if kind == "o" and view.open is not None:
        return ("Selecione", *s.page.fields[view.open].options)[i]
    if kind == "entry" and not view.popup:
        return s.page.title
    control = view.control(view.focus)
    if kind == "p":
        return "Página " + control.title
    if kind != "f":
        return "Botão " + getattr(control, "label", "")
    value = s.values[control.key]
    if isinstance(control, FilePicker) and control.recursive and view.open == i:
        return f"{control.label}, {view.folder}{control.entries(view.folder)[view.option_index] or 'Selecione'}"
    if isinstance(control, Tabs):
        return f"{control.label}, aba {value}"
    if isinstance(control, TreeView) and value in control.branches:
        expanded = "recolhido" if value in view.collapsed.get(id(control), ()) else "expandido"
        return f"{control.label}, {value}, {expanded}"
    if control.checkbox:
        state = "marcado" if value else "desmarcado"
    elif control.options or isinstance(control, Slider):
        state = str(value) or "sem seleção"
    else:
        state = "campo de texto"
    return f"{control.label}, {state}"
