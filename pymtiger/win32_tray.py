"""Área de notificação opcional para janelas Win32."""
import ctypes as c
from ctypes import wintypes as w

from .win32_ui import I, P, S, bind, user


class _Icon(c.Structure):
    # NOTIFYICONDATAW versão 2.
    _fields_ = [
        ("size", w.DWORD), ("hwnd", P), ("uid", w.UINT),
        ("flags", w.UINT), ("message", w.UINT), ("icon", P),
        ("tip", c.c_wchar * 128), ("state", w.DWORD), ("mask", w.DWORD),
        ("info", c.c_wchar * 256), ("timeout", w.UINT),
        ("title", c.c_wchar * 64), ("info_flags", w.DWORD),
    ]


_notify = bind(c.WinDLL("shell32"), "Shell_NotifyIconW", I, w.DWORD, P)
_register = bind(user, "RegisterWindowMessageW", w.UINT, S)
_foreground = bind(user, "SetForegroundWindow", I, P)
_create = bind(user, "CreatePopupMenu", P)
_append = bind(user, "AppendMenuW", I, P, w.UINT, c.c_size_t, S)
_track = bind(user, "TrackPopupMenu", I, P, w.UINT, I, I, I, P, P)
_destroy = bind(user, "DestroyMenu", I, P)
_item_at = bind(user, "MenuItemFromPoint", I, P, P, w.POINT)
_message_pos = bind(user, "GetMessagePos", w.DWORD)


class Tray:
    callback = 0x8041

    def __init__(self, title):
        self.title = title
        self.restart = _register("TaskbarCreated")
        self.hidden = self.exiting = False
        self._active_menu = None
        self.data = None

    def menu_hit(self, hwnd, x, y):
        menu = self._active_menu
        return bool(menu and self.data and self.data.hwnd == hwnd
                    and _item_at(None, menu, w.POINT(x, y)) in (0, 1))

    def attach(self, hwnd, icon):
        self.data = _Icon(c.sizeof(_Icon), hwnd, 1, 7, self.callback, icon, self.title)
        if not _notify(0, c.byref(self.data)):
            self.hidden = False

    def detach(self):
        if self.data is not None:
            _notify(2, c.byref(self.data))
            self.data = None

    def restore(self):
        hwnd = self.data.hwnd
        self.hidden = False
        user.ShowWindow(hwnd, 9 if user.IsIconic(hwnd) else 5)
        _foreground(hwnd)

    def menu(self):
        hwnd = self.data.hwnd
        point = w.POINT()
        menu = _create()
        if not menu:
            self.restore()
            return
        try:
            if not user.GetCursorPos(c.byref(point)):
                # A mensagem preserva coordenadas assinadas em monitores à esquerda ou acima.
                pos = _message_pos()
                point.x = c.c_short(pos).value
                point.y = c.c_short(pos >> 16).value
            if not (_append(menu, 0, 1, "Abrir " + self.title) and
                    _append(menu, 0, 2, "Encerrar " + self.title)):
                self.restore()
                return
            _foreground(hwnd)
            self._active_menu = menu
            choice = _track(menu, 0x102, point.x, point.y, 0, hwnd, None)
            user.PostMessageW(hwnd, 0, 0, 0)
        finally:
            self._active_menu = None
            _destroy(menu)
        if choice == 1:
            self.restore()
        elif choice == 2:
            self.exiting = True
            user.DestroyWindow(hwnd)

    def handle(self, msg, wp, lp):
        if self.data is None:
            return False
        if msg == 0x10:  # WM_CLOSE
            # Só ocultar se o Explorer confirmar o ícone.
            if _notify(1, c.byref(self.data)) or _notify(0, c.byref(self.data)):
                self.hidden = True
                user.ShowWindow(self.data.hwnd, 0)
            else:
                user.ShowWindow(self.data.hwnd, 6)
        elif self.restart and msg == self.restart:
            if not _notify(0, c.byref(self.data)) and self.hidden:
                self.restore()
        elif msg == self.callback and wp == 1:
            if lp == 0x202:
                self.restore()
            elif lp == 0x205:
                self.menu()
        else:
            return False
        return True
