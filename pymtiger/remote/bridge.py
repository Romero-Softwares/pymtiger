"""API da ponte Remote. Um login por conexão TLS."""
import argparse
from collections import defaultdict, deque
from contextlib import closing
import hashlib
import hmac
import json
import re
import secrets
import socket
import socketserver
import sqlite3
import ssl
import threading
import time


def send(stream, **message):
    data = json.dumps(message).encode()
    stream.sendall(len(data).to_bytes(2, "big") + data)


def receive(stream):
    def exact(size):
        buf = bytearray()
        while len(buf) < size:
            chunk = stream.recv(size - len(buf))
            if not chunk:
                raise EOFError("Conexão encerrada")
            buf.extend(chunk)
        return buf

    size = int.from_bytes(exact(2), "big")
    if not 0 < size <= 8192:
        raise ValueError("Mensagem inválida")
    data = json.loads(exact(size))
    if not isinstance(data, dict):
        raise ValueError("Objeto esperado")
    return data


class Handler(socketserver.BaseRequestHandler):
    def handle(self):
        server = self.server
        self.request.settimeout(10)
        try:
            with server.context.wrap_socket(self.request, server_side=True) as tls:
                try:
                    email = server.authenticate(receive(tls), self.client_address[0])
                    send(tls, ok=True)
                    server.commands(tls, email)
                except PermissionError as exc:
                    send(tls, error=str(exc))
        except (EOFError, OSError, ValueError, KeyError, TypeError, RecursionError):
            return


class Match:
    def __init__(self, name):
        self.name = name
        self.claimed = threading.Event()
        self.sync = threading.Barrier(2, timeout=15)
        self.public = {}
        self.links = {}

    def connect(self, tls, role):
        other = "viewer" if role == "host" else "host"
        try:
            send(tls, role=role)
            self.public[role] = receive(tls)
            self.sync.wait()
            send(tls, peer=self.public[other])
            self.sync.wait()
            # No WSS o TLS externo permanece ativo no adaptador.
            with (tls.unwrap() if isinstance(tls, ssl.SSLSocket) else tls) as link:
                link.settimeout(30)
                self.links[role] = link
                link.sendall(b"R")
                self.sync.wait()
                try:
                    while data := link.recv(65536):
                        self.links[other].sendall(data)
                finally:
                    for sock in tuple(self.links.values()):
                        try:
                            sock.shutdown(socket.SHUT_RDWR)
                        except OSError:
                            pass
        except threading.BrokenBarrierError:
            return
        finally:
            self.sync.abort()


class BridgeCore:
    def __init__(self, database):
        self.database = database
        with closing(sqlite3.connect(database)) as db:
            db.execute("CREATE TABLE IF NOT EXISTS accounts(email TEXT PRIMARY KEY, salt BLOB, digest BLOB)")
        self.lock = threading.Lock()
        self.offers = {}
        self.attempts = defaultdict(deque)
        self.slots = threading.BoundedSemaphore(128)

    def authenticate(self, data, ip):
        if not isinstance(data["email"], str):
            raise PermissionError("E-mail inválido.")
        email = data["email"].strip().casefold()
        password = data["password"]
        if (len(email) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email)
                or not isinstance(password, str) or not 12 <= len(password) <= 256):
            raise PermissionError("Informe e-mail válido e senha de 12 a 256 caracteres.")
        with self.lock:
            now = time.monotonic()
            for key in list(self.attempts):
                if self.attempts[key][-1] <= now - 60:
                    del self.attempts[key]
            recent = self.attempts[ip]
            while recent and recent[0] <= now - 60:
                recent.popleft()
            if len(recent) >= 12:
                raise PermissionError("Aguarde um minuto para tentar novamente.")
            recent.append(now)
        with closing(sqlite3.connect(self.database)) as db:
            row = db.execute("SELECT salt,digest FROM accounts WHERE email=?", (email,)).fetchone()
            salt = row[0] if row else secrets.token_bytes(16)
            digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600000)
            if data["op"] == "register" and not row:
                try:
                    with db:
                        db.execute("INSERT INTO accounts VALUES(?,?,?)", (email, salt, digest))
                    return email
                except sqlite3.IntegrityError:
                    pass
            if data["op"] == "login" and row and hmac.compare_digest(row[1], digest):
                return email
        raise PermissionError("Não foi possível entrar ou cadastrar essa conta.")

    def commands(self, tls, email):
        while True:
            tls.settimeout(900)
            data = receive(tls)
            tls.settimeout(15)
            op = data["op"]
            if op == "list":
                with self.lock:
                    devices = {code: m.name for (owner, code), m in self.offers.items()
                               if owner == email}
                send(tls, devices=devices)
            elif op == "offer":
                name = data["name"]
                if not re.fullmatch(r"[\w .-]{1,32}", name):
                    raise PermissionError("Nome do PC inválido.")
                match = Match(name)
                with self.lock:
                    code = secrets.token_hex(4)
                    while (email, code) in self.offers:
                        code = secrets.token_hex(4)
                    self.offers[email, code] = match
                try:
                    send(tls, code=code)
                    while not match.claimed.wait(2):
                        send(tls, ping=True)
                        if receive(tls) != {"pong": True}:
                            return
                    return match.connect(tls, "host")
                finally:
                    with self.lock:
                        self.offers.pop((email, code), None)
            elif op == "connect":
                with self.lock:
                    match = self.offers.pop((email, data["code"]), None)
                if match is None:
                    send(tls, error="PC indisponível. Atualize a lista.")
                    continue
                match.claimed.set()
                return match.connect(tls, "viewer")
            else:
                return


class Bridge(BridgeCore, socketserver.ThreadingTCPServer):
    daemon_threads = True
    request_queue_size = 64

    def __init__(self, address, database, cert, key):
        self.context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        self.context.minimum_version = ssl.TLSVersion.TLSv1_2
        self.context.load_cert_chain(cert, key)
        BridgeCore.__init__(self, database)
        socketserver.ThreadingTCPServer.__init__(self, address, Handler)

    def process_request(self, request, address):
        if self.slots.acquire(False):
            super().process_request(request, address)
        else:
            self.shutdown_request(request)

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.slots.release()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=48632)
    parser.add_argument("--database", required=True)
    parser.add_argument("--cert", required=True)
    parser.add_argument("--key", required=True)
    args = parser.parse_args()
    with Bridge((args.bind, args.port), args.database, args.cert, args.key) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
