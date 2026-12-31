from pathlib import Path
import sys
import unittest
from unittest.mock import patch


@unittest.skipUnless(sys.platform == "win32", "Área de notificação do Windows")
class RemoteTrayTests(unittest.TestCase):
    def test_right_click_uses_message_position_when_cursor_unavailable(self):
        from pymtiger import win32_tray as native

        tray = native.Tray("Teste")
        position = ((-80 & 0xffff) << 16) | (-320 & 0xffff)
        with patch.object(native, "user") as user, patch.object(native, "_notify"), \
                patch.object(native, "_foreground"), patch.object(native, "_track", return_value=2) as track, \
                patch.object(native, "_message_pos", return_value=position):
            user.GetCursorPos.return_value = 0
            tray.attach(10, 11)
            self.assertTrue(tray.handle(tray.callback, 1, 0x205))
            self.assertEqual(track.call_args.args[2:4], (-320, -80))
            self.assertTrue(tray.exiting)
            user.DestroyWindow.assert_called_once_with(10)

    def test_remote_exit_only_inside_active_tray_menu(self):
        import os
        from types import SimpleNamespace
        from unittest.mock import Mock, call
        from pymtiger import win32_tray as native
        from pymtiger.remote.windows import DesktopInput

        tray = native.Tray("PyMTiger Remote")
        device = DesktopInput(Mock(selection=(1, -1920, 0, 0, 1080)))
        device.window = (10, SimpleNamespace(tray=tray))
        api = Mock()
        api.WindowFromPoint.return_value = api.GetAncestor.return_value = 20

        def owner(hwnd, pid):
            pid._obj.value = os.getpid()
            return 1

        api.GetWindowThreadProcessId.side_effect = owner
        size = (960, 540)

        def choose(menu, *args):
            def item_at(hwnd, handle, point):
                self.assertEqual(handle, menu)
                return 1 if (point.x, point.y) == (-200, 960) else -1

            with patch.object(native, "_item_at", side_effect=item_at):
                device.event(["left", 1, 1], size)
                device.event(["down", "right", 860, 480], size)
                send.assert_not_called()
                device.event(["move", 860, 480], size)
                device.event(["down", "left", 860, 480], size)
                device.event(["up", "left", 860, 480], size)
                self.assertEqual(send.call_args_list, [
                    call(single_mouse=(2, 0)), call(single_mouse=(4, 0))])
                self.assertFalse(device.held)
                self.assertIsNone(device.target)
                device.event(["left", 860, 480], size)
                send.assert_called_with(mouse=2)
            return 2

        with patch("pymtiger.remote.windows.desktop"), patch.object(device, "_send") as send, \
                patch("pymtiger.win32_ui.bind", lambda lib, name, *args: getattr(api, name)), \
                patch.object(native, "_notify"), patch.object(native, "user") as user, \
                patch.object(native, "_foreground"), patch.object(native, "_track", side_effect=choose):
            tray.attach(10, 11)
            tray.handle(tray.callback, 1, 0x205)
            self.assertTrue(tray.exiting)
            user.DestroyWindow.assert_called_once_with(10)
            send.reset_mock()
            device.event(["left", 860, 480], size)
            send.assert_not_called()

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
