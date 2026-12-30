import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from exemplos.remote.assistencia import Sessao
from pymtiger.remote import RemoteSession, State, Synthetic
from pymtiger.remote.windows import DesktopInput


class TestFullscreen(unittest.TestCase):
    def test_minimiza_apenas_apos_autorizacao_local(self):
        ep = SimpleNamespace(ip="127.0.0.1", port=1234, history=[], stop=threading.Event())
        remote = RemoteSession(Synthetic(), DesktopInput(None))
        remote.request("teste")
        remote.approve()
        view = Sessao(ep, "", "Teste", remote, code="123")
        with self.assertRaises(PermissionError):
            view.authorize_control()
        remote.request_control(remote.status()[1])
        view.refresh()
        self.assertIsNone(view.window_command)
        index = next(i for i, action in enumerate(view.session.page.actions)
                     if action.label == "Autorizar mouse e teclado")
        view.activate("a", index)
        self.assertEqual(remote.status()[0], State.CONTROL)
        self.assertEqual(view.window_command, "minimize")
        view.window_command = None
        view.refresh()
        self.assertIsNone(view.window_command)
        remote.revoke()
        self.assertEqual(remote.status()[0], State.VIEW)

    def test_pedido_em_tela_cheia_exige_autorizacao(self):
        frame = SimpleNamespace(width=4, height=3, rgb=bytes(36))
        ep = SimpleNamespace(ip="192.0.2.1", port=1234, state=State.VIEW, epoch="a",
                             history=[], stop=threading.Event(), metrics="",
                             sink=SimpleNamespace(frame=frame), desktop_control=False,
                             control_available=False, submit=Mock(), event=Mock())
        view = Sessao(ep, "", "Teste", code="123")
        view.full = True
        view.refresh()
        view.pointer(view.width - 270, 15, None, True)
        ep.submit.assert_not_called()
        ep.desktop_control = ep.control_available = True
        view.refresh()
        view.pointer(view.width - 270, 15, None, True)
        view.pointer(view.width - 270, 15, None, True)
        ep.submit.assert_called_once_with()
        self.assertIn("Aguardando", view.control_hint())
        view.pointer(view.width // 2, view.height // 2, None, True)
        ep.event.assert_not_called()
        ep.state = State.CONTROL
        view.refresh()
        view.pointer(view.width // 2, view.height // 2, None, True)
        ep.event.assert_called_once_with("left", 2, 1)

    def test_video_sem_controles_ocultos(self):
        frame = SimpleNamespace(width=4, height=3, rgb=bytes(36))
        ep = SimpleNamespace(ip="192.0.2.1", port=1234, state=State.CONTROL,
                             history=[], stop=threading.Event(), metrics="",
                             sink=SimpleNamespace(frame=frame), desktop_control=True,
                             control_available=True, submit=Mock(), event=Mock())
        view = Sessao(ep, "", "Teste", code="123")
        view.refresh()
        boxes = view.boxes.copy()
        view.hover = view.focus = ("f", 0)
        view.full = True
        view.refresh()
        view.refresh(reuse=True)
        self.assertFalse(view.boxes)
        self.assertIsNone(view.focus)
        for x, y, width, height in boxes.values():
            view.mouse_move(x + width // 2, y + height // 2)
            self.assertIsNone(view.hover)
            self.assertEqual(view.mouse_cursor, "default")
        view.pointer(view.width // 2, view.height // 2, None, True)
        ep.event.assert_called_once_with("left", 2, 1)
        view.full = None
        view.refresh()
        self.assertEqual(view.boxes, boxes)
