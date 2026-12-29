"""Captura de monitor e entrada opcional em sessão supervisionada."""
import os
import sys
from contextlib import contextmanager
from struct import pack

from .session import Frame, Unavailable


@contextmanager
def desktop():
    if sys.platform != "win32":
        raise Unavailable("Captura exige Windows")
    from ..win32_ui import P, I, bind, c, user, set_awareness
    previous = set_awareness(-4) if set_awareness else None
    if not previous:
        raise Unavailable("DPI por monitor indisponível")
    try:
        wts = c.WinDLL("wtsapi32")
        query = bind(wts, "WTSQuerySessionInformationW", I, P, I, I, P, P)
        data, length = P(), I()
        # WTS_CURRENT_SESSION, WTSConnectState, WTSActive.
        if not query(None, -1, 8, c.byref(data), c.byref(length)):
            raise Unavailable("Sessão do Windows indisponível")
        try:
            if not data or length.value < 4 or c.cast(data, c.POINTER(I))[0] != 0:
                raise Unavailable("Sessão do Windows inativa")
        finally:
            bind(wts, "WTSFreeMemory", None, P)(data)
        handle = bind(user, "OpenInputDesktop", P, I, I, I)(0, 0, 1)
        if not handle:
            raise Unavailable("Área de trabalho indisponível")
        try:
            name = c.create_unicode_buffer(256)
            size = I()
            info = bind(user, "GetUserObjectInformationW", I, P, I, P, I, P)
            if not info(handle, 2, name, c.sizeof(name), c.byref(size)) or name.value.lower() != "default":
                raise Unavailable("Área de trabalho protegida")
        finally:
            bind(user, "CloseDesktop", I, P)(handle)
        yield
    finally:
        set_awareness(previous)


def monitors():
    with desktop():
        from ..win32_ui import P, I, bind, c, user, w
        result = []

        @c.WINFUNCTYPE(I, P, P, c.POINTER(w.RECT), w.LPARAM)
        def collect(handle, dc, rect, data):
            box = rect.contents
            result.append((handle, box.left, box.top, box.right, box.bottom))
            return 1

        if not bind(user, "EnumDisplayMonitors", I, P, P, P, w.LPARAM)(None, None, collect, 0):
            raise Unavailable("Falha ao listar monitores")
        return result


class Monitor:
    def __init__(self, selection):
        self.selection = selection

    def check(self):
        if self.selection not in monitors():
            raise Unavailable("Monitor alterado. Selecione novamente")

    def capture(self):
        self.check()
        _, x, y, right, bottom = self.selection
        sw, sh = right - x, bottom - y
        scale = min(1, 1920 / sw, 1080 / sh)
        width, height = max(1, round(sw * scale)), max(1, round(sh * scale))
        if not (0 < width <= 4096 and 0 < height <= 4096 and width*height <= 9_000_000):
            raise Unavailable("Resolução fora do limite")
        with desktop():
            from ..win32_ui import P, I, bind, c, gdi, user
            screen = bind(user, "GetDC", P, P)(None)
            if not screen:
                raise Unavailable("Sem acesso ao monitor")
            dc = bitmap = old = None
            try:
                dc = gdi.CreateCompatibleDC(screen)
                bits = P()
                header = pack("<IiiHH6I", 40, width, -height, 1, 32, 0, 0, 0, 0, 0, 0)
                bitmap = gdi.CreateDIBSection(screen, header, 0, c.byref(bits), None, 0)
                if not dc or not bitmap or not bits:
                    raise Unavailable("Superfície indisponível")
                old = gdi.SelectObject(dc, bitmap)
                if not old:
                    raise Unavailable("Bitmap indisponível")
                if (width, height) == (sw, sh):
                    copied = gdi.BitBlt(dc, 0, 0, width, height, screen, x, y, 0x00CC0020)
                else:
                    stretch = bind(gdi, "StretchBlt", I, P, I, I, I, I, P, I, I, I, I, I)
                    copied = stretch(dc, 0, 0, width, height, screen, x, y, sw, sh, 0x00CC0020)
                if not copied:
                    raise Unavailable(f"Captura recusada pelo Windows ({c.get_last_error()})")
                if not gdi.GdiFlush():
                    raise Unavailable("Falha na cópia")
                bgra = c.string_at(bits, width*height*4)
            finally:
                if old:
                    gdi.SelectObject(dc, old)
                if bitmap:
                    gdi.DeleteObject(bitmap)
                if dc:
                    gdi.DeleteDC(dc)
                bind(user, "ReleaseDC", I, P, P)(None, screen)
        self.check()
        rgb = bytearray(width*height*3)
        for index in range(3):
            rgb[index::3] = bgra[2-index::4]
        return Frame(width, height, bytes(rgb))


