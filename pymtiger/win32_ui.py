"""Janela Win32 e superfície GDI sem controles do sistema."""
import ctypes as c
from array import array
from itertools import chain, groupby, islice
from ctypes import wintypes as w
from functools import lru_cache
from pathlib import Path
from struct import pack
from time import monotonic, sleep
from .repaint import BOXES, damage as _damage, interpolate, padding, needs_backdrop
from .shadow import pixels
from .gradient import strip
from .compositor import blend
from . import raster

P, I, S = c.c_void_p, c.c_int, c.c_wchar_p
proc = c.WINFUNCTYPE(c.c_ssize_t, P, w.UINT, w.WPARAM, w.LPARAM)
user, gdi = c.WinDLL("user32", use_last_error=True), c.WinDLL("gdi32")


def _wait_for_copy(deadline):
    remaining = deadline - monotonic()
    if remaining > 0:
        sleep(remaining)


def _next_frame(deadline, now, period):
    # Compensa pequenos atrasos sem acumular quadros após uma pausa.
    if now >= deadline + period:
        return now + period
    return deadline + period


class Class(c.Structure):
    _fields_ = [("style", w.UINT), ("callback", proc), ("extra", I), ("window", I),
                ("instance", P), ("icon", P), ("cursor", P), ("brush", P),
                ("menu", S), ("name", S)]


class Paint(c.Structure):
    _fields_ = [("dc", P), ("erase", I), ("rect", w.RECT), ("restore", I),
                ("update", I), ("reserved", c.c_byte * 32)]


def bind(lib, name, result, *args):
    api = getattr(lib, name)
    api.argtypes, api.restype = args, result
    return api


module = bind(c.windll.kernel32, "GetModuleHandleW", P, S)
bind(user, "RegisterClassW", w.ATOM, P)
bind(user, "UnregisterClassW", I, S, P)
bind(user, "LoadCursorW", P, P, P)
bind(user, "GetForegroundWindow", P)
bind(user, "SetCursor", P, P)
bind(user, "ClientToScreen", I, P, P)
bind(user, "ClipCursor", I, P)
bind(user, "SetCursorPos", I, I, I)
bind(user, "GetCursorPos", I, P)
bind(user, "TrackMouseEvent", I, P)


class MouseTrack(c.Structure):
    _fields_ = [("size", w.DWORD), ("flags", w.DWORD), ("window", P), ("time", w.DWORD)]


bind(user, "CreateIcon", P, P, I, I, w.BYTE, w.BYTE, P, P)
bind(user, "DestroyIcon", I, P)
bind(user, "LoadImageW", P, P, S, w.UINT, I, I, w.UINT)
bind(user, "CreateWindowExW", P, w.DWORD, S, S, w.DWORD, I, I, I, I, P, P, P, P)
bind(user, "DefWindowProcW", c.c_ssize_t, P, w.UINT, w.WPARAM, w.LPARAM)
bind(user, "BeginPaint", P, P, P)
bind(user, "EndPaint", I, P, P)
bind(user, "InvalidateRect", I, P, P, I)
bind(user, "GetMessageW", I, P, P, I, I)
bind(user, "PeekMessageW", I, P, P, I, I, I)
bind(user, "IsIconic", I, P)
bind(user, "DispatchMessageW", c.c_ssize_t, P)
bind(user, "DestroyWindow", I, P)
bind(user, "IsWindowVisible", I, P)
bind(user, "ShowWindow", I, P, I)
bind(user, "ScreenToClient", I, P, P)
bind(user, "IsZoomed", I, P)
bind(user, "PostMessageW", I, P, w.UINT, w.WPARAM, w.LPARAM)
bind(user, "SetWindowPos", I, P, P, I, I, I, I, w.UINT)
bind(user, "GetClientRect", I, P, P)
if hasattr(user, "SetThreadDpiAwarenessContext") and hasattr(user, "GetDpiForWindow"):
    set_awareness = bind(user, "SetThreadDpiAwarenessContext", P, P)
    window_dpi = bind(user, "GetDpiForWindow", w.UINT, P)
else:
    set_awareness = window_dpi = None
bind(user, "SetCapture", P, P)
bind(user, "SetTimer", c.c_size_t, P, c.c_size_t, w.UINT, P)
bind(user, "KillTimer", I, P, c.c_size_t)
bind(user, "SystemParametersInfoW", I, w.UINT, w.UINT, P, w.UINT)
bind(gdi, "CreateCompatibleDC", P, P)
bind(gdi, "CreateCompatibleBitmap", P, P, I, I)
bind(gdi, "CreateBitmap", P, I, I, I, I, P)
bind(gdi, "SetViewportOrgEx", I, P, I, I, P)
bind(gdi, "SetMapMode", I, P, I)
bind(gdi, "SetWindowExtEx", I, P, I, I, P)
bind(gdi, "SetViewportExtEx", I, P, I, I, P)
bind(gdi, "DeleteDC", I, P)
bind(gdi, "BitBlt", I, P, I, I, I, I, P, I, I, w.DWORD)
bind(gdi, "StretchDIBits", I, P, I, I, I, I, I, I, I, I, P, P, w.UINT, w.DWORD)
bind(gdi, "SelectObject", P, P, P)
bind(gdi, "DeleteObject", I, P)
bind(gdi, "CreateFontW", P, *([I] * 13), S)
bind(gdi, "SetBkMode", I, P, I)
bind(gdi, "SetTextAlign", I, P, I)
bind(gdi, "SetTextColor", w.DWORD, P, w.DWORD)
bind(gdi, "TextOutW", I, P, I, I, S, I)
bind(gdi, "GetTextExtentPoint32W", I, P, S, I, P)
bind(gdi, "CreateDIBSection", P, P, P, w.UINT, P, P, w.DWORD)
bind(gdi, "GdiFlush", I)
bind(gdi, "LPtoDP", I, P, P, I)
bind(gdi, "SetPixelV", I, P, I, I, w.DWORD)


@lru_cache(maxsize=64)
def rgb(color):
    return int.from_bytes(bytes.fromhex(color[1:]), "little")


@lru_cache(maxsize=2048)
def measure(text, size, weight=600, family="Segoe UI"):
    """Largura lógica da mesma fonte usada pela superfície."""
    dc = gdi.CreateCompatibleDC(None)
    font = gdi.CreateFontW(-size, 0, 0, 0, weight, 0, 0, 0, 1, 0, 0, 5, 0, family)
    old = gdi.SelectObject(dc, font)
    try:
        bounds = w.SIZE()
        units = len(text.encode("utf-16-le"))//2
        if not old or not gdi.GetTextExtentPoint32W(dc, text, units, c.byref(bounds)):
            raise c.WinError()
        return bounds.cx
    finally:
        gdi.SelectObject(dc, old)
        gdi.DeleteObject(font)
        gdi.DeleteDC(dc)


def fit_text(text, width, size, weight=600, family="Segoe UI"):
    if measure(text, size, weight, family) <= width:
        return text
    from .editing import boundaries
    stops = boundaries(text)
    lo, hi = 0, len(stops)-1
    while hi-lo > 1:
        mid = (lo+hi)//2
        if measure(text[:stops[mid]]+"…", size, weight, family) <= width:
            lo = mid
        else:
            hi = mid
    return text[:stops[lo]]+"…"


