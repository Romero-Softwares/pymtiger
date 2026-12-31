"""Captura de monitor e entrada opcional em sessão supervisionada."""
import os
import sys
from contextlib import contextmanager
from struct import pack

from .session import Frame, InputNotSent, InputRejected, Unavailable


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


def swap_red_blue(pixels):
    result = bytearray(pixels)
    result[::3] = pixels[2::3]
    result[2::3] = pixels[::3]
    return bytes(result)


def _convert_pixels(pixels, previous=None, converted=None, table=None):
    def convert(data):
        result = swap_red_blue(data)
        return result.translate(table) if table is not None else result

    if previous is None or converted is None or len(previous) != len(pixels):
        return convert(pixels)
    if pixels == previous:
        return converted
    # Blocos alinhados a pixels RGB. Compare antes de alocar as partes alteradas.
    block = 3 * 16384
    view = memoryview(pixels)
    changed = []
    for start in range(0, len(pixels), block):
        if not previous.startswith(view[start:start + block], start):
            changed.append(start)
            if len(changed) * block * 2 >= len(pixels):
                return convert(pixels)
    saved = memoryview(converted)
    parts = []
    offset = 0
    for start in changed:
        parts.append(saved[offset:start])
        offset = start + block
        parts.append(convert(pixels[start:offset]))
    parts.append(saved[offset:])
    return b"".join(parts)


def video_dib(frame, previous=None, dib=None):
    row = frame.width * 3
    padding = bytes(-row % 4)
    if not padding:
        if previous and (previous.width, previous.height) == (frame.width, frame.height):
            return _convert_pixels(frame.rgb, previous.rgb, dib)
        return swap_red_blue(frame.rgb)
    pixels = swap_red_blue(frame.rgb)
    return b"".join(pixels[i:i + row] + padding for i in range(0, len(pixels), row))


@contextmanager
def filtered_scale(dc):
    from ..win32_ui import P, I, bind, c, gdi, w
    mode = bind(gdi, "SetStretchBltMode", I, P, I)
    origin = bind(gdi, "SetBrushOrgEx", I, P, I, I, P)
    point = w.POINT()
    previous = mode(dc, 4)  # HALFTONE
    saved = previous and origin(dc, 0, 0, c.byref(point))
    try:
        yield
    finally:
        if previous:
            mode(dc, previous)
        if saved:
            origin(dc, point.x, point.y, None)


class Monitor:
    max_size = (1920, 1080)
    color_table = None

    def set_color_depth(self, bits):
        if bits not in (4, 6, 8):
            raise ValueError("Escolha 4, 6 ou 8 bits por canal.")
        levels = (1 << bits) - 1
        self.color_table = None if bits == 8 else bytes(
            round(round(v * levels / 255) * 255 / levels) for v in range(256))

    def __init__(self, selection):
        self.selection = selection

    def check(self):
        if self.selection not in monitors():
            raise Unavailable("Monitor alterado. Selecione novamente")

    def drop_folder(self, x, y, geometry):
        from .drop import shell_folder
        point = DesktopInput(self).point(x, y, geometry)
        self.check()
        with desktop():
            return shell_folder(*point)

    def capture(self):
        return self.capture_incremental(None)[0]

    def capture_incremental(self, reference):
        self.check()
        _, x, y, right, bottom = self.selection
        sw, sh = right - x, bottom - y
        scale = min(1, self.max_size[0] / sw, self.max_size[1] / sh)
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
                header = pack("<IiiHH6I", 40, width, -height, 1, 24, 0, 0, 0, 0, 0, 0)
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
                    with filtered_scale(dc):
                        copied = stretch(dc, 0, 0, width, height, screen, x, y, sw, sh, 0x00CC0020)
                if not copied:
                    raise Unavailable(f"Captura recusada pelo Windows ({c.get_last_error()})")
                if not gdi.GdiFlush():
                    raise Unavailable("Falha na cópia")
                row = width * 3
                stride = (row + 3) & ~3
                bgr = c.string_at(bits, stride * height)
            finally:
                if old:
                    gdi.SelectObject(dc, old)
                if bitmap:
                    gdi.DeleteObject(bitmap)
                if dc:
                    gdi.DeleteDC(dc)
                bind(user, "ReleaseDC", I, P, P)(None, screen)
        self.check()
        if stride != row:
            bgr = b"".join(bgr[i:i + row] for i in range(0, len(bgr), stride))
        table = self.color_table
        previous, converted = None, None
        if reference and reference[0] == table:
            _, previous, converted = reference
        pixels = _convert_pixels(bgr, previous, converted, table)
        return Frame(width, height, pixels), (table, bgr, pixels)


