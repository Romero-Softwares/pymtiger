"""Assistência de laboratório. Execute com python -m exemplos.remote.assistencia."""
import argparse
import hashlib
from ipaddress import IPv4Address
from pathlib import Path
import ssl
import sys
import threading
from pymtiger.native_ui import Window, show_window

from pymtiger.remote import RemoteHost, RemoteViewer, RemoteSession, State, Synthetic, Unavailable
from pymtiger.remote.windows import DesktopInput, Monitor, monitors, desktop
from pymtiger.ui import Action, App, Column, Field, Label, Page, Row
from .local import Pad


def fingerprint(path):
    der = ssl.PEM_cert_to_DER_cert(path.read_text("ascii"))
    return hashlib.sha256(der).hexdigest()


def video_surface():
    from pymtiger.win32_ui import Surface, I, gdi, c

    class VideoSurface(Surface):
        def remote_video(self, x, y, width, height, sw, sh, pixels):
            # DIB de cima para baixo. A escala fica a cargo do GDI da PyMTiger.
            source = (I * 10)(40, sw, -sh, (32 << 16) | 1)
            if gdi.StretchDIBits(self.dc, x, y, width, height, 0, 0, sw, sh,
                                 pixels, source, 0, 0xCC0020) == -1:
                raise c.WinError()
    return VideoSurface


