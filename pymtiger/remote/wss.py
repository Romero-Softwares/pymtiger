"""Transporte binário do Remote por WebSocket seguro."""
import asyncio
import base64
from concurrent.futures import Future
import hashlib
import secrets
import socket
import threading
from urllib.parse import urlsplit


def connect(address, context):
    url = urlsplit(address)
    if (url.scheme not in ("https", "wss") or not url.hostname or url.username is not None
            or url.query or url.fragment or url.path.rstrip("/") not in
            ("", "/api/pymtiger/remote", "/api/pymtiger/remote/ws")):
        raise ValueError("Informe a URL HTTPS do servidor Remote.")
    ready = Future()
    client, local = socket.socketpair()
    local.setblocking(False)
    client.settimeout(12)

    def run():
        try:
            asyncio.run(_tunnel(url, context, local, ready))
        except Exception as exc:
            if not ready.done():
                ready.set_exception(exc)
        finally:
            local.close()

    threading.Thread(target=run, daemon=True).start()
    try:
        ready.result(timeout=12)
        return client
    except Exception:
        client.close()
        raise


async def _tunnel(url, context, local, ready):
    reader, writer = await asyncio.wait_for(
        asyncio.open_connection(url.hostname, url.port or 443, ssl=context), 10)
    try:
        key = base64.b64encode(secrets.token_bytes(16)).decode()
        writer.write((
            f"GET /api/pymtiger/remote/ws HTTP/1.1\r\nHost: {url.netloc}\r\n"
            "Upgrade: websocket\r\nConnection: Upgrade\r\n"
            f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n"
        ).encode("ascii"))
        head = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), 10)
        status, *lines = head.decode("latin1").split("\r\n")
        headers = {k.lower(): v.strip() for k, _, v in (line.partition(":") for line in lines)}
        guid = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
        accept = base64.b64encode(hashlib.sha1((key + guid).encode()).digest()).decode()
        if (status.split()[1:2] != ["101"] or headers.get("upgrade", "").lower() != "websocket"
                or "upgrade" not in [s.strip() for s in headers.get("connection", "").lower().split(",")]
                or headers.get("sec-websocket-accept") != accept):
            raise ConnectionError("Servidor recusou o WebSocket do Remote.")
        ready.set_result(True)
        tasks = [asyncio.create_task(_upload(local, writer)),
                 asyncio.create_task(_download(local, reader, writer))]
        try:
            await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
    finally:
        writer.close()
        try:
            await asyncio.wait_for(writer.wait_closed(), 2)
        except (OSError, asyncio.TimeoutError):
            writer.transport.abort()


async def _send(writer, opcode, data):
    size = len(data)
    length = bytes([128 | size]) if size < 126 else b"\xfe" + size.to_bytes(2, "big")
    mask = secrets.token_bytes(4)
    # XOR em blocos inteiros para evitar um laço Python por byte de vídeo.
    pad = (mask * ((size + 3) // 4))[:size]
    masked = int.from_bytes(data, "big") ^ int.from_bytes(pad, "big")
    writer.write(bytes([128 | opcode]) + length + mask + masked.to_bytes(size, "big"))
    await writer.drain()


async def _upload(local, writer):
    loop = asyncio.get_running_loop()
    while data := await loop.sock_recv(local, 65535):
        await _send(writer, 2, data)
    await _send(writer, 8, b"")


async def _download(local, reader, writer):
    loop = asyncio.get_running_loop()
    continuation = False
    while True:
        first, length = await reader.readexactly(2)
        opcode = first & 15
        if first & 112 or length & 128 or (opcode >= 8 and (length > 125 or first < 128)):
            raise ValueError("Quadro WebSocket inválido")
        if length >= 126:
            length = int.from_bytes(await reader.readexactly(2 if length == 126 else 8), "big")
        if length > 65536:
            raise ValueError("Quadro WebSocket excessivo")
        data = await reader.readexactly(length)
        if opcode == 8:
            await _send(writer, 8, data)
            return
        if opcode == 9:
            await _send(writer, 10, data)
        elif opcode != 10:
            if opcode != (0 if continuation else 2):
                raise ValueError("Esperado quadro binário")
            continuation = first < 128
            await loop.sock_sendall(local, data)
