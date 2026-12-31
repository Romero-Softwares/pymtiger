"""Janela nativa de assistência supervisionada."""
from contextlib import nullcontext
from ipaddress import IPv4Address
import sys
import threading
import time

from ..icons import Icon
from ..native_ui import Window
from ..ui import Action, App, Column, Field, Label, Page, Row
from .session import State, Unavailable
from .transport import RemoteHost
from .windows import DesktopInput, desktop, filtered_scale, video_dib


_CURSOR = Icon(((4, 3), (20, 11), (13, 13), (17, 20), (14, 22),
                (10, 15), (5, 20), (4, 3)))


def video_surface():
    from pymtiger.win32_ui import Surface, I, gdi, c

    class VideoSurface(Surface):
        def remote_video(self, x, y, width, height, sw, sh, pixels):
            # DIB de cima para baixo. A escala fica a cargo do GDI da PyMTiger.
            source = (I * 10)(40, sw, -sh, (24 << 16) | 1)
            with filtered_scale(self.dc) if width < sw or height < sh else nullcontext():
                if gdi.StretchDIBits(self.dc, x, y, width, height, 0, 0, sw, sh,
                                     pixels, source, 0, 0xCC0020) == -1:
                    raise c.WinError()
    return VideoSurface


class BorderedWindow(Window):
    def draw_border(self):
        w, h = self.width, self.height
        for rect in ((0, 0, w, 2), (0, h-2, w, 2), (0, 0, 2, h), (w-2, 0, 2, h)):
            self.frame.rect(*rect, "#2865aa")


