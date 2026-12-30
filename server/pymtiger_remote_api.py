"""Adaptador FastAPI do PyMTiger Remote."""
import asyncio
import logging
import os
from pathlib import Path
import socket
import threading

from fastapi import WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse


logger = logging.getLogger(__name__)


def _remote_flags():
    keys = ("PYMTIGER_REMOTE_ENABLED", "PYMTIGER_REMOTE_REGISTER")
    values = {}
    env = Path(__file__).with_name(".env")
    if not all(key in os.environ for key in keys) and env.is_file():
        for line in env.read_text(encoding="utf-8-sig").splitlines():
            key, _, value = line.partition("=")
            if key.strip() in keys:
                values.setdefault(key.strip(), value.strip().strip("\"'"))
    return tuple(os.getenv(key, values.get(key)) == "1" for key in keys)


def install_pymtiger_remote_api(app, database=None):

    for route in app.routes:
        path = getattr(route, "path", "").rstrip("/")
        if path == "/api/pymtiger/remote" or path.startswith("/api/pymtiger/remote/"):
            logger.warning(
                "PyMTiger Remote desativado: rota existente em %s", path
            )
            return
    core = None
    enabled, registration = _remote_flags()
    if database is not None or enabled:
        # O pacote do servidor leva uma cópia local da ponte da biblioteca.
        if Path(__file__).with_name("pymtiger_remote_bridge.py").is_file():
            if __package__:
                from .pymtiger_remote_bridge import BridgeCore, receive, send
            else:
                from pymtiger_remote_bridge import BridgeCore, receive, send
        else:
            from pymtiger.remote.bridge import BridgeCore, receive, send

        path = Path(database or Path(__file__).parent / "data" / "pymtiger_remote.sqlite3")
        path.parent.mkdir(parents=True, exist_ok=True)
        core = BridgeCore(path)

    @app.get("/api/pymtiger/remote/health", tags=["PyMTiger Remote"])
    def health():
        return JSONResponse({"ok": core is not None, "registration": bool(core and registration)},
                            status_code=200 if core else 503, headers={"Cache-Control": "no-store"})

    def serve(stream, ip):
        try:
            with stream:
                stream.settimeout(10)
                try:
                    data = receive(stream)
                    if data.get("op") == "register" and not registration:
                        raise PermissionError("Cadastro fechado pelo servidor.")
                    email = core.authenticate(data, ip)
                    send(stream, ok=True)
                    core.commands(stream, email)
                except PermissionError as exc:
                    send(stream, error=str(exc))
        except (EOFError, OSError, ValueError, KeyError, TypeError, RecursionError):
            pass
        finally:
            core.slots.release()

    @app.websocket("/api/pymtiger/remote/ws")
    async def remote(ws: WebSocket):
        reason = None
        if core is None:
            reason = "desativado (verifique PYMTIGER_REMOTE_ENABLED=1)"
        elif ws.scope["scheme"] != "wss":
            reason = "WSS ausente (verifique TLS e X-Forwarded-Proto no proxy confiável)"
        elif "origin" in ws.headers:
            reason = "Origin presente (use o cliente nativo)"
        elif not core.slots.acquire(False):
            reason = "limite de conexões atingido"
        if reason:
            logger.warning("PyMTiger Remote WebSocket recusado (403): %s", reason)
            await ws.close(code=1008)
            return
        try:
            await ws.accept()
            local, stream = socket.socketpair()
            local.setblocking(False)
            ip = ws.client.host if ws.client else "unknown"
            threading.Thread(target=serve, args=(stream, ip), daemon=True).start()
        except BaseException:
            core.slots.release()
            raise
        loop = asyncio.get_running_loop()

        async def incoming():
            while True:
                message = await ws.receive()
                data = message.get("bytes")
                if not data or len(data) > 65536:
                    return
                await loop.sock_sendall(local, data)

        async def outgoing():
            while data := await loop.sock_recv(local, 65536):
                await ws.send_bytes(data)

        tasks = [asyncio.create_task(incoming()), asyncio.create_task(outgoing())]
        try:
            done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
        except (OSError, WebSocketDisconnect):
            pass
        finally:
            for task in tasks:
                task.cancel()
            local.close()
            await asyncio.gather(*tasks, return_exceptions=True)
            try:
                await ws.close()
            except (OSError, WebSocketDisconnect, RuntimeError):
                pass
