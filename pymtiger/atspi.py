"""Ponte opcional AT-SPI2 sobre o barramento de acessibilidade da sessão."""
import os

from .ui import Slider, ProgressBar, Tabs, TreeView, FilePicker

BASE = "/org/a11y/atspi/accessible"
ROOT = BASE + "/root"
NULL = ("", BASE + "/null")
ACCESS = "org.a11y.atspi.Accessible"
APP = "org.a11y.atspi.Application"
ACTION = "org.a11y.atspi.Action"
PROPS = "org.freedesktop.DBus.Properties"


def snapshot(view):
    session = view.session
    nodes = {}
    for key in view.boxes:
        kind, index = key
        if session.dialog and kind != "d":
            continue
        if view.popup and kind != "entry":
            continue
        control = view.control(key)
        role, name = (43, "push button"), getattr(control, "label", "")
        checked = False
        if kind == "p":
            name, role = control.title, (37, "page tab")
        elif kind == "d":
            name = session.dialog.buttons[index]
        elif kind == "menu":
            name = "Páginas"
        elif kind == "window":
            name = ("Minimizar", "Restaurar" if view.maximized else "Maximizar", "Fechar")[index]
        elif kind == "bar":
            name = session.page.menus[index][0]
        elif kind == "o":
            options = (control.entries(view.folder) if isinstance(control, FilePicker)
                       and control.recursive else ("", *control.options))
            name = options[index] or "Selecione"
        elif kind == "f":
            value = session.values[control.key]
            if control.checkbox:
                role, checked = (7, "check box"), bool(value)
            elif isinstance(control, (ProgressBar, Slider, Tabs, TreeView)) or control.options:
                role = next((item for cls, item in (
                    (ProgressBar, (42, "progress bar")), (Slider, (51, "slider")),
                    (Tabs, (38, "page tab list")), (TreeView, (65, "tree")))
                    if isinstance(control, cls)), (11, "combo box"))
                name += " " + str(value)
            else:
                role = (79, "entry")
        state = 1 << 30
        x, y, width, height = view.boxes[key]
        if x < view.width and y < view.height and x+width > 0 and y+height > 0:
            state |= 1 << 25
        if view.enabled(key):
            state |= (1 << 8) | (1 << 11) | (1 << 24)
        if key == view.focus:
            state |= 1 << 12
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
            name = dialog.title + " " + dialog.message if dialog else view.session.app.title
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
                view.set_focus(key)
                view.activate(*key)
                view.refresh()
                return "b", True
            return "s", {"GetName": "click", "GetLocalizedName": "Ativar",
                         "GetDescription": "Ativar", "GetKeyBinding": ""}[method]
        if interface == PROPS:
            target = wire.get("s")
            if target == APP:
                props = dict(ToolkitName=("s", "PyMTiger"), Version=("s", "1.1.0"),
                             AtspiVersion=("s", "2.1"), Id=("i", app_id))
            elif target == ACTION and actionable:
                props = dict(NActions=("i", 1))
            elif target == ACCESS:
                props = dict(Name=("s", name), Description=("s", ""),
                             Parent=("(so)", parent if root else (owner, ROOT)),
                             ChildCount=("i", len(nodes) if root else 0), Locale=("s", ""),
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

    def update():
        nonlocal nodes
        import struct
        current = snapshot(view)
        for path, (_, _, state) in current.items():
            old = nodes.get(path, ("", (), 0))[2]
            for bit, label in ((12, "focused"), (4, "checked")):
                if (old ^ state) & (1 << bit):
                    conn.send(4, {1: ("o", path), 2: ("s", "org.a11y.atspi.Event.Object"),
                                  3: ("s", "StateChanged")}, "siiva{sv}", label,
                              int(bool(state & (1 << bit))), 0, ("s", ""), [])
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