class RemoteWindow(BorderedWindow):
    """Visualizador ou anfitrião com controles integrados e autorização local."""
    bar_height = 34
    frame_ms = 33
    refining = True
    width, height = 900, 720

    def __init__(self, endpoint, peer, scope='Remote', remote=None, pad=None, *, code=None):
        if remote is None and isinstance(endpoint, RemoteHost):
            remote = endpoint.session
        self.code = code
        self.endpoint, self.remote, self.pad = endpoint, remote, pad
        self.host = remote is not None
        self.return_on_disconnect = False
        self.worker = self.last = self.video = None
        self.paste_point = None
        self.typing = False
        self.remote_buttons = set()
        self.request_epoch = None
        self.request_until = 0
        self.request_error = ""
        self.error = ""
        self.state = State.IDLE
        self.pending = False
        self.screen = None
        self.details = False
        self.seen_chat = ""
        self.offset = 0
        self.system = self.host and isinstance(remote.backend, DesktopInput)
        if not self.host and sys.platform == "win32":
            self.surface_factory = video_surface()
        profile = "Supervisionado" if self.host else "Supervisão"
        title = ("Código da sessão • " + code
                 if code else "SHA-256 do visualizador • " + peer)
        items = [Label(title), Label(lambda s: self.status)]
        active = lambda s: self.state in (State.VIEW, State.CONTROL)
        if self.host:
            waiting = lambda s: self.state == State.WAIT
            items.extend([
                *([] if code else [Field("invite", "Convite único • selecione e copie com Ctrl+C")]),
                Row(self.button("Compartilhar", remote.approve, waiting),
                    self.button("Recusar", remote.close, waiting),
                    self.button("Pausar", remote.pause, active),
                    self.button("Retomar", remote.resume, lambda s: self.state == State.PAUSE)),
            ])
            if pad or self.system:
                items.extend([
                    Row(self.button("Autorizar mouse e teclado" if self.system else "Autorizar editor",
                                    self.authorize_control, lambda s: self.pending),
                        self.button("Negar / revogar", remote.revoke,
                                    lambda s: self.pending or self.state == State.CONTROL)),
                    Label(lambda s: "Editor descartável • " + pad.text[-80:].replace("\n", " ↵ ")
                          if pad else "Ao autorizar, a janela minimiza. Restaure pela barra de tarefas para revogar."),
                ])
        else:
            items.extend([
                Row(*([] if code else [
                    Field("invite", "Convite do Supervisionado", enabled=lambda s: self.worker is None),
                    Action("Conectar", self.connect, enabled=lambda s: self.worker is None)]),
                    self.button("Solicitar controle", self.request_control, lambda s: self.can_request()),
                    self.button("Recolher painel", self.toggle_details,
                                lambda s: active(s) and endpoint.sink.frame is not None)),
                Label(lambda s: self.control_hint() + "   " + endpoint.metrics),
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
        self.files = getattr(endpoint, "files", None)
        self.drop_error = ""
        if self.files:
            controls = [Label(lambda s: self.file_hint())]
            if not self.files.auto_receive:
                controls.append(self.button("Confirmar", self.files.accept,
                                            lambda s: self.files.phase == "pending"))
            controls.append(self.button("Cancelar", self.files.cancel, lambda s: bool(self.files.phase)))
            items.append(Row(*controls, weights=(5,) + (1,) * (len(controls) - 1)))
        page = Page(f"{scope}   •   TLS   •   {endpoint.ip}:{endpoint.port}", layout=Column(*items, gap=6))
        super().__init__(App("PyMTiger Remote • " + profile, page, hover_ms=0))

    def toggle_details(self):
        self.details = not self.details
        self.scroll = 0
        self.set_focus(None)

    def draw_toolbar(self):
        # Reutiliza as ações da página para manter foco, teclado e permissões.
        self.frame.commands.clear()
        self.boxes.clear()
        self.scroll = self.limit = 0
        self.text_drag = self.scroll_grab = None
        self.popup = self.search = self.palette = None
        self.frame.rect(0, 0, self.width, self.height, "#101820")
        narrow = self.width < 400
        top = 68 if narrow else 44
        self.frame.rect(0, 0, self.width, top, "#152840")
        status = self.status
        if self.state == State.CONTROL:
            status = "Controle ativo" if self.endpoint.desktop_control else "Editor ativo"
        elif self.endpoint.control_available and not self.can_request():
            status = "Aguardando autorização"
        status = self.session.message or status
        if self.files and (self.files.status or self.drop_error):
            status = self.file_hint()
        elif self.can_request() and self.request_error:
            status = self.request_error
        buttons = []
        if self.can_request():
            buttons.append(("Solicitar controle", _CURSOR))
        pending = self.files and self.files.phase == "pending"
        unread = getattr(self.endpoint, "chat", "") != self.seen_chat
        buttons.append(("Recolher painel", "file" if pending else "chat"))
        if sys.platform == "win32":
            buttons.append(("Tela cheia", "expand"))
        buttons.append(("Encerrar (Esc)", "close"))
        width = max(1, min(36, (self.width-10)//len(buttons)-6))
        left = self.width - 2 - (width+6)*len(buttons)
        room = self.width if narrow else left
        self.frame.text(12, 19 if narrow else 27, self.fit(status, max(1, room-20), 14), "#ffffff", 14)
        keys = {a.label: ("a", i) for i, a in enumerate(self.session.page.actions)}
        y = top-38
        for index, (label, _) in enumerate(buttons):
            self.boxes[keys[label]] = left + index*(width+6), y, width, 32
        # A página base calcula o hover com as posições do painel expandido.
        self.hover = self.hit_test(*self.mouse_position) if self.mouse_position else None
        for label, icon in buttons:
            key = keys[label]
            left = self.boxes[key][0]
            normal, hover, pressed = (("#972e43", "#db354f", "#721e32") if icon == "close"
                                      else ("#274360", "#2375cc", "#164d90"))
            color = pressed if key == self.pressed else hover if key == self.hover else normal
            if key == self.focus:
                self.frame.rect(left-2, y-2, width+4, 36, "#9ddaff", 10)
            self.frame.rect(left, y, width, 32, color, 8)
            size = min(22, width)
            self.frame.icon(left+(width-size)//2, y+(32-size)//2, icon, "#ffffff", size)
            if icon in ("file", "chat") and (pending or unread):
                self.frame.circle(left+width-4, y+4, 5, color)
                self.frame.circle(left+width-4, y+4, 4, "#ffbe46" if pending else "#45efc1")
        if self.focus not in self.boxes:
            self.set_focus(None)
        if self.pressed not in self.boxes:
            self.pressed = None
        return top

    def file_hint(self):
        if self.files.phase:
            return self.files.status
        if not self.files.epoch:
            return "Arquivos indisponíveis • requer sessão ativa e ambos os PCs atualizados"
        return self.drop_error or self.files.status or "Arraste arquivos ou pastas ou use Ctrl+V"

    def drop_at(self, paths, point):
        if self.host or self.files.phase == "pending":
            return self.drop_files(paths)
        if self.state != State.CONTROL:
            self.drop_error = "Solicite controle para soltar na tela remota"
            self.refresh()
            return
        if self.screen and point and self.source_size:
            a, b, width, height = self.screen
            x, y = point
            if a <= x < a + width and b <= y < b + height:
                sw, sh = self.source_size
                return self.drop_files(paths, drop=((x-a)*sw//width, (y-b)*sh//height))
        self.drop_error = "Solte sobre a imagem do computador remoto"
        self.refresh()

    def drop_files(self, paths, *, drop=None):
        self.drop_error = ""
        try:
            self.files.drop_files(paths, drop=drop)
        except (ValueError, BufferError) as exc:
            self.drop_error = str(exc)
        except OSError:
            self.drop_error = "Falha ao acessar arquivo"
        self.refresh()

    def remote_paste(self, hwnd, repeat=False):
        if not self.files or self.state not in (State.CONTROL, State.VIEW):
            return False
        if repeat:
            return True
        try:
            point = self.paste_point if self.typing and self.live_input() else None
            if not self.endpoint.paste_clipboard(hwnd, drop=point, allow_text=self.typing):
                return False
            self.drop_error = ""
        except (BufferError, PermissionError, ValueError) as exc:
            self.drop_error = str(exc)
        except OSError:
            self.drop_error = "Não foi possível ler a área de transferência"
        self.refresh()
        return True

    def authorize_control(self):
        self.remote.decide_control(True)
        if self.system:
            self.window_command = "minimize"

    def can_request(self):
        return (self.state == State.VIEW and self.endpoint.control_available
                and (self.request_epoch != self.endpoint.epoch or time.monotonic() >= self.request_until))

    def request_control(self):
        if not self.can_request():
            return
        epoch = self.endpoint.epoch
        try:
            self.endpoint.submit()
        except (PermissionError, BufferError) as exc:
            self.request_error = str(exc)
            return
        self.request_error = ""
        self.request_epoch = epoch
        self.request_until = time.monotonic() + 30

    def control_hint(self):
        ep = self.endpoint
        if self.state == State.CONTROL:
            return ("Mouse e teclado autorizados • clique na imagem" if ep.desktop_control
                    else "Somente editor • clique na imagem para digitar")
        if self.state != State.VIEW or not ep.control_available:
            return "Somente visualização • mouse e teclado desativados"
        if not self.can_request():
            return "Aguardando autorização no outro PC"
        return self.request_error or ("Visualização • solicite mouse e teclado" if ep.desktop_control
                                      else "Visualização • disponível apenas o editor")

    def history_step(self, step):
        self.offset = max(0, min(self.offset + step, len(self.endpoint.history)-1))

    def history_line(self):
        log = self.endpoint.history
        if not log:
            return "Histórico vazio"
        return f"{len(log)-self.offset}/{len(log)}  " + log[-1-self.offset].replace("\n", " ↵ ")

    def fullscreen(self):
        from pymtiger.win32_ui import P, I, bind, user, w
        local = IPv4Address(self.endpoint.ip).is_loopback
        affinity = bind(user, "SetWindowDisplayAffinity", I, P, w.DWORD)
        if self.full:
            self.release_controls()
        elif local:
            # Em loopback o monitor também contém o próprio visualizador.
            if sys.getwindowsversion().build < 19041 or not affinity(self._hwnd, 0x11):
                raise RuntimeError("O Windows não conseguiu excluir a Supervisão da captura local.")
        try:
            super().fullscreen()
        finally:
            if local and not self.full and not affinity(self._hwnd, 0):
                self.error = "A janela continua excluída da captura"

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

    def start(self, *args, **kwargs):
        def network():
            try:
                self.endpoint.run(*args, **kwargs)
            except Exception as exc:
                self.error = str(exc) if isinstance(exc, Unavailable) else type(exc).__name__
            finally:
                self.endpoint.close()
        self.worker = threading.Thread(target=network, name="RemoteTLS")
        self.worker.start()

    def close(self):
        self.return_on_disconnect = False
        self.endpoint.close()
        self.window_command = "finish" if getattr(self, "tray", None) else "close"

    def release_controls(self):
        self.remote_buttons.clear()
        if self.typing:
            self.typing = False
            self.endpoint.discard_input()

    def live_input(self):
        return (not self.host and self.state == State.CONTROL and self.screen
                and not self.endpoint.stop.is_set() and self.endpoint.state == State.CONTROL
                and self.endpoint.control_available
                and self.source_size and self.endpoint.desktop_control
                and getattr(self.endpoint, "transitions", False))

    def remote_pointer(self, x, y, kind, value=None):
        if not self.live_input():
            return False
        a, b, w, h = self.screen
        if not self.remote_buttons and not (a <= x < a+w and b <= y < b+h):
            return False
        sw, sh = self.source_size
        point = (max(0, min(sw-1, int((x-a)*sw/w))),
                 max(0, min(sh-1, int((y-b)*sh/h))))
        if kind == "move":
            if self.hover is not None:
                self.mouse_leave()
            self.forward(kind, *point)
            return True
        if kind == "down":
            self.set_focus(None)
            self.typing = True
            self.paste_point = point
            self.remote_buttons.add(value)
        elif kind == "up":
            if value not in self.remote_buttons:
                return False
            self.remote_buttons.remove(value)
        self.forward(kind, value, *point)
        return True

    def forward(self, *event):
        try:
            self.endpoint.event(*event)
        except PermissionError:
            # A autorização pode ter mudado entre o evento nativo e a fila.
            self.release_controls()
        except BufferError as exc:
            self.session.message = str(exc)

    def context_menu(self, x, y):
        if self.screen and self.state == State.CONTROL and self.endpoint.desktop_control:
            return self.pointer(x, y, None, True, "right")
        super().context_menu(x, y)

    def pointer(self, x, y, size, down, button="left"):
        if self.full and y < self.bar_height:
            if down and button == "left" and x >= self.width - 180:
                self.fullscreen()
            elif down and button == "left" and self.width - 360 <= x < self.width - 180:
                self.request_control()
                self.refresh()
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
            if self.state in (State.VIEW, State.CONTROL):
                callback = getattr(self, "on_connected", None)
                if callback:
                    self.on_connected = None
                    callback()
        if ep.stop.is_set():
            self.state, self.pending = State.END, False
            if self.return_on_disconnect:
                self.window_command = "finish" if getattr(self, "tray", None) else "close"
        if self.state != State.CONTROL:
            self.release_controls()
        self.status = "Aguardando conexão" if self.state == State.IDLE else self.state.value
        if self.state == State.WAIT:
            self.status = ("Confira o código e clique em Compartilhar para liberar a tela."
                           if self.host else "Aguarde o outro PC clicar em Compartilhar.")
        if self.pending:
            self.status += " • Pedido de " + ("mouse e teclado do Windows" if self.system else "controle do editor")
        if self.error:
            self.status += " • " + self.error
        fields = self.session.values
        secret = fields.get("invite", "")
        if self.host and not self.code:
            fields["invite"] = ep.invite.secret if self.state == State.IDLE else ""
        elif not self.code:
            fields["invite"] = "•" * len(secret)
        position = self.mouse_position
        if not self.host and not self.full and not self.details and ep.sink.frame is not None:
            # Evita um segundo refresh por hover em controles ocultos.
            self.mouse_position = self.hover = None
        try:
            super().refresh(reuse=reuse)
        finally:
            self.mouse_position = position
            if not self.host and not self.code:
                fields["invite"] = secret
        self.shimmer = self.state != State.END
        if not self.host:
            self.draw_video(ep.sink.frame if self.state in (State.VIEW, State.CONTROL) else None)
        if not self.full:
            self.draw_border()

    def draw_video(self, frame):
        self.screen = None
        self.source_size = (frame.width, frame.height) if frame else None
        if self.full:
            self.clear_frame()
            self.frame.rect(0, 0, self.width, self.height, "#101820")
            top = self.bar_height
            status = self.status if frame is None else self.control_hint()
            if self.files and (self.files.status or self.drop_error):
                status = self.file_hint()
                if self.files.phase == "pending":
                    status = "Saia da tela cheia para confirmar • " + status
            if frame and self.width >= 1000:
                status += "   " + self.endpoint.metrics
            self.frame.text(12, 22, status, "#ffffff", 14)
            if frame and self.can_request():
                self.frame.rect(self.width-360, 0, 180, top, "#1851a0")
                self.frame.text(self.width-270, 22, "Solicitar controle", "#ffffff", 14, "middle")
            self.frame.rect(self.width-180, 0, 180, top, "#006653")
            shortcut = "Shift+Esc" if self.typing and self.live_input() else "Esc"
            self.frame.text(self.width-90, 22, f"Sair da tela cheia ({shortcut})", "#ffffff", 14, "middle")
        if frame is None:
            self.last = self.video = None
            return
        compact = not self.full and not self.details
        if compact:
            top = self.draw_toolbar()
        elif not self.full:
            self.seen_chat = getattr(self.endpoint, "chat", "")
            top = max(y+h for x, y, w, h in self.boxes.values()) + 46
        if top >= self.height - 10 or self.width <= 40:
            return
        margin = 0 if self.full else 4 if compact else 20
        bottom = 0 if self.full else 4 if compact else 10
        scale = min((self.width-2*margin)/frame.width, (self.height-top-bottom)/frame.height)
        w, h = max(1, round(frame.width*scale)), max(1, round(frame.height*scale))
        x = (self.width-w)//2
        if self.full or compact:
            top += (self.height-top-bottom-h)//2
        self.screen = x, top, w, h
        if not self.full:
            self.frame.rect(x-3, top-3, w+6, h+6, "#00876a" if self.typing else "#152840")
        if sys.platform == "win32":
            if frame is not self.last:
                self.video = video_dib(frame, self.last, self.video)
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
