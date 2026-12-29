import multiprocessing
import socket
import ssl
import tempfile
import threading
import time
import unittest
from pathlib import Path

from exemplos.remote.certificados import issue, openssl
from exemplos.remote.local import Pad
from pymtiger.remote import Frame, RemoteHost, RemoteSession, RemoteViewer, State, Synthetic
from pymtiger.remote.transport import Channel, HEADER, Invitation, address


class SessionTests(unittest.TestCase):
    def test_native_frame(self):
        from pymtiger.software_window import region
        drawing = Frame(1, 2, bytes.fromhex("ff0000 0000ff")).drawing(4, 2)
        self.assertEqual((drawing.width, drawing.height), (1, 2))
        self.assertEqual(bytes(region(drawing, (0, 0, 1, 2), 1)), bytes.fromhex("ff0000ff 0000ffff"))

    def test_resolution_change(self):
        source = Synthetic()
        session = RemoteSession(source, Pad())
        session.request("par")
        session.approve()
        session.snapshot()
        session.request_control(session.epoch)
        session.decide_control(True)
        source.width = 640
        self.assertIsNone(session.snapshot())
        self.assertEqual(session.state, State.PAUSE)
        session.resume()
        self.assertEqual(session.snapshot().width, 640)
        self.assertEqual(session.state, State.VIEW)

    def test_compressed_limit(self):
        import zlib
        a, b = socket.socketpair()
        with a, b:
            data = zlib.compress(bytes(50000))
            a.sendall(HEADER.pack(b"MT1", 2, 1, 5, len(data)) + b"[1,1]" + data)
            with self.assertRaises(ValueError):
                Channel(b).receive(2)

    def test_refusal_and_expiry(self):
        for refuse in (True, False):
            source = Synthetic()
            session = RemoteSession(source, clock=lambda: now)
            now = 0
            session.request("par")
            if refuse:
                session.close()
            now = 61
            with self.assertRaises(PermissionError):
                session.approve()
            self.assertIsNone(session.snapshot())
            self.assertEqual(source.count, 0)
            with self.assertRaises(PermissionError):
                session.request("outro")

    def test_pause_during_capture(self):
        started, finish = threading.Event(), threading.Event()

        class Slow:
            def capture(self):
                started.set()
                finish.wait(2)
                return Synthetic().capture()

        session = RemoteSession(Slow())
        session.request("par")
        session.approve()
        frames = []
        worker = threading.Thread(target=lambda: frames.append(session.snapshot()))
        worker.start()
        self.assertTrue(started.wait(1))
        session.pause()
        finish.set()
        worker.join(2)
        self.assertEqual(frames, [None])
        session.resume()
        self.assertEqual(session.state, State.VIEW)

    def test_revoke_under_load(self):
        for _ in range(20):
            pad = Pad()
            session = RemoteSession(Synthetic(), pad)
            session.request("par")
            session.approve()
            session.request_control(session.epoch)
            session.decide_control(True)
            epoch = session.epoch
            started = threading.Event()

            def type_text():
                session.insert(epoch, "x")
                started.set()
                for _ in range(100):
                    session.insert(epoch, "y")

            thread = threading.Thread(target=type_text)
            thread.start()
            self.assertTrue(started.wait(1))
            session.revoke()
            before = pad.text
            thread.join(1)
            self.assertFalse(thread.is_alive())
            session.request_control(session.epoch)
            session.decide_control(True)
            self.assertFalse(session.insert(epoch, "late"))
            self.assertEqual(before, pad.text)
            session.close()

    def test_invitation(self):
        now = 0
        invite = Invitation("a", lambda: now)
        secret = invite.secret
        with self.assertRaises(PermissionError):
            invite.consume("b", secret)
        invite.consume("a", secret)
        with self.assertRaises(PermissionError):
            invite.consume("a", secret)
        invite = Invitation("a", lambda: now)
        now = 121
        with self.assertRaises(PermissionError):
            invite.consume("a", invite.secret)

    def test_bounds(self):
        for ip, lan in (("0.0.0.0", True), ("192.168.0.2", False), ("8.8.8.8", True)):
            with self.assertRaises(ValueError):
                address(ip, lan)
        with self.assertRaises(ValueError):
            Frame(1, 1, b"")
        for length in (50, 9000):
            a, b = socket.socketpair()
            with a, b:
                a.sendall(HEADER.pack(b"MT1", 1, 1, length, 0))
                a.shutdown(socket.SHUT_WR)
                with self.assertRaises((ValueError, ConnectionError)):
                    Channel(b).receive(1)


