from pathlib import Path
import sys
import unittest
from unittest.mock import patch


@unittest.skipUnless(sys.platform == "win32", "Área de notificação do Windows")
class RemoteTrayTests(unittest.TestCase):
    def test_no_icon_keeps_window_accessible(self):
        from pymtiger import win32_tray as native

        tray = native.Tray("Teste")
        with patch.object(native, "_notify", return_value=0), patch.object(native, "user") as user:
            tray.attach(10, 11)
            self.assertTrue(tray.handle(0x10, 0, 0))
            self.assertFalse(tray.hidden)
            user.ShowWindow.assert_called_once_with(10, 6)
            tray.detach()

    def test_close_restore_exit(self):
        from exemplos.remote.rede import Seletor
        from pymtiger import win32_tray as native
        from pymtiger.native_ui import show_window

        events = []

        class Probe(native.Tray):
            def attach(self, hwnd, icon):
                super().attach(hwnd, icon)
                for msg, wp, lp in [(0x112, 0xF060, 0), (self.callback, 1, 0x202),
                                    (0x10, 0, 0), (self.callback, 1, 0x205)]:
                    native.user.PostMessageW(hwnd, msg, wp, lp)
                native.user.PostMessageW(hwnd, 0x8045, 0, 0)

            def handle(self, msg, wp, lp):
                if msg == 0x8045 and self.data:
                    native.user.DestroyWindow(self.data.hwnd)
                    return True
                handled = super().handle(msg, wp, lp)
                if handled and self.data:
                    events.append(bool(native.user.IsWindowVisible(self.data.hwnd)))
                return handled

        view = Seletor(Path("."), account_first=True)
        view.tray = Probe("PyMTiger Remote - teste")
        with patch.object(native.user, "GetCursorPos", return_value=1):
            with patch.object(native, "_track", return_value=2), patch.object(native, "_notify", return_value=1):
                show_window(view)
        self.assertEqual(events, [False, True, False])
        self.assertTrue(view.tray.exiting)
        self.assertIsNone(view.tray.data)
