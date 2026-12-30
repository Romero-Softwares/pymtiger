import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from pymtiger.remote import FileTransfer, RemoteHost, RemoteViewer, State
from pymtiger.remote.files import BLOCK, valid_offer


class TransferTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.tx = FileTransfer()
        self.rx = FileTransfer(auto_receive=True)
        self.rx.folder = self.root / "destino"
        for side in (self.tx, self.rx):
            side.activate("session")
            self.addCleanup(side.activate, None)

    def pump(self):
        for _ in range(50):
            for sender, receiver in ((self.tx, self.rx), (self.rx, self.tx)):
                packet, data = sender.outgoing()
                receiver.incoming(json.loads(json.dumps(packet)), data)
            if not self.tx.phase:
                return
        self.fail("Fila não terminou")

    def test_mixed(self):
        folder = self.root / "ação"
        (folder / "vazia").mkdir(parents=True)
        (folder / "zero").touch()
        data = bytes(BLOCK) + b"fim"
        (folder / "bin").write_bytes(data)
        first = self.root / "um.txt"
        first.write_bytes(b"um")
        last = self.root / "dois.pdf"
        last.write_bytes(b"dois")
        host = RemoteHost(None, "a" * 64, None, None, None)
        host.files = self.tx
        host.send_files([first, folder, last])
        self.pump()
        dest = self.rx.folder
        self.assertTrue((dest / "ação/vazia").is_dir())
        self.assertEqual((dest / "ação/zero").read_bytes(), b"")
        self.assertEqual((dest / "ação/bin").read_bytes(), data)
        self.assertEqual((dest / first.name).read_bytes(), b"um")
        self.assertEqual((dest / last.name).read_bytes(), b"dois")
        self.assertTrue(valid_offer("grande", 5 * 1024**3))

    def test_reject_invalid_tree(self):
        for parts in (["..", "escape"], ["x/y"], ["C:teste"], [], ["a", "x"]):
            self.rx.incoming(["folder", "pasta", 0], b"")
            self.rx.outgoing()
            self.rx.incoming(["entry", parts, 0], b"")
            self.assertEqual(self.rx.outgoing()[0], ["cancel"])
            self.assertFalse(list(self.rx.folder.iterdir()))
        self.assertFalse((self.rx.folder / "escape").exists())

    def test_cancel_tree(self):
        self.rx.incoming(["folder", "pasta", BLOCK+1], b"")
        self.rx.outgoing()
        self.rx.incoming(["entry", ["data"], BLOCK+1], bytes(BLOCK))
        self.rx.activate(None)
        self.assertFalse(list(self.rx.folder.iterdir()))

    def test_paste(self):
        viewer = RemoteViewer(None, None, None)
        with self.assertRaises(PermissionError):
            viewer.paste("teste")
        viewer.control_available = viewer.desktop_control = viewer.transitions = True
        viewer.state = State.CONTROL
        viewer.paste("ação\r\n" + "α" * 600)
        self.assertEqual(viewer._next_action()[0], "event")
        self.assertEqual("".join(viewer._next_action()[1] for _ in range(3)),
                         "ação\n" + "α" * 600)

    @unittest.skipUnless(sys.platform == "win32", "Windows")
    def test_clipboard_without_window(self):
        viewer = RemoteViewer(None, None, None)
        with patch("pymtiger.win32_ui.clipboard_files", return_value=None), \
                patch("pymtiger.win32_ui.clipboard_text", return_value="ação") as read:
            self.assertFalse(viewer.paste_clipboard())
            viewer.state = State.CONTROL
            viewer.control_available = True
            self.assertFalse(viewer.paste_clipboard(allow_text=False))
            read.assert_not_called()
            self.assertTrue(viewer.paste_clipboard())
            self.assertEqual(viewer._next_action()[1], "ação")

    @unittest.skipUnless(sys.platform == "win32", "Windows")
    def test_paste_files(self):
        from pymtiger.remote.window import RemoteWindow
        view = RemoteWindow.__new__(RemoteWindow)
        view.endpoint = RemoteViewer(None, None, None)
        view.endpoint.files = self.tx
        view.files, view.typing, view.state = self.tx, False, State.VIEW
        view.refresh = Mock()
        folder = self.root / "vazia"
        folder.mkdir()
        with patch("pymtiger.win32_ui.clipboard_files", return_value=[folder]):
            self.assertTrue(view.remote_paste(None))
        self.pump()
        self.assertTrue((self.rx.folder / folder.name).is_dir())
