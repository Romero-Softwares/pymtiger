"""Transporte Wayland por SDL2. Os controles e eventos pertencem à PyMTiger."""
import ctypes as c
import struct
from contextlib import ExitStack
from .x11 import library, render_bindings, paint, P, I, S, U
from .editing import Editor, clipboard_key


def bindings():
    return library("libSDL2-2.0.so.0", {
        "SDL_VideoInit": (I, S), "SDL_VideoQuit": (None,),
        "SDL_GetError": (S,), "SDL_GetCurrentVideoDriver": (S,),
        "SDL_CreateWindow": (P, S, I, I, I, I, U),
        "SDL_DestroyWindow": (None, P),
        "SDL_CreateRenderer": (P, P, I, U), "SDL_DestroyRenderer": (None, P),
        "SDL_CreateTexture": (P, P, U, I, I, I), "SDL_DestroyTexture": (None, P),
        "SDL_UpdateTexture": (I, P, P, P, I),
        "SDL_RenderCopy": (I, P, P, P, P), "SDL_RenderPresent": (None, P),
        "SDL_WaitEventTimeout": (I, P, I),
        "SDL_StartTextInput": (None,), "SDL_StopTextInput": (None,),
        "SDL_GetClipboardText": (P,), "SDL_SetClipboardText": (I, S),
        "SDL_free": (None, P),
    })


KEYS = {8: "BackSpace", 9: "Tab", 13: "Return", 27: "Escape", 127: "Delete"}
KEYS.update({(1 << 30) | code: name for code, name in
             zip(range(74, 83), ("Home", "Prior", "Delete", "End", "Next",
                                 "Right", "Left", "Down", "Up"))})


def _shortcut(view, api, key, shift):
    def copy(text):
        # SDL recebe uma string terminada em NUL. Não recorte só um prefixo.
        return "\0" not in text and api.SDL_SetClipboardText(text.encode()) == 0

    def paste():
        ptr = api.SDL_GetClipboardText()
        if not ptr:
            return None
        try:
            Editor.clipboard = c.string_at(ptr).decode("utf8", "replace")
            return Editor.clipboard
        finally:
            api.SDL_free(ptr)

    return clipboard_key(view, key, shift, copy, paste)


def dispatch(view, data, api):
    # SDL2 SDL_Event: cabeçalho comum e campos de cada variante em ordem nativa.
    kind = struct.unpack_from("=I", data)[0]
    if kind == 0x100 or (kind == 0x200 and data[12] == 14):
        return False
    if kind == 0x200:
        if data[12] == 6:
            width, height = struct.unpack_from("=ii", data, 16)
            if min(width, height) > 0:
                view.resize(width, height)
        elif data[12] == 11:
            view.mouse_leave()
        elif data[12] in (12, 13):  # SDL_WINDOWEVENT_FOCUS_GAINED / LOST
            view.keyboard_focused = data[12] == 12
            if not view.keyboard_focused and hasattr(view, "release_controls"):
                view.release_controls()
    elif kind in (0x300, 0x303) and not getattr(view, "keyboard_focused", True):
        return True
    elif kind == 0x303:
        for char in data[12:44].split(b"\0")[0].decode("utf8", "replace"):
            view.key(char)
    elif kind == 0x300:
        sym, mod = struct.unpack_from("=iH", data, 20)
        if mod & 0xc0 and 97 <= sym <= 122:
            _shortcut(view, api, "Ctrl+" + chr(sym), bool(mod & 3))
        elif sym in KEYS:
            view.key(KEYS[sym], bool(mod & 3))
    elif kind in (0x400, 0x401, 0x402):
        x, y = struct.unpack_from("=ii", data, 20)
        if kind == 0x400:
            view.mouse_move(x, y)
        elif data[16] == 1:
            view.pointer(x, y, (view.width, view.height), kind == 0x401)
        elif data[16] == 3 and kind == 0x401:
            view.context_menu(x, y)
    elif kind == 0x403:
        y, flipped = struct.unpack_from("=iI", data, 20)
        view.wheel(y * (48 if flipped else -48))
    return True


def show(view, *, once=False):
    try:
        api = bindings()
    except OSError:
        from .wayland_direct import show as direct_show
        return direct_show(view, once=once)
    try:
        libs = (None, *render_bindings())
    except OSError as exc:
        raise RuntimeError("Renderização Wayland requer Cairo e librsvg no Linux") from exc

    def check(value):
        if value is None or value < 0:
            raise RuntimeError(api.SDL_GetError().decode("utf8", "replace"))
        return value

    with ExitStack() as resources:
        from .atspi import attach
        view.keyboard_focused = False
        accessibility = attach(view, resources)
        check(api.SDL_VideoInit(b"wayland"))
        resources.callback(api.SDL_VideoQuit)
        if api.SDL_GetCurrentVideoDriver() != b"wayland":
            raise RuntimeError("Driver Wayland indisponível")
        win = check(api.SDL_CreateWindow(view.session.app.title.encode(), 0, 0,
                                         view.width, view.height, 0x24))
        resources.callback(api.SDL_DestroyWindow, win)
        gpu = api.SDL_CreateRenderer(win, -1, 2)
        renderer = gpu or check(api.SDL_CreateRenderer(win, -1, 1))
        resources.callback(api.SDL_DestroyRenderer, renderer)
        api.SDL_StartTextInput()
        resources.callback(api.SDL_StopTextInput)
        event = c.create_string_buffer(64)
        buffers = resources.enter_context(ExitStack())
        size = previous = None
        cairo = libs[1]
        while True:
            if accessibility:
                accessibility()
            if size != (view.width, view.height):
                buffers.close()
                size = view.width, view.height
                pitch = view.width * 4
                pixels = c.create_string_buffer(pitch * view.height)
                surface = cairo.cairo_image_surface_create_for_data(pixels, 0, *size, pitch)
                buffers.callback(cairo.cairo_surface_destroy, surface)
                # SDL_PIXELFORMAT_ARGB8888 e SDL_TEXTUREACCESS_STREAMING
                texture = check(api.SDL_CreateTexture(renderer, 0x16362004, 1, *size))
                buffers.callback(api.SDL_DestroyTexture, texture)
                previous = None
            if previous is not view.frame:
                from .gpu_frame import pixels as gpu_pixels
                accelerated = gpu_pixels(view.frame, (0, 0, *size))
                if accelerated is None:
                    paint(view, size, surface, libs)
                check(api.SDL_UpdateTexture(texture, None, accelerated or pixels, pitch))
                check(api.SDL_RenderCopy(renderer, texture, None, None))
                api.SDL_RenderPresent(renderer)
                previous = view.frame
                if once:
                    return "accelerated" if gpu else "software"
            if api.SDL_WaitEventTimeout(event, 16 if view.page_start is not None or getattr(view, "shimmer", False) else 100):
                if not dispatch(view, event.raw, api):
                    return
                if event.raw[:4] == struct.pack("=I", 0x200):
                    previous = None
            view.expire()
