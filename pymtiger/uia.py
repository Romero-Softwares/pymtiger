"""Provedor UI Automation de fragmentos para a janela Win32."""
import ctypes as c
from ctypes import wintypes as w
from uuid import UUID

from .atspi import snapshot
from .win_announce import functions

P, I, D = c.c_void_p, c.c_int, c.c_double
OUT = c.POINTER(P)
UNKNOWN, SIMPLE, FRAGMENT, ROOT = [UUID(value).bytes_le for value in (
    "00000000-0000-0000-c000-000000000046", "d6dd68d1-86fd-4332-8666-9abedea2d24c",
    "f7063da8-8359-439c-9297-bbc5299a7d87", "620ce2a5-ab8f-40a9-86cb-de3c75599b58")]
LIVE = {}
FOCUS = 0x8000 + 63
FOCUS_CHANGED = 20005
uia, ole = functions()
uia.UiaRaiseAutomationEvent.argtypes = (P, I)
uia.UiaReturnRawElementProvider.argtypes = (P, w.WPARAM, w.LPARAM, P)
uia.UiaReturnRawElementProvider.restype = c.c_ssize_t
ole.SafeArrayCreateVector.argtypes = (c.c_ushort, I, c.c_ulong)
ole.SafeArrayCreateVector.restype = P
ole.SafeArrayPutElement.argtypes = (P, c.POINTER(I), P)
user = c.WinDLL("user32")
user.GetFocus.restype = P
user.ClientToScreen.argtypes = (P, c.POINTER(w.POINT))
user.PostMessageW.argtypes = (P, w.UINT, w.WPARAM, w.LPARAM)


class Variant(c.Structure):
    _fields_ = [("vt", c.c_ushort), ("reserved", c.c_ushort*3), ("data", P*2)]


class Provider:
    def __init__(self, tree, path, number):
        self.tree, self.path, self.number = tree, path, number
        self.refs = 0
        self.interfaces = {}
        self.keep = []
        self.table(SIMPLE, (self.options, c.POINTER(I)), (self.empty, I, OUT),
                   (self.prop, I, c.POINTER(Variant)), (self.host, OUT))
        self.table(FRAGMENT, (self.navigate, I, OUT), (self.runtime, OUT),
                   (self.bounds, c.POINTER(D)), (self.empty, OUT), (self.focus,),
                   (self.root, OUT))
        if not path:
            self.table(ROOT, (self.hit, D, D, OUT), (self.focused, OUT))

    def table(self, iid, *methods):
        def wrap(fn, *args):
            def invoke(this, *values):
                try:
                    return fn(*values)
                except Exception:
                    return -2147467259
            return c.WINFUNCTYPE(I, P, *args)(invoke)
        base = [(self.query, P, OUT), (self.add,), (self.release,)]
        callbacks = [wrap(*spec) for spec in (*base, *methods)]
        table = (P*len(callbacks))(*(c.cast(fn, P) for fn in callbacks))
        instance = P(c.addressof(table))
        self.keep.extend((callbacks, table, instance))
        self.interfaces[iid] = c.addressof(instance)

    def add(self):
        self.refs += 1
        LIVE[id(self)] = self
        return self.refs

    def release(self):
        self.refs -= 1
        if not self.refs:
            LIVE.pop(id(self), None)
        return self.refs

    def query(self, iid, out):
        key = c.string_at(iid, 16)
        out[0] = self.interfaces.get(SIMPLE if key == UNKNOWN else key)
        if not out[0]:
            return -2147467262
        self.add()
        return 0

    def options(self, out):
        out[0] = 2
        return 0

    def empty(self, *args):
        args[-1][0] = None
        return 0

    def host(self, out):
        if self.path or not self.tree.hwnd:
            return self.empty(out)
        return uia.UiaHostProviderFromHwnd(self.tree.hwnd, out)

    def prop(self, key, out):
        c.memset(out, 0, c.sizeof(Variant))
        if self.path not in self.tree.nodes:
            return -2147220991
        name, role, state, _, _ = self.tree.nodes[self.path]
        item = out.contents
        if key in (30005, 30011, 30024):
            value = {30005: name, 30011: self.path, 30024: "PyMTiger"}[key]
            item.vt, item.data[0] = 8, ole.SysAllocString(value)
        elif key == 30003:
            types = {"entry": 50004, "check box": 50002, "combo box": 50003,
                     "slider": 50015, "progress bar": 50012, "page tab": 50019,
                     "page tab list": 50018, "tree": 50023, "application": 50032}
            item.vt, item.data[0] = 3, types.get(role, 50000)
        elif key == 30022:
            item.vt, item.data[0] = 11, 0 if state & (1 << 25) else 65535
        elif key in (30008, 30009, 30010, 30016, 30017):
            bit = {30008: 12, 30009: 11, 30010: 8}.get(key)
            item.vt = 11
            item.data[0] = 65535 if bit is None or state & (1 << bit) else 0
        return 0

    def give(self, path, out, iid=FRAGMENT):
        out[0] = None
        if path in self.tree.nodes:
            provider = self.tree.providers[path]
            provider.add()
            out[0] = provider.interfaces[iid]
        return 0

    def navigate(self, direction, out):
        paths = list(self.tree.nodes)
        target = None
        if not self.path and len(paths) > 1 and direction in (3, 4):
            target = paths[1 if direction == 3 else -1]
        elif self.path and self.path in paths:
            index = paths.index(self.path)
            if direction == 0:
                target = ""
            elif direction == 1 and index+1 < len(paths):
                target = paths[index+1]
            elif direction == 2 and index > 1:
                target = paths[index-1]
        return self.give(target, out)

    def runtime(self, out):
        if not self.path:
            return self.empty(out)
        out[0] = ole.SafeArrayCreateVector(3, 0, 2)
        if not out[0]:
            return -2147024882
        for i, value in enumerate((3, self.number)):
            status = ole.SafeArrayPutElement(out[0], c.byref(I(i)), c.byref(I(value)))
            if status < 0:
                return status
        return 0

    def bounds(self, out):
        for i, value in enumerate(self.tree.nodes[self.path][3]):
            out[i] = value
        return 0

    def focus(self):
        if self.tree.hwnd and self.path in self.tree.nodes:
            if user.PostMessageW(self.tree.hwnd, FOCUS, self.number, 0):
                return 0
        return -2147467259

    def root(self, out):
        return self.give("", out, ROOT)

    def hit(self, x, y, out):
        for path, node in reversed(tuple(self.tree.nodes.items())):
            a, b, width, height = node[3]
            if a <= x < a+width and b <= y < b+height:
                return self.give(path, out)
        return self.empty(out)

    def focused(self, out):
        path = next((p for p, node in self.tree.nodes.items() if node[2] & 4096), None)
        return self.give(path, out)


