import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

from pymtiger.remote.files import BLOCK, MAX_SIZE, FileTransfer, valid_offer


class FileTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.rx = FileTransfer()
        self.rx.folder = Path(tmp.name)
        self.rx.activate("session")
        self.addCleanup(self.rx.activate, None)

    def offer(self, size=1):
        self.rx.incoming(["offer", "teste.txt", size], b"")
        self.rx.accept()
        return self.rx.outgoing()[0]

    def test_names(self):
        for name in ("", ".", "..", "../x", "C:dest", "x:y", "CON.txt", "x.", "x\\y", "a\x00b"):
            self.assertFalse(valid_offer(name, 1), name)
        for size in (-1, True, MAX_SIZE + 1):
            self.assertFalse(valid_offer("a", size))

    def test_pause_and_cancel(self):
        for cancel in (True, False):
            self.assertEqual(self.offer(BLOCK + 1), ["accept"])
            self.rx.incoming(["data"], bytes(BLOCK))
            self.assertEqual(self.rx.count, BLOCK)
            if cancel:
                self.rx.cancel()
                self.assertEqual(self.rx.outgoing()[0], ["cancel"])
            else:
                self.rx.activate(None)
            self.assertEqual(list(self.rx.folder.iterdir()), [])

    def test_corruption(self):
        self.offer()
        self.rx.incoming(["last", "wrong"], b"x")
        self.assertEqual(list(self.rx.folder.iterdir()), [])
        self.assertEqual(self.rx.outgoing()[0], ["cancel"])

    def test_existing(self):
        target = self.rx.folder / "teste.txt"
        target.write_bytes(b"original")
        self.assertEqual(self.offer(), ["cancel"])
        self.assertEqual(target.read_bytes(), b"original")

    def test_space(self):
        with patch("shutil.disk_usage", return_value=Mock(free=0)):
            self.assertEqual(self.offer(), ["cancel"])

    def test_drop_at_scaled_image(self):
        from pymtiger.remote.window import RemoteWindow, State
        viewer = RemoteWindow.__new__(RemoteWindow)
        viewer.host = False
        viewer.state = State.CONTROL
        viewer.refresh = Mock()
        viewer.files = FileTransfer()
        viewer.files.activate("session")
        viewer.screen = (20, 90, 640, 360)
        viewer.source_size = (1920, 1080)
        source = self.rx.folder / "amostra.txt"
        source.write_bytes(b"teste")
        viewer.drop_at([source], (660, 100))
        self.assertFalse(viewer.files.phase)
        viewer.drop_at([source], (340, 270))
        folder = self.rx.folder / "destino"
        folder.mkdir()
        resolve = Mock(return_value=folder)
        self.rx.auto_receive = True
        self.rx.incoming(*viewer.files.outgoing(), resolve_drop=resolve)
        resolve.assert_called_once_with(960, 540)
        viewer.files.incoming(*self.rx.outgoing())
        self.rx.incoming(*viewer.files.outgoing())
        viewer.files.incoming(*self.rx.outgoing())
        self.assertEqual((folder / source.name).read_bytes(), b"teste")
        self.assertFalse(viewer.files.phase)

    def test_invalid_drop_never_falls_back(self):
        self.rx.auto_receive = True
        for point in (["pasta", 0], [False, 5], [100, 200]):
            resolve = Mock(side_effect=ValueError())
            self.rx.incoming(["offer", "teste.txt", 1, *point], b"", resolve_drop=resolve)
            self.assertEqual(self.rx.outgoing()[0], ["invalid_drop"])
            self.assertEqual(list(self.rx.folder.iterdir()), [])

    def test_empty_custom_destination(self):
        tx = FileTransfer()
        tx.activate("session")
        source = self.rx.folder / "empty"
        source.touch()
        tx.send(source)
        self.rx.incoming(*tx.outgoing())
        folder = self.rx.folder / "dest"
        folder.mkdir()
        self.rx.destination(folder)
        self.rx.accept()
        tx.incoming(*self.rx.outgoing())
        self.rx.incoming(*tx.outgoing())
        tx.incoming(*self.rx.outgoing())
        self.assertEqual((folder / "empty").read_bytes(), b"")
        self.assertFalse(tx.phase)
