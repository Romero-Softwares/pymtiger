"""Ponte opcional AT-SPI2 sobre o barramento de acessibilidade da sessão."""
import os

from .ui import Slider, ProgressBar, Tabs, TreeView, FilePicker

BASE = "/org/a11y/atspi/accessible"
ROOT = BASE + "/root"
NULL = ("", BASE + "/null")
ACCESS = "org.a11y.atspi.Accessible"
APP = "org.a11y.atspi.Application"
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
    import dbus
    import dbus.service
    from dbus.mainloop.glib import DBusGMainLoop
    from gi.repository import GLib
    loop = DBusGMainLoop()
    session = dbus.SessionBus(private=True, mainloop=loop)
    resources.callback(session.close)
    bus = session.get_object("org.a11y.Bus", "/org/a11y/bus")
    address = bus.GetAddress(dbus_interface="org.a11y.Bus")
    conn = dbus.bus.BusConnection(address, mainloop=loop)
    resources.callback(conn.close)
    owner = conn.get_unique_name()
    method = dbus.service.method

    class Tree(dbus.service.FallbackObject):
        parent = NULL
        app_id = 0
        nodes = {}

        def node(self, path):
            if path == ROOT:
                dialog = view.session.dialog
                title = dialog.title + " " + dialog.message if dialog else view.session.app.title
                return title, (75, "application"), 1 << 30
            return self.nodes[path]

        @method(PROPS, in_signature="s", out_signature="a{sv}", path_keyword="path")
        def GetAll(self, interface, path=None):
            if interface == APP:
                return dict(ToolkitName="PyMTiger", Version="0.5", AtspiVersion="2.1",
                            Id=dbus.Int32(self.app_id))
            name = self.node(path)[0]
            parent = self.parent if path == ROOT else (owner, ROOT)
            return dict(Name=name, Description="", Parent=dbus.Struct(parent, signature="so"),
                        ChildCount=dbus.Int32(len(self.nodes) if path == ROOT else 0),
                        Locale="", AccessibleId=path.rsplit("/", 1)[-1])

        @method(PROPS, in_signature="ss", out_signature="v", path_keyword="path")
        def Get(self, interface, prop, path=None):
            return self.GetAll(interface, path)[prop]

        @method(PROPS, in_signature="ssv", out_signature="")
        def Set(self, interface, prop, value):
            if interface == APP and prop == "Id":
                self.app_id = int(value)

        @method(ACCESS, out_signature="a(so)", path_keyword="path")
        def GetChildren(self, path=None):
            return [(owner, p) for p in self.nodes] if path == ROOT else []

        @method(ACCESS, in_signature="i", out_signature="(so)", path_keyword="path")
        def GetChildAtIndex(self, index, path=None):
            children = self.GetChildren(path)
            return children[index] if 0 <= index < len(children) else NULL

        @method(ACCESS, out_signature="i", path_keyword="path")
        def GetIndexInParent(self, path=None):
            return -1 if path == ROOT else list(self.nodes).index(path)

        @method(ACCESS, out_signature="(so)")
        def GetApplication(self):
            return owner, ROOT

        @method(ACCESS, out_signature="as", path_keyword="path")
        def GetInterfaces(self, path=None):
            return [ACCESS, APP] if path == ROOT else [ACCESS]

        @method(ACCESS, out_signature="u", path_keyword="path")
        def GetRole(self, path=None):
            return self.node(path)[1][0]

        @method(ACCESS, out_signature="s", path_keyword="path")
        def GetRoleName(self, path=None):
            return self.node(path)[1][1]

        @method(ACCESS, out_signature="au", path_keyword="path")
        def GetState(self, path=None):
            return [self.node(path)[2], 0]

        @method(ACCESS, out_signature="a{ss}")
        def GetAttributes(self):
            return {}

        @method(ACCESS, out_signature="a(ua(so))")
        def GetRelationSet(self):
            return []

    tree = Tree(conn, BASE)
    resources.callback(tree.remove_from_connection)
    tree.nodes = snapshot(view)
    registry = conn.get_object("org.a11y.atspi.Registry", ROOT, introspect=False)
    tree.parent = registry.Embed((owner, dbus.ObjectPath(ROOT)),
                                 dbus_interface="org.a11y.atspi.Socket", signature="(so)")
    context = GLib.MainContext.default()

    def update():
        current = snapshot(view)
        for path, (_, _, state) in current.items():
            old = tree.nodes.get(path, ("", (), 0))[2]
            for bit, label in ((12, "focused"), (4, "checked")):
                if (old ^ state) & (1 << bit):
                    signal = dbus.lowlevel.SignalMessage(path, "org.a11y.atspi.Event.Object",
                                                         "StateChanged")
                    signal.append(label, int(bool(state & (1 << bit))), 0, "", {},
                                  signature="siiva{sv}")
                    conn.send_message(signal)
        tree.nodes = current
        for _ in range(32):
            if not context.iteration(False):
                break
    update.owner = owner
    return update
