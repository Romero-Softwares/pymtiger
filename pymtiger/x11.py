"""Janela X11 com bindings mínimos para as bibliotecas do sistema."""
import ctypes as c
import shutil
import subprocess
from functools import lru_cache
from contextlib import ExitStack
from select import select
from time import monotonic

from .desktop import Desktop
from .drawing import Drawing
from .repaint import BOXES, damage, interpolate, padding
from .svg import render

P, I, U, L, S = c.c_void_p, c.c_int, c.c_uint, c.c_ulong, c.c_char_p
KEY, DOWN, UP, EXPOSE, CONFIGURE, CLIENT = 2, 4, 5, 12, 22, 33
KEY_RELEASE, FOCUS_OUT = 3, 10


class Header(c.Structure):
    _fields_ = [("type", I), ("serial", L), ("sent", I), ("display", P), ("window", L)]


class Input(Header):
    _fields_ = [("root", L), ("child", L), ("time", L), ("x", I), ("y", I),
                ("root_x", I), ("root_y", I), ("state", U), ("code", U), ("same", I)]


class Configure(Header):
    _fields_ = [("target", L), ("x", I), ("y", I), ("width", I), ("height", I)]


class Client(Header):
    _fields_ = [("atom", L), ("format", I), ("data", L * 5)]


class Event(c.Union):
    _fields_ = [("type", I), ("input", Input), ("resize", Configure),
                ("client", Client), ("pad", c.c_long * 24)]


def library(name, signatures):
    lib = c.CDLL(name)
    for symbol, (result, *args) in signatures.items():
        fn = getattr(lib, symbol)
        fn.restype, fn.argtypes = result, args
    return lib


def bindings():
    x = library("libX11.so.6", {
        "XOpenDisplay": (P, S), "XCloseDisplay": (I, P),
        "XCreateFontCursor": (L, P, U), "XDefineCursor": (I, P, L, L),
        "XFreeCursor": (I, P, L),
        "XDefaultScreen": (I, P), "XDefaultRootWindow": (L, P),
        "XDefaultVisual": (P, P, I), "XConnectionNumber": (I, P),
        "XCreateSimpleWindow": (L, P, L, I, I, U, U, U, L, L),
        "XSelectInput": (I, P, L, c.c_long), "XMapWindow": (I, P, L),
        "XInternAtom": (L, P, S, I), "XSetWMProtocols": (I, P, L, P, I),
        "XChangeProperty": (I, P, L, L, L, I, I, S, I),
        "XPending": (I, P), "XNextEvent": (I, P, P), "XFlush": (I, P),
        "XLookupKeysym": (L, P, I), "XKeysymToString": (S, L),
        "XLookupString": (I, P, P, I, P, P),
        "XSetLocaleModifiers": (S, S), "XOpenIM": (P, P, P, S, S),
        "XCloseIM": (I, P), "XCreateIC": (P, P), "XDestroyIC": (None, P),
        "XSetICFocus": (None, P), "XUnsetICFocus": (None, P),
        "XFilterEvent": (I, P, L), "Xutf8LookupString": (I, P, P, P, I, P, P),
    })
    return (x, *render_bindings())


def render_bindings():
    cairo = library("libcairo.so.2", {
        "cairo_image_surface_create_for_data": (P, P, I, I, I, I),
        "cairo_xlib_surface_create": (P, P, L, P, I, I),
        "cairo_xlib_surface_set_size": (None, P, I, I),
        "cairo_create": (P, P), "cairo_destroy": (None, P),
        "cairo_surface_destroy": (None, P), "cairo_surface_flush": (None, P),
        "cairo_status": (I, P), "cairo_paint": (None, P),
        "cairo_rectangle": (None, P, c.c_double, c.c_double, c.c_double, c.c_double),
        "cairo_clip": (None, P),
        "cairo_set_source_rgb": (None, P, c.c_double, c.c_double, c.c_double),
    })
    svg = library("librsvg-2.so.2", {
        "rsvg_handle_new_from_data": (P, S, c.c_size_t, P),
        "rsvg_handle_render_document": (I, P, P, P, P),
    })
    objects = library("libgobject-2.0.so.0", {"g_object_unref": (None, P)})
    return cairo, svg, objects


