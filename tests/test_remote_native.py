import sys
import tempfile
import time
import unittest
from pathlib import Path

from exemplos.remote.assistencia import Sessao, Pad, RemoteHost, RemoteViewer, RemoteSession, State, Synthetic
from exemplos.remote.certificados import issue
from exemplos.remote.painel import Painel


def click(view, kind, index):
    x, y, w, h = view.boxes[kind, index]
    for down in (True, False):
        view.pointer(x+w//2, y+h//2, None, down)


class NativeRemoteTests(unittest.TestCase):
    def test_painel_recolhido_preserva_video_e_rascunho(self):
        from pymtiger.remote import Frame
        client = RemoteViewer(None, None, None)
        view = Sessao(client, "", code="1234")
        client.state = State.VIEW
        client.sink.show(1, Frame(4, 3, bytes(36)))
        view.resize(876, 680)
        initial = view.screen
        self.assertGreater(initial[3], view.height * 0.9)
        self.assertNotIn(("f", 0), view.boxes)
        toggle = next(i for i, action in enumerate(view.session.page.actions)
                      if action.label == "Recolher painel")
        click(view, "a", toggle)
        click(view, "f", 0)
        view.key("A")
        click(view, "a", toggle)
        self.assertEqual(view.screen, initial)
        self.assertEqual(view.session.values["chat"], "A")
        self.assertNotIn(("f", 0), view.boxes)
        view.resize(460, 380)
        for x, y, w, h in view.boxes.values():
            self.assertLessEqual(y+h, view.screen[1])
            self.assertLessEqual(x+w, view.width)

    @unittest.skipUnless(sys.platform == "win32", "Superfície nativa do Windows")
    def test_video_pixels(self):
        from pymtiger.remote import Frame
        from pymtiger.win32_ui import I, P, c, draw_region, gdi
        client = RemoteViewer(None, None, None)
        view = Sessao(client, "a"*64, "Visualizador")
        client.state = State.VIEW
        client.sink.show(1, Frame(1, 2, bytes((255, 0, 0, 0, 0, 255))))
        view.refresh()
        x, y, w, h = view.screen
        dc = gdi.CreateCompatibleDC(None)
        bits = P()
        header = (I * 10)(40, view.width, -view.height, (32 << 16) | 1)
        bitmap = gdi.CreateDIBSection(dc, header, 0, c.byref(bits), None, 0)
        old = gdi.SelectObject(dc, bitmap)
        try:
            draw_region(dc, view.frame, (0, 0, view.width, view.height), surface_factory=view.surface_factory)
            gdi.GdiFlush()
            for row, bgr in ((y+h//4, b"\x00\x00\xff"), (y+3*h//4, b"\xff\x00\x00")):
                pos = bits.value + 4*(row*view.width+x+w//2)
                self.assertEqual(c.string_at(pos, 3), bgr)
        finally:
            gdi.SelectObject(dc, old)
            gdi.DeleteObject(bitmap)
            gdi.DeleteDC(dc)

    def test_profiles(self):
        panel = Painel()
        self.assertEqual(panel.session.page.actions[-1].label, "Criar convite")
        click(panel, "p", 1)
        self.assertEqual(panel.session.page.actions[-1].label, "Conectar com convite")
        self.assertNotIn("editor", panel.session.values)
        click(panel, "a", 1)
        self.assertTrue(panel.session.error)
        click(panel, "p", 0)
        self.assertTrue(panel.session.values["editor"])

    def test_native_session(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "lab"
            peer = issue(path, "127.0.0.1")
            pad = Pad()
            session = RemoteSession(Synthetic(), pad)
            server = RemoteHost(session, peer, path/"ca.pem", path/"host.pem", path/"host.key", port=0)
            host = Sessao(server, peer, "Sintética", session, pad)
            host.start()
            viewer = None
            try:
                self.assertTrue(server.ready.wait(5))
                client = RemoteViewer(path/"ca.pem", path/"viewer.pem", path/"viewer.key", port=server.port)
                viewer = Sessao(client, peer, "Visualizador")
                viewer.session.values["invite"] = host.session.values["invite"]
                viewer.refresh()
                self.assertNotIn(server.invite.secret, repr(viewer.frame.commands))
                click(viewer, "a", 0)

                def wait(predicate):
                    for _ in range(100):
                        host.refresh(reuse=True)
                        viewer.refresh(reuse=True)
                        if predicate():
                            return
                        time.sleep(.03)
                    self.fail((host.status, viewer.status, host.session.message, viewer.session.message))

                wait(lambda: host.state == State.WAIT)
                self.assertFalse(host.session.values["invite"])
                self.assertIsNone(viewer.screen)
                click(host, "a", 0)
                wait(lambda: viewer.screen is not None)
                click(viewer, "a", 1)
                wait(lambda: host.pending)
                click(host, "a", 4)
                wait(lambda: viewer.state == State.CONTROL)
                x, y, _, _ = viewer.screen
                viewer.pointer(x+1, y+1, None, True)
                viewer.pointer(x+1, y+1, None, False)
                viewer.key("ç")
                wait(lambda: pad.text == "ç")
                self.assertNotIn(("f", 1), viewer.boxes)
                click(viewer, "a", 2)
                click(viewer, "f", 1)
                viewer.key("A")
                viewer.key("Return")
                wait(lambda: server.chat == "A")
                click(host, "a", 5)
                wait(lambda: viewer.state == State.VIEW)
                click(host, "a", 2)
                wait(lambda: viewer.state == State.PAUSE and viewer.screen is None)
                click(host, "a", 3)
                wait(lambda: viewer.screen is not None)
                viewer.key("Escape")
                self.assertTrue(client.stop.is_set())
            finally:
                for view in (viewer, host):
                    if view:
                        view.close()
                        if view.worker:
                            view.worker.join(6)
