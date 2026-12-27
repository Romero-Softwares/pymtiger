"""OpenGL do sistema em X11 e XWayland."""
from contextlib import ExitStack
from select import select

from .x11 import (CLIENT, CONFIGURE, DOWN, EXPOSE, Event, I, KEY, L, P, S,
                  U, UP, c, library)


class VisualInfo(c.Structure):
    _fields_ = [("visual", P), ("id", L), ("screen", I), ("depth", I),
                ("kind", I), ("red", L), ("green", L), ("blue", L),
                ("size", I), ("bits", I)]


class Attributes(c.Structure):
    _fields_ = [("background_pixmap", L), ("background", L), ("border_pixmap", L),
                ("border", L), ("bit_gravity", I), ("win_gravity", I), ("store", I),
                ("planes", L), ("pixel", L), ("save", I), ("events", c.c_long),
                ("propagate", c.c_long), ("override", I), ("colormap", L), ("cursor", L)]


def run(view, title, create, capture, *, session=None):
    x = library("libX11.so.6", {
        "XOpenDisplay": (P, S), "XCloseDisplay": (I, P), "XDefaultScreen": (I, P),
        "XDefaultRootWindow": (L, P), "XCreateColormap": (L, P, L, P, I),
        "XCreateWindow": (L, P, L, I, I, U, U, U, I, U, P, L, P),
        "XFree": (I, P), "XStoreName": (I, P, L, S), "XMapWindow": (I, P, L),
        "XInternAtom": (L, P, S, I), "XSetWMProtocols": (I, P, L, P, I),
        "XConnectionNumber": (I, P), "XPending": (I, P), "XNextEvent": (I, P, P),
        "XLookupKeysym": (L, P, I),
    })
    gl = library("libGL.so.1", {
        "glXChooseVisual": (c.POINTER(VisualInfo), P, I, P),
        "glXCreateContext": (P, P, P, P, I), "glXMakeCurrent": (I, P, L, P),
        "glXDestroyContext": (None, P, P), "glXSwapBuffers": (None, P, L),
        "glXGetCurrentDisplay": (P,), "glXGetCurrentDrawable": (L,),
        "glXGetCurrentContext": (P,),
    })

    def bind(name, result, *args):
        fn = getattr(gl, name, None)
        if fn is None:
            raise RuntimeError(f"Função OpenGL indisponível: {name}")
        fn.restype, fn.argtypes = result, args
        return fn

    with ExitStack() as stack:
        display = x.XOpenDisplay(None)
        if not display:
            raise RuntimeError("OpenGL requer uma sessão X11 ou XWayland")
        stack.callback(x.XCloseDisplay, display)
        # GLX_RGBA, GLX_DOUBLEBUFFER, canais RGB de 8 bits.
        options = (I * 9)(4, 5, 8, 8, 9, 8, 10, 8, 0)
        if session:
            options = (I * 11)(4, 5, 8, 8, 9, 8, 10, 8, 12, 24, 0)
        visual = gl.glXChooseVisual(display, x.XDefaultScreen(display), options)
        if not visual:
            raise RuntimeError("Visual GLX indisponível")
        stack.callback(x.XFree, visual)
        root = x.XDefaultRootWindow(display)
        info = visual.contents
        attrs = Attributes(colormap=x.XCreateColormap(display, root, info.visual, 0),
                           events=1 | 4 | 8 | 64 | (1 << 15) | (1 << 17))
        window = x.XCreateWindow(display, root, 0, 0, view.width, view.height, 0,
                                 info.depth, 1, info.visual, (1 << 13) | (1 << 11) | 8, c.byref(attrs))
        ctx = gl.glXCreateContext(display, visual, None, 1)
        if not ctx:
            raise RuntimeError("Contexto GLX indisponível")
        stack.callback(gl.glXDestroyContext, display, ctx)
        old = gl.glXGetCurrentDisplay(), gl.glXGetCurrentDrawable(), gl.glXGetCurrentContext()
        if not gl.glXMakeCurrent(display, window, ctx):
            raise RuntimeError("Falha ao ativar GLX")
        stack.callback(gl.glXMakeCurrent, old[0] or display, old[1], old[2])
        renderer = create(bind)
        if session:
            return session(renderer)
        if capture:
            renderer.draw(view.width, view.height, view.phase)
            return renderer.read(view.width, view.height)
        close = L(x.XInternAtom(display, b"WM_DELETE_WINDOW", 0))
        x.XSetWMProtocols(display, window, c.byref(close), 1)
        x.XStoreName(display, window, title.encode())
        x.XMapWindow(display, window)
        fd = x.XConnectionNumber(display)
        event = Event()
        while view.running:
            while x.XPending(display):
                x.XNextEvent(display, c.byref(event))
                kind, data = event.type, event.input
                if kind == CLIENT and event.client.data[0] == close.value:
                    return
                if kind == KEY:
                    key = x.XLookupKeysym(c.byref(data), 0)
                    if key == 0xff1b:
                        return
                    if key == 32:
                        view.toggle()
                elif kind == DOWN:
                    if data.code == 1:
                        view.drag = data.x, data.y
                    elif data.code in (4, 5):
                        view.zoom(1 if data.code == 4 else -1)
                elif kind == UP and data.code == 1:
                    view.drag = None
                elif kind == 6:
                    view.move(data.x, data.y)
                elif kind == CONFIGURE:
                    view.width, view.height = event.resize.width, event.resize.height
                    view.dirty = True
                elif kind == EXPOSE:
                    view.dirty = True
            active = view.paint(renderer, lambda: gl.glXSwapBuffers(display, window))
            if not x.XPending(display):
                select([fd], [], [], view.frame_delay() if active else None)