def input_context(x, display, window, resources):
    x.XSetLocaleModifiers(b"")
    im = x.XOpenIM(display, None, None, None)
    if not im:
        return None
    resources.callback(x.XCloseIM, im)
    # XIMPreeditNothing | XIMStatusNothing
    ic = x.XCreateIC(im, S(b"inputStyle"), L(0x408), S(b"clientWindow"), L(window),
                     S(b"focusWindow"), L(window), P())
    if ic:
        resources.callback(x.XDestroyIC, ic)
    return ic


@lru_cache(maxsize=1)
def keysym_converter():
    try:
        convert = c.CDLL("libxkbcommon.so.0").xkb_keysym_to_utf32
    except (OSError, AttributeError):
        return None
    convert.argtypes, convert.restype = [U], U
    return convert


def xclip(text=None):
    reading = text is None
    try:
        result = subprocess.run(
            ["xclip", "-selection", "clipboard", "-target", "UTF8_STRING",
             "-out" if reading else "-in"],
            input=b"" if reading else text.encode("utf8"),
            stdout=subprocess.PIPE if reading else subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, timeout=1, check=True)
        if reading:
            return result.stdout.decode("utf8")
        return True
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return None if reading else False


def lookup_text(x, ic, event):
    buf = c.create_string_buffer(64)
    if not ic:
        symbol = L()
        n = x.XLookupString(c.byref(event), buf, len(buf), c.byref(symbol), None)
        key = symbol.value
        if 0x01000100 <= key <= 0x0110FFFF:
            code = key & 0xFFFFFF
            return "" if 0xD800 <= code <= 0xDFFF else chr(code)
        if key > 255:
            convert = keysym_converter()
            code = convert(key) if convert else 0
            if code:
                return chr(code)
        return buf.raw[:n].decode("latin1")
    status, symbol = I(), L()
    for _ in range(2):
        n = x.Xutf8LookupString(ic, c.byref(event), buf, len(buf),
                                c.byref(symbol), c.byref(status))
        if status.value != -1:
            return buf.raw[:n].decode("utf8", "replace") if status.value in (2, 4) else ""
        buf = c.create_string_buffer(n+1)
    return ""


def visible_frame(frame, bounds):
    """Mantém a ordem das camadas e as dimensões originais do formulário."""
    if bounds is None or bounds == (0, 0, frame.width, frame.height):
        return frame
    left, top, right, bottom = bounds
    visible = Drawing(frame.width, frame.height)
    for cmd in frame.commands:
        # Grupos e extensões podem conter estilos ou referências globais.
        if cmd.operation in ("group", "raw_svg", "effect"):
            return frame
        if cmd.operation in BOXES:
            x, y, width, height = cmd.args[:4]
            pad = padding(cmd)
            if (x - pad >= right or x + width + pad <= left
                    or y - pad >= bottom or y + height + pad <= top):
                continue
        visible.commands.append(cmd)
    return visible


def paint(view, size, surface, libs, *, frame=None, bounds=None):
    _, cairo, svg, objects = libs
    if libs[0] is not None:
        cairo.cairo_xlib_surface_set_size(surface, *size)
    with ExitStack() as resources:
        if frame is None:
            data = view.svg
        else:
            source = visible_frame(frame, bounds) if size == (frame.width, frame.height) else frame
            data = render(source, "DejaVu Sans").encode()
        handle = svg.rsvg_handle_new_from_data(data, len(data), None)
        if not handle:
            raise ValueError("SVG inválido para a janela X11")
        resources.callback(objects.g_object_unref, handle)
        ctx = cairo.cairo_create(surface)
        resources.callback(cairo.cairo_destroy, ctx)
        if bounds is not None:
            left, top, right, bottom = bounds
            cairo.cairo_rectangle(ctx, left, top, right-left, bottom-top)
            cairo.cairo_clip(ctx)
        background = view.background if hasattr(view, "background") else view.board.theme.background
        rgb = bytes.fromhex(background[1:])
        cairo.cairo_set_source_rgb(ctx, *(v / 255 for v in rgb))
        cairo.cairo_paint(ctx)
        viewport = (c.c_double * 4)(*view.viewport(*size))
        if not svg.rsvg_handle_render_document(handle, ctx, viewport, None) or cairo.cairo_status(ctx):
            raise RuntimeError("Falha ao desenhar a janela X11")
    cairo.cairo_surface_flush(surface)


