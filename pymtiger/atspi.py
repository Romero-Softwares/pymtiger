"""Ponte opcional AT-SPI2 sobre o barramento de acessibilidade da sessão."""
import os

from .accessibility import calendar_name, tree_name, window_button_name
from .ui import DatePicker, Slider, ProgressBar, Tabs, TreeView, FilePicker

BASE = "/org/a11y/atspi/accessible"
ROOT = BASE + "/root"
NULL = ("", BASE + "/null")
ACCESS = "org.a11y.atspi.Accessible"
APP = "org.a11y.atspi.Application"
ACTION = "org.a11y.atspi.Action"
PROPS = "org.freedesktop.DBus.Properties"


def _state(view, box, enabled, focused):
    state = 1 << 30
    x, y, width, height = box
    if x < view.width and y < view.height and x+width > 0 and y+height > 0:
        state |= 1 << 25
    if enabled:
        state |= (1 << 8) | (1 << 11) | (1 << 24)
    # O controle permanece selecionado para quando a janela recuperar o foco.
    if focused and getattr(view, "keyboard_focused", True):
        state |= 1 << 12
    return state


def snapshot(view):
    session = view.session
    nodes = {}
    search = getattr(view, "search", None)
    if search and not session.dialog:
        for index, box in enumerate(search.boxes):
            role = (79, "entry") if index < len(search.fields) else (43, "push button")
            state = _state(view, box, True, index == search.index)
            path = f"{BASE}/p{session.index}_search_{index}"
            nodes[path] = search.accessible_label(index), role, state
        return nodes
    for key in view.boxes:
        kind, index = key
        if session.dialog and kind != "d":
            continue
        if view.popup and kind != "entry":
            continue
        control = view.control(key)
        role, name = (43, "push button"), getattr(control, "label", "")
        checked = False
        if kind in ("a", "entry"):
            name = session.translate(name)
        elif kind == "r":
            name = session.page.table.row_label(session, index)
        elif kind == "p":
            name, role = session.translate(control.title), (37, "page tab")
        elif kind == "d":
            name = session.translate(session.dialog.buttons[index])
        elif kind == "menu":
            name = session.translate("Páginas")
        elif kind == "window":
            name = window_button_name(view, index)
        elif kind == "bar":
            name = session.translate(session.page.menus[index][0])
        elif kind == "o":
            options = (control.entries(view.folder) if isinstance(control, FilePicker)
                       and control.recursive else ("", *control.options))
            name = options[index] or session.translate("Selecione")
        elif kind == "f":
            name = session.translate(name)
            value = session.values[control.key]
            if isinstance(control, DatePicker):
                name = calendar_name(session, name, value)
                role = (5, "calendar")
            elif isinstance(control, TreeView):
                name = tree_name(view, control, name, value)
                role = (65, "tree")
            elif control.checkbox:
                role, checked = (7, "check box"), bool(value)
            elif isinstance(control, (ProgressBar, Slider, Tabs)) or control.options:
                role = next((item for cls, item in (
                    (ProgressBar, (42, "progress bar")), (Slider, (51, "slider")),
                    (Tabs, (38, "page tab list")))
                    if isinstance(control, cls)), (11, "combo box"))
                name += " " + str(value)
            else:
                role = (79, "entry")
        state = _state(view, view.boxes[key], view.enabled(key), key == view.focus)
        if checked:
            state |= 1 << 4
        path = f"{BASE}/p{session.index}_{kind}_{index}"
        nodes[path] = (name, role, state)
    return nodes