class DesktopInput:
    """Mantém apenas as entradas pressionadas pela sessão autorizada."""
    buttons = {"left": (2, 0), "right": (8, 0), "middle": (32, 0),
               "x1": (128, 1), "x2": (128, 2)}
    desktop_control = True
    keys = {"BackSpace": 8, "Return": 13, "Left": 37, "Up": 38,
            "Right": 39, "Down": 40, "Delete": 46, "Home": 36, "End": 35}

    def __init__(self, monitor):
        self.monitor = monitor
        self.target = None
        self.held = {}
        self.window = None

    def release(self):
        self.target = None
        for token in reversed(tuple(self.held)):
            try:
                self._up(token)
            except Unavailable:
                continue

    def _up(self, token):
        if token in self.held:
            self._send(**self.held[token])
            del self.held[token]

    def _keyboard(self, vk, extended, down):
        if (type(vk) is not int or not 8 <= vk <= 254 or
                type(extended) is not bool or type(down) is not bool):
            raise ValueError("Tecla inválida")
        token = vk, extended
        if not down:
            return self._up(token)
        if not self.target:
            return
        from ..win32_ui import P, bind, user
        self.monitor.check()
        with desktop():
            if bind(user, "GetForegroundWindow", P)() != self.target:
                return self.release()
            flags = int(extended)
            from ..win32_ui import I
            scan = bind(user, "MapVirtualKeyW", I, I, I)(vk, 0)
            self._send(single_key=(vk, scan, flags))
            self.held[token] = dict(single_key=(vk, scan, flags | 2))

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
        if event == ["release"]:
            return self.release()
        kind = event[0]
        if kind == "vk" and len(event) == 4:
            return self._keyboard(*event[1:])
        if kind in ("down", "up") and len(event) == 4 and event[1] in self.buttons:
            button = event[1]
            if kind == "up" and button not in self.held:
                return
        elif kind in ("wheel", "hwheel") and len(event) == 4 and type(event[1]) is int and -32768 <= event[1] <= 32767:
            button = None
        elif kind in ("left", "right", "move") and len(event) == 3:
            button = kind
        else:
            raise ValueError("Evento de mouse inválido")
        x, y = self.point(*event[-2:], geometry)
        if kind == "up":
            try:
                self._pointer("move", None, x, y, 0)
            finally:
                self._up(button)
            return
        self._pointer(kind, button, x, y, event[1])

    def _pointer(self, kind, button, x, y, delta):
        self.monitor.check()
        with desktop():
            from ..win32_ui import P, I, bind, c, user, w
            if kind in ("down", "left", "right"):
                self.target = None
            hit = bind(user, "WindowFromPoint", P, w.POINT)(w.POINT(x, y))
            root = bind(user, "GetAncestor", P, P, I)(hit, 2)
            pid = w.DWORD()
            owner = bind(user, "GetWindowThreadProcessId", w.DWORD, P, P)
            if not root or not owner(root, c.byref(pid)):
                return
            local = pid.value == os.getpid()
            # O menu da bandeja tem janela própria. Não liberar o painel de autorização.
            tray = getattr(self.window[1], "tray", None) if local and self.window else None
            if tray and tray.menu_hit(self.window[0], x, y):
                if kind != "move" and not (button == "left" and kind in ("down", "left")):
                    return
            elif local:
                if not self.window or root != self.window[0]:
                    return
                view = self.window[1]
                point = w.POINT(x, y)
                if not user.ScreenToClient(root, c.byref(point)):
                    return
                dpi = view.remote_dpi
                px, py = point.x * 96 // dpi, point.y * 96 // dpi
                if kind != "move":
                    if button != "left" or kind != "down":
                        return
                    if view.titlebar:
                        item = view.hit_test(px, py)
                        if py >= view.header or item not in (None, ("window", 0), ("window", 1)):
                            return
                    elif py >= 0:
                        return
            title = c.create_unicode_buffer(256)
            # A barra de tarefas pode ter título vazio sem erro de leitura.
            get_title = bind(user, "GetWindowTextW", I, P, P, I)
            c.set_last_error(0)
            if not local and not get_title(root, title, 256) and c.get_last_error():
                return
            if title.value.startswith("PyMTiger Remote"):
                return
            if not bind(user, "SetCursorPos", I, I, I)(x, y):
                if kind == "move" and not self.held:
                    # O próximo movimento traz a posição absoluta atualizada.
                    return
                raise InputNotSent("Cursor indisponível")
            if kind == "move":
                return
            if kind in ("wheel", "hwheel"):
                return self._send(single_mouse=(2048 if kind == "wheel" else 4096, delta))
            flag, data = self.buttons[button]
            if kind == "down":
                if button not in self.held:
                    self._send(single_mouse=(flag, data))
                    self.held[button] = dict(single_mouse=(flag * 2, data))
            else:
                self._send(mouse=flag)
            if not local:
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
    def _send(keys=(), mouse=0, single_mouse=None, single_key=None):
        from ..win32_ui import P, I, bind, c, user

        class Mouse(c.Structure):
            _fields_ = [("x", I), ("y", I), ("data", I), ("flags", I), ("time", I), ("extra", P)]

        class Key(c.Structure):
            _fields_ = [("vk", c.c_ushort), ("scan", c.c_ushort), ("flags", I), ("time", I), ("extra", P)]

        class Data(c.Union):
            _fields_ = [("mouse", Mouse), ("key", Key)]

        class Input(c.Structure):
            _fields_ = [("kind", I), ("data", Data)]

        if single_mouse:
            flags, data = single_mouse
            events = [Input(0, Data(mouse=Mouse(flags=flags, data=data)))]
        elif single_key:
            events = [Input(1, Data(key=Key(*single_key)))]
        elif mouse:
            events = [Input(0, Data(mouse=Mouse(flags=f))) for f in (mouse, mouse*2)]
        else:
            events = [Input(1, Data(key=Key(vk, scan, flags | up)))
                      for vk, scan, flags in keys for up in (0, 2)]
        count = len(events)
        send = bind(user, "SendInput", I, I, P, I)
        sent = send(count, (Input * count)(*events), c.sizeof(Input))
        if sent == 0:
            raise InputNotSent("Entrada recusada pelo Windows")
        if sent != count:
            raise InputRejected("Entrada recusada pelo Windows")
