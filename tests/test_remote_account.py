from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from queue import Queue
import tempfile
import threading
import time
import unittest

from pymtiger.remote import State, Synthetic
from pymtiger.remote.account import Account, AccountSession
from pymtiger.remote.bridge import Bridge
from pymtiger.remote.credentials import issue


class AccountTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        folder = self.root / "server"
        issue(folder, "127.0.0.1")
        self.ca = folder / "ca.pem"
        server = Bridge(("127.0.0.1", 0), self.root / "accounts.db",
                        folder / "host.pem", folder / "host.key")
        self.address = "127.0.0.1:%d" % server.server_address[1]
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

    def client(self, email="pc@example.org", register=False, password="teste-local-123"):
        client = Account(self.address, email, password, register=register, ca=self.ca)
        self.addCleanup(client.close)
        return client

    def test_login(self):
        self.client(register=True)
        with self.assertRaises(PermissionError):
            self.client(register=True)
        with self.assertRaises(PermissionError):
            self.client(password="outra-senha-123")
        self.assertEqual(self.client("PC@example.org").devices(), {})

    def test_relay(self):
        host = self.client(register=True)
        viewer = self.client()
        stranger = self.client("other@example.org", True)
        session = AccountSession(Synthetic())
        codes = Queue()
        with ThreadPoolExecutor(1) as pool:
            future = pool.submit(host.share, self.root / "a", "PC-A", session, codes.put)
            try:
                code = codes.get(timeout=5)
                self.assertEqual(viewer.devices(), {code: "PC-A"})
                self.assertEqual(stranger.devices(), {})
                with self.assertRaises(PermissionError):
                    stranger.connect(self.root / "other", code)
                b = viewer.connect(self.root / "b", code)
                a = future.result(timeout=12)
            finally:
                host.close()
        try:
            self.assertEqual(a.code, b.code)
            self.wait(lambda: b.endpoint.state == State.WAIT)
            self.assertIsNone(b.endpoint.sink.frame)
            session.approve()
            self.wait(lambda: b.endpoint.sink.frame is not None)
            self.assertFalse(b.endpoint.control_available)
            self.assertIsNone(viewer.stream)
            a.endpoint.files.folder = self.root / "host-downloads"
            b.endpoint.files.folder = self.root / "viewer-downloads"
            source = self.root / "teste.txt"
            source.write_bytes(b"direto")
            folder = self.root / "pasta"
            folder.mkdir()
            (folder / "item").write_bytes(b"conteudo")
            self.wait(lambda: a.endpoint.files.epoch and b.endpoint.files.epoch)
            for sender, receiver in ((b.endpoint, a.endpoint), (a.endpoint, b.endpoint)):
                sender.send_files([source, folder])
                self.wait(lambda: not sender.files.phase)
                dest = receiver.files.folder
                self.assertEqual((dest / source.name).read_bytes(), b"direto")
                self.assertEqual((dest / "pasta" / "item").read_bytes(), b"conteudo")
        finally:
            for view in (a, b):
                view.endpoint.close()
                view.worker.join(6)

    def wait(self, predicate):
        end = time.monotonic() + 5
        while not predicate() and time.monotonic() < end:
            time.sleep(.02)
        self.assertTrue(predicate())

    def test_direct_host_recovers_lost_offer(self):
        import os
        from unittest.mock import patch
        from exemplos.remote import rede

        panel = rede.Seletor(self.root, account_first=True)
        panel.account = self.client(register=True)
        panel.saved = True
        panel.connected_at = time.monotonic()
        panel.settings = dict(allow=True, direct=True, full=False, name="Destino",
                              resolution="960×540", quality="Original", fps="10")
        login = (self.address, "pc@example.org", "teste-local-123")
        with patch.dict(os.environ, PYMTIGER_REMOTE_CA=str(self.ca)), \
                patch.object(panel, "saved_login", return_value=login), \
                patch.object(rede, "monitors", return_value=[None]), \
                patch.object(rede, "Monitor"), \
                patch.object(AccountSession, "desktop", side_effect=lambda *a, **kw: AccountSession(Synthetic())):
            panel.offer(None, None)
            try:
                self.wait(lambda: panel.status.startswith("Disponível"))
                first = panel.account
                old = self.client().devices()
                self.assertEqual(list(old.values()), ["Destino"])
                first.close()
                self.wait(lambda: panel.account is not None and panel.account is not first
                          and panel.status.startswith("Disponível"))
                new = self.client().devices()
                self.assertEqual(list(new.values()), ["Destino"])
                self.assertTrue(old.keys().isdisjoint(new))
            finally:
                panel.cancel_attempt(None, None)
                panel.task.join(5)
            self.assertFalse(panel.task.is_alive())

    def test_direct_host_returns_after_viewer_disconnect(self):
        import os
        from unittest.mock import patch
        from exemplos.remote import rede

        panel = rede.Seletor(self.root, account_first=True)
        panel.account = self.client(register=True)
        panel.saved = True
        panel.connected_at = time.monotonic()
        panel.settings = dict(allow=True, direct=True, full=False, name="Destino",
                              resolution="960×540", quality="Original", fps="10")
        login = (self.address, "pc@example.org", "teste-local-123")
        viewers = []

        def show(window):
            if window is panel:
                if not viewers:
                    panel.offer(None, None)
                elif len(viewers) == 2:
                    self.assertFalse(panel.pairing)
                    return
                self.assertTrue(panel.shimmer)
                self.wait(lambda: panel.status.startswith("Disponível") or panel.error)
                self.assertIsNone(panel.error)
                client = self.client()
                devices = client.devices()
                self.assertEqual(list(devices.values()), ["Destino"])
                viewer = client.connect(self.root / f"viewer{len(viewers)}", next(iter(devices)))
                viewers.append(viewer)
                self.addCleanup(viewer.worker.join, 6)
                self.addCleanup(viewer.endpoint.close)
                panel.task.join(10)
                panel.refresh()
                self.assertIsNone(panel.error)
                panel.window_command = None
                return
            viewer = viewers[-1]
            self.wait(lambda: viewer.endpoint.sink.frame is not None)
            if len(viewers) == 1:
                viewer.close()
                self.wait(window.endpoint.stop.is_set)
                window.refresh()
                self.assertIn(window.window_command, ("finish", "close"))
            else:
                window.close()
                self.assertFalse(window.return_on_disconnect)

        with patch.dict(os.environ, PYMTIGER_REMOTE_CA=str(self.ca)), \
                patch.object(rede, "Seletor", return_value=panel), \
                patch.object(panel, "saved_login", return_value=login), \
                patch.object(rede, "monitors", return_value=[None]), \
                patch.object(rede, "Monitor"), \
                patch.object(AccountSession, "desktop", side_effect=lambda *a, **kw: AccountSession(Synthetic())), \
                patch.object(rede, "show_window", side_effect=show):
            rede.abrir()
        self.assertEqual(len(viewers), 2)

    def test_local_policy(self):
        session = AccountSession(Synthetic())
        session.supervised = False
        session.request("peer")
        self.assertEqual(session.status()[0], State.VIEW)
        session.request_control(session.status()[1])
        self.assertFalse(session.status()[2])
        session.pause()
        session.close()
        self.assertFalse(session.can_reoffer)

    def test_account_window(self):
        from exemplos.remote.rede import Seletor
        from unittest.mock import patch
        import os
        panel = Seletor(self.root, account_first=True)
        ui = panel.session
        with patch.dict(os.environ, PYMTIGER_REMOTE_CA=str(self.ca)):
            ui.submit("a1", dict(server=self.address, email="test@example.org", password="teste-local-123"))
            panel.task.join(10)
            panel.refresh()
            self.assertIsNone(panel.error)
            self.assertIsNotNone(panel.account)
            self.addCleanup(panel.account.close)
            self.assertFalse(ui.values["password"])
            self.assertNotIn("password", ui.state)
            ui._select_page(1)
            panel.refresh()
            self.assertFalse(ui.values["direct"])
            self.assertFalse(ui.values["allow"])
            ui.submit("a0", dict(ui.values, allow=True, full=True))
            self.assertTrue(ui.values["full"])
            ui._select_page(0)
            ui.submit("a2", ui.values)
            ui._select_page(1)
            self.assertFalse(ui.values["allow"])

    def test_revoke(self):
        from unittest.mock import Mock
        session = AccountSession(Synthetic(), Mock())
        session.supervised = False
        session.request("peer")
        session.request_control(session.status()[1])
        self.assertEqual(session.status()[0], State.CONTROL)
        session.revoke()
        self.assertFalse(session.can_reoffer)
        session.request_control(session.status()[1])
        self.assertEqual(session.status()[0], State.VIEW)
        self.assertTrue(session.status()[2])
