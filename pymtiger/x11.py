"""Janela X11 com bindings mínimos para as bibliotecas do sistema."""
import ctypes as c
from contextlib import ExitStack
from select import select
from time import monotonic

from .desktop import Desktop

P, I, U, L, S = c.c_void_p, c.c_int, c.c_uint, c.c_ulong, c.c_char_p
KEY, DOWN, UP, EXPOSE, CONFIGURE, CLIENT = 2, 4, 5, 12, 22, 33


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
        "XDefaultScreen": (I, P), "XDefaultRootWindow": (L, P),
        "XDefaultVisual": (P, P, I), "XConnectionNumber": (I, P),
        "XCreateSimpleWindow": (L, P, L, I, I, U, U, U, L, L),
        "XSelectInput": (I, P, L, c.c_long), "XMapWindow": (I, P, L),
        "XInternAtom": (L, P, S, I), "XSetWMProtocols": (I, P, L, P, I),
        "XChangeProperty": (I, P, L, L, L, I, I, S, I),
        "XPending": (I, P), "XNextEvent": (I, P, P), "XFlush": (I, P),
        "XLookupKeysym": (L, P, I), "XKeysymToString": (S, L),
    })
    cairo = library("libcairo.so.2", {
        "cairo_xlib_surface_create": (P, P, L, P, I, I),
        "cairo_xlib_surface_set_size": (None, P, I, I),
        "cairo_create": (P, P), "cairo_destroy": (None, P),
        "cairo_surface_destroy": (None, P), "cairo_surface_flush": (None, P),
        "cairo_status": (I, P), "cairo_paint": (None, P),
        "cairo_set_source_rgb": (None, P, c.c_double, c.c_double, c.c_double),
    })
    svg = library("librsvg-2.so.2", {
        "rsvg_handle_new_from_data": (P, S, c.c_size_t, P),
        "rsvg_handle_render_document": (I, P, P, P, P),
    })
    objects = library("libgobject-2.0.so.0", {"g_object_unref": (None, P)})
    return x, cairo, svg, objects


def paint(view, size, surface, libs):
    _, cairo, svg, objects = libs
    cairo.cairo_xlib_surface_set_size(surface, *size)
    with ExitStack() as resources:
        handle = svg.rsvg_handle_new_from_data(view.svg, len(view.svg), None)
        if not handle:
            raise ValueError("SVG inválido para a janela X11")
        resources.callback(objects.g_object_unref, handle)
        ctx = cairo.cairo_create(surface)
        resources.callback(cairo.cairo_destroy, ctx)
        rgb = bytes.fromhex(view.board.theme.background[1:])
        cairo.cairo_set_source_rgb(ctx, *(v / 255 for v in rgb))
        cairo.cairo_paint(ctx)
        viewport = (c.c_double * 4)(*view.viewport(*size))
        if not svg.rsvg_handle_render_document(handle, ctx, viewport, None) or cairo.cairo_status(ctx):
            raise RuntimeError("Falha ao desenhar a janela X11")
    cairo.cairo_surface_flush(surface)


def run(board, tick=None):
    view = Desktop(board)
    try:
        libs = bindings()
    except (OSError, AttributeError) as exc:
        raise RuntimeError("X11 requer libX11, Cairo e librsvg 2.46+ no Linux") from exc
    x, cairo, _, _ = libs
    with ExitStack() as resources:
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
        close = L(atom(b"WM_DELETE_WINDOW"))
        protocols = atom(b"WM_PROTOCOLS")
        x.XSetWMProtocols(display, window, c.byref(close), 1)
        # KeyPress, ButtonPress, ButtonRelease, Exposure, StructureNotify
        x.XSelectInput(display, window, 1 | 4 | 8 | (1 << 15) | (1 << 17))
        visual = x.XDefaultVisual(display, x.XDefaultScreen(display))
        surface = cairo.cairo_xlib_surface_create(display, window, visual, *size)
        resources.callback(cairo.cairo_surface_destroy, surface)
        x.XMapWindow(display, window)
        fd = x.XConnectionNumber(display)
        event = Event()
        deadline = monotonic() + 1
        dirty = True
        while True:
            for _ in range(x.XPending(display)):
                x.XNextEvent(display, c.byref(event))
                if event.type == CLIENT:
                    if event.client.atom == protocols and event.client.data[0] == close.value:
                        return
                    continue
                if event.type == CONFIGURE:
                    size = event.resize.width, event.resize.height
                elif event.type == KEY:
                    symbol = x.XLookupKeysym(c.byref(event), 0)
                    name = (x.XKeysymToString(symbol) or b"").decode()
                    if name == "Escape":
                        return
                    view.key(name, bool(event.input.state & 1))
                elif event.type in (DOWN, UP) and event.input.code == 1:
                    view.pointer(event.input.x, event.input.y, size, event.type == DOWN)
                elif event.type != EXPOSE:
                    continue
                dirty = True
            if tick is not None and monotonic() >= deadline:
                tick()
                view.refresh()
                dirty = True
                deadline = monotonic() + 1
            if dirty:
                paint(view, size, surface, libs)
                x.XFlush(display)
                dirty = False
            if not x.XPending(display):
                timeout = max(0, deadline - monotonic()) if tick is not None else None
                select([fd], [], [], timeout)
