"""Verifica o pacote com credenciais temporárias, sem abrir portas."""
from pathlib import Path
import ssl
import tempfile

from pymtiger.remote.transport import context
from .painel import Painel, command, provision


def verificar(role):
    Painel(role)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "lab"
        provision(path, "127.0.0.1")
        command(role, path / role, "127.0.0.1", 48630)
        client, server = ssl.MemoryBIO(), ssl.MemoryBIO()
        peers = []
        for name in ("viewer", "host"):
            folder = path / name
            ctx = context(folder / "ca.pem", folder / (name + ".pem"),
                          folder / (name + ".key"), name == "host")
            if name == "host":
                peers.append(ctx.wrap_bio(server, client, server_side=True))
            else:
                peers.append(ctx.wrap_bio(client, server, server_hostname="127.0.0.1"))
        for _ in range(12):
            for peer in peers[:]:
                try:
                    peer.do_handshake()
                except ssl.SSLWantReadError:
                    continue
                peers.remove(peer)
            if not peers:
                return
        raise RuntimeError("TLS incompleto")
