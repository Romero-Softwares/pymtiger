"""Notificações UI Automation para a janela ativa."""
import ctypes as c
from functools import lru_cache

P = c.c_void_p
I = c.c_int


@lru_cache(1)
def functions():
    uia = c.WinDLL("UIAutomationCore")
    ole = c.WinDLL("oleaut32")
    uia.UiaHostProviderFromHwnd.argtypes = (P, c.POINTER(P))
    uia.UiaRaiseNotificationEvent.argtypes = (P, I, I, P, P)
    ole.SysAllocString.argtypes = (c.c_wchar_p,)
    ole.SysAllocString.restype = P
    ole.SysFreeString.argtypes = (P,)
    ole.SysFreeString.restype = None
    return uia, ole


def notify(hwnd, text):
    try:
        uia, ole = functions()
    except (AttributeError, OSError):
        return False
    if not uia.UiaClientsAreListening():
        return False
    provider = P()
    if uia.UiaHostProviderFromHwnd(hwnd, c.byref(provider)) < 0 or not provider:
        return False
    title = ole.SysAllocString(text)
    activity = ole.SysAllocString("PyMTiger.Focus")
    try:
        # NotificationKind_Other, NotificationProcessing_MostRecent
        return bool(title and activity and
                    uia.UiaRaiseNotificationEvent(provider, 4, 3, title, activity) >= 0)
    finally:
        ole.SysFreeString(title)
        ole.SysFreeString(activity)
        table = c.cast(provider, c.POINTER(c.POINTER(P)))[0]
        release = c.WINFUNCTYPE(c.c_ulong, P)(table[2])
        release(provider)