class DesktopInput:
    """Cliques completos e teclas completas, sem manter botões pressionados."""
    desktop_control = True
    keys = {"BackSpace": 8, "Return": 13, "Left": 37, "Up": 38,
            "Right": 39, "Down": 40, "Delete": 46, "Home": 36, "End": 35}

    def __init__(self, monitor):
        self.monitor = monitor
        self.target = None

    def release(self):
        self.target = None

    def point(self, x, y, geometry):
        w, h = geometry
        if type(x) is not int or type(y) is not int or not (0 <= x < w and 0 <= y < h):
            raise ValueError("Ponto fora da imagem")
        _, a, b, r, d = self.monitor.selection
        return a + x * (r-a) // w, b + y * (d-b) // h

    def event(self, event, geometry):
        if type(event) is not list or not event:
            raise ValueError("Evento inválido")
        if len(event) == 2 and event[0] == "key" and event[1] in self.keys:
            return self._type([(self.keys[event[1]], 0, 0)])
        if len(event) != 3 or event[0] not in ("left", "right"):
            raise ValueError("Clique inválido")
        x, y = self.point(*event[1:], geometry)
        self.release()
        self.monitor.check()
        with desktop():
            from ..win32_ui import P, I, bind, c, user, w
            hit = bind(user, "WindowFromPoint", P, w.POINT)(w.POINT(x, y))
            root = bind(user, "GetAncestor", P, P, I)(hit, 2)
            pid = w.DWORD()
            owner = bind(user, "GetWindowThreadProcessId", w.DWORD, P, P)
            if not root or not owner(root, c.byref(pid)) or pid.value == os.getpid():
                return
            title = c.create_unicode_buffer(256)
            if not bind(user, "GetWindowTextW", I, P, P, I)(root, title, 256):
                return
            if title.value.startswith("PyMTiger Remote"):
                return
            if not bind(user, "SetCursorPos", I, I, I)(x, y):
                raise Unavailable("Cursor indisponível")
            flag = 2 if event[0] == "left" else 8
            self._send(mouse=flag)
            self.target = root

    def insert(self, text):
        units = text.replace("\n", "\r").encode("utf-16-le")
        self._type([(0, a + (b << 8), 4) for a, b in zip(units[::2], units[1::2])])

    def _type(self, keys):
        if not self.target:
            return
        self.monitor.check()
        with desktop():
            from ..win32_ui import P, bind, user
            if bind(user, "GetForegroundWindow", P)() != self.target:
                self.release()
                return
            self._send(keys)

    @staticmethod
    def _send(keys=(), mouse=0):
        from ..win32_ui import P, I, bind, c, user

        class Mouse(c.Structure):
            _fields_ = [("x", I), ("y", I), ("data", I), ("flags", I), ("time", I), ("extra", P)]

        class Key(c.Structure):
            _fields_ = [("vk", c.c_ushort), ("scan", c.c_ushort), ("flags", I), ("time", I), ("extra", P)]

        class Data(c.Union):
            _fields_ = [("mouse", Mouse), ("key", Key)]

        class Input(c.Structure):
            _fields_ = [("kind", I), ("data", Data)]

        if mouse:
            events = [Input(0, Data(mouse=Mouse(flags=f))) for f in (mouse, mouse*2)]
        else:
            events = [Input(1, Data(key=Key(vk, scan, flags | up)))
                      for vk, scan, flags in keys for up in (0, 2)]
        count = len(events)
        send = bind(user, "SendInput", I, I, P, I)
        if send(count, (Input * count)(*events), c.sizeof(Input)) != count:
            raise Unavailable("Entrada recusada pelo Windows")