class FormPainter:
    def __init__(self, view):
        self.view = view
        self.displayed = None
        self.transition = None
        self.next_frame = None

    def update(self, now, hover, full, surface, libs):
        view = self.view
        target = view.frame
        size = target.width, target.height
        app = view.session.app
        duration = app.hover_ms / 1000
        previous = self.displayed
        if full or hover is not None:
            self.transition = None
            if hover and not full and duration and view.pressed is None and previous is not None:
                area = damage(previous, target)
                if area and area != (0, 0, *size):
                    self.transition = previous, now
        self.next_frame = None
        if self.transition and duration:
            start, began = self.transition
            target = interpolate(start, target, (now-began)/duration, app.hover_curve)
            if target is view.frame:
                self.transition = None
            else:
                self.next_frame = now + 0.016
        bounds = (0, 0, *size) if full or previous is None else damage(previous, target)
        if bounds:
            paint(view, size, surface, libs, frame=target, bounds=bounds)
        self.displayed = target


def run(board, tick=None, *, view=None):
    form = view is not None
    if not form:
        view = Desktop(board)
    try:
        libs = bindings()
    except (OSError, AttributeError) as exc:
        raise RuntimeError("X11 requer libX11, Cairo e librsvg 2.46+ no Linux") from exc
    x, cairo, _, _ = libs
    with ExitStack() as resources:
        from .atspi import attach
        accessibility = attach(view, resources) if form else None
        display = x.XOpenDisplay(None)
        if not display:
            raise RuntimeError("Não foi possível conectar ao X11. Confira DISPLAY.")
        resources.callback(x.XCloseDisplay, display)
        size = view.width, view.height
        window = x.XCreateSimpleWindow(display, x.XDefaultRootWindow(display),
                                       0, 0, *size, 0, 0, 0)

        def atom(name):
            return x.XInternAtom(display, name, 0)

        title = board.title.encode()
        x.XChangeProperty(display, window, atom(b"_NET_WM_NAME"), atom(b"UTF8_STRING"),
                          8, 0, title, len(title))
        if hasattr(view, "session"):
            from .icons import window_pixels
            app = view.session.app
            pixels = window_pixels(app.icon, app.theme.accent)
            icon = (L * 1026)(32, 32, *memoryview(pixels).cast("I"))
            x.XChangeProperty(display, window, atom(b"_NET_WM_ICON"), atom(b"CARDINAL"),
                              32, 0, c.cast(icon, S), len(icon))
        close = L(atom(b"WM_DELETE_WINDOW"))
        protocols = atom(b"WM_PROTOCOLS")
        x.XSetWMProtocols(display, window, c.byref(close), 1)
        # KeyPress, ButtonPress, ButtonRelease, Exposure, StructureNotify
        mask = 1 | 4 | 8 | (1 << 15) | (1 << 17)
        if form:
            mask |= 16 | 32 | 64  # EnterWindow, LeaveWindow, PointerMotion
            cursors = {}
            for name, code in {"default": 68, "pointer": 60, "text": 152,
                               "wait": 150, "crosshair": 34, "not-allowed": 88}.items():
                cursors[name] = x.XCreateFontCursor(display, code)
                resources.callback(x.XFreeCursor, display, cursors[name])
        controls = getattr(view, "control_keys", ())
        if controls:
            mask |= 2 | (1 << 21)  # KeyReleaseMask, FocusChangeMask
            # Evita solturas artificiais durante a repetição de teclas nesta conexão.
            if hasattr(x, "XkbSetDetectableAutoRepeat"):
                supported = I()
                x.XkbSetDetectableAutoRepeat(P(display), 1, c.byref(supported))
        ic = input_context(x, display, window, resources) if form and not controls else None
        if form and shutil.which("xclip"):
            view.system_copy = view.system_paste = xclip
        if ic:
            mask |= 1 << 21  # FocusChangeMask
        x.XSelectInput(display, window, mask)
        visual = x.XDefaultVisual(display, x.XDefaultScreen(display))
        surface = cairo.cairo_xlib_surface_create(display, window, visual, *size)
        resources.callback(cairo.cairo_surface_destroy, surface)
        x.XMapWindow(display, window)
        fd = x.XConnectionNumber(display)
        event = Event()
        deadline = monotonic() + 1
        dirty = True
        painter = FormPainter(view) if form else None
        while True:
            full = dirty
            hover = None
            for _ in range(x.XPending(display)):
                x.XNextEvent(display, c.byref(event))
                if controls and event.type == FOCUS_OUT:
                    view.release_controls()
                    dirty = True
                    continue
                if ic and x.XFilterEvent(c.byref(event), 0):
                    continue
                if ic and event.type in (9, 10):
                    (x.XSetICFocus if event.type == 9 else x.XUnsetICFocus)(ic)
                    continue
                if event.type == CLIENT:
                    if event.client.atom == protocols and event.client.data[0] == close.value:
                        return
                    continue
                if event.type == CONFIGURE:
                    size = event.resize.width, event.resize.height
                    if form:
                        view.resize(*size)
                elif event.type in (KEY, KEY_RELEASE):
                    symbol = x.XLookupKeysym(c.byref(event), 0)
                    name = (x.XKeysymToString(symbol) or b"").decode()
                    if controls and name.lower() in controls:
                        view.set_control(name.lower(), event.type == KEY)
                        dirty = True
                        continue
                    if event.type == KEY_RELEASE:
                        continue
                    if form:
                        text = lookup_text(x, ic, event)
                        if event.input.state & 4 and len(name) == 1 and "a" <= name.lower() <= "z":
                            name = "Ctrl+" + name.lower()
                        elif text and text.isprintable():
                            for char in text[:-1]:
                                view.key(char)
                            name = text[-1]
                        elif ic and len(name) == 1:
                            continue
                        elif name == "KP_Enter":
                            name = "Return"
                    elif name == "Escape":
                        return
                    view.key(name, bool(event.input.state & 1))
                    if controls and view.window_command == "close":
                        return
                elif form and event.type in (6, 7):
                    if not view.mouse_move(event.input.x, event.input.y):
                        continue
                elif form and event.type == 8:
                    view.mouse_leave()
                elif form and event.type == DOWN and event.input.code == 3:
                    view.context_menu(event.input.x, event.input.y)
                elif form and event.type == DOWN and event.input.code in (4, 5):
                    view.wheel(-60 if event.input.code == 4 else 60)
                elif event.type in (DOWN, UP) and event.input.code == 1:
                    view.pointer(event.input.x, event.input.y, size, event.type == DOWN)
                elif event.type != EXPOSE:
                    continue
                full |= event.type in (EXPOSE, CONFIGURE)
                if hover is not False:
                    hover = event.type in (6, 7, 8)
                dirty = True
            if tick is not None and monotonic() >= deadline:
                tick()
                view.refresh()
                hover = False
                dirty = True
                deadline = monotonic() + 1
            now = monotonic()
            if form and (getattr(view, "shimmer", False) or getattr(view, "toast_until", None) or getattr(view, "page_start", None) is not None) and view.expire():
                dirty = True
            if dirty or (form and painter.next_frame is not None and now >= painter.next_frame):
                if form:
                    if dirty:
                        x.XDefineCursor(display, window, cursors[view.mouse_cursor])
                    painter.update(now, hover, full, surface, libs)
                else:
                    paint(view, size, surface, libs)
                x.XFlush(display)
                dirty = False
            if accessibility:
                accessibility()
            if not x.XPending(display):
                wake = deadline if tick is not None else None
                if form and painter.next_frame is not None:
                    wake = min(wake, painter.next_frame) if wake is not None else painter.next_frame
                if form and getattr(view, "shimmer", False):
                    deadline_frame = now + getattr(view, "frame_ms", 33)/1000
                    wake = min(wake, deadline_frame) if wake else deadline_frame
                if form and getattr(view, "toast_until", None):
                    wake = min(wake, view.toast_until) if wake else view.toast_until
                if form and getattr(view, "page_start", None) is not None:
                    wake = min(wake, now+0.016) if wake else now+0.016
                timeout = max(0, wake - monotonic()) if wake is not None else None
                if accessibility:
                    timeout = min(0.04, timeout) if timeout is not None else 0.04
                select([fd], [], [], timeout)
