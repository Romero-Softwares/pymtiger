"""Janela OpenGL Win32 com contexto privado WGL."""
from contextlib import ExitStack
from time import sleep

from .win32_ui import Class, I, P, bind, c, gdi, module, proc, tiger_icon, user, w

gl = c.WinDLL("opengl32")
address = bind(gl, "wglGetProcAddress", P, c.c_char_p)
current = bind(gl, "wglMakeCurrent", I, P, P)
bind(gl, "wglGetCurrentDC", P)
bind(gl, "wglGetCurrentContext", P)
bind(gl, "wglCreateContext", P, P)
bind(gl, "wglDeleteContext", I, P)
bind(user, "GetDC", P, P)
bind(user, "ReleaseDC", I, P, P)
bind(user, "AdjustWindowRect", I, P, w.DWORD, I)
bind(user, "PeekMessageW", I, P, P, I, I, I)
bind(user, "MsgWaitForMultipleObjects", w.DWORD, w.DWORD, P, I, w.DWORD, w.DWORD)
bind(gdi, "ChoosePixelFormat", I, P, P)
bind(gdi, "SetPixelFormat", I, P, I, P)
bind(gdi, "SwapBuffers", I, P)


def function(name, result, *args):
    if hasattr(gl, name):
        return bind(gl, name, result, *args)
    ptr = address(name.encode())
    if ptr in (None, 1, 2, 3, P(-1).value):
        raise RuntimeError(f"OpenGL 3.3 necessário ({name})")
    return c.WINFUNCTYPE(result, *args)(ptr)


def run(view, title, create, capture, *, session=None):
    @proc
    def callback(hwnd, msg, key, data):
        x, y = c.c_short(data).value, c.c_short(data >> 16).value
        if msg == 0x10:
            view.running = False
            return 0
        if msg == 5:
            view.width, view.height = data & 65535, (data >> 16) & 65535
            view.dirty = True
        elif msg == 15:
            view.dirty = True
        elif msg == 0x201:
            user.SetCapture(hwnd)
            view.drag = x, y
        elif msg == 0x202:
            user.ReleaseCapture()
            view.drag = None
        elif msg == 0x215:
            view.drag = None
        elif msg == 0x200:
            view.move(x, y)
        elif msg == 0x20A:
            view.zoom(c.c_short(key >> 16).value / 120)
        elif msg == 0x100 and not data & (1 << 30):
            if key == 27:
                view.running = False
            elif key == 32:
                view.toggle()
        return user.DefWindowProcW(hwnd, msg, key, data)

    with ExitStack() as stack:
        instance = module(None)
        name = f"PyMTigerGL{id(view)}"
        icon = tiger_icon()
        if icon:
            stack.callback(user.DestroyIcon, icon)
        cls = Class(0x20, callback, 0, 0, instance, icon, user.LoadCursorW(None, 32512), None, None, name)
        if not user.RegisterClassW(c.byref(cls)):
            raise c.WinError(c.get_last_error())
        stack.callback(user.UnregisterClassW, name, instance)
        style = 0x80000000 if capture else 0x00CF0000
        rect = w.RECT(0, 0, view.width, view.height)
        user.AdjustWindowRect(c.byref(rect), style, False)
        hwnd = user.CreateWindowExW(0, name, title, style, 60, 60, rect.right-rect.left,
                                    rect.bottom-rect.top, None, None, instance, None)
        if not hwnd:
            raise c.WinError(c.get_last_error())
        stack.callback(user.DestroyWindow, hwnd)
        dc = user.GetDC(hwnd)
        stack.callback(user.ReleaseDC, hwnd, dc)
        # PIXELFORMATDESCRIPTOR: janela, OpenGL, buffer duplo, RGBA 32 bits.
        fmt = (c.c_ubyte * 40)(40, 0, 1, 0, 0x25, 0, 0, 0, 0, 32)
        if session:
            fmt[23] = 24  # cDepthBits
        index = gdi.ChoosePixelFormat(dc, fmt)
        if not index or not gdi.SetPixelFormat(dc, index, fmt):
            raise RuntimeError("Formato de pixel OpenGL indisponível")
        ctx = gl.wglCreateContext(dc)
        if not ctx:
            raise RuntimeError("Contexto WGL indisponível")
        stack.callback(gl.wglDeleteContext, ctx)
        old = gl.wglGetCurrentDC(), gl.wglGetCurrentContext()
        if not current(dc, ctx):
            raise RuntimeError("Falha ao ativar WGL")
        stack.callback(current, *old)
        renderer = create(function)
        if session:
            return session(renderer)
        if capture:
            renderer.draw(view.width, view.height, view.phase)
            return renderer.read(view.width, view.height)
        user.ShowWindow(hwnd, 5)
        msg = w.MSG()
        while view.running:
            while user.PeekMessageW(c.byref(msg), None, 0, 0, 1):
                if msg.message == 18:
                    user.PostQuitMessage(msg.wParam)
                    return
                user.TranslateMessage(c.byref(msg))
                user.DispatchMessageW(c.byref(msg))
            if view.running:
                active = view.paint(renderer, lambda: gdi.SwapBuffers(dc))
                if active:
                    delay = view.frame_delay()
                    if delay:
                        sleep(delay)
                else:
                    user.MsgWaitForMultipleObjects(0, None, False, 0xffffffff, 0x4ff)