class Surface:
    def plot_bgra(self, x, y, width, height, data):
        if width <= 0 or height <= 0 or not isinstance(data, bytes) or len(data) != width*height*4:
            raise ValueError("Quadro de curva inválido")
        source = (I * 10)(40, width, height, (32 << 16) | 1)
        if gdi.StretchDIBits(self.dc, x, y, width, height, 0, 0, width, height,
                             data, source, 0, 0xCC0020) == -1:
            raise c.WinError()

    def __init__(self, dc, bits, size, dpi=96):
        self.scale = dpi / 96
        self.bits, self.size = bits, size
        self.dc = dc
        self.fonts = {}
        gdi.SetBkMode(dc, 1)

    def text(self, x, y, value, color, size, anchor, weight, family="Segoe UI", fallback=None):
        key = size, weight, family
        if key not in self.fonts:
            self.fonts[key] = gdi.CreateFontW(-size, 0, 0, 0, weight, 0, 0, 0,
                                              1, 0, 0, 5, 0, family)
        old = gdi.SelectObject(self.dc, self.fonts[key])
        gdi.SetTextAlign(self.dc, 24 | {"middle": 6, "end": 2}.get(anchor, 0))
        gdi.SetTextColor(self.dc, rgb(color))
        gdi.TextOutW(self.dc, round(x), round(y), value, len(value.encode("utf-16-le")) // 2)
        gdi.SelectObject(self.dc, old)

    def _map(self, points):
        coords = (w.POINT * len(points))(*((round(x), round(y)) for x, y in points))
        if not gdi.LPtoDP(self.dc, coords, len(points)) or not gdi.GdiFlush():
            raise c.WinError()
        array = c.c_ubyte * (4*self.size[0]*self.size[1])
        return memoryview(array.from_address(self.bits.value)).cast("B"), coords

    def rect(self, x, y, width, height, fill, radius, stroke, thickness):
        target, (a, b) = self._map(((x, y), (x+width, y+height)))
        raster.rect(target, self.size, (a.x, a.y, b.x, b.y), fill,
                    round(radius*self.scale), stroke, round(thickness*self.scale))

    def overlay(self, x, y, width, height, fill, radius, opacity):
        alpha = round(opacity * 255)
        if not alpha or not width or not height:
            return
        color = bytes.fromhex(fill[1:])[::-1] + bytes([255])
        self._blend(x, y, width, height, 1, 1, color, alpha, radius)

    def smooth_gradient(self, x, y, width, height, start, end, a, b, horizontal):
        if not a and not b:
            return
        sw, sh = (width, 1) if horizontal else (1, height)
        data = strip(max(sw, sh), start, end, a, b)
        self._blend(x, y, width, height, sw, sh, data, 255)

    def effect(self, x, y, width, height, radius, effect):
        from .effect_pixels import paint
        target, (a, b) = self._map(((round(x), round(y)), (round(x+width), round(y+height))))
        paint(target, self.size, (a.x, a.y, b.x, b.y), round(radius*self.scale), effect, self.scale)

    def shadow(self, x, y, width, height, fill, radius, opacity, blur):
        if not blur:
            return self.overlay(x, y, width, height, fill, radius, opacity)
        alpha = round(opacity * 255)
        if not alpha or not width or not height:
            return
        pad = 3 * blur
        sw, sh = width + 2 * pad, height + 2 * pad
        data = pixels(width, height, radius, blur, fill)
        self._blend(x-pad, y-pad, sw, sh, sw, sh, data, alpha)

    def _blend(self, x, y, width, height, sw, sh, data, alpha, radius=0):
        target, (a, b, corner) = self._map(((x, y), (x+width, y+height), (x+radius, y)))
        blend(target, self.size, (a.x, a.y, b.x, b.y), data, (sw, sh),
              alpha, corner.x-a.x)

    def _vector(self, points):
        # Mantém coordenadas fracionárias até a rasterização.
        target, (origin,) = self._map(((0, 0),))
        return target, [(origin.x+x*self.scale, origin.y+y*self.scale) for x, y in points]

    def ellipse(self, x, y, rx, ry, fill):
        target, (center,) = self._vector(((x, y),))
        raster.ellipse(target, self.size, *center, rx*self.scale, ry*self.scale, fill)

    def circle(self, x, y, radius, color):
        self.ellipse(x, y, radius, radius, color)

    def polygon(self, points, fill, stroke, thickness=0.7):
        target, coords = self._vector(points)
        raster.polygon(target, self.size, coords, fill, stroke, thickness*self.scale)

    def bezier(self, points, color, thickness, dashed):
        target, coords = self._vector(points)
        raster.bezier(target, self.size, coords, color, thickness*self.scale,
                      5*self.scale if dashed else 0)

    def line(self, points, color, thickness, dashed):
        if len(points) < 2:
            return
        target, coords = self._vector(points)
        raster.line(target, self.size, coords, color,
                    max(1, thickness*self.scale), 5*self.scale if dashed else 0)

    def segment(self, x1, y1, x2, y2, color, thickness, dashed):
        self.line(((x1, y1), (x2, y2)), color, thickness, dashed)


bind(gdi, "GetStockObject", w.HANDLE, w.INT)
bind(gdi, "SetDCBrushColor", w.DWORD, w.HDC, w.DWORD)
bind(gdi, "SetDCPenColor", w.DWORD, w.HDC, w.DWORD)
bind(gdi, "Polygon", w.BOOL, w.HDC, c.POINTER(w.POINT), w.INT)
bind(gdi, "Polyline", w.BOOL, w.HDC, c.POINTER(w.POINT), w.INT)
bind(gdi, "PolyPolyline", w.BOOL, w.HDC, c.POINTER(w.POINT), c.POINTER(w.DWORD), w.DWORD)
bind(gdi, "CreatePen", w.HANDLE, w.INT, w.INT, w.DWORD)


def _vertices(points):
    # POINT contém dois LONG consecutivos. A vista mantém o buffer vivo.
    coords = array("l", map(round, chain.from_iterable(points)))
    return (w.POINT * len(points)).from_buffer(coords)


vertices_gdi = lru_cache(maxsize=2048)(_vertices)


@lru_cache(maxsize=1)
def _plot_gdiplus():
    """Inicialização sob demanda, com Polyline como alternativa ao GDI+."""
    import atexit

    class Startup(c.Structure):
        _fields_ = [("version", w.DWORD), ("callback", P),
                    ("no_thread", I), ("no_codecs", I)]

    try:
        lib = c.WinDLL("gdiplus")
        bind(lib, "GdiplusStartup", I, P, P, P)
        bind(lib, "GdiplusShutdown", None, P)
        bind(lib, "GdipCreateBitmapFromScan0", I, I, I, I, I, P, P)
        bind(lib, "GdipDisposeImage", I, P)
        bind(lib, "GdipGetImageGraphicsContext", I, P, P)
        bind(lib, "GdipDeleteGraphics", I, P)
        bind(lib, "GdipSetSmoothingMode", I, P, I)
        bind(lib, "GdipSetPixelOffsetMode", I, P, I)
        bind(lib, "GdipCreatePen1", I, w.DWORD, c.c_float, I, P)
        bind(lib, "GdipDeletePen", I, P)
        bind(lib, "GdipSetPenLineJoin", I, P, I)
        bind(lib, "GdipDrawLines", I, P, P, P, I)
        bind(lib, "GdipCreateSolidFill", I, w.DWORD, P)
        bind(lib, "GdipDeleteBrush", I, P)
        bind(lib, "GdipFillEllipse", I, P, P, *([c.c_float] * 4))
    except (OSError, AttributeError):
        return None
    token = P()
    if lib.GdiplusStartup(c.byref(token), c.byref(Startup(1)), None):
        return None
    atexit.register(lib.GdiplusShutdown, token)
    return lib


def damage(before, after):
    """Limite a faixa ao conteúdo móvel quando o fundo CPU for idêntico."""
    if before is after:
        return None
    if (not hasattr(after, "cpu_curves")
            or not hasattr(before, "cpu_curves")
            or not getattr(after, "reuse_bitmap", False)
            or not getattr(before, "reuse_bitmap", False)
            or (before.width, before.height) != (after.width, after.height)):
        return _damage(before, after)
    split = after.dynamic_start
    if (before.dynamic_start != split or before.commands[:split] != after.commands[:split]
            or any(cmd.operation == "effect" for cmd in islice(after.commands, split))):
        return _damage(before, after)
    from math import ceil, floor
    from operator import itemgetter

    # Inclua também os traços antigos que sumiram ou se dividiram numa lacuna.
    # A largura inteira cobre os rótulos, mesmo com substituição de fonte.
    top, bottom = after.height, 0
    if before.commands[split:] == after.commands[split:]:
        return None
    # O zoom central mantém as leituras mesmo quando uma lacuna divide
    # o traço. Compare os textos em ordem, sem depender do número de linhas.
    def labels(frame):
        return [cmd for cmd in islice(frame.commands, split, None) if cmd.operation == "text"]

    same_labels = labels(before) == labels(after)
    for frame in (before, after):
        for cmd in frame.commands[split:]:
            args = cmd.args
            if cmd.operation == "line" and id(cmd) in frame.cpu_curves and args[0]:
                bounds = getattr(args[0], "y_bounds", None)
                if bounds is None:
                    ys = list(map(itemgetter(1), args[0]))
                    low, high = min(ys), max(ys)
                else:
                    low, high = bounds
                pad = args[2] + 2
            elif cmd.operation == "circle":
                low = high = args[1]
                pad = args[2] + 2
            elif cmd.operation == "segment":
                low, high, pad = min(args[1], args[3]), max(args[1], args[3]), abs(args[5]) + 2
            elif cmd.operation == "text":
                if same_labels:
                    continue
                low = high = args[1]
                pad = args[4] * 3
            else:
                return _damage(before, after)
            top, bottom = min(top, low - pad), max(bottom, high + pad)
    top, bottom = max(0, floor(top)), min(after.height, ceil(bottom))
    if top < bottom:
        return 0, top, after.width, bottom


def _curve_visible(cmd, clip):
    """Descarte apenas traços inteiros fora do recorte, incluindo a suavização."""
    left, top, right, bottom = clip
    if cmd.operation == "circle":
        x, y, radius, _ = cmd.args
        pad = radius + 2
        return left - pad <= x <= right + pad and top - pad <= y <= bottom + pad
    points, _, thickness, _ = cmd.args
    pad = thickness + 2
    bounds = getattr(points, "y_bounds", None)
    if bounds and (bounds[1] < top - pad or bounds[0] > bottom + pad):
        return False
    # Um segmento pode cruzar a região mesmo sem vértices internos.
    return not (all(x < left - pad for x, y in points)
                or all(x > right + pad for x, y in points)
                or (bounds is None and (all(y < top - pad for x, y in points)
                                        or all(y > bottom + pad for x, y in points))))


def _gdiplus_vertices(points, scale, left, top):
    """Pares PointF no espaço do DIB, sem tupla temporária por vértice."""
    coords = []
    if left or top:
        for x, y in points:
            coords.append(x * scale - left)
            coords.append(y * scale - top)
    else:
        for x, y in points:
            coords.append(x * scale)
            coords.append(y * scale)
    # GdipDrawLines recebe o endereço e a contagem de pares. O buffer
    # binário permanece vivo até o fim da chamada síncrona.
    return pack(f"{len(coords)}f", *coords)


def _smooth_curves(surface, commands, color, left, top):
    """Quantidade de traços ou pontos concluídos antes de uma falha do GDI+."""
    lib = _plot_gdiplus()
    if lib is None or not gdi.GdiFlush():
        return 0
    width, height = surface.size
    image, graphics, pen, brush = P(), P(), P(), P()
    # PixelFormat32bppRGB lê o DIB opaco sem interpretar o byte reservado.
    if lib.GdipCreateBitmapFromScan0(width, height, 4 * width, 0x22009,
                                     surface.bits, c.byref(image)):
        return 0
    try:
        scale = surface.scale
        argb = 0xff000000 | int(color[1:], 16)
        if (lib.GdipGetImageGraphicsContext(image, c.byref(graphics)) or
                lib.GdipSetSmoothingMode(graphics, 4) or  # AntiAlias
                lib.GdipSetPixelOffsetMode(graphics, 4)):  # Half
            return 0
        pen_width = None
        for index, cmd in enumerate(commands):
            if cmd.operation == "circle":
                if not brush and lib.GdipCreateSolidFill(argb, c.byref(brush)):
                    return index
                x, y, radius, _ = cmd.args
                diameter = 2 * radius * scale
                if lib.GdipFillEllipse(graphics, brush, (x - radius) * scale - left,
                                       (y - radius) * scale - top, diameter, diameter):
                    return index
                continue
            points, _, thickness, _ = cmd.args
            if thickness != pen_width:
                if pen:
                    lib.GdipDeletePen(pen)
                    pen = P()
                if (lib.GdipCreatePen1(argb, thickness * scale, 2, c.byref(pen)) or
                        lib.GdipSetPenLineJoin(pen, 2)):  # Round
                    return index
                pen_width = thickness
            data = _gdiplus_vertices(points, scale, left, top)
            if lib.GdipDrawLines(graphics, pen, data, len(points)):
                return index
        return len(commands)
    finally:
        if brush:
            lib.GdipDeleteBrush(brush)
        if pen:
            lib.GdipDeletePen(pen)
        if graphics:
            lib.GdipDeleteGraphics(graphics)
        lib.GdipDisposeImage(image)


class FastSurface(Surface):
    def segments(self, points, color, thickness):
        n = len(points) // 2
        counts = (w.DWORD * n)(*([2] * n))
        self._stroke(points, color, thickness, gdi.PolyPolyline, counts, n)

    def line(self, points, color, thickness, dashed):
        if dashed or len(points) < 2:
            return super().line(points, color, thickness, dashed)
        self._stroke(points, color, thickness, gdi.Polyline, len(points))

    def _stroke(self, points, color, thickness, draw, *args, cache=True):
        vertices = vertices_gdi(tuple(map(tuple, points))) if cache else _vertices(points)
        pen = gdi.CreatePen(0, max(1, round(thickness)), rgb(color))
        if not pen:
            raise c.WinError()
        old = gdi.SelectObject(self.dc, pen)
        try:
            if not old or not draw(self.dc, vertices, *args):
                raise c.WinError()
        finally:
            if old:
                gdi.SelectObject(self.dc, old)
            gdi.DeleteObject(pen)

    def polygon(self, points, fill, stroke, thickness=0.7):
        if not fill or fill != stroke or fill == "none" or not 0 < thickness <= 1 or len(points) < 3:
            return super().polygon(points, fill, stroke, thickness)
        if not hasattr(self, "_brush"):
            self._brush = gdi.GetStockObject(18)  # DC_BRUSH
            gdi.SelectObject(self.dc, self._brush)
            gdi.SelectObject(self.dc, gdi.GetStockObject(19))  # DC_PEN
        cor = rgb(fill)
        gdi.SetDCBrushColor(self.dc, cor)
        gdi.SetDCPenColor(self.dc, cor)
        vertices = vertices_gdi(tuple(map(tuple, points)))
        if not gdi.Polygon(self.dc, vertices, len(points)):
            raise c.WinError()



def batches(commands, start, stop):
    from .drawing import Command

    def style(cmd):
        if cmd.operation == "segment" and not cmd.args[-1]:
            return cmd.args[4:6]

    for key, group in groupby(islice(commands, start, stop), style):
        if key is None:
            yield from group
        else:
            points = tuple(p for cmd in group for p in (cmd.args[:2], cmd.args[2:4]))
            yield Command("segments", (points, *key))


class _MonitorInfo(c.Structure):
    _fields_ = [("size", w.DWORD), ("monitor", w.RECT),
                ("work", w.RECT), ("flags", w.DWORD)]


def toggle_fullscreen(view):
    """Muda o estado antes de SetWindowPos, que envia WM_SIZE síncrono."""
    hwnd = view._hwnd
    get_style = bind(user, "GetWindowLongW", I, P, I)
    set_style = bind(user, "SetWindowLongW", I, P, I, I)
    previous = view.full
    current = get_style(hwnd, -16)
    if previous:
        _, style, rect, topmost = previous
        target = None
    else:
        saved = w.RECT()
        if not bind(user, "GetWindowRect", I, P, P)(hwnd, c.byref(saved)):
            raise RuntimeError(str(c.WinError(c.get_last_error())))
        monitor = bind(user, "MonitorFromWindow", P, P, I)(hwnd, 2)
        info = _MonitorInfo(c.sizeof(_MonitorInfo))
        if not monitor or not bind(user, "GetMonitorInfoW", I, P, P)(monitor, c.byref(info)):
            raise RuntimeError(str(c.WinError(c.get_last_error())))
        target = (hwnd, current, saved, bool(get_style(hwnd, -20) & 8))
        style, rect, topmost = current & ~0x00CF0000, info.monitor, True

    c.set_last_error(0)
    if not set_style(hwnd, -16, style) and c.get_last_error():
        raise RuntimeError(str(c.WinError(c.get_last_error())))
    view.full = target
    if not user.SetWindowPos(hwnd, -1 if topmost else -2, rect.left, rect.top,
                             rect.right - rect.left, rect.bottom - rect.top, 0x20):
        error = c.WinError(c.get_last_error())
        view.full = previous
        set_style(hwnd, -16, current)
        raise RuntimeError(str(error))


def window_size(width, height, dpi=96):
    rect = w.RECT(*scale_bounds((0, 0, width, height), 96, dpi))
    if hasattr(user, "AdjustWindowRectExForDpi"):
        ok = user.AdjustWindowRectExForDpi(c.byref(rect), 0x00CF0000, False, 0, dpi)
    else:
        ok = user.AdjustWindowRectEx(c.byref(rect), 0x00CF0000, False, 0)
    if not ok:
        raise c.WinError(c.get_last_error())
    return rect.right - rect.left, rect.bottom - rect.top


def scale_bounds(bounds, source, target):
    """Arredonda para fora para incluir pixels nas bordas fracionárias."""
    x, y, right, bottom = bounds
    return (x * target // source, y * target // source,
            -(-right * target // source), -(-bottom * target // source))


def mouse_point(lp, dpi):
    # O GDI arredonda as bordas para o pixel mais próximo.
    return tuple((c.c_short(v).value * 96 + 47) // dpi for v in (lp, lp >> 16))


class _PanelBitmap:
    """DIB desmarcado do DC entre pinturas, com vida limitada ao cache."""
    def __init__(self, handle, bits):
        from weakref import finalize
        self.handle = handle
        self.bits = bits
        self.fonts = {}
        finalize(self, self._release, handle, self.fonts)

    @staticmethod
    def _release(handle, fonts):
        for font in fonts.values():
            gdi.DeleteObject(font)
        gdi.DeleteObject(handle)


def draw_region(target, frame, bounds, dpi=96, surface_factory=Surface, *, timings=None,
                present_at=None):
    left, top, right, bottom = bounds
    width, height = right-left, bottom-top
    if width <= 0 or height <= 0:
        return
    cache = getattr(frame, "static_pixels", None)
    reusable = getattr(frame, "reuse_bitmap", False) and cache is not None
    dest_x, dest_y, copy_w, copy_h = left, top, width, height
    clip = None
    if (reusable and hasattr(frame, "cpu_curves") and surface_factory is Surface
            and left >= 0 and top >= 0):
        # Transladar as curvas densas para um DIB menor altera o arredondamento
        # do GDI+. Reutilize o DIB inteiro e recorte apenas a cópia ao destino.
        key = cache.get("key")
        if (key and key[1:4] == (dpi, frame.width, frame.height)
                and key[0][:2] == (0, 0) and right <= key[0][2] and bottom <= key[0][3]):
            bounds = key[0]
        elif (left or top) and left * 96 < frame.width * dpi and top * 96 < frame.height * dpi:
            # Primeiro recorte ou troca de DPI, ainda sem bitmap compatível.
            bounds = (0, 0, right, bottom)
        if bounds != (left, top, right, bottom):
            clip = scale_bounds((left, top, right, bottom), dpi, 96)
        left, top, right, bottom = bounds
        width, height = right - left, bottom - top
    # O framebuffer cobre a região inteira. Reutilize só o DIB, nunca os pixels do HUD.
    presentation = getattr(frame, "presentation_bitmap", None) if cache is None else None
    storage = cache if reusable else presentation
    saved = storage.pop("bitmap", None) if storage is not None else None
    dc = gdi.CreateCompatibleDC(target)
    if saved and storage.get("key", ())[:2] == (bounds, dpi):
        gdi.GdiFlush()
        bitmap, bits = saved.handle, saved.bits
    else:
        saved = None
        # BITMAPINFOHEADER com altura negativa para linhas de cima para baixo.
        header = (I * 10)(40, width, -height, (32 << 16) | 1)
        bits = P()
        bitmap = gdi.CreateDIBSection(dc, header, 0, c.byref(bits), None, 0)
    old = gdi.SelectObject(dc, bitmap)
    surface = None
    try:
        surface = surface_factory(dc, bits, (width, height), dpi)
        if not old or not bits.value:
            raise c.WinError()
        if dpi != 96:
            if not (gdi.SetMapMode(dc, 8) and  # MM_ANISOTROPIC
                    gdi.SetWindowExtEx(dc, 96, 96, None) and
                    gdi.SetViewportExtEx(dc, dpi, dpi, None)):
                raise c.WinError()
        if not gdi.SetViewportOrgEx(dc, -left, -top, None):
            raise c.WinError()
        x0, y0, x1, y1 = scale_bounds(bounds, dpi, 96)
        # Recompõe as camadas na ordem original, inclusive sob controles arredondados.
        from .gpu_frame import pixels
        background = frame.commands and frame.commands[0].operation == "framebuffer"
        if background:
            args = frame.commands[0].args
            if len(args) == 6 and args[5] == "BGRA":
                logical_w, logical_h, sw, sh, data, _ = args
                if sw <= 0 or sh <= 0 or not isinstance(data, bytes) or len(data) != sw*sh*4:
                    raise ValueError("Framebuffer BGRA inválido")
                # Altura positiva preserva a ordem de linhas do OpenGL.
                source = (I * 10)(40, sw, sh, (32 << 16) | 1)
                if timings:
                    scale_start = monotonic()
                if not gdi.StretchDIBits(dc, 0, 0, logical_w, logical_h, 0, 0,
                                       sw, sh, data, source, 0, 0xCC0020):
                    raise c.WinError()
                if timings:
                    hud_start = monotonic()
                accelerated = None
            else:
                timings = None
                from .software_window import region
                accelerated = region(frame, bounds, dpi/96)
        else:
            timings = None
            accelerated = pixels(frame, bounds, dpi/96) if surface_factory is Surface else None
        if accelerated:
            c.memmove(bits, accelerated, len(accelerated))
        commands = frame.commands[1:] if background else (() if accelerated else frame.commands)
        # Guarda apenas o fundo anterior ao primeiro efeito interativo da janela.
        start = 0
        if commands and cache is not None:
            split = frame.dynamic_start
            key = (bounds, dpi, frame.width, frame.height, surface_factory, commands[:split])
            prior = cache.get("key")
            if (prior and prior[1:] == key[1:] and prior[0] != bounds
                    and hasattr(frame, "slide_region")
                    and prior[0][0] <= left and prior[0][1] <= top
                    and prior[0][2] >= right and prior[0][3] >= bottom):
                # Reutilize o fundo da janela na primeira repintura parcial.
                x, y, end_x, _ = prior[0]
                source = c.cast(cache["pixels"], P).value
                pitch = (end_x-x)*4
                source += (top-y)*pitch + (left-x)*4
                for row in range(height):
                    c.memmove(bits.value + row*width*4, source + row*pitch, width*4)
                start = split
            elif prior == key:
                if clip and copy_h < height:
                    # O destino só recebe esta faixa. Em cada repintura as
                    # linhas solicitadas partem novamente do fundo intacto.
                    stride = width * 4
                    offset = (dest_y - top) * stride
                    source = c.cast(cache["pixels"], P).value
                    c.memmove(bits.value + offset, source + offset, copy_h * stride)
                else:
                    c.memmove(bits, cache["pixels"], width*height*4)
                start = split
            else:
                cache.clear()
                if saved:
                    c.memset(bits, 0, width*height*4)

        # Apenas ao reaproveitar o fundo do painel CPU, quando só os
        # cursores precisam de texto. As fontes da grade ficam de fora.
        keep_fonts = presentation is not None or (
            reusable and start > 0 and surface_factory is Surface and hasattr(frame, "cpu_curves"))
        if saved and saved.fonts:
            surface.fonts.update(saved.fonts)
            saved.fonts.clear()

        curves = getattr(frame, "cpu_curves", ()) if surface_factory is Surface else ()

        def render(begin, end):
            if isinstance(surface, FastSurface):
                yield from batches(commands, begin, end)
            elif not curves:
                yield from islice(commands, begin, end)
            else:
                def curve_color(cmd):
                    if id(cmd) in curves:
                        return cmd.args[3] if cmd.operation == "circle" else cmd.args[1]

                # Não atravesse a divisão do cache nem mude a ordem de composição.
                for color, group in groupby(islice(commands, begin, end), curve_color):
                    if color is None:
                        yield from group
                        continue
                    # A camada fixa pode ser usada por um recorte futuro.
                    if clip and begin >= split:
                        batch = tuple(cmd for cmd in group if _curve_visible(cmd, clip))
                        if not batch:
                            continue
                    else:
                        batch = tuple(group)
                    done = _smooth_curves(surface, batch, color, left, top)
                    for part in batch[done:]:
                        if part.operation == "circle":
                            yield part
                            continue
                        points = part.args[0]
                        FastSurface._stroke(surface, points, color, part.args[2], gdi.Polyline,
                                            len(points), cache=False)

        def operations():
            cut = split if commands and cache is not None else len(commands)
            yield from render(start, cut)
            if commands and cache is not None and not cache:
                gdi.GdiFlush()
                cache.update(key=key, pixels=c.string_at(bits, width*height*4))
            yield from render(cut, len(commands))

        # O rasterizador também escreve diretamente no DIB, fora do recorte GDI.
        # Preserve o fundo e copie de volta apenas a área visível do slide.
        clips = []
        for cmd in operations():
            args = cmd.args
            if cmd.operation == "clip_start":
                x, y, rw, rh = args
                x0p, y0p, x1p, y1p = (round(v*dpi/96) for v in (x, y, x+rw, y+rh))
                a, b = max(left, x0p)-left, max(top, y0p)-top
                u, v = min(right, x1p)-left, min(bottom, y1p)-top
                if (a, b, u, v) == (0, 0, width, height):
                    clips.append(None)
                else:
                    gdi.GdiFlush()
                    clips.append((a, b, u, v, bytearray(c.string_at(bits, width*height*4))))
                continue
            if cmd.operation == "clip_end":
                saved_clip = clips.pop()
                if saved_clip is not None:
                    a, b, u, v, original = saved_clip
                    gdi.GdiFlush()
                    pixels_view = memoryview((c.c_ubyte * len(original)).from_address(bits.value)).cast("B")
                    if a < u:
                        for row in range(b, v):
                            lo, hi = (row*width+a)*4, (row*width+u)*4
                            original[lo:hi] = pixels_view[lo:hi]
                    pixels_view[:] = original
                continue
            if cmd.operation in BOXES or cmd.operation == "effect":
                x, y, rw, rh = args[:4]
                pad = padding(cmd)
                if (x-pad >= x1 or x+rw+pad <= x0 or
                        y-pad >= y1 or y+rh+pad <= y0):
                    continue
            elif cmd.operation == "text":
                baseline, margin = args[1], args[4] * 3
                if baseline + margin < y0 or baseline - margin > y1:
                    continue
            getattr(surface, cmd.operation)(*args)
        if timings:
            hud_end = monotonic()
        if dpi != 96 and not gdi.SetMapMode(dc, 1):
            raise c.WinError()
        if not gdi.SetViewportOrgEx(dc, 0, 0, None):
            raise c.WinError()
        if present_at is not None:
            _wait_for_copy(present_at)
        if timings:
            copy_start = monotonic()
        if not gdi.BitBlt(target, dest_x, dest_y, copy_w, copy_h,
                          dc, dest_x - left, dest_y - top, 0xCC0020):
            raise c.WinError()
        if timings:
            timings(frame, hud_start - scale_start, hud_end - hud_start, monotonic() - copy_start)
        if presentation is not None:
            presentation["key"] = (bounds, dpi)
        if storage is not None and "key" in storage:
            saved = saved or _PanelBitmap(bitmap, bits)
            if keep_fonts and len(surface.fonts) <= 16 and all(surface.fonts.values()):
                saved.fonts.update(surface.fonts)
                surface.fonts.clear()
            storage["bitmap"] = saved
    finally:
        gdi.SelectObject(dc, old)
        if saved is None:
            gdi.DeleteObject(bitmap)
        gdi.DeleteDC(dc)
        for font in surface.fonts.values() if surface else ():
            gdi.DeleteObject(font)


def client_bounds(hwnd):
    r = w.RECT()
    if not user.GetClientRect(hwnd, c.byref(r)):
        raise c.WinError(c.get_last_error())
    return 0, 0, r.right, r.bottom


def paint(hwnd, frame, destination=None, dpi=96, surface_factory=Surface, *, timings=None,
          present_at=None):
    if destination:
        return draw_region(destination, frame, client_bounds(hwnd), dpi, surface_factory)
    info = Paint()
    target = user.BeginPaint(hwnd, c.byref(info))
    try:
        r = info.rect
        bounds = (r.left, r.top, r.right, r.bottom)
        if needs_backdrop(frame):
            bounds = client_bounds(hwnd)
        draw_region(target, frame, bounds, dpi, surface_factory, timings=timings,
                    present_at=present_at)
    finally:
        user.EndPaint(hwnd, c.byref(info))


KEYS = {8: "BackSpace", 9: "Tab", 13: "Return", 27: "Escape", 33: "Prior",
        34: "Next", 35: "End", 36: "Home", 37: "Left", 38: "Up",
        39: "Right", 40: "Down", 46: "Delete"}


def tiger_icon():
    path = Path(__file__).parent / "assets" / "pymtiger.ico"
    # IMAGE_ICON, LR_LOADFROMFILE | LR_DEFAULTSIZE
    return user.LoadImageW(None, str(path), 1, 0, 0, 0x10 | 0x40)


def make_icon(instance, app):
    if app.icon == "pymtiger":
        icon = tiger_icon()
        if icon:
            return icon
    from .icons import window_pixels
    mask = (c.c_ubyte * 128)()
    data = window_pixels(app.icon, app.theme.accent)
    pixels = (w.DWORD * 1024).from_buffer(data)
    for y in range(16):
        top, bottom = y * 128, (31-y) * 128
        data[top:top+128], data[bottom:bottom+128] = data[bottom:bottom+128], data[top:top+128]
    return user.CreateIcon(instance, 32, 32, 1, 32, mask, pixels)


kernel = c.windll.kernel32
bind(kernel, "GlobalAlloc", P, w.UINT, c.c_size_t)
bind(kernel, "GlobalLock", P, P)
bind(kernel, "GlobalUnlock", I, P)
bind(kernel, "GlobalSize", c.c_size_t, P)
bind(kernel, "GlobalFree", P, P)
bind(user, "OpenClipboard", I, P)
bind(user, "GetClipboardData", P, w.UINT)
bind(user, "SetClipboardData", P, w.UINT, P)


def clipboard_text(hwnd, text=None):
    if text is not None and "\0" in text:
        # CF_UNICODETEXT terminaria antes do fim da seleção.
        return None
    if not user.OpenClipboard(hwnd):
        return None
    try:
        if text is None:
            handle = user.GetClipboardData(13)
            size = kernel.GlobalSize(handle) if handle else 0
            address = kernel.GlobalLock(handle) if 0 < size <= 2097152 else None
            if address:
                try:
                    raw = c.string_at(address, size).decode("utf-16-le", "replace")
                    return raw.partition("\0")[0].replace("\r\n", "\n")
                finally:
                    kernel.GlobalUnlock(handle)
            return None
        raw = (text.replace("\n", "\r\n")+"\0").encode("utf-16-le")
        handle = kernel.GlobalAlloc(2, len(raw))
        if handle:
            address = kernel.GlobalLock(handle)
            if address:
                c.memmove(address, raw, len(raw))
                kernel.GlobalUnlock(handle)
                if user.EmptyClipboard() and user.SetClipboardData(13, handle):
                    return text
            kernel.GlobalFree(handle)
    finally:
        user.CloseClipboard()


def _control_key(view, hwnd, key):
    from .editing import clipboard_key

    # Editor só remove a seleção depois da confirmação de SetClipboardData.
    return clipboard_key(view, key, False, lambda text: clipboard_text(hwnd, text) is not None,
                         lambda: clipboard_text(hwnd))


def show(view, *, surface_factory=None):
    import os
    monitor = None
    if os.getenv("PYMTIGER_FPS") == "1" and getattr(view, "frame_monitor", None) is None:
        from .diagnostics import DesktopMonitor
        monitor = view.frame_monitor = DesktopMonitor()
    previous = (set_awareness(-4) or set_awareness(-3)) if set_awareness else None
    try:
        default = FastSurface if getattr(view, "fast_polygons", False) else Surface
        _show(view, surface_factory or getattr(view, "surface_factory", None) or default)
    finally:
        if previous:
            set_awareness(previous)
        if monitor is not None:
            print("PyMTiger", monitor.summary())
            view.frame_monitor = None


SYSTEM_COMMANDS = {"minimize": 0xF020, "maximize": 0xF030, "restore": 0xF120, "close": 0xF060}


def frame_hit(view, x, y):
    if not view.maximized:
        left, right = x < 6, x >= view.width - 6
        if y < 6:
            return 13 if left else 14 if right else 12
        if y >= view.height - 6:
            return 16 if left else 17 if right else 15
        if left or right:
            return 10 if left else 11
    if y < view.header and not view.menu and view.open is None and not view.hit_test(x, y):
        return 2  # HTCAPTION permite arrastar e maximizar com clique duplo.
    return 1  # HTCLIENT


def clipboard_files(hwnd):
    if not user.OpenClipboard(hwnd):
        raise OSError("Área de transferência ocupada")
    try:
        handle = user.GetClipboardData(15)  # CF_HDROP pertence ao Windows
        return _dropped_files(handle, finish=False) if handle else None
    finally:
        user.CloseClipboard()


def _dropped_files(handle, *, finish=True):
    shell = c.WinDLL("shell32")
    query = bind(shell, "DragQueryFileW", w.UINT, P, w.UINT, S, w.UINT)
    try:
        paths = []
        for index in range(query(handle, 0xffffffff, None, 0)):
            size = query(handle, index, None, 0)
            path = c.create_unicode_buffer(size + 1)
            if not size or query(handle, index, path, size + 1) != size:
                return []
            paths.append(path.value)
        return paths
    finally:
        if finish:
            bind(shell, "DragFinish", None, P)(handle)


def _remote_mouse(view, hwnd, msg, wp, lp, dpi):
    if not view.live_input():
        return False
    if msg in (522, 526):
        point = w.POINT(*mouse_point(lp, 96))
        if not user.ScreenToClient(hwnd, c.byref(point)):
            return False
        return view.remote_pointer((point.x*96+47)//dpi, (point.y*96+47)//dpi,
                                   "wheel" if msg == 522 else "hwheel",
                                   c.c_short(wp >> 16).value)
    x, y = mouse_point(lp, dpi)
    if msg == 512:
        if user.GetForegroundWindow() != hwnd:
            return False
        return view.remote_pointer(x, y, "move")
    group, phase = divmod(msg-513, 3)
    if group == 3:
        button = "x1" if wp >> 16 == 1 else "x2"
        phase = int(msg == 524)
    else:
        button = ("left", "right", "middle")[group]
    if not view.remote_pointer(x, y, "up" if phase == 1 else "down", button):
        return False
    if phase != 1:
        user.SetCapture(hwnd)
        view.remote_captured = True
    elif not view.remote_buttons:
        view.remote_captured = False
        user.ReleaseCapture()
    return True


def _show(view, surface_factory):
    from .accessibility import announcement
    from .win_announce import notify
    last_notice = None
    accessibility = None
    dpi = 96
    app = view.session.app
    view.titlebar = (app.sidebar or app.titlebar is not None) and app.custom_titlebar
    if view.titlebar:
        view.refresh()
    initial = view.width, view.height
    animate = I(1)
    user.SystemParametersInfoW(0x1042, 0, c.byref(animate), 0)  # SPI_GETCLIENTAREAANIMATION
    # A preferência de efeitos da interface não deve interromper a física.
    view.reduce_motion = not (animate.value or getattr(view, "game_loop", False)
                              or getattr(view, "force_slide_motion", False))
    duration = view.session.app.hover_ms / 1000 if animate.value else 0
    displayed = view.frame
    transition = None
    cursors = {name: user.LoadCursorW(None, code) for name, code in
               dict(default=32512, pointer=32649, text=32513, wait=32514,
                    crosshair=32515, **{"not-allowed": 32648}).items()}
    errors = []
    timer_running = False
    target_fps = getattr(view, "target_fps", 0)

    def schedule_animation(hwnd):
        nonlocal timer_running
        if target_fps or not view.shimmer or (
                view.reduce_motion and not getattr(view, "refining", False)):
            return
        default_ms = 16 if getattr(view.frame, "animated_slides", False) else 33
        delay = max(getattr(view, "frame_ms", default_ms),
                    round(min(3600, getattr(view, "slide_wait", 0))*1000))
        if timer_running != delay:
            timer_running = delay if user.SetTimer(hwnd, 4, delay, None) else False

    lead = getattr(view, "render_lead_ms", 0) / 1000
    pending_copy = None
    closed = False
    high = None

    capture_mouse = getattr(view, "capture_mouse", False)
    focused = False
    center = None

    def release_mouse(hwnd):
        nonlocal center
        if center is not None:
            user.KillTimer(hwnd, 5)
            user.ClipCursor(None)
            user.SetCursor(cursors["default"])
            center = None

    def sync_mouse(hwnd):
        nonlocal center
        release_mouse(hwnd)
        if not focused:
            return
        rect, origin = w.RECT(), w.POINT()
        if not user.GetClientRect(hwnd, c.byref(rect)) or not user.ClientToScreen(hwnd, c.byref(origin)):
            return
        if rect.right < 2 or rect.bottom < 2:
            return
        x, y = origin.x, origin.y
        bounds = w.RECT(x, y, x + rect.right, y + rect.bottom)
        target = (x + rect.right // 2, y + rect.bottom // 2)
        if user.ClipCursor(c.byref(bounds)):
            if user.SetCursorPos(*target):
                center = target
                user.SetCursor(None)
                # Também amostra o cursor quando WM_MOUSEMOVE não chega.
                user.SetTimer(hwnd, 5, view.frame_ms, None)
            else:
                user.ClipCursor(None)

    tray = getattr(view, "tray", None)

    @proc
    def dispatch(hwnd, msg, wp, lp):
        nonlocal focused, pending_copy
        nonlocal last_notice, accessibility, timer_running
        nonlocal closed, high, displayed, transition, dpi
        try:
            if tray and tray.handle(msg, wp, lp):
                return 0
            if msg == 0x233 and hasattr(view, "drop_files"):  # WM_DROPFILES
                point = w.POINT()
                query = bind(c.WinDLL("shell32"), "DragQueryPoint", I, P, P)
                client = query(wp, c.byref(point))
                paths = _dropped_files(wp)
                if hasattr(view, "drop_at"):
                    view.drop_at(paths, ((point.x*96+47)//dpi, (point.y*96+47)//dpi)
                                 if client else None)
                else:
                    view.drop_files(paths)
                return 0
            if capture_mouse and msg in (2, 3, 5, 7, 8):
                # Destroy, move, resize, focus gained/lost.
                if msg in (2, 7, 8) or (msg == 5 and wp == 1):
                    focused = msg == 7
                sync_mouse(hwnd)
            if msg == 0x3D and c.c_int(lp).value == -25:
                import os
                if os.getenv("PYMTIGER_UIA") == "1":
                    from .uia import Tree
                    if accessibility is None:
                        accessibility = Tree(hwnd)
                    accessibility.update(view, dpi, announce=False)
                    return accessibility.result(wp, lp)
            if view.titlebar:
                if msg == 0x83:  # WM_NCCALCSIZE
                    if user.IsZoomed(hwnd):
                        # Preserva a margem externa invisível da janela maximizada.
                        rect = c.cast(lp, c.POINTER(w.RECT)).contents
                        left, top = rect.left, rect.top
                        user.DefWindowProcW(hwnd, msg, wp, lp)
                        rect.top = top + rect.left - left
                    return 0
                if msg == 0x84:  # WM_NCHITTEST
                    point = w.POINT(*mouse_point(lp, 96))
                    if user.ScreenToClient(hwnd, c.byref(point)):
                        return frame_hit(view, (point.x*96+47)//dpi, (point.y*96+47)//dpi)
                if msg == 0x24:  # WM_GETMINMAXINFO
                    minimum = c.cast(lp, c.POINTER(w.POINT))[3]
                    minimum.x, minimum.y = 260*dpi//96, 160*dpi//96
                    return 0
            if msg == 2:  # WM_DESTROY
                if tray:
                    tray.detach()
                if accessibility:
                    accessibility.nodes = {}
                    accessibility.hwnd = None
                closed = True
                user.PostQuitMessage(0)
                return 0
            if msg == 15:
                schedule_animation(hwnd)
                monitor = getattr(view, "frame_monitor", None)
                before_paint = getattr(monitor, "before_paint", None)
                if before_paint is not None:
                    before_paint(monotonic())
                pending, pending_copy = pending_copy, None
                paint(hwnd, displayed, dpi=dpi, surface_factory=surface_factory,
                      present_at=pending[1] if pending and pending[0] is displayed else None,
                      timings=getattr(monitor, "paint_stages", None))
                if monitor is not None:
                    monitor.present(displayed, monotonic(), getattr(view, "playing", True))
                return 0
            if msg == 0x0318:  # WM_PRINTCLIENT
                paint(hwnd, displayed, wp, dpi, surface_factory)
                return 0
            if msg == 20:
                return 1
            previous = displayed
            if msg == 0x113 and wp == 4:
                if not view.shimmer or (view.reduce_motion and not getattr(view, "refining", False)):
                    user.KillTimer(hwnd, 4)
                    timer_running = False
                    return 0
                if transition is not None:
                    return 0
                timing = getattr(getattr(view, "frame_monitor", None), "timer_refresh", None)
                if timing is not None:
                    timer_start = monotonic()
                view.refresh(reuse=True)
                displayed = view.frame
                if timing is not None:
                    timing(displayed, timer_start, monotonic())
            elif msg == 0x113 and wp == 2:
                if not view.expire():
                    return 0
                if not view.toast_until:
                    user.KillTimer(hwnd, 2)
                displayed = view.frame
            elif msg == 0x113 and wp == 3:
                view.expire()
                if view.page_start is None:
                    user.KillTimer(hwnd, 3)
                displayed = view.frame
            elif msg == 0x113 and wp == 1:  # WM_TIMER
                if transition is None:
                    return 0
                start, began = transition
                displayed = interpolate(start, view.frame, (monotonic()-began)/duration,
                                        view.session.app.hover_curve)
                if displayed is view.frame:
                    user.KillTimer(hwnd, 1)
                    transition = None
            elif accessibility and msg == 0x803F:
                accessibility.focus(view, wp)
            elif accessibility and (msg in (3, 7) or (msg == 8 and not hasattr(view, "release_controls"))):
                accessibility.update(view, dpi)
                return user.DefWindowProcW(hwnd, msg, wp, lp)
            elif msg == 0x02E0:  # WM_DPICHANGED
                logical = view.width, view.height
                dpi = (wp & 65535) or 96
                if getattr(view, "system", False) and hasattr(view, "remote_buttons"):
                    view.remote_dpi = dpi
                r = c.cast(lp, c.POINTER(w.RECT)).contents
                outer = r.right-r.left, r.bottom-r.top
                if getattr(view, "client_size", False) and not view.titlebar and not user.IsZoomed(hwnd):
                    outer = window_size(*logical, dpi)
                if not user.SetWindowPos(hwnd, None, r.left, r.top, *outer, 0x14):
                    raise c.WinError(c.get_last_error())
                # O tamanho físico pode permanecer igual, sem WM_SIZE.
                _, _, width, height = scale_bounds(client_bounds(hwnd), dpi, 96)
                if width and height and (width, height) != (view.width, view.height):
                    view.resize(width, height)
                user.InvalidateRect(hwnd, None, False)
            elif msg == 5 and wp != 1:
                view.maximized = bool(user.IsZoomed(hwnd))
                _, _, width, height = scale_bounds((0, 0, lp & 65535, (lp >> 16) & 65535), dpi, 96)
                view.resize(max(1, width), max(1, height))
            elif msg == 32 and lp & 65535 == 1:  # WM_SETCURSOR, HTCLIENT
                user.SetCursor(None if center else cursors[view.mouse_cursor])
                return 1
            elif center and (msg == 512 or (msg == 0x113 and wp == 5)):
                point = w.POINT()
                if not user.GetCursorPos(c.byref(point)):
                    release_mouse(hwnd)
                    return 0
                dx, dy = point.x - center[0], point.y - center[1]
                if not (dx or dy):
                    return 0
                if not user.SetCursorPos(*center):
                    release_mouse(hwnd)
                    return 0
                if not view.on_relative_move(dx * 96 / dpi, dy * 96 / dpi):
                    return 0
                view.refresh(reuse=True)
                displayed = view.frame
            elif msg in (513, 514) and center:
                return 0
            elif (512 <= msg <= 526 and hasattr(view, "remote_pointer")
                  and _remote_mouse(view, hwnd, msg, wp, lp, dpi)):
                return 1 if msg in (523, 524) else 0
            elif msg == 512:
                track = MouseTrack(c.sizeof(MouseTrack), 2, hwnd, 0)
                user.TrackMouseEvent(c.byref(track))
                if not view.mouse_move(*mouse_point(lp, dpi)):
                    return 0
            elif msg == 0x2A3:
                view.mouse_leave()
            elif msg == 0x215:  # WM_CAPTURECHANGED
                if getattr(view, "remote_captured", False):
                    view.remote_captured = False
                if getattr(view, "remote_buttons", None):
                    view.release_controls()
                if view.pressed is None:
                    return 0
                view.pressed = None
                view.refresh()
            elif msg in (513, 514):
                if msg == 513:
                    user.SetCapture(hwnd)
                view.pointer(*mouse_point(lp, dpi), None, msg == 513)
                if msg == 514:
                    user.ReleaseCapture()
            elif msg == 522:
                view.wheel(-c.c_short(wp >> 16).value // 2)
            elif msg == 517:
                view.context_menu(*mouse_point(lp, dpi))
            elif msg == 8 and hasattr(view, "release_controls"):  # WM_KILLFOCUS
                captured = bool(getattr(view, "remote_buttons", None))
                view.release_controls()
                if captured:
                    user.ReleaseCapture()
            elif (msg == 256 and wp == 86 and hasattr(view, "remote_paste")
                  and user.GetKeyState(17) & 0x8000 and not user.GetKeyState(18) & 0x8000
                  and not user.GetKeyState(16) & 0x8000
                  and (view.typing or not view.focus or view.focus[0] != "f")
                  and view.remote_paste(hwnd, bool(lp & (1 << 30)))):
                return 0
            elif (msg in (256, 257, 258, 260, 261, 262) and hasattr(view, "live_input")
                  and view.typing and view.live_input()):
                if msg in (258, 262):
                    return 0
                if wp == 27 and user.GetKeyState(16) & 0x8000:
                    view.release_controls()
                    if view.full:
                        view.fullscreen()
                elif 8 <= wp <= 254:
                    vk = 161 if wp == 16 and (lp >> 16) & 255 == 54 else wp
                    view.forward("vk", vk, bool(lp & (1 << 24)), msg in (256, 260))
            elif msg in (256, 257) and hasattr(view, "control_keys") and (
                    wp in KEYS or 65 <= wp <= 90) and (
                    key := KEYS.get(wp, chr(wp)).lower()) in view.control_keys:
                if msg == 256 and lp & (1 << 30):
                    return 0
                view.set_control(key, msg == 256)
            elif msg == 258 and hasattr(view, "control_keys") and chr(wp).lower() in view.control_keys:
                return 0
            elif msg == 256 and 65 <= wp <= 90 and user.GetKeyState(17) & 0x8000:
                _control_key(view, hwnd, "Ctrl+" + chr(wp).lower())
            elif msg == 256 and wp in KEYS:
                view.key(KEYS[wp], bool(user.GetKeyState(16) & 0x8000))
            elif msg == 258 and wp >= 32:
                if 0xD800 <= wp <= 0xDBFF:
                    high = wp
                    return 0
                if 0xDC00 <= wp <= 0xDFFF:
                    if high is None:
                        return 0
                    wp = 65536 + ((high - 0xD800) << 10) + wp - 0xDC00
                high = None
                view.key(chr(wp))
            else:
                return user.DefWindowProcW(hwnd, msg, wp, lp)
            if accessibility:
                accessibility.update(view, dpi)
            if view.page_start is not None and msg != 0x113:
                user.SetTimer(hwnd, 3, 16, None)
            if view.toast_until and msg != 0x113:
                user.SetTimer(hwnd, 2, max(10, int((view.toast_until-monotonic())*1000)), None)
            if msg in (0x100, 0x102, 0x201, 0x202, 0x205):
                notice = (view.focus, announcement(view))
                if notice != last_notice:
                    last_notice = notice
                    notify(hwnd, notice[1])
            if view.window_command:
                command, view.window_command = view.window_command, None
                if command == "finish":
                    user.DestroyWindow(hwnd)
                    return 0
                if not user.PostMessageW(hwnd, 0x112, SYSTEM_COMMANDS[command], 0):
                    raise c.WinError(c.get_last_error())
            if getattr(view, "remote_captured", False) and not view.remote_buttons:
                view.remote_captured = False
                user.ReleaseCapture()
            if view.mouse_position is not None and not center:
                user.SetCursor(cursors[view.mouse_cursor])
            if msg != 0x113:
                if transition is not None:
                    user.KillTimer(hwnd, 1)
                    transition = None
                displayed = view.frame
                if duration and msg in (512, 0x2A3) and view.pressed is None:
                    area = damage(previous, displayed)
                    if area and area != (0, 0, displayed.width, displayed.height):
                        if user.SetTimer(hwnd, 1, 16, None):
                            transition = previous, monotonic()
                            return 0
            bounds = ((0, 0, displayed.width, displayed.height)
                      if getattr(view, "full_redraw", False) else damage(previous, displayed))
            if bounds:
                pixels = scale_bounds(bounds, 96, dpi)
                user.InvalidateRect(hwnd, c.byref(w.RECT(*pixels)), False)
            else:
                # A interpolação pode iniciar sem deslocar um pixel no primeiro passo.
                schedule_animation(hwnd)
        except BaseException as exc:
            errors.append(exc)
            user.DestroyWindow(hwnd)
        return 0

    name = f"PyMTiger_{id(view)}"
    instance = module(None)
    icon = make_icon(instance, view.session.app)
    cls = Class(3, dispatch, 0, 0, instance, icon, user.LoadCursorW(None, 32512),
                None, None, name)
    if not user.RegisterClassW(c.byref(cls)):
        error = c.WinError(c.get_last_error())
        user.DestroyIcon(icon)
        raise error
    hwnd = None
    try:
        hwnd = user.CreateWindowExW(0, name, view.session.app.title, 0x00CF0000,
                                    -2147483648, 0, view.width, view.height,
                                    None, None, instance, None)
        if not hwnd:
            raise c.WinError(c.get_last_error())
        if window_dpi:
            dpi = window_dpi(hwnd) or 96
        if getattr(view, "system", False) and hasattr(view, "remote_buttons"):
            view.remote_dpi = dpi
            view.remote.backend.window = (hwnd, view)
        client = getattr(view, "client_size", False) and not view.titlebar
        fit_work_area = getattr(view, "fit_work_area", False)
        if dpi != 96 or client or fit_work_area:
            if client:
                width, height = window_size(*initial, dpi)
            else:
                _, _, width, height = scale_bounds((0, 0, *initial), 96, dpi)
            x, y, flags = 0, 0, 0x16
            if fit_work_area:
                monitor = bind(user, "MonitorFromWindow", P, P, I)(hwnd, 2)
                info = _MonitorInfo(c.sizeof(_MonitorInfo))
                if monitor and bind(user, "GetMonitorInfoW", I, P, P)(monitor, c.byref(info)):
                    area = info.work
                    width = min(width, area.right - area.left)
                    height = min(height, area.bottom - area.top)
                    x = area.left + (area.right - area.left - width) // 2
                    y = area.top + (area.bottom - area.top - height) // 2
                    flags = 0x14  # Permite posicionar dentro da área útil.
            if not user.SetWindowPos(hwnd, None, x, y, width, height, flags):
                raise c.WinError(c.get_last_error())
        def invalidate(bounds):
            nonlocal displayed, transition
            displayed = view.frame
            if transition is not None:
                user.KillTimer(hwnd, 1)
                transition = None
            area = w.RECT(*scale_bounds(bounds, 96, dpi)) if bounds else None
            user.InvalidateRect(hwnd, c.byref(area) if area is not None else None, False)

        view._hwnd = hwnd
        if hasattr(view, "drop_files"):
            bind(c.WinDLL("shell32"), "DragAcceptFiles", None, P, I)(hwnd, 1)
        view._invalidate = invalidate
        if tray:
            tray.attach(hwnd, icon)
        if tray and tray.hidden:
            schedule_animation(hwnd)
        else:
            user.ShowWindow(hwnd, 5)
            # O inicializador da IDE pode ocultar a primeira janela do processo.
            if not user.IsWindowVisible(hwnd):
                user.ShowWindow(hwnd, 5)  # SW_SHOW
        msg = w.MSG()
        deadline = None
        while True:
            if target_fps and not closed and view.shimmer and not user.IsIconic(hwnd):
                if not user.PeekMessageW(c.byref(msg), None, 0, 0, 1):  # PM_REMOVE
                    now = monotonic()
                    if deadline is None:
                        deadline = now
                    advance = min(lead, 1 / target_fps) if lead and view.playing else 0
                    if now < deadline - advance:
                        sleep(deadline - advance - now)
                        continue
                    due = deadline
                    deadline = _next_frame(deadline, now, 1 / target_fps)
                    dispatch(hwnd, 0x113, 4, 0)
                    pending_copy = (displayed, due) if advance else None
                    continue
                if msg.message == 0x12:  # WM_QUIT
                    break
            else:
                deadline = None
                pending_copy = None
                status = user.GetMessageW(c.byref(msg), None, 0, 0)
                if status < 0:
                    raise c.WinError(c.get_last_error())
                if not status:
                    break
            user.TranslateMessage(c.byref(msg))
            user.DispatchMessageW(c.byref(msg))
        if errors:
            raise errors[0]
    finally:
        view._hwnd = view.full = None
        if hasattr(view, "_invalidate"):
            del view._invalidate
        if hwnd and not closed:
            user.DestroyWindow(hwnd)
        user.UnregisterClassW(name, instance)
        user.DestroyIcon(icon)