def credentials(path, role):
    return path / "ca.pem", path / (role + ".pem"), path / (role + ".key")


def serve(pipe, path, fingerprint):
    pad = Pad()
    session = RemoteSession(Synthetic(), pad)
    host = RemoteHost(session, fingerprint, *credentials(path, "host"), port=0)
    errors = []

    def run():
        try:
            host.run()
        except (ConnectionError, ssl.SSLError, OSError) as exc:
            errors.append(type(exc).__name__)

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    if host.ready.wait(4):
        pipe.send((host.port, host.invite.secret))
        deadline = time.monotonic() + 15
        while thread.is_alive() and time.monotonic() < deadline:
            if not pipe.poll(.05):
                continue
            op = pipe.recv()
            if op == "status":
                pipe.send((session.state, session.pending, pad.text, host.chat))
            elif op == "grant":
                session.decide_control(True)
            elif op == "close":
                host.close()
                break
            else:
                getattr(session, op)()
    thread.join(5)
    pipe.send(("end", session.state, errors))


@unittest.skipUnless(openssl(), "OpenSSL de laboratório ausente")
class Loopback(unittest.TestCase):
    def test_two_processes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "lab"
            fingerprint = issue(path, "127.0.0.1")
            for valid in (False, True):
                pipe, other = multiprocessing.Pipe()
                process = multiprocessing.Process(target=serve, args=(other, path, fingerprint))
                process.start()
                other.close()
                try:
                    self.assertTrue(pipe.poll(8))
                    port, token = pipe.recv()
                    viewer = RemoteViewer(*credentials(path, "viewer"), port=port,
                                          ip="127.0.0.1" if valid else "127.0.0.2")
                    if not valid:
                        # O mesmo servidor responde, mas seu SAN não inclui localhost.
                        with socket.create_connection(("127.0.0.1", port), timeout=3) as sock:
                            from pymtiger.remote.transport import context
                            ctx = context(*credentials(path, "viewer"), False)
                            with self.assertRaises(ssl.SSLCertVerificationError):
                                ctx.wrap_socket(sock, server_hostname="localhost")
                        self.assertTrue(pipe.poll(5))
                        self.assertEqual(pipe.recv()[:2], ("end", State.END))
                        continue

                    def connect():
                        try:
                            viewer.run(token)
                        except OSError:
                            pass

                    worker = threading.Thread(target=connect, daemon=True)
                    worker.start()

                    def wait_for(predicate):
                        for _ in range(100):
                            pipe.send("status")
                            self.assertTrue(pipe.poll(2))
                            status = pipe.recv()
                            if predicate(*status):
                                return
                            time.sleep(.03)
                        self.fail("Transição não observada")

                    wait_for(lambda s, *_: s == State.WAIT)
                    self.assertIsNone(viewer.sink.frame)
                    pipe.send("approve")
                    wait_for(lambda *_: viewer.sink.frame is not None)
                    viewer.submit()
                    wait_for(lambda s, pending, *_: pending)
                    pipe.send("grant")
                    wait_for(lambda *_: viewer.state == State.CONTROL)
                    viewer.submit("ação")
                    viewer.send_chat("Olá!")
                    wait_for(lambda s, p, t, c: (t, c) == ("ação", "Olá!"))
                    pipe.send("revoke")
                    wait_for(lambda *_: viewer.state == State.VIEW and viewer.sink.frame is not None)
                    pipe.send("pause")
                    wait_for(lambda *_: viewer.state == State.PAUSE and viewer.sink.frame is None)
                    pipe.send("resume")
                    wait_for(lambda *_: viewer.sink.frame is not None)
                    viewer.close()
                    worker.join(3)
                    self.assertFalse(worker.is_alive())
                    self.assertIsNone(viewer.sink.frame)
                    self.assertTrue(pipe.poll(5))
                    self.assertEqual(pipe.recv()[:2], ("end", State.END))
                finally:
                    pipe.close()
                    process.join(6)
                    if process.is_alive():
                        process.terminate()
                        process.join()
                    self.assertEqual(process.exitcode, 0)