def items(view):
    if hasattr(view, "accessible_items"):
        yield from view.accessible_items()
        return
    for path, (name, role, state) in snapshot(view).items():
        _, kind, index = path.rsplit("_", 2)
        key = kind, int(index)
        box = view.search.boxes[key[1]] if kind == "search" else view.boxes[key]
        yield path, name, role[1], state, box, key


class Tree:
    def __init__(self, hwnd):
        self.hwnd = hwnd
        self.providers = {}
        self.nodes = {}

    def update(self, view, dpi, *, announce=True):
        previous = next((p for p, node in self.nodes.items() if node[2] & 4096), None)
        active = user.GetFocus() == self.hwnd
        current = None
        origin = w.POINT()
        user.ClientToScreen(self.hwnd, c.byref(origin))
        scale = dpi/96
        nodes = {"": (view.session.app.title, "application", 256 | (1 << 25),
                      (origin.x, origin.y, view.width*scale, view.height*scale), None)}
        for path, name, role, state, bounds, key in items(view):
            if not active:
                state &= ~4096
            elif state & 4096:
                current = path
            x, y, width, height = bounds
            box = origin.x+x*scale, origin.y+y*scale, width*scale, height*scale
            nodes[path] = name, role, state, box, key
        for path in nodes:
            if path not in self.providers:
                self.providers[path] = Provider(self, path, len(self.providers)+1)
        self.nodes = nodes
        self._dialog = getattr(view.session, "dialog", None)
        if announce and current and current != previous and uia.UiaClientsAreListening():
            uia.UiaRaiseAutomationEvent(self.providers[current].interfaces[SIMPLE], FOCUS_CHANGED)

    def result(self, wp, lp):
        return uia.UiaReturnRawElementProvider(self.hwnd, wp, lp,
                                               self.providers[""].interfaces[SIMPLE])

    def focus(self, view, number):
        for path, node in self.nodes.items():
            if self.providers[path].number != number or node[4] is None:
                continue
            if hasattr(view, "focus_item"):
                view.focus_item(node[4])
                return
            kind, index = node[4]
            # Um pedido pode chegar entre o fechamento do diálogo e update().
            if self._dialog is not view.session.dialog:
                return
            if kind == "search":
                if view.search and view.search.index != index:
                    view.search.select(index)
                    view.refresh()
                return
            if getattr(view, "search", None):
                return
            if view.enabled(node[4]):
                view.set_focus(node[4])
                view.refresh()
                return
