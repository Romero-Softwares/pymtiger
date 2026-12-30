import socket
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from exemplos.remote.certificados import issue
from pymtiger.remote import RemoteHost, RemoteSession, RemoteViewer, State, Synthetic


class BridgeTests(unittest.TestCase):
    def test_manual_option(self):
        files = RemoteViewer(None, None, None, auto_receive=False).files
        files.activate("active")
        files.incoming(["offer", "file.txt", 10], b"")
        self.assertEqual(files.phase, "pending")
        self.assertEqual(files.outgoing(), ([], b""))
        files.cancel()

    def test_connected_pair(self):
        with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(2) as pool:
            path = Path(tmp) / "lab"
            fingerprint = issue(path, "127.0.0.1")
            session = RemoteSession(Synthetic(), None)
            host = RemoteHost(session, fingerprint, path/"ca.pem", path/"host.pem", path/"host.key")
            viewer = RemoteViewer(path/"ca.pem", path/"viewer.pem", path/"viewer.key")
            host.files.folder = path / "h"
            viewer.files.folder = path / "v"
            a, b = socket.socketpair()
            server = pool.submit(host.run, connection=a)
            client = pool.submit(viewer.run, host.invite.secret, connection=b)

            def wait(predicate):
                for _ in range(150):
                    for job in (client, server):
                        if job.done():
                            job.result()
                            self.fail("Sessão encerrada")
                    if predicate():
                        return
                    time.sleep(.03)
                self.fail((session.state, host.files.status, viewer.files.status))

            try:
                wait(lambda: session.state == State.WAIT)
                source = path / "sample.txt"
                source.write_bytes(b"x" * 160000)
                with self.assertRaises(BufferError):
                    viewer.files.send(source)
                session.approve()
                wait(lambda: host.files.epoch and viewer.files.epoch)
                for sender, receiver in ((host, viewer), (viewer, host)):
                    sender.files.send(source)
                    wait(lambda: not sender.files.phase)
                    self.assertEqual((receiver.files.folder / source.name).read_bytes(), source.read_bytes())
            finally:
                viewer.close()
                host.close()