def attach(view, resources):
    if os.getenv("PYMTIGER_ATSPI") != "1":
        return None
    from ._bus import accessibility_bus
    conn = accessibility_bus(resources)
    owner = conn.owner
    nodes = snapshot(view)
    app_id = 0
    parent, = conn.call("org.a11y.atspi.Registry", ROOT, "org.a11y.atspi.Socket",
                        "Embed", "(so)", (owner, ROOT))

    def reply(fields, wire):
        nonlocal app_id
        path, interface, method = fields[1], fields[2], fields[3]
        root = path == ROOT
        if root:
            dialog = view.session.dialog
            name = (view.session.translate(dialog.title) + " " + dialog.message
                    if dialog else view.session.app.title)
            role, state = (75, "application"), 1 << 30
        else:
            name, role, state = nodes[path]
        actionable = role[1] in ("push button", "check box", "page tab", "combo box")
        if interface == ACTION and actionable:
            if method == "GetActions":
                return "a(sss)", [("click", "Ativar", "")]
            if wire.get("i") != 0:
                return ("b", False) if method == "DoAction" else ("s", "")
            if method == "DoAction":
                if snapshot(view).get(path) != nodes[path] or not state & (1 << 8):
                    return "b", False
                _, kind, index = path.rsplit("_", 2)
                key = kind, int(index)
                if kind == "search":
                    view.search.select(key[1])
                    view.key("Return")
                    return "b", True
                view.set_focus(key)
                view.activate(*key)
                view.refresh()
                return "b", True
            return "s", {"GetName": "click", "GetLocalizedName": "Ativar",
                         "GetDescription": "Ativar", "GetKeyBinding": ""}[method]
        if interface == PROPS:
            target = wire.get("s")
            if target == APP:
                props = dict(ToolkitName=("s", "PyMTiger"), Version=("s", "1.3.0"),
                             AtspiVersion=("s", "2.1"), Id=("i", app_id))
            elif target == ACTION and actionable:
                props = dict(NActions=("i", 1))
            elif target == ACCESS:
                props = dict(Name=("s", name), Description=("s", ""),
                             Parent=("(so)", parent if root else (owner, ROOT)),
                             ChildCount=("i", len(nodes) if root else 0), Locale=("s", view.session.language),
                             AccessibleId=("s", path.rsplit("/", 1)[-1]))
            else:
                raise KeyError(target)
            if method == "GetAll":
                return "a{sv}", props.items()
            if method == "Get":
                return "v", props[wire.get("s")]
            if method == "Set" and target == APP and wire.get("s") == "Id":
                app_id = int(wire.get("v"))
                return ("",)
        if interface != ACCESS:
            raise KeyError(interface)
        if method in ("GetChildren", "GetChildAtIndex"):
            children = [(owner, p) for p in nodes] if root else []
            if method == "GetChildren":
                return "a(so)", children
            index = wire.get("i")
            return "(so)", children[index] if 0 <= index < len(children) else NULL
        if method == "GetIndexInParent":
            return "i", -1 if root else list(nodes).index(path)
        return {
            "GetApplication": ("(so)", (owner, ROOT)),
            "GetInterfaces": ("as", [ACCESS, APP] if root else [ACCESS, ACTION] if actionable else [ACCESS]),
            "GetRole": ("u", role[0]), "GetRoleName": ("s", role[1]),
            "GetState": ("au", [state, 0]), "GetAttributes": ("a{ss}", []),
            "GetRelationSet": ("a(ua(so))", []),
        }[method]

    def state_changed(path, label, value):
        conn.send(4, {1: ("o", path), 2: ("s", "org.a11y.atspi.Event.Object"),
                      3: ("s", "StateChanged")}, "siiva{sv}", label,
                  int(value), 0, ("s", ""), [])

    def update():
        nonlocal nodes
        import struct
        current = snapshot(view)
        # A troca de camada remove o nó anterior da árvore por completo.
        for path, (_, _, state) in nodes.items():
            if state & (1 << 12) and path not in current:
                state_changed(path, "focused", False)
        for path, (name, role, state) in current.items():
            old_name, old_role, old = nodes.get(path, ("", (), 0))
            if role == old_role == (65, "tree") and name != old_name:
                conn.send(4, {1: ("o", path), 2: ("s", "org.a11y.atspi.Event.Object"),
                              3: ("s", "PropertyChange")}, "siiva{sv}", "accessible-name",
                          0, 0, ("s", name), [])
            for bit, label in ((12, "focused"), (4, "checked")):
                if (old ^ state) & (1 << bit):
                    state_changed(path, label, bool(state & (1 << bit)))
        nodes = current
        for _ in range(32):
            message = conn.receive()
            if not message:
                break
            kind, serial, fields, wire = message
            if kind != 1:
                continue
            dest = {5: ("u", serial), 6: ("s", fields[7])}
            try:
                result = reply(fields, wire)
            except (KeyError, ValueError, TypeError, IndexError, struct.error):
                dest[4] = ("s", "org.freedesktop.DBus.Error.InvalidArgs")
                conn.send(3, dest, "s", "Consulta inválida")
            else:
                conn.send(2, dest, *result)

    update.owner = owner
    return update
