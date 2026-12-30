from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import socket
import tempfile
import threading
import time
import unittest


class TestRede(unittest.TestCase):
    def test_encerrar_volta_ao_seletor_e_permite_nova_sessao(self):
        from unittest.mock import Mock, patch
        from exemplos.remote import rede

        selector = rede.Seletor(Path("."), account_first=True)
        first, second = Mock(), Mock()
        account = Mock()
        windows = []

        def show(view):
            windows.append(view)
            if len(windows) == 1:
                selector.view = first
                selector.account_task = selector.saved = True
                selector.account = account
            elif len(windows) == 3:
                first.endpoint.close.assert_called_once()
                first.worker.join.assert_called_once()
                account.close.assert_called_once()
                self.assertIsNone(selector.account)
                self.assertIsNone(selector.view)
                selector.list_devices.assert_called_once()
                selector.account_task = False
                selector.view = second
            elif len(windows) == 4 and hasattr(selector, "tray"):
                selector.tray.exiting = True
            elif len(windows) > 5:
                self.fail("O seletor reabriu após sair")

        with patch.object(rede, "Seletor", return_value=selector), patch.object(
                rede, "show_window", side_effect=show), patch.object(selector, "list_devices"):
            rede.abrir()
        expected = [selector, first, selector, second]
        if not hasattr(selector, "tray"):
            expected.append(selector)
        self.assertEqual(windows, expected)
        second.endpoint.close.assert_called_once()
        second.worker.join.assert_called_once()

    def test_revelar_senha(self):
        from exemplos.remote.rede import Seletor
        from unittest.mock import patch

        window = Seletor(Path("."), account_first=True)
        key = ("f", 2)
        field = window.control(key)
        secret = "teste de senha"
        window.session.values["password"] = secret
        window.refresh()
        x, y, w, h = window.boxes[key]

        def toggle():
            for down in (True, False):
                window.pointer(x+w-16, y+h//2, (window.width, window.height), down)

        self.assertEqual(window._input_text(field, secret), "•" * len(secret))
        toggle()
        self.assertEqual(window._input_text(field, secret), secret)
        window.cursor = 3
        toggle()
        self.assertEqual(window.cursor, 3)
        self.assertEqual(window._input_text(field, secret), "•" * len(secret))
        toggle()
        window.set_focus(("f", 1))
        self.assertIsNone(window.revealed_password)
        self.assertEqual(window.session.values["password"], secret)
        toggle()
        with patch.object(window, "background"):
            window.login({}, window.session.values)
        self.assertIsNone(window.revealed_password)
        self.assertEqual(window.session.values["password"], "")

    def test_pareamento(self):
        self.check_pair("")

    def test_ip_direto(self):
        self.check_pair("127.0.0.1")

    def check_pair(self, direct):
        from exemplos.remote.rede import discover, pair
        from pymtiger.remote import RemoteSession, State, Synthetic

        def discovery_port():
            for _ in range(32):
                with socket.create_server(("", 0)) as sock:
                    port = sock.getsockname()[1]
                    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
                        try:
                            udp.bind(("", port))
                        except OSError:
                            continue
                        return port
            self.fail("Nenhuma porta disponível para TCP e UDP")

        def wait(condition):
            end = time.monotonic() + 5
            while not condition() and time.monotonic() < end:
                time.sleep(.03)
            self.assertTrue(condition())

        cancel = threading.Event()
        with socket.create_server(("127.0.0.1", 0)) as video_socket:
            video = video_socket.getsockname()[1]
            discovery = discovery_port()
        session = RemoteSession(Synthetic())

        def open_role(host):
            conn, ip = discover(host, cancel, "127.0.0.1", discovery, direct=direct)
            with conn:
                return pair(conn, ip, Path(tmp) / str(host), session if host else None, video)

        with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(2) as pool:
            futures = [pool.submit(open_role, host) for host in (True, False)]
            try:
                host, viewer = (f.result(timeout=12) for f in futures)
                self.assertEqual(host.code, viewer.code)
                wait(lambda: viewer.endpoint.state == State.WAIT)
                self.assertIsNone(viewer.endpoint.sink.frame)
                host.refresh()
                viewer.refresh()
                self.assertIn("clique em Compartilhar", host.status)
                self.assertIn("outro PC", viewer.status)
                host.session.submit("a0", {})
                wait(lambda: viewer.endpoint.sink.frame is not None)
                self.assertEqual(viewer.endpoint.state, State.VIEW)
                self.assertFalse(viewer.endpoint.control_available)
                if direct:
                    for sender, receiver in ((viewer, host), (host, viewer)):
                        wait(lambda: sender.files.epoch is not None)
                        receiver.files.folder = Path(tmp) / str(receiver.host) / "inbox"
                        path = Path(tmp) / "ação.bin"
                        path.write_bytes(bytes(range(256)) * 1200)
                        folder = Path(tmp) / str(sender.host) / "pasta"
                        (folder / "vazia").mkdir(parents=True)
                        (folder / "dados.txt").write_bytes(b"conteudo")
                        sender.drop_files([path, folder])
                        self.assertNotEqual(sender.files.phase, "confirm")
                        self.assertNotIn("Confirmar", [action.label for action in receiver.session.page.actions])
                        wait(lambda: sender.files.status.startswith("Enviado"))
                        self.assertEqual((receiver.files.folder / path.name).read_bytes(),
                                         path.read_bytes())
                        received = receiver.files.folder / folder.name
                        self.assertTrue((received / "vazia").is_dir())
                        self.assertEqual((received / "dados.txt").read_bytes(), b"conteudo")
            finally:
                cancel.set()
                for future in futures:
                    if not future.exception(timeout=12):
                        view = future.result()
                        view.endpoint.close()
                        view.worker.join(6)

    def test_busca_em_varias_interfaces(self):
        from unittest.mock import patch, MagicMock
        from exemplos.remote import rede

        cancel = threading.Event()
        sockets = [MagicMock() for _ in range(3)]
        for sock in sockets:
            sock.__enter__.return_value = sock
        sockets[0].sendto.side_effect = OSError("Adaptador indisponível")
        def ready(readers, writers, errors, timeout):
            cancel.set()
            self.assertEqual(readers, sockets[1:])
            return [], [], []

        with patch.object(rede, "local_ips", return_value=["172.23.80.1", "192.168.1.24"]), \
                patch.object(socket, "socket", side_effect=sockets), \
                patch.object(rede.select, "select", ready):
            with self.assertRaises(TimeoutError):
                rede.discover(False, cancel)
        sockets[1].bind.assert_called_once_with(("192.168.1.24", 0))
        sockets[1].sendto.assert_called_once()

    def test_seletor_nativo(self):
        from unittest.mock import patch
        from exemplos.remote.rede import Seletor
        from pymtiger.native_ui import Window

        selector = Seletor(Path("."))
        self.assertIsInstance(selector, Window)
        self.assertFalse(selector.session.values["control"])
        with patch.object(selector, "start") as start:
            selector.session.submit("a0", {"control": True})
            start.assert_called_with(False, False, "")
            self.assertTrue(selector.session.values["control"])
            selector.session.submit("a1", {"control": True})
            start.assert_called_with(True, True)
            selector.session.submit("a0", {"target": "8.8.8.8"})
            self.assertTrue(selector.session.error)
            self.assertEqual(start.call_count, 2)

    def test_cancelar_e_repetir(self):
        from unittest.mock import patch
        from exemplos.remote.rede import Seletor

        selector = Seletor(Path("."))
        with patch.object(selector, "connect", side_effect=lambda *args: selector.cancel.wait(2)):
            for _ in range(2):
                selector.session.submit("a0", {"control": True, "target": "192.168.1.5"})
                self.assertFalse(selector.cancel.is_set())
                selector.session.submit("a2", {})
                self.assertTrue(selector.cancel.is_set())
                selector.task.join(1)
                selector.refresh()
                self.assertIsNone(selector.task)
                self.assertFalse(selector.window_command)
                self.assertTrue(selector.session.values["control"])
                self.assertEqual(selector.session.values["target"], "192.168.1.5")
