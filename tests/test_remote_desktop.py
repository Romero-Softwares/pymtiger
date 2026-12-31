import os
import ssl
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from exemplos.remote.assistencia import Sessao
from exemplos.remote.certificados import issue
from exemplos.remote.painel import Painel
from pymtiger.remote import RemoteSession, RemoteViewer, RemoteHost, Synthetic, State
from pymtiger.remote.windows import DesktopInput, Monitor, monitors


class DesktopTests(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "win32" and os.getenv("PYMTIGER_TEST_MONITOR") == "1",
                         "Janela nativa opcional")
    def test_local_fullscreen(self):
        from pymtiger.remote import Frame
        from pymtiger.win32_ui import I, P, bind, c, gdi, user, w, set_awareness

        previous = set_awareness(-4)
        self.addCleanup(set_awareness, previous)

        client = RemoteViewer(None, None, None)
        viewer = Sessao(client, "a"*64, "Visualizador")
        client.state = State.VIEW
        hwnd = user.CreateWindowExW(0, "STATIC", "Teste PyMTiger", 0x00CF0000,
                                    50, 50, 500, 400, None, None, None, None)
        self.assertTrue(hwnd)
        self.addCleanup(user.DestroyWindow, hwnd)
        user.ShowWindow(hwnd, 5)
        bind(user, "SetActiveWindow", P, P)(hwnd)
        self.assertEqual(bind(user, "GetActiveWindow", P)(), hwnd)
        handle = bind(user, "MonitorFromWindow", P, P, I)(hwnd, 2)
        monitor = Monitor(next(m for m in monitors() if m[0] == handle))
        _, left, top, right, bottom = monitor.selection
        get_affinity = bind(user, "GetWindowDisplayAffinity", I, P, P)
        affinity = w.DWORD()
        for keyboard in (True, False):
            viewer.fullscreen()
            self.assertTrue(get_affinity(hwnd, c.byref(affinity)))
            self.assertEqual(affinity.value, 0x11)
            if keyboard:
                # Altere o fundo sob a Supervisão e confira os pixels capturados pelo host.
                self.assertTrue(user.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x13))
                for op, expected in ((0x42, 0), (0xFF0062, 255)):
                    tile = user.CreateWindowExW(8, "STATIC", "", 0x80000000,
                                                (left+right)//2-64, (top+bottom)//2-64,
                                                128, 128, None, None, None, None)
                    self.assertTrue(tile)
                    try:
                        self.assertTrue(user.SetWindowPos(tile, hwnd, 0, 0, 0, 0, 0x53))
                        bind(user, "UpdateWindow", I, P)(tile)
                        dc = bind(user, "GetDC", P, P)(tile)
                        try:
                            fill = bind(gdi, "PatBlt", I, P, I, I, I, I, w.DWORD)
                            self.assertTrue(fill(dc, 0, 0, 128, 128, op))
                            gdi.GdiFlush()
                        finally:
                            bind(user, "ReleaseDC", I, P, P)(tile, dc)
                        for _ in range(10):
                            time.sleep(.05)
                            shot = monitor.capture()
                            offset = 3 * (shot.width * (shot.height//2) + shot.width//2)
                            pixel = shot.rgb[offset:offset+3]
                            if pixel == bytes([expected]*3):
                                break
                        self.assertEqual(pixel, bytes([expected]*3))
                    finally:
                        user.DestroyWindow(tile)
            for color in (50, 200):
                client.sink.show(client.sink.sequence+1, Frame(1, 1, bytes([color, 0, 0])))
                viewer.refresh(reuse=True)
                self.assertEqual(viewer.video[2], color)
                self.assertGreaterEqual(viewer.screen[1], viewer.bar_height)
            if keyboard:
                viewer.key("Escape")
            else:
                viewer.pointer(viewer.width-50, 15, None, True)
            self.assertIsNone(viewer.full)
            self.assertFalse(client.stop.is_set())
            self.assertTrue(get_affinity(hwnd, c.byref(affinity)))
            self.assertEqual(affinity.value, 0)

    @unittest.skipUnless(sys.platform == "win32", "Windows")
    def test_taskbar_click_and_protected_windows(self):
        from pymtiger.win32_ui import c

        device = DesktopInput(Mock(selection=(1, 0, 0, 1920, 1080)))
        api = Mock()
        api.WindowFromPoint.return_value = 10
        api.GetAncestor.return_value = 20

        def owner(hwnd, pid):
            pid._obj.value = process
            return 1

        def read_title(hwnd, buffer, size):
            buffer.value = title
            if error:
                c.set_last_error(error)
            return len(title)

        api.GetWindowThreadProcessId.side_effect = owner
        api.GetWindowTextW.side_effect = read_title
        with patch("pymtiger.remote.windows.desktop"), patch.object(device, "_send") as send, \
                patch("pymtiger.win32_ui.bind", lambda lib, name, *args: getattr(api, name)):
            other = os.getpid() + 1
            for process, title, error, allowed in (
                (other, "", 0, True),
                (other, "Iniciar", 0, True),
                (other, "", 5, False),
                (other, "PyMTiger Remote - Sessão", 0, False),
                (os.getpid(), "", 0, False),
            ):
                with self.subTest(title=title, process=process, error=error):
                    api.reset_mock()
                    send.reset_mock()
                    c.set_last_error(5)
                    device.event(["left", 480, 530], (960, 540))
                    if allowed:
                        api.SetCursorPos.assert_called_once_with(960, 1060)
                        send.assert_called_once_with(mouse=2)
                        self.assertEqual(device.target, 20)
                    else:
                        api.SetCursorPos.assert_not_called()
                        send.assert_not_called()
                        self.assertIsNone(device.target)

    @unittest.skipUnless(sys.platform == "win32", "Windows")
    def test_cursor_refusal_keeps_video(self):
        from pymtiger.remote.session import Unavailable

        device = DesktopInput(Mock(selection=(1, 0, 0, 320, 180)))
        session = RemoteSession(Synthetic(), device)
        session.request("viewer")
        session.approve()
        session.snapshot()
        session.request_control(session.epoch)
        session.decide_control(True)
        epoch = session.epoch
        api = Mock()
        api.SetCursorPos.side_effect = [0, 1, 1, 0, 1]
        with patch("pymtiger.remote.windows.desktop"), patch.object(device, "_send") as send, \
                patch("pymtiger.win32_ui.bind", lambda lib, name, *args: getattr(api, name)):
            self.assertTrue(session.event(epoch, ["move", 1, 2]))
            self.assertTrue(session.event(epoch, ["move", 3, 4]))
            api.SetCursorPos.assert_called_with(3, 4)
            self.assertTrue(session.event(epoch, ["down", "left", 3, 4]))
            self.assertFalse(session.event(epoch, ["move", 5, 6]))
            send.assert_called_with(single_mouse=(4, 0))
            self.assertFalse(device.held)
            self.assertEqual(session.state, State.CONTROL)
            self.assertIsNotNone(session.snapshot())
            self.assertFalse(session.event(epoch, ["left", 5, 6]))
            self.assertTrue(session.event(session.epoch, ["move", 7, 8]))
            api.SetCursorPos.assert_called_with(7, 8)
            device.monitor.check.side_effect = Unavailable("Monitor alterado")
            with self.assertRaises(Unavailable):
                session.event(session.epoch, ["move", 1, 2])

    @unittest.skipUnless(sys.platform == "win32", "Windows")
    def test_repeated_input_refusals_and_partial_send(self):
        device = DesktopInput(Mock(selection=(1, 0, 0, 320, 180)))
        session = RemoteSession(Synthetic(), device)
        session.request("viewer")
        session.approve()
        session.snapshot()
        session.request_control(session.epoch)
        session.decide_control(True)
        api = Mock()
        api.SendInput.return_value = 0
        api.GetForegroundWindow.return_value = 20
        with patch("pymtiger.remote.windows.desktop"), patch(
                "pymtiger.win32_ui.bind", lambda lib, name, *args: getattr(api, name)):
            for _ in range(50):
                epoch = session.epoch
                self.assertFalse(session.event(epoch, ["down", "left", 1, 2]))
                self.assertEqual(session.state, State.CONTROL)
                self.assertNotEqual(session.epoch, epoch)
                self.assertFalse(device.held)
            device.target = 20
            self.assertFalse(session.insert(session.epoch, "a"))
            self.assertEqual(session.state, State.CONTROL)
            api.SendInput.return_value = 2
            self.assertTrue(session.event(session.epoch, ["left", 1, 2]))
            api.SendInput.return_value = 1
            self.assertFalse(session.event(session.epoch, ["left", 1, 2]))
            self.assertEqual(session.state, State.VIEW)

    def test_bounds_and_generation(self):
        device = DesktopInput(Monitor((1, -3840, 0, 0, 2160)))
        size = (1920, 1080)
        self.assertEqual(device.point(960, 540, size), (-1920, 1080))
        for x, y in ((-1, 0), (1920, 0), (0, 1080), (True, 1)):
            with self.assertRaises(ValueError):
                device.point(x, y, size)
        session = RemoteSession(Synthetic(), device)
        session.request("viewer")
        session.approve()
        session.snapshot()
        event = ["left", 10, 10]
        with patch.object(device, "event") as send:
            self.assertFalse(session.event(session.epoch, event))
            session.request_control(session.epoch)
            session.decide_control(True)
            epoch = session.epoch
            self.assertTrue(session.event(epoch, event))
            session.pause()
            session.resume()
            session.request_control(session.epoch)
            session.decide_control(True)
            self.assertFalse(session.event(epoch, event))
            session.revoke()
            self.assertFalse(session.event(session.epoch, event))
            send.assert_called_once_with(event, (320, 180))

    @unittest.skipUnless(sys.platform == "win32", "Windows")
    def test_local_monitor(self):
        with patch("pymtiger.remote.windows.monitors", return_value=[(1, 0, 0, 800, 600)]):
            panel = Painel()
        values = panel.session.values
        self.assertFalse(values["control"])
        values["control"] = True
        with patch("exemplos.remote.painel.provision"), patch("exemplos.remote.painel.command") as cmd, \
                patch("exemplos.remote.painel.subprocess.Popen"):
            self.assertIsNotNone(panel.run_mode("local", "host", values))
            cmd.assert_not_called()
            try:
                panel.run_mode("local", "host", values, True)
                self.assertEqual(cmd.call_args_list[0].args[4:], (0, True, True))
            finally:
                panel.temporary.cleanup()

    @unittest.skipUnless(sys.platform == "win32", "Windows")
    def test_input_layout(self):
        from pymtiger.win32_ui import c
        events = []

        def record(count, batch, size):
            self.assertEqual(size, 40 if c.sizeof(c.c_void_p) == 8 else 28)
            for item in batch:
                data = item.data.key if item.kind else item.data.mouse
                events.append((item.kind, data.flags))
            return count

        with patch("pymtiger.win32_ui.bind", return_value=record):
            DesktopInput._send(mouse=2)
            DesktopInput._send([(0, 225, 4)])
        self.assertEqual(events, [(0, 2), (0, 4), (1, 4), (1, 6)])

    @unittest.skipUnless(ssl.HAS_ALPN, "ALPN")
    def test_desktop_tls(self):
        self.check_stream(Synthetic())

    @unittest.skipUnless(sys.platform == "win32" and os.getenv("PYMTIGER_TEST_MONITOR") == "1",
                         "Captura local opcional")
    def test_monitor_loopback(self):
        self.check_stream(Monitor(monitors()[0]))

    def check_stream(self, source):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "lab"
            peer = issue(path, "127.0.0.1")
            device = DesktopInput(None)
            device.event, device.insert = Mock(), Mock()
            session = RemoteSession(source, device)
            server = RemoteHost(session, peer, path/"ca.pem", path/"host.pem", path/"host.key", port=0)
            host = Sessao(server, peer, "Teste local", session)
            host.start()
            viewer = None
            try:
                self.assertTrue(server.ready.wait(5))
                client = RemoteViewer(path/"ca.pem", path/"viewer.pem", path/"viewer.key", port=server.port)
                viewer = Sessao(client, peer, "Visualizador")
                viewer.start(server.invite.secret)

                def wait(condition):
                    for _ in range(150):
                        viewer.refresh()
                        if condition():
                            return
                        time.sleep(.025)
                    self.fail((host.error, viewer.error, session.state, client.state))

                wait(lambda: session.state == State.WAIT)
                session.approve()
                wait(lambda: client.control_available)
                with self.assertRaises(PermissionError):
                    client.event("left", 1, 1)
                client.submit()
                wait(lambda: session.pending)
                session.decide_control(True)
                wait(lambda: viewer.state == State.CONTROL and viewer.screen)
                x, y, w, h = viewer.screen
                viewer.pointer(x+w/2, y+h/2, None, True)
                viewer.key("á")
                client.send_chat("teste")
                wait(lambda: device.insert.called and server.chat and client.metrics)
                sw, sh = viewer.source_size
                self.assertGreater(client.sink.sequence, 1)
                device.event.assert_called_once_with(["left", sw//2, sh//2], (sw, sh))
                device.insert.assert_called_once_with("á")
                self.assertIn("Mb/s", client.metrics)
                self.assertIn("ms", client.metrics)
                self.assertEqual(server.history[-1], "Par • teste")
                self.assertEqual(client.history[-1], "Eu • teste")
                session.revoke()
                wait(lambda: viewer.state == State.VIEW)
                self.assertFalse(viewer.typing)
            finally:
                for view in (viewer, host):
                    if view:
                        view.close()
                        if view.worker:
                            view.worker.join(6)