class Sessao(Window):
    bar_height = 34
    frame_ms = 50
    refining = True
    width, height = 900, 720

    def __init__(self, endpoint, peer, scope, remote=None, pad=None):
        self.endpoint, self.remote, self.pad = endpoint, remote, pad
        self.host = remote is not None
        self.worker = self.last = self.video = None
        self.typing = False
        self.error = ""
        self.state = State.IDLE
        self.pending = False
        self.screen = None
        self.full = None
        self.offset = 0
        self.system = self.host and isinstance(remote.backend, DesktopInput)
        if not self.host and sys.platform == "win32":
            self.surface_factory = video_surface()
        profile = "Supervisionado" if self.host else "Supervisão"
        items = [Label("SHA-256 do visualizador • " + peer), Label(lambda s: self.status)]
        active = lambda s: self.state in (State.VIEW, State.CONTROL)
        if self.host:
            waiting = lambda s: self.state == State.WAIT
            items.extend([
                Field("invite", "Convite único • selecione e copie com Ctrl+C"),
                Row(self.button("Compartilhar", remote.approve, waiting),
                    self.button("Recusar", remote.close, waiting),
                    self.button("Pausar", remote.pause, active),
                    self.button("Retomar", remote.resume, lambda s: self.state == State.PAUSE)),
            ])
            if pad or self.system:
                items.extend([
                    Row(self.button("Autorizar mouse e teclado" if self.system else "Autorizar editor",
                                    lambda: remote.decide_control(True), lambda s: self.pending),
                        self.button("Negar / revogar", remote.revoke,
                                    lambda s: self.pending or self.state == State.CONTROL)),
                    Label(lambda s: "Editor descartável • " + pad.text[-80:].replace("\n", " ↵ ")
                          if pad else "Controle do Windows • Esc encerra esta sessão"),
                ])
        else:
            items.extend([
                Row(Field("invite", "Convite do Supervisionado", enabled=lambda s: self.worker is None),
                    Action("Conectar", self.connect, enabled=lambda s: self.worker is None),
                    self.button("Solicitar controle", endpoint.submit,
                                lambda s: self.state == State.VIEW and endpoint.control_available)),
                Label(lambda s: ("Mouse e teclado • clique na janela de destino" if endpoint.desktop_control
                      else "Editor descartável • clique na imagem para digitar" if endpoint.control_available
                      else "Somente visualização") + "   " + endpoint.metrics),
            ])
        items.extend([
            Row(Label(lambda s: self.history_line()),
                self.button("Anterior", lambda: self.history_step(1), lambda s: self.offset+1 < len(endpoint.history)),
                self.button("Próxima", lambda: self.history_step(-1), lambda s: self.offset > 0),
                *([self.button("Tela cheia", self.fullscreen, active)] if not self.host and sys.platform == "win32" else []),
                weights=(5, 1, 1, 1) if not self.host and sys.platform == "win32" else (5, 1, 1)),
            Row(Field("chat", "Chat • Enter para enviar", enabled=active, remember=True),
                Action("Enviar", self.send, enabled=active),
                self.button("Encerrar (Esc)", self.close, lambda s: True), weights=(5, 1, 1)),
        ])
        page = Page(f"{scope}   •   TLS   •   {endpoint.ip}:{endpoint.port}", layout=Column(*items, gap=6))
        super().__init__(App("PyMTiger Remote • " + profile, page, hover_ms=0))

    def history_step(self, step):
        self.offset = max(0, min(self.offset + step, len(self.endpoint.history)-1))

    def history_line(self):
        log = self.endpoint.history
        if not log:
            return "Histórico vazio"
        return f"{len(log)-self.offset}/{len(log)}  " + log[-1-self.offset].replace("\n", " ↵ ")

    def fullscreen(self):
        from pymtiger.win32_ui import P, I, bind, c, user, w
        style = bind(user, "SetWindowLongW", I, P, I, I)
        local = IPv4Address(self.endpoint.ip).is_loopback
        affinity = bind(user, "SetWindowDisplayAffinity", I, P, w.DWORD)
        if self.full:
            hwnd, original, rect = self.full
            self.release_controls()
            self.full = None
            style(hwnd, -16, original)
            x, y, r, b = rect.left, rect.top, rect.right, rect.bottom
            if local and not affinity(hwnd, 0):
                self.error = "A janela continua excluída da captura"
        else:
            hwnd = bind(user, "GetActiveWindow", P)()
            rect = w.RECT()
            if not hwnd or not bind(user, "GetWindowRect", I, P, P)(hwnd, c.byref(rect)):
                return
            handle = bind(user, "MonitorFromWindow", P, P, I)(hwnd, 2)
            _, x, y, r, b = next(m for m in monitors() if m[0] == handle)
            original = bind(user, "GetWindowLongW", I, P, I)(hwnd, -16)
            # Em loopback o monitor também contém o próprio visualizador.
            if local and (sys.getwindowsversion().build < 19041 or not affinity(hwnd, 0x11)):
                raise RuntimeError("O Windows não conseguiu excluir a Supervisão da captura local.")
            self.full = hwnd, original, rect
            style(hwnd, -16, original & ~0x00CF0000)
        user.SetWindowPos(hwnd, None, x, y, r-x, b-y, 0x34)
        self.refresh()

    def button(self, title, action, enabled):
        def invoke(state, fields):
            state["chat"] = fields["chat"]
            try:
                action()
            except (PermissionError, BufferError, RuntimeError) as exc:
                raise ValueError(str(exc)) from exc
        return Action(title, invoke, enabled=enabled)

    def send(self, state, fields):
        try:
            self.endpoint.send_chat(fields["chat"])
            self.offset = 0
        except BufferError as exc:
            raise ValueError(str(exc)) from exc
        state["chat"] = ""

    def connect(self, state, fields):
        if not fields["invite"]:
            raise ValueError("Cole o convite antes de conectar.")
        self.start(fields["invite"])

    def start(self, *args):
        def network():
            try:
                self.endpoint.run(*args)
            except Exception as exc:
                self.error = str(exc) if isinstance(exc, Unavailable) else type(exc).__name__
            finally:
                self.endpoint.close()
        self.worker = threading.Thread(target=network, name="RemoteTLS")
        self.worker.start()

    def close(self):
        self.endpoint.close()
        self.window_command = "close"

    def release_controls(self):
        if self.typing:
            self.typing = False
            self.endpoint.discard_input()

    def forward(self, *event):
        try:
            self.endpoint.event(*event)
        except (PermissionError, BufferError) as exc:
            self.session.message = str(exc)

    def context_menu(self, x, y):
        if self.screen and self.state == State.CONTROL and self.endpoint.desktop_control:
            return self.pointer(x, y, None, True, "right")
        if not self.full:
            super().context_menu(x, y)

    def pointer(self, x, y, size, down, button="left"):
        if self.full and y < self.bar_height:
            if down and button == "left" and x >= self.width - 180:
                self.fullscreen()
            return
        if down:
            if self.screen and self.state == State.CONTROL:
                a, b, w, h = self.screen
                if a <= x < a+w and b <= y < b+h:
                    self.set_focus(None)
                    self.typing = True
                    if self.endpoint.desktop_control and self.source_size:
                        sw, sh = self.source_size
                        self.forward(button, int((x-a)*sw/w), int((y-b)*sh/h))
                    self.refresh()
                    return
            self.release_controls()
        if not self.full:
            super().pointer(x, y, size, down)

    def key(self, name, shift=False):
        if name == "Escape":
            if self.full:
                self.fullscreen()
                return
            self.close()
            return
        if self.full and not self.typing:
            return
        if self.typing:
            if name == "Tab":
                self.release_controls()
                return
            elif self.endpoint.desktop_control and name in DesktopInput.keys:
                self.forward("key", name)
                return
            elif self.state == State.CONTROL and (name == "Return" or len(name) == 1):
                try:
                    self.endpoint.submit("\n" if name == "Return" else name)
                    self.session.message = ""
                except (PermissionError, BufferError, ValueError) as exc:
                    self.session.message = str(exc)
                return
            else:
                return
        if name == "Return" and self.focus and self.focus[0] == "f":
            key = self.session.page.fields[self.focus[1]].key
            if key == "chat" or not self.host:
                label = "Enviar" if key == "chat" else "Conectar"
                index = next(i for i, a in enumerate(self.session.page.actions) if a.label == label)
                if self.enabled(("a", index)):
                    self.activate("a", index)
                    self.refresh()
            return
        super().key(name, shift)

    def refresh(self, *, reuse=False):
        ep = self.endpoint
        if sys.platform == "win32" and self.worker and not ep.stop.is_set():
            try:
                with desktop():
                    pass
            except Unavailable:
                ep.close()
        if self.host:
            self.state, _, self.pending = self.remote.status()
        else:
            self.state = ep.state
        if ep.stop.is_set():
            self.state, self.pending = State.END, False
        if self.state != State.CONTROL:
            self.release_controls()
        self.status = "Aguardando conexão" if self.state == State.IDLE else self.state.value
        if self.pending:
            self.status += " • Pedido de " + ("mouse e teclado do Windows" if self.system else "controle do editor")
        if self.error:
            self.status += " • " + self.error
        fields = self.session.values
        secret = fields["invite"]
        if self.host:
            fields["invite"] = ep.invite.secret if self.state == State.IDLE else ""
        else:
            fields["invite"] = "•" * len(secret)
        try:
            super().refresh(reuse=reuse)
        finally:
            if not self.host:
                fields["invite"] = secret
        self.shimmer = self.state != State.END
        if not self.host:
            self.draw_video(ep.sink.frame if self.state in (State.VIEW, State.CONTROL) else None)

    def draw_video(self, frame):
        self.screen = None
        self.source_size = (frame.width, frame.height) if frame else None
        if self.full:
            self.frame.commands.clear()
            self.frame.rect(0, 0, self.width, self.height, "#101820")
            top = self.bar_height
            status = self.status if frame is None else self.endpoint.metrics
            self.frame.text(12, 22, status, "#ffffff", 14)
            self.frame.rect(self.width-180, 0, 180, top, "#006653")
            self.frame.text(self.width-90, 22, "Sair da tela cheia (Esc)", "#ffffff", 14, "middle")
        if frame is None:
            self.last = self.video = None
            return
        if not self.full:
            top = max(y+h for x, y, w, h in self.boxes.values()) + 46
        if top >= self.height - 10 or self.width <= 40:
            return
        scale = (min(self.width/frame.width, (self.height-top)/frame.height) if self.full else
                 min((self.width-40)/frame.width, (self.height-top-10)/frame.height))
        w, h = max(1, round(frame.width*scale)), max(1, round(frame.height*scale))
        x = (self.width-w)//2
        if self.full:
            top += (self.height-top-h)//2
        self.screen = x, top, w, h
        if not self.full:
            self.frame.rect(x-3, top-3, w+6, h+6, "#00876a" if self.typing else "#152840")
        if sys.platform == "win32":
            if frame is not self.last:
                pixels = bytearray(frame.width*frame.height*4)
                for i in range(3):
                    pixels[i::4] = frame.rgb[2-i::3]
                self.video = bytes(pixels)
                self.last = frame
            self.frame.add("remote_video", x, top, w, h, frame.width, frame.height, self.video)
        else:
            # Prévia portátil em blocos nos backends sem a superfície Win32.
            from itertools import groupby
            cols = min(w, frame.width, 160)
            rows = min(160, max(1, round(cols*h/w)))
            for j in range(rows):
                offset = 3 * (j * frame.height // rows) * frame.width
                starts = (offset + 3*(i*frame.width//cols) for i in range(cols))
                left = 0
                for rgb, run in groupby(frame.rgb[k:k+3] for k in starts):
                    right = left + sum(1 for _ in run)
                    self.frame.rect(x+w*left/cols, top+h*j/rows, w*(right-left)/cols,
                                    h/rows, "#" + rgb.hex())
                    left = right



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
        session = RemoteSession(capture, DesktopInput(capture) if args.control else pad)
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
