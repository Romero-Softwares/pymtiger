"""Anúncios do foco sem expor o conteúdo de campos de texto."""
from .ui import DatePicker, Slider, FilePicker, Tabs, TreeView


def window_button_name(view, index):
    labels = ("Minimizar", "Restaurar" if view.maximized else "Maximizar", "Fechar")
    return view.session.translate(labels[index])


def calendar_name(session, label, value):
    return f"{label}, {session.translate('calendário')}, {value}"


def tree_name(view, control, label, value):
    tr = view.session.translate
    name = f"{label}, {value or tr('sem seleção')}"
    if value in control.branches:
        collapsed = value in view.collapsed.get(id(control), ())
        name += ", " + tr("recolhido" if collapsed else "expandido")
    return name


def announcement(view):
    s = view.session
    if hasattr(view, "accessible_items") and view.panel.focus is not None:
        return view.accessible_label(view.panel.focus)
    if s.dialog:
        button = s.dialog.buttons[view.focus[1]] if view.focus and view.focus[0] == "d" else ""
        return " ".join((s.translate(s.dialog.title), s.dialog.message, s.translate(button)))
    search = getattr(view, "search", None)
    if search:
        label = search.accessible_label(search.index)
        if search.index < len(search.fields):
            label += ", " + s.translate("campo de texto")
        else:
            label = s.translate("Botão") + " " + label
        return " ".join(filter(None, (label, search.status)))
    if not view.focus:
        return s.translate(s.page.title)
    kind, i = view.focus
    if kind == "r":
        return s.page.table.row_label(s, i)
    if kind == "window":
        return window_button_name(view, i)
    if kind == "menu":
        return s.translate("Páginas")
    if kind == "bar":
        return s.translate(s.page.menus[i][0])
    if kind == "o" and view.open is not None:
        return (s.translate("Selecione"), *s.page.fields[view.open].options)[i]
    if kind == "entry" and not view.popup:
        return s.translate(s.page.title)
    control = view.control(view.focus)
    if kind == "p":
        return s.translate("Página") + " " + s.translate(control.title)
    if kind != "f":
        return s.translate("Botão") + " " + s.translate(getattr(control, "label", ""))
    value = s.values[control.key]
    label = s.translate(control.label)
    if isinstance(control, DatePicker):
        return calendar_name(s, label, value)
    if isinstance(control, FilePicker) and control.recursive and view.open == i:
        entry = control.entries(view.folder)[view.option_index] or s.translate("Selecione")
        return f"{label}, {view.folder}{entry}"
    if isinstance(control, Tabs):
        return f"{label}, {s.translate('aba')} {value}"
    if isinstance(control, TreeView):
        return tree_name(view, control, label, value)
    if control.checkbox:
        state = s.translate("marcado" if value else "desmarcado")
    elif control.options or isinstance(control, Slider):
        state = str(value) or s.translate("sem seleção")
    else:
        state = s.translate("campo de texto")
    return f"{label}, {state}"
