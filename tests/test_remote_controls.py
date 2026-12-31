import os
import sys
import unittest
from unittest.mock import Mock, patch

from pymtiger.remote import RemoteWindow as Sessao, RemoteSession, Monitor, RemoteHost
from pymtiger.remote.session import Frame, State
from pymtiger.remote.transport import RemoteViewer
from pymtiger.remote.windows import DesktopInput


class Controls(unittest.TestCase):
    def setUp(self):
        ep = self.ep = RemoteViewer("", "", "")
        ep.state = State.CONTROL
        ep.control_available = ep.desktop_control = ep.transitions = True
        ep.sink.show(1, Frame(4, 3, bytes(36)))

    def test_desktop_defaults(self):
        with patch("pymtiger.remote.windows.monitors", return_value=[(1, 0, 0, 800, 600)]):
            session = RemoteSession.desktop()
        self.assertIsInstance(session.source, Monitor)
        self.assertIsInstance(session.backend, DesktopInput)
        self.assertIs(session.backend.monitor, session.source)
        host = RemoteHost(session, "a"*64, "", "", "")
        view = Sessao(host, "teste")
        self.assertTrue(view.system)
        session.request("teste")
        session.approve()
        session.request_control(session.status()[1])
        self.assertEqual(session.status()[0], State.VIEW)
        view.authorize_control()
        self.assertEqual(session.status()[0], State.CONTROL)
        session.revoke()
        self.assertEqual(session.status()[0], State.VIEW)
        self.assertIsNone(RemoteSession.desktop(session.source, control=False).backend)
        self.assertIsNone(RemoteSession(session.source).backend)

    def test_toolbar_icons_and_hover(self):
        self.ep.state = State.VIEW
        view = Sessao(self.ep, "", "Teste", code="123")
        for view.width in (320, 900):
            view.refresh()
            self.assertEqual(len(view.boxes), 4 if sys.platform == "win32" else 3)
            self.assertEqual(sum(c.operation == "text" for c in view.frame.commands), 1)
            for key, box in list(view.boxes.items()):
                x, y, w, h = box
                self.assertTrue(0 <= x < x+w <= view.width)
                def background():
                    return next(c.args[4] for c in view.frame.commands
                                if c.operation == "rect" and c.args[:4] == box)
                normal = background()
                view.mouse_move(x+w//2, y+h//2)
                self.assertEqual(view.hover, key)
                self.assertNotEqual(background(), normal)
                view.mouse_leave()
                self.assertEqual(background(), normal)
        self.ep.state = State.CONTROL
        view.refresh()
        x, y, w, h = next(iter(view.boxes.values()))
        view.mouse_move(x+w//2, y+h//2)
        self.assertIsNotNone(view.hover)
        view.remote_pointer(*view.screen[:2], "move")
        self.assertIsNone(view.hover)

    def test_hover_after_disconnect_preserves_message(self):
        view = Sessao(self.ep, "", "Teste", code="123")
        view.refresh()
        view.session.message = "Sessão encerrada"
        self.ep.stop.set()
        self.assertFalse(view.remote_pointer(*view.screen[:2], "move"))
        self.assertEqual(view.session.message, "Sessão encerrada")
        self.assertFalse(self.ep.actions)

    def test_hover_without_keyboard(self):
        view = Sessao(self.ep, "", "Teste", code="123")
        for view.full in (False, True):
            view.refresh()
            x, y, w, h = view.screen
            self.assertFalse(view.remote_pointer(x-1, y, "move"))
            self.assertTrue(view.remote_pointer(x, y, "move"))
            self.assertTrue(view.remote_pointer(x+w-1, y+h-1, "move"))
            self.assertFalse(view.typing)
            self.assertFalse(view.remote_buttons)
            self.assertEqual(self.ep._next_action(), ("event", ["batch", ("move", 3, 2)]))
        self.ep.state = State.VIEW
        view.refresh()
        self.assertFalse(view.remote_pointer(x, y, "move"))
        self.assertFalse(self.ep.actions)

    @unittest.skipUnless(sys.platform == "win32", "Windows")
    def test_hover_foreground(self):
        from pymtiger import win32_ui
        view = Sessao(self.ep, "", "Teste", code="123")
        view.refresh()
        x, y, _, _ = view.screen
        with patch.object(win32_ui, "user") as api:
            api.GetForegroundWindow.side_effect = [11, 10]
            self.assertFalse(win32_ui._remote_mouse(view, 10, 512, 0, y << 16 | x, 96))
            self.assertFalse(self.ep.actions)
            self.assertTrue(win32_ui._remote_mouse(view, 10, 512, 0, y << 16 | x, 96))
            self.assertEqual(self.ep._next_action(), ("event", ["batch", ("move", 0, 0)]))

    def test_drag_outside(self):
        view = Sessao(self.ep, "", "Teste", code="123")
        view.refresh()
        x, y, w, h = view.screen
        view.remote_pointer(x, y, "down", "left")
        for i in range(100):
            view.remote_pointer(x+i, y, "move")
        view.remote_pointer(x+w, y+h, "move")
        view.remote_pointer(x+w, y+h, "up", "left")
        self.assertEqual(self.ep._next_action(), ("event", [
            "batch", ("down", "left", 0, 0), ("move", 3, 2)]))
        self.assertEqual(self.ep._next_action(), ("event", ["batch", ("up", "left", 3, 2)]))
        view.release_controls()
        self.assertEqual(self.ep._next_action(), ("event", ["batch", ("release",)]))

    @unittest.skipUnless(sys.platform == "win32", "Windows")
    def test_input_sequence(self):
        api = Mock()
        api.GetAncestor.return_value = api.GetForegroundWindow.return_value = 10
        api.MapVirtualKeyW.return_value = 29
        api.GetWindowThreadProcessId.side_effect = lambda h, p: setattr(p._obj, "value", os.getpid()+1) or 1
        device = DesktopInput(Mock(selection=(1, 0, 0, 100, 100)))
        events = []

        def send(count, batch, size):
            for item in batch:
                if item.kind:
                    events.append((item.data.key.flags, item.data.key.vk))
                else:
                    events.append((item.data.mouse.flags, item.data.mouse.data))
            return count

        api.SendInput.side_effect = send
        with patch("pymtiger.remote.windows.desktop"), patch(
                "pymtiger.win32_ui.bind", lambda lib, name, *args: getattr(api, name)):
            for event in (["down", "left", 1, 1], ["move", 20, 20], ["up", "left", 30, 30],
                          ["wheel", -120, 30, 30], ["down", "x2", 10, 10],
                          ["vk", 17, False, True], ["release"]):
                device.event(event, (100, 100))
        self.assertEqual(events, [(2, 0), (4, 0), (2048, -120), (128, 2),
                                  (0, 17), (2, 17), (256, 2)])
        self.assertFalse(device.held)
