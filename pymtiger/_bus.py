"""Transporte local do protocolo de acessibilidade via socket Unix."""
import os
import select
import socket
import struct
from time import monotonic
from urllib.parse import unquote


def types(signature):
    while signature:
        end = 0
        while signature[end] == "a":
            end += 1
        depth = 0
        for char in signature[end:]:
            end += 1
            depth += int(char in "({") - int(char in ")}")
            if not depth:
                break
        yield signature[:end]
        signature = signature[end:]


class Wire:
    def __init__(self, data=b"", order="<"):
        self.data = bytearray(data)
        self.pos = 0
        self.order = order

    def align(self, kind, writing):
        size = 8 if kind[0] in "({" else 1 if kind[0] in "ygv" else 4
        if writing:
            self.data.extend(bytes(-len(self.data) % size))
        else:
            self.pos += -self.pos % size

    def put(self, kind, value):
        self.align(kind, True)
        if kind == "b":
            self.put("u", int(bool(value)))
        elif kind in ("y", "u", "i"):
            self.data.extend(struct.pack("<" + {"y": "B", "u": "I", "i": "i"}[kind], value))
        elif kind in ("g", "s", "o"):
            raw = value.encode()
            self.put("y" if kind == "g" else "u", len(raw))
            self.data.extend(raw + bytes(1))
        elif kind == "v":
            self.put("g", value[0])
            self.put(*value)
        elif kind.startswith("a"):
            index = len(self.data)
            self.put("u", 0)
            self.align(kind[1:], True)
            start = len(self.data)
            for item in value:
                self.put(kind[1:], item)
            struct.pack_into("<I", self.data, index, len(self.data) - start)
        elif kind.startswith(("(", "{")):
            for subtype, item in zip(types(kind[1:-1]), value, strict=True):
                self.put(subtype, item)
        else:
            raise ValueError(kind)

    def get(self, kind):
        self.align(kind, False)
        if kind in ("y", "u", "i", "b", "h"):
            fmt = {"y": "B", "i": "i"}.get(kind, "I")
            value, = struct.unpack_from(self.order + fmt, self.data, self.pos)
            self.pos += struct.calcsize(fmt)
            return value
        if kind in ("g", "s", "o"):
            size = self.get("y" if kind == "g" else "u")
            self.pos += size + 1
            if self.pos > len(self.data):
                raise ValueError("String truncada")
            return self.data[self.pos-size-1:self.pos-1].decode()
        if kind == "v":
            return self.get(self.get("g"))
        if kind.startswith("a"):
            size = self.get("u")
            self.align(kind[1:], False)
            end = self.pos + size
            if end > len(self.data):
                raise ValueError("Lista truncada")
            items = []
            while self.pos < end:
                start = self.pos
                items.append(self.get(kind[1:]))
                if not start < self.pos <= end:
                    raise ValueError(kind)
            return items
        if kind.startswith(("(", "{")):
            return tuple(self.get(t) for t in types(kind[1:-1]))
        raise ValueError(kind)


class Bus:
    def __init__(self, address, resources):
        address = address.split(";")[0]
        if not address.startswith("unix:"):
            raise ValueError("Barramento local necessário")
        options = dict(pair.split("=", 1) for pair in address[5:].split(","))
        path = options["path"] if "path" in options else chr(0) + options["abstract"]
        self.sock = resources.enter_context(socket.socket(socket.AF_UNIX))
        self.sock.settimeout(2)
        self.sock.connect(unquote(path))
        uid = str(os.getuid()).encode().hex().encode()
        self.sock.sendall(b"\0AUTH EXTERNAL " + uid + b"\r\n")
        with self.sock.makefile("rb", buffering=0) as stream:
            if not stream.readline(512).startswith(b"OK "):
                raise ConnectionError("Autenticação local recusada")
        self.sock.sendall(b"BEGIN\r\n")
        self.serial = 0
        self.buffer = bytearray()
        name = "org.freedesktop.DBus"
        self.owner, = self.call(name, "/org/freedesktop/DBus", name, "Hello")

    def send(self, kind, fields, signature, *values):
        self.serial += 1
        body = Wire()
        for t, value in zip(types(signature), values, strict=True):
            body.put(t, value)
        header = Wire(struct.pack("<cBBBII", b"l", kind, 0, 1, len(body.data), self.serial))
        if signature:
            fields[8] = ("g", signature)
        header.put("a(yv)", fields.items())
        header.align("(", True)
        self.sock.sendall(header.data + body.data)
        return self.serial

    def receive(self, timeout=0):
        deadline = monotonic() + timeout
        while True:
            if len(self.buffer) >= 16:
                order = "<" if self.buffer[0] == 108 else ">"
                kind, size, serial, header = struct.unpack_from(order + "xBxxIII", self.buffer)
                offset = (header + 23) & ~7
                total = offset + size
                if total > 16777216:
                    raise ValueError("Mensagem excessiva")
                if len(self.buffer) >= total:
                    wire = Wire(self.buffer[:total], order)
                    del self.buffer[:total]
                    wire.pos = 12
                    fields = dict(wire.get("a(yv)"))
                    wire.pos = offset
                    return kind, serial, fields, wire
            if not select.select([self.sock], [], [], max(0, deadline - monotonic()))[0]:
                return None
            data = self.sock.recv(65536)
            if not data:
                raise ConnectionError("Barramento encerrado")
            self.buffer.extend(data)

    def call(self, dest, path, interface, method, signature="", *values):
        serial = self.send(1, {6: ("s", dest), 1: ("o", path), 2: ("s", interface),
                               3: ("s", method)}, signature, *values)
        deadline = monotonic() + 2
        while monotonic() < deadline:
            message = self.receive(deadline - monotonic())
            if not message:
                break
            kind, _, fields, wire = message
            if fields.get(5) == serial:
                if kind == 3:
                    raise RuntimeError(fields[4])
                return tuple(wire.get(t) for t in types(fields.get(8, "")))
        raise TimeoutError(method)


def accessibility_bus(resources):
    address = os.getenv("DBUS_SESSION_BUS_ADDRESS", "unix:path=/run/user/%d/bus" % os.getuid())
    session = Bus(address, resources)
    address, = session.call("org.a11y.Bus", "/org/a11y/bus", "org.a11y.Bus", "GetAddress")
    return Bus(address, resources)
