"""Assistência de laboratório. Execute com python -m exemplos.remote.assistencia."""
import argparse
import hashlib
from pathlib import Path
import ssl
import sys
from pymtiger.native_ui import show_window

from pymtiger.remote import RemoteHost, RemoteViewer, RemoteSession, State, Synthetic, RemoteWindow as Sessao
from pymtiger.remote.windows import Monitor, monitors
from .local import Pad


def fingerprint(path):
    der = ssl.PEM_cert_to_DER_cert(path.read_text("ascii"))
    return hashlib.sha256(der).hexdigest()


def main():
    if len(sys.argv) == 1:
        from .painel import abrir
        return abrir()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=["host", "viewer", "monitors"])
    parser.add_argument("--certs", type=Path)
    parser.add_argument("--lan", metavar="IP")
    parser.add_argument("--port", type=int, default=48630)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--monitor", type=int)
    source.add_argument("--synthetic", action="store_true")
    controls = parser.add_mutually_exclusive_group()
    controls.add_argument("--editor", action="store_true")
    controls.add_argument("--control", action="store_true")
    args = parser.parse_args()
    if args.role == "monitors":
        for index, (_, *box) in enumerate(monitors()):
            print(index, box)
        return
    host = args.role == "host"
    if args.control and (not host or args.monitor is None):
        parser.error("--control exige host com --monitor")
    path = args.certs
    if not path or (host and args.monitor is None and not args.synthetic):
        parser.error("Informe --certs e, no anfitrião, --monitor ou --synthetic")
    if not host and (args.monitor is not None or args.editor or args.synthetic):
        parser.error("Somente o anfitrião escolhe a fonte e habilita o editor")
    credentials = path / "ca.pem", path / (args.role + ".pem"), path / (args.role + ".key")
    options = dict(ip=args.lan or "127.0.0.1", port=args.port, lan=bool(args.lan))
    peer = fingerprint(path / "viewer.pem")
    pad = Pad() if args.editor else None
    scope = "Imagem sintética"
    if host:
        capture = Synthetic()
        if args.monitor is not None:
            choices = monitors()
            if not 0 <= args.monitor < len(choices):
                parser.error("Escolha um monitor listado")
            capture = Monitor(choices[args.monitor])
            scope = f"Monitor {args.monitor} • {capture.selection[1:]}"
        session = RemoteSession.desktop(capture) if args.control else RemoteSession(capture, pad)
        endpoint = RemoteHost(session, peer, *credentials, **options)
    else:
        endpoint = RemoteViewer(*credentials, **options)
        scope = "Visualizador"
    view = Sessao(endpoint, peer, scope, session if host else None, pad)
    try:
        if host:
            view.start()
        show_window(view)
    finally:
        endpoint.close()
        if view.worker:
            view.worker.join(6)


if __name__ == "__main__":
    main()
