"""Um pedido por resposta. Sem fila de vídeo e sem desserialização de objetos."""
import hashlib
import ipaddress
import json
import secrets
import socket
import ssl
import struct
import sys
import threading
import time
import zlib
from collections import deque

from . import codec
from .files import BLOCK, FileTransfer
from .session import Frame, MemorySink, State, valid_text

HEADER = struct.Struct("!3sBIII")
REMOTE_V2 = "pymtiger-remote/2"
REMOTE_V3 = "pymtiger-remote/3"
REMOTE_V4 = "pymtiger-remote/4"
LIMIT = 27_000_000
NETWORKS = tuple(map(ipaddress.ip_network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")))


def address(ip, lan):
    addr = ipaddress.IPv4Address(ip)
    if not addr.is_loopback and not (lan and any(addr in net for net in NETWORKS)):
        raise ValueError("Use loopback ou habilite explicitamente a LAN privada")
    return str(addr)


def context(ca, cert, key, server):
    purpose = ssl.Purpose.CLIENT_AUTH if server else ssl.Purpose.SERVER_AUTH
    ctx = ssl.create_default_context(purpose, cafile=ca)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.verify_mode = ssl.CERT_REQUIRED
    if ssl.HAS_ALPN:
        ctx.set_alpn_protocols([REMOTE_V4, REMOTE_V3, REMOTE_V2, codec.PROTOCOL])
    ctx.load_cert_chain(cert, key)
    return ctx


class Invitation:
    def __init__(self, peer, clock=time.monotonic):
        self.clock = clock
        self.peer = peer
        self.secret = secrets.token_urlsafe(24)
        self.expires = clock() + 120
        self.remaining = 3
        self.lock = threading.Lock()

    def consume(self, peer, token):
        with self.lock:
            if self.remaining <= 0 or self.clock() >= self.expires:
                raise PermissionError("Convite indisponível")
            self.remaining -= 1
            if (peer != self.peer or type(token) is not str or not token.isascii()
                    or not secrets.compare_digest(token, self.secret)):
                raise PermissionError("Convite inválido")
            self.remaining = 0
            self.secret = ""


def read_exact(stream, count):
    data = bytearray()
    deadline = time.monotonic() + 5
    while len(data) < count:
        if time.monotonic() >= deadline:
            raise TimeoutError("Mensagem incompleta")
        chunk = stream.recv(min(65536, count - len(data)))
        if not chunk:
            raise ConnectionError("Canal encerrado")
        data.extend(chunk)
    return bytes(data)


class Channel:
    def __init__(self, stream, *, blocks=False):
        self.stream = stream
        self.tx = self.rx = 0
        self.blocks = blocks
        self.extended = False
        self.files = False
        self.received = 0
        self.reference = self.key = None

    def base(self, fields):
        if len(fields) != 6:
            raise ValueError("Metadados de vídeo inválidos")
        key = (fields[0], fields[1], fields[4], fields[5])
        if key != self.key:
            self.reference = None
        self.key = key
        return self.reference

    def send(self, kind, fields, frame=None):
        body = json.dumps(fields, ensure_ascii=False).encode()
        data = b""
        if kind == 4:
            data = frame or b""
            if len(data) > BLOCK:
                raise ValueError("Bloco excessivo")
        elif kind == 2 and self.blocks:
            if frame:
                data = codec.encode(frame, self.base(fields))
            self.reference = frame
        elif frame:
            data = zlib.compress(frame.rgb, 1)
        if len(body) > 8192 or len(data) > LIMIT + 65536:
            raise ValueError("Mensagem excessiva")
        self.tx += 1
        prefix = HEADER.pack(b"MT1", kind, self.tx, len(body), len(data)) + body
        if len(data) <= 65536:
            self.stream.sendall(prefix + data)
        else:
            self.stream.sendall(prefix)
            self.stream.sendall(data)

    def receive(self, expected):
        magic, kind, seq, length, size = HEADER.unpack(read_exact(self.stream, HEADER.size))
        if (magic != b"MT1" or kind != expected or seq != self.rx + 1 or length > 8192
                or size > LIMIT + 65536 or (size and kind not in (2, 4))
                or (kind == 4 and size > BLOCK)):
            raise ValueError("Cabeçalho inválido")
        self.rx = seq
        self.received += HEADER.size + length + size
        fields = json.loads(read_exact(self.stream, length).decode())
        if not isinstance(fields, list):
            raise ValueError("Mensagem inválida")
        if kind == 4:
            return fields, read_exact(self.stream, size)
        frame = None
        if size:
            width, height = fields[-2:]
            if not all(type(n) is int and 0 < n <= 4096 for n in (width, height)):
                raise ValueError("Dimensões inválidas")
            limit = width * height * 3
            if limit > LIMIT:
                raise ValueError("Imagem excessiva")
            data = read_exact(self.stream, size)
            if self.blocks:
                frame = codec.decode(data, width, height, self.base(fields))
            else:
                frame = Frame(width, height, codec.inflate(data, limit))
        if kind == 2 and self.blocks:
            self.reference = frame
        return fields, frame


def video_channel(stream):
    # socketpair() usa sockets Unix no Linux e TCP no Windows.
    if stream.family in (socket.AF_INET, socket.AF_INET6):
        stream.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    protocol = stream.selected_alpn_protocol() if ssl.HAS_ALPN else None
    channel = Channel(stream, blocks=protocol in (REMOTE_V4, REMOTE_V3, REMOTE_V2, codec.PROTOCOL))
    channel.extended = protocol in (REMOTE_V4, REMOTE_V3, REMOTE_V2)
    channel.transitions = protocol in (REMOTE_V4, REMOTE_V3)
    channel.files = protocol == REMOTE_V4
    return channel


class Endpoint:
    def __init__(self, ca, cert, key, *, ip="127.0.0.1", port=48630, lan=False, auto_receive=True):
        self.ip = address(ip, lan)
        self.port = port
        self.credentials = ca, cert, key
        self.stop = threading.Event()
        self.stream = None
        self.chat = ""
        self.history = deque(maxlen=100)
        self.outbox = None
        self.guard = threading.Lock()
        self.files = FileTransfer(auto_receive=auto_receive)

    def send_files(self, paths, *, confirm=False, drop=None):
        """Enfileira arquivos e pastas na sessão ativa."""
        self.files.send_many(paths, confirm=confirm, drop=drop)

    def paste_clipboard(self, hwnd=None, *, drop=None, allow_text=True):
        """Processa uma colagem explícita do Windows. Retorna se foi tratada."""
        if sys.platform != "win32":
            raise NotImplementedError("Colagem nativa disponível apenas no Windows")
        from ..win32_ui import clipboard_files, clipboard_text

        paths = clipboard_files(hwnd)
        if paths is not None:
            self.files.drop_files(paths, drop=drop)
            return True
        if (not allow_text or not isinstance(self, RemoteViewer)
                or self.state != State.CONTROL or not self.control_available or self.stop.is_set()):
            return False
        text = clipboard_text(hwnd)
        if not text:
            return False
        self.paste(text)
        return True

    def send_chat(self, text):
        if not valid_text(text, 1024):
            raise ValueError("Mensagem inválida")
        with self.guard:
            if self.stop.is_set() or self.outbox is not None:
                raise BufferError("Canal ocupado ou fechado")
            self.outbox = text
            self.history.append("Eu • " + text)

    def received_chat(self, text):
        with self.guard:
            self.chat = text
            self.history.append("Par • " + text)

    def take_chat(self):
        with self.guard:
            message, self.outbox = self.outbox, None
            return message

    def close(self):
        self.stop.set()
        self.files.activate(None)
        if self.stream:
            try:
                self.stream.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass


class RemoteHost(Endpoint):
    def __init__(self, session, fingerprint, *args, fps=20, **kwargs):
        super().__init__(*args, **kwargs)
        if type(fps) is not int or not 1 <= fps <= 60:
            raise ValueError("FPS deve ser inteiro entre 1 e 60")
        self.period = 1 / fps
        self.session = session
        self.invite = Invitation(fingerprint.lower().replace(":", ""))
        self.ready = threading.Event()

    def close(self):
        self.session.close()
        super().close()

    def _serve(self, client, ctx):
        with client:
            client.settimeout(5)
            with ctx.wrap_socket(client, server_side=True) as stream:
                self.stream = stream
                channel = video_channel(stream)
                peer = hashlib.sha256(stream.getpeercert(True)).hexdigest()
                (token,), _ = channel.receive(1)
                self.invite.consume(peer, token)
                self.session.request(peer)
                return self.exchange(channel)

    def run(self, *, connection=None):
        try:
            if connection is not None:
                with connection:
                    ctx = context(*self.credentials, True)
                    self.ready.set()
                    return self._serve(connection, ctx)
            ctx = context(*self.credentials, True)
            with socket.create_server((self.ip, self.port), backlog=1) as listener:
                self.port = listener.getsockname()[1]
                listener.settimeout(.2)
                self.ready.set()
                while not self.stop.is_set():
                    if time.monotonic() >= self.invite.expires:
                        raise TimeoutError("Convite vencido")
                    try:
                        client, _ = listener.accept()
                    except socket.timeout:
                        continue
                    listener.close()
                    return self._serve(client, ctx)
        finally:
            self.close()

    def exchange(self, channel):
        session = self.session
        desktop = getattr(session.backend, "desktop_control", False)
        available = session.backend is not None and (not desktop or channel.extended)
        delay = 0
        while not self.stop.is_set():
            started = time.monotonic()
            before = session.status()[1]
            frame = session.snapshot()
            state, epoch, _ = session.status()
            if state == State.END:
                return
            if before != epoch:
                frame = None
            message = self.take_chat() if frame else None
            capability = [available, desktop, delay] if channel.extended else available
            sent = time.monotonic()
            channel.send(2, [state.value, epoch, capability,
                             message if frame else None, frame.width if frame else 0,
                             frame.height if frame else 0], frame)
            if channel.files:
                self.files.activate(epoch if frame and session.status()[1] == epoch else None)
                channel.send(4, *self.files.outgoing())
            (reply, action, text, chat), _ = channel.receive(3)
            if channel.files:
                packet = channel.receive(4)
                if session.status()[1] == epoch and frame:
                    def resolve_drop(x, y):
                        from .windows import Monitor
                        if state != State.CONTROL or not isinstance(session.source, Monitor):
                            raise ValueError()
                        folder = session.source.drop_folder(x, y, (frame.width, frame.height))
                        if session.status()[1] != epoch:
                            raise ValueError()
                        return folder

                    self.files.incoming(*packet, resolve_drop=resolve_drop)
            delay = round((time.monotonic() - sent) * 1000)
            if reply != epoch or action not in ("poll", "request", "insert", "event"):
                raise ValueError("Resposta inválida")
            if session.status()[1] != epoch:
                continue
            if action != "poll" and (not frame or not available):
                raise PermissionError("Sem imagem autorizada")
            if action == "request":
                session.request_control(epoch)
            if action == "insert" and state == State.CONTROL:
                session.insert(epoch, text)
            if action == "event" and desktop:
                if channel.transitions and isinstance(text, list) and text[:1] == ["batch"]:
                    if not 2 <= len(text) <= 25:
                        raise ValueError("Lote de entrada inválido")
                    for item in text[1:]:
                        if not session.event(epoch, item):
                            break
                else:
                    session.event(epoch, text)
            if chat is not None and frame and valid_text(chat, 1024):
                self.received_chat(chat)
            # Limita a cadência sem somar captura, compressão e ida e volta à espera.
            period = self.period if frame else .05
            self.stop.wait(max(0, period - (time.monotonic() - started)))


class RemoteViewer(Endpoint):
    def __init__(self, *args, sink=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.sink = sink or MemorySink()
        self.state = State.IDLE
        self.epoch = None
        self.control_available = False
        self.desktop_control = False
        self.metrics = ""
        self.transitions = False
        self.actions = deque(maxlen=96)

    def event(self, *args):
        with self.guard:
            if (self.stop.is_set() or self.state != State.CONTROL
                    or not self.control_available or not self.desktop_control):
                raise PermissionError("Controle indisponível")
            if (args[:1] == ("move",) and self.actions and self.actions[-1][0] == "event"
                    and self.actions[-1][1][:1] == ("move",)):
                self.actions.pop()
            if len(self.actions) == self.actions.maxlen:
                if self.transitions:
                    self.actions.clear()
                    self.actions.append(("event", ("release",)))
                raise BufferError("Entrada ocupada")
            self.actions.append(("event", args))

    def submit(self, text=None):
        with self.guard:
            if not self.control_available or self.stop.is_set():
                raise PermissionError("Controle indisponível")
            if self.actions:
                kind, buffered = self.actions[-1]
                if kind == "insert" and valid_text(text, 256) and len(buffered) + len(text) <= 256:
                    self.actions[-1] = (kind, buffered + text)
                    return
                if len(self.actions) == self.actions.maxlen or text is None:
                    raise BufferError("Entrada ocupada")
            if text is None and self.state == State.VIEW:
                self.actions.append(("request", None))
            elif self.state == State.CONTROL and valid_text(text, 256):
                self.actions.append(("insert", text))
            else:
                raise PermissionError("Ação indisponível")

    def paste(self, text):
        text = text.replace("\r\n", "\n").replace("\r", "\n").expandtabs(4)
        if not valid_text(text, 1_048_576):
            raise ValueError("Texto muito longo ou com caracteres de controle")
        with self.guard:
            if self.stop.is_set() or self.state != State.CONTROL or not self.control_available:
                raise PermissionError("Controle indisponível")
            if len(self.actions) + 3 > self.actions.maxlen or any(k == "paste" for k, _ in self.actions):
                raise BufferError("Entrada ocupada")
            if self.transitions and self.desktop_control:
                # Solta Ctrl esquerdo e direito sem perder a janela de destino.
                for extended in (False, True):
                    self.actions.append(("event", ("vk", 17, extended, False)))
            self.actions.append(("paste", (text, 0)))

    def discard_input(self):
        with self.guard:
            self.actions.clear()
            if self.transitions and self.desktop_control and self.state == State.CONTROL:
                self.actions.append(("event", ("release",)))

    def _next_action(self):
        if not self.actions:
            return "poll", None
        action = self.actions.popleft()
        if action[0] == "paste":
            text, offset = action[1]
            if offset + 256 < len(text):
                self.actions.appendleft(("paste", (text, offset + 256)))
            return "insert", text[offset:offset + 256]
        if self.transitions and action[0] == "event":
            batch = ["batch", action[1]]
            while len(batch) < 25 and self.actions and self.actions[0][0] == "event":
                # Dê ao Windows um ciclo para iniciar o arraste antes de soltar.
                if batch[-1][:1] == ("move",) and self.actions[0][1][:1] == ("up",):
                    break
                if batch[-1][:1] in (("down",), ("up",)) and self.actions[0][1][:1] == ("vk",):
                    break
                batch.append(self.actions.popleft()[1])
            return "event", batch
        return action

    def run(self, token, *, connection=None):
        try:
            if connection is None:
                connection = socket.create_connection((self.ip, self.port), timeout=5)
            with connection as client:
                client.settimeout(5)
                ctx = context(*self.credentials, False)
                with ctx.wrap_socket(client, server_hostname=self.ip) as stream:
                    self.stream = stream
                    channel = video_channel(stream)
                    channel.send(1, [token])
                    sample, count, total = time.monotonic(), 0, 0
                    while not self.stop.is_set():
                        fields, frame = channel.receive(2)
                        label, epoch, available, chat, w, h = fields
                        desktop, delay = False, None
                        if channel.extended:
                            available, desktop, delay = available
                            if type(desktop) is not bool or type(delay) is not int or delay < 0:
                                raise ValueError("Metadados inválidos")
                        count += int(frame is not None)
                        now = time.monotonic()
                        elapsed = now - sample
                        if elapsed >= 1:
                            rate = (channel.received - total) * 8 / elapsed / 1e6
                            self.metrics = f"{count/elapsed:.1f} FPS • {rate:.2f} Mb/s"
                            if delay is not None:
                                self.metrics += f" • ciclo {delay} ms"
                            sample, count, total = now, 0, channel.received
                        state = State(label)
                        if (type(epoch) is not str or len(epoch) != 32 or type(available) is not bool
                                or (frame and state not in (State.VIEW, State.CONTROL))
                                or (not frame and (w or h))):
                            raise ValueError("Imagem fora da sessão")
                        with self.guard:
                            if epoch != self.epoch or not frame:
                                self.actions.clear()
                            self.epoch, self.state = epoch, state
                            self.control_available = bool(frame and available)
                            self.desktop_control = desktop
                            self.transitions = channel.transitions
                            action = self._next_action()
                        if frame:
                            self.sink.show(channel.rx, frame)
                            if valid_text(chat, 1024):
                                self.received_chat(chat)
                        else:
                            self.sink.clear()
                        message = self.take_chat() if frame else None
                        if channel.files:
                            self.files.activate(epoch if frame else None)
                            self.files.incoming(*channel.receive(4))
                        channel.send(3, [epoch, *action, message if frame else None])
                        if channel.files:
                            channel.send(4, *self.files.outgoing())
        finally:
            self.close()
            self.state = State.END
            self.discard_input()
            self.sink.clear()
