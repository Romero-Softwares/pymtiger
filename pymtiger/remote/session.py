"""Sessão de um único par. Só o anfitrião chama as decisões locais."""
from dataclasses import dataclass
from enum import Enum
from threading import RLock
from time import monotonic
from typing import Protocol
import secrets


class Unavailable(RuntimeError):
    """Plataforma ou fonte indisponível."""


class InputRejected(Unavailable):
    """O Windows recusou a entrada em uma área de trabalho já verificada."""


class InputNotSent(InputRejected):
    """Nenhum evento da chamada foi aplicado pelo Windows."""


class State(str, Enum):
    IDLE = "Inativo"
    WAIT = "Aguardando aprovação"
    VIEW = "Visualização"
    CONTROL = "Controle autorizado"
    PAUSE = "Pausado"
    END = "Encerrado"


@dataclass(frozen=True)
class Frame:
    width: int
    height: int
    rgb: bytes

    def __post_init__(self):
        if (type(self.width) is not int or type(self.height) is not int
                or not 1 <= self.width <= 4096 or not 1 <= self.height <= 4096
                or self.width * self.height > 9_000_000
                or type(self.rgb) is not bytes or len(self.rgb) != 3*self.width*self.height):
            raise ValueError("Quadro RGB inválido")

    def drawing(self, width, height):
        """Framebuffer RGBA para CanvasWindow, sem passar pelo disco."""
        from ..drawing import Drawing, Command
        if min(width, height) < 1:
            raise ValueError("Área vazia")
        scale = min(width / self.width, height / self.height)
        w, h = max(1, round(self.width*scale)), max(1, round(self.height*scale))
        rgba = bytearray(b"\xff" * (self.width*self.height*4))
        for channel in range(3):
            rgba[channel::4] = self.rgb[channel::3]
        drawing = Drawing(w, h)
        drawing.commands.append(Command("framebuffer", (w, h, self.width, self.height, bytes(rgba))))
        return drawing


class FrameSource(Protocol):
    def capture(self) -> Frame: ...


class InputBackend(Protocol):
    def insert(self, text: str) -> None: ...
    def release(self) -> None: ...


class Synthetic:
    def __init__(self, width=320, height=180):
        self.width, self.height = width, height
        self.count = 0

    def capture(self):
        self.count += 1
        color = bytes((21, 85, self.count % 256))
        return Frame(self.width, self.height, color * (self.width*self.height))


class MemorySink:
    def __init__(self):
        self.frame = None
        self.sequence = 0

    def show(self, sequence, frame):
        if sequence <= self.sequence:
            raise ValueError("Quadro atrasado")
        self.sequence, self.frame = sequence, frame

    def clear(self):
        self.frame = None


class RemoteSession:
    def __init__(self, source: FrameSource, backend: InputBackend | None = None, *, clock=monotonic):
        self.source, self.backend = source, backend
        self.clock = clock
        self.lock = RLock()
        self.state = State.IDLE
        self.epoch = secrets.token_hex(16)
        self.peer = ""
        self.pending = False
        self.geometry = None
        self._capture_reference = None

    @classmethod
    def desktop(cls, monitor=None, *, control=True, clock=monotonic):
        """Oferece pedidos de controle no Windows. A autorização continua local."""
        from .windows import DesktopInput, Monitor, monitors

        if monitor is None:
            choices = monitors()
            if not choices:
                raise Unavailable("Nenhum monitor disponível")
            monitor = Monitor(choices[0])
        if not isinstance(monitor, Monitor):
            raise TypeError("Informe um Monitor do Windows")
        return cls(monitor, DesktopInput(monitor) if control else None, clock=clock)

    def _change(self, state):
        self._capture_reference = None
        previous = self.state
        self.state = state
        self.epoch = secrets.token_hex(16)
        self.pending = False
        if previous == State.CONTROL:
            self.backend.release()

    def status(self):
        with self.lock:
            if self.state == State.WAIT and self.clock() >= self.deadline:
                self._change(State.END)
            if self.pending and self.clock() >= self.control_deadline:
                self.pending = False
            return self.state, self.epoch, self.pending

    def request(self, peer):
        with self.lock:
            if self.state != State.IDLE or not peer:
                raise PermissionError("Sessão indisponível")
            self.peer = peer
            self.deadline = self.clock() + 60
            self._change(State.WAIT)

    def approve(self):
        with self.lock:
            if self.status()[0] != State.WAIT:
                raise PermissionError("Sem solicitação válida")
            self._change(State.VIEW)

    def request_control(self, epoch):
        with self.lock:
            if (self.backend is not None and self.state == State.VIEW
                    and epoch == self.epoch and not self.pending):
                self.control_deadline = self.clock() + 30
                self.pending = True

    def decide_control(self, allow):
        with self.lock:
            if not self.status()[2]:
                raise PermissionError("Sem solicitação válida")
            self._change(State.CONTROL if allow else State.VIEW)

    def _reject_input(self, error):
        # Descarte o lote e a fila antiga sem repetir cliques ou texto.
        if isinstance(error, InputNotSent):
            self.backend.release()
            if getattr(self.backend, "held", None) == {}:
                self.epoch = secrets.token_hex(16)
                return
        self._change(State.VIEW)

    def insert(self, epoch, text):
        with self.lock:
            if self.state != State.CONTROL or epoch != self.epoch:
                return False
            if not valid_text(text, 256):
                raise ValueError("Entrada inválida")
            try:
                self.backend.insert(text)
            except InputRejected as error:
                self._reject_input(error)
                return False
            return True

    def event(self, epoch, event):
        with self.lock:
            if (self.state != State.CONTROL or self.epoch != epoch
                    or not self.geometry or not getattr(self.backend, "desktop_control", False)):
                return False
            try:
                self.backend.event(event, self.geometry)
            except InputRejected as error:
                self._reject_input(error)
                return False
            return True

    def revoke(self):
        with self.lock:
            if self.state in (State.CONTROL, State.VIEW):
                self._change(State.VIEW)

    def pause(self):
        with self.lock:
            if self.state in (State.CONTROL, State.VIEW):
                self._change(State.PAUSE)

    def resume(self):
        with self.lock:
            if self.state == State.PAUSE:
                self._change(State.VIEW)

    def close(self):
        with self.lock:
            if self.state != State.END:
                self._change(State.END)

    def snapshot(self):
        with self.lock:
            state, epoch, _ = self.status()
            reference = self._capture_reference
        if state not in (State.VIEW, State.CONTROL):
            return None
        try:
            incremental = getattr(type(self.source), "capture_incremental", None)
            if incremental is None:
                frame = self.source.capture()
                reference = None
            else:
                frame, reference = incremental(self.source, reference)
        except Exception:
            self.close()
            raise
        with self.lock:
            if self.epoch != epoch:
                return None
            size = frame.width, frame.height
            if self.geometry and size != self.geometry:
                self.geometry = size
                self.pause()
                return None
            self.geometry = size
            self._capture_reference = reference
            return frame


def valid_text(value, limit):
    return (type(value) is str and 0 < len(value) <= limit
            and all(c.isprintable() or c == "\n" for c in value))
