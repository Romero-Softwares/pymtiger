"""Cliente de conta e pareamento de uma única sessão Remote."""
import hashlib
import os
import secrets
import socket
import ssl

from .bridge import receive, send
from .credentials import issue
from .session import RemoteSession, State
from .transport import RemoteHost, RemoteViewer
from .window import RemoteWindow


class OfferRetry:
    """Espera interrompível entre tentativas de disponibilizar um PC."""

    def __init__(self):
        self.delay = 2

    def ready(self):
        self.delay = 2

    def wait(self, cancel, notify):
        notify(self.delay)
        stopped = cancel.wait(self.delay)
        self.delay = min(60, self.delay * 2)
        return not stopped


class AccountSession(RemoteSession):
    supervised = True
    paused = False
    on_availability = None

    def _change(self, state):
        if state != State.END:
            self.paused = state == State.PAUSE
        super()._change(state)

    @property
    def can_reoffer(self):
        return not self.supervised and not self.paused

    def revoke(self):
        self.supervised = True
        super().revoke()
        if self.on_availability:
            self.on_availability(False)

    def pause(self):
        super().pause()
        if self.on_availability and self.paused:
            self.on_availability(False)

    def resume(self):
        super().resume()
        if self.on_availability and self.can_reoffer:
            self.on_availability(True)

    def request(self, peer):
        super().request(peer)
        if not self.supervised:
            self.approve()

    def request_control(self, epoch):
        super().request_control(epoch)
        if not self.supervised and self.status()[2]:
            self.decide_control(True)


class Account:
    def __init__(self, address, email, password, *, register=False, ca=None):
        address = address.strip()
        ctx = ssl.create_default_context(cafile=ca or os.getenv("PYMTIGER_REMOTE_CA"))
        if "://" in address:
            from .wss import connect
            self.stream = connect(address, ctx)
        else:
            host, _, port = address.partition(":")
            with socket.create_connection((host, int(port or 48632)), timeout=12) as raw:
                self.stream = ctx.wrap_socket(raw, server_hostname=host)
        try:
            self.reply(op="register" if register else "login", email=email, password=password)
        except Exception:
            self.close()
            raise

    def close(self):
        stream = self.stream
        if stream is None:
            return
        try:
            stream.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        stream.close()

    def reply(self, **data):
        if data:
            send(self.stream, **data)
        result = receive(self.stream)
        if "error" in result:
            if result["error"] == "Aguarde um minuto para tentar novamente.":
                raise BlockingIOError(result["error"])
            raise PermissionError(result["error"])
        return result

    def devices(self):
        return self.reply(op="list")["devices"]

    def share(self, folder, name, session, notify, fps=20):
        notify(self.reply(op="offer", name=name)["code"])
        while True:
            msg = self.reply()
            if not msg.get("ping"):
                break
            send(self.stream, pong=True)
        return self.pair(folder, msg, session, fps)

    def connect(self, folder, code):
        return self.pair(folder, self.reply(op="connect", code=code.strip().lower()))

    def pair(self, folder, msg, session=None, fps=20):
        host = session is not None
        role = "host" if host else "viewer"
        if msg.get("role") != role:
            raise ValueError("Papel inválido")
        fingerprint = issue(folder, "127.0.0.1")
        ca = (folder / "ca.pem").read_text("ascii")
        token = secrets.token_urlsafe(24) if host else ""
        peer = self.reply(ca=ca, fingerprint=fingerprint, token=token)["peer"]
        remote_ca = folder / "peer.pem"
        remote_ca.write_text(peer["ca"], encoding="ascii")
        args = remote_ca, folder / (role + ".pem"), folder / (role + ".key")
        identity = peer["fingerprint"] if host else fingerprint
        der = ssl.PEM_cert_to_DER_cert(ca if host else peer["ca"])
        code = hashlib.sha256(der + bytes.fromhex(identity)).hexdigest()[:12].upper()
        if host:
            endpoint = RemoteHost(session, identity, *args, fps=fps)
            endpoint.invite.secret = token
            params = ()
        else:
            endpoint = RemoteViewer(*args)
            params = (peer["token"],)
        view = RemoteWindow(endpoint, identity, code=code)
        link = self.stream.unwrap() if isinstance(self.stream, ssl.SSLSocket) else self.stream
        self.stream = None
        try:
            if link.recv(1) != b"R":
                raise EOFError("Ponte encerrada")
            view.start(*params, connection=link)
        except Exception:
            link.close()
            raise
        return view
