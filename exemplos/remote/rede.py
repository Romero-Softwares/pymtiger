"""Pareamento efêmero para dois PCs na mesma rede privada."""
from contextlib import ExitStack
import hashlib
import ipaddress
from pathlib import Path
import secrets
import select
import socket
import ssl
import sys
import tempfile
import threading
import time

from pymtiger.remote.window import BorderedWindow
from pymtiger.remote.profile import RemoteProfile
from pymtiger.remote.recent import RecentDevices
from pymtiger.remote.session import Unavailable
from pymtiger.ui import Action, App, Appearance, ButtonStyle, Column, Field, Label, Page, Row, Theme
from pymtiger.remote.account import Account, AccountSession, OfferRetry
from pymtiger.remote.transport import address, read_exact
from .assistencia import (Monitor, RemoteHost, RemoteSession,
                          RemoteViewer, Sessao, monitors, show_window)
from pymtiger.remote.credentials import issue as emitir

PORT = 48631
QUERY = b"PyMTiger-LAN/1?"


def local_ips():
    try:
        ips = socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError:
        return []
    private = []
    for ip in ips:
        try:
            if not ipaddress.IPv4Address(ip).is_loopback:
                private.append(address(ip, True))
        except ValueError:
            continue
    return list(dict.fromkeys(private))


def listen(cancel, port, deadline):
    with socket.create_server(("", port)) as listener, socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
        udp.bind(("", port))
        while not cancel.is_set() and time.monotonic() < deadline:
            ready, _, _ = select.select([listener, udp], [], [], .25)
            if listener in ready:
                conn, peer = listener.accept()
                try:
                    address(peer[0], True)
                    return conn, address(conn.getsockname()[0], True)
                except ValueError:
                    conn.close()
            if udp in ready:
                try:
                    data, sender = udp.recvfrom(128)
                    address(sender[0], True)
                    if len(data) == len(QUERY) + 16 and data.startswith(QUERY):
                        udp.sendto(b"!" + data, sender)
                except (ConnectionResetError, ValueError):
                    continue
    raise TimeoutError("Confira a rede privada e o firewall nos dois PCs.")


def discover(host, cancel, target="255.255.255.255", port=PORT, *, direct=""):
    deadline = time.monotonic() + 90
    if host:
        return listen(cancel, port, deadline)
    if direct:
        ip = address(direct, True)
        end = time.monotonic() + 15
        while not cancel.is_set():
            try:
                return socket.create_connection((ip, port), timeout=2), ip
            except (ConnectionRefusedError, TimeoutError):
                if time.monotonic() >= end:
                    raise TimeoutError(f"Sem resposta de {ip}. Confira o IP e a porta TCP {port}.") from None
                cancel.wait(.3)
        raise InterruptedError("Tentativa cancelada")
    query = QUERY + secrets.token_bytes(16)
    with ExitStack() as stack:
        # A rota padrão de broadcast pode apontar para um adaptador virtual.
        sources = local_ips() if target == "255.255.255.255" else []
        sockets = []
        for source in sources + [""]:
            udp = stack.enter_context(socket.socket(socket.AF_INET, socket.SOCK_DGRAM))
            try:
                udp.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
                udp.bind((source, 0))
            except OSError:
                if source:
                    continue
                if not sockets:
                    raise
                break
            sockets.append(udp)
        next_send = 0
        while not cancel.is_set() and time.monotonic() < deadline:
            if time.monotonic() >= next_send:
                for udp in sockets.copy():
                    try:
                        udp.sendto(query, (target, port))
                    except OSError:
                        sockets.remove(udp)
                        if not sockets:
                            raise
                next_send = time.monotonic() + 1
            ready, _, _ = select.select(sockets, [], [], .25)
            for udp in ready:
                try:
                    data, sender = udp.recvfrom(128)
                    ip = address(sender[0], True)
                except (ConnectionResetError, ValueError):
                    continue
                if data == b"!" + query and sender[1] == port:
                    return socket.create_connection(sender, timeout=5), ip
    raise TimeoutError("Confira a rede privada e o firewall nos dois PCs.")


def send(stream, data):
    stream.sendall(len(data).to_bytes(2, "big") + data)


def receive(stream):
    size = int.from_bytes(read_exact(stream, 2), "big")
    if not 0 < size <= 2048:
        raise ValueError("Resposta inválida")
    return read_exact(stream, size)


def pair(conn, ip, folder, session=None, port=48630):
    # Cada lado gera a própria chave. Só certificados públicos cruzam a rede.
    host = session is not None
    role = "host" if host else "viewer"
    peer = emitir(folder, ipaddress.IPv4Address(ip))
    ca = (folder / "ca.pem").read_bytes()
    cert, key = folder / (role + ".pem"), folder / (role + ".key")
    remote_ca = folder / "peer.pem"
    conn.settimeout(5)
    if host:
        send(conn, ca)
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(cert, key)
    else:
        ca = receive(conn)
        remote_ca.write_bytes(ca)
        ctx = ssl.create_default_context(cafile=remote_ca)
    # A confiança inicial é confirmada visualmente antes de liberar a imagem.
    with ctx.wrap_socket(conn, server_side=host, server_hostname=None if host else ip) as tls:
        if host:
            remote_ca.write_bytes(receive(tls))
            peer = read_exact(tls, 32).hex()
        else:
            send(tls, (folder / "ca.pem").read_bytes())
            tls.sendall(bytes.fromhex(peer))
        digest = hashlib.sha256(ca + bytes.fromhex(peer)).hexdigest().upper()
        code = " ".join(digest[i:i+4] for i in (0, 4, 8))
        args = remote_ca, cert, key
        options = dict(ip=ip, lan=True, port=port)
        if host:
            endpoint = RemoteHost(session, peer, *args, **options)
            view = Sessao(endpoint, peer, "Supervisionado", session, code=code)
            view.start()
            try:
                if not endpoint.ready.wait(4):
                    raise RuntimeError("Não foi possível iniciar a sessão TCP.")
                send(tls, endpoint.invite.secret.encode("ascii"))
            except Exception:
                endpoint.close()
                view.worker.join(6)
                raise
        else:
            endpoint = RemoteViewer(*args, **options)
            view = Sessao(endpoint, peer, "Supervisor", code=code)
            view.start(receive(tls).decode("ascii"))
        return view


class Seletor(BorderedWindow):
    password_fields = ("password",)
    width = 800
    height = 650
    frame_ms = 100
    refining = True

    def __init__(self, folder, *, account_first=False, profile=None):
        self.profile = profile
        self.saved = False
        self.offering = False
        self.identity = None
        self.connected_at = 0
        self.account_task = False
        self.directory = folder
        self.cancel = threading.Event()
        self.task = self.view = self.error = None
        self.account = None
        self.status = "Entre para consultar os computadores disponíveis."
        self.devices = ""
        self.codes = []
        self.recent = RecentDevices()
        self.next_check = None
        self.history_warning = ""
        self.settings = {}
        self.notice = "O IP será detectado automaticamente."
        idle = lambda state: self.task is None
        offline = lambda s: idle(s) and self.account is None and not self.saved
        online = lambda s: idle(s) and self.account is not None
        entry = Appearance(height=30, font_size=14, padding=9)
        choice = Appearance(height=30, font_size=14, width=430)
        note = Appearance(height=23, font_size=13, color="#52647a")
        section = Appearance(y=8, height=24, font_size=16, color="#183451")
        primary = ButtonStyle("#1863bf", "#1556a6", "#124887")

        def button(title, icon, callback, enabled, width=174, *, main=False):
            return Action(title, callback, enabled=enabled, icon=icon,
                          style=primary if main else None,
                          appearance=Appearance(width=width, height=32, radius=5, font_size=14))

        page = Page("Rede local", icon="network", layout=Column(
            Label("Ver outro computador", appearance=section),
            Field("target", "IPv4 do outro PC", placeholder="Deixe vazio para buscar na rede",
                  remember=True, enabled=idle, appearance=Appearance(width=310, height=30, font_size=14)),
            button("Ver tela", "eye", self.supervisor, idle, 124, main=True),
            Label("Compartilhar este computador", appearance=section),
            Field("control", "Aceitar pedidos de mouse e teclado com aprovação",
                  checkbox=True, default=False, remember=True, enabled=idle, appearance=choice),
            button("Compartilhar monitor 1", "share", self.host, idle, 216),
            Label(lambda s: self.notice, appearance=note),
            button("Cancelar", "close", self.cancel_attempt,
                   lambda s: self.task is not None and not self.cancel.is_set(), 124),
            gap=10,
        ))
        account = Page("Minha conta", icon="user", layout=Column(
            Field("server", "Servidor", default="https://merotec.online",
                  remember=True, enabled=offline, appearance=Appearance(width=270, height=30, font_size=14)),
            Row(Field("email", "E-mail", enabled=offline, remember=True, appearance=entry),
                Field("password", "Senha (mínimo de 12 caracteres)", enabled=offline, appearance=entry)),
            Row(button("Entrar", "login", self.login, offline, main=True),
                button("Criar conta", "add", self.register, offline),
                button("Sair", "logout", self.logout, lambda s: online(s) or (idle(s) and self.saved), 102),
                gap=8, min_width=119, weights=(1, 2, 1)),
            Label(lambda s: self.status, appearance=note),
            Label("Computadores da conta", appearance=section),
            Row(button("Disponibilizar este PC", "share", self.offer, online, 216),
                button("Atualizar", "refresh", self.list_devices, lambda s: online(s) or (idle(s) and self.saved), 132),
                gap=8, min_width=202, weights=(1, 4)),
            Label(lambda s: self.devices or "Nenhum computador disponível", appearance=note),
            Row(button("Próximo PC", "next", self.next_device, lambda s: online(s) and len(self.codes) > 1),
                button("Conectar", "monitor", self.join, lambda s: online(s) and bool(self.codes), main=True),
                button("Cancelar espera", "close", self.cancel_attempt, lambda s: self.task is not None),
                gap=8, min_width=156),
            Label("Últimos PCs conectados", appearance=section),
            Column(*(Label(lambda s, i=i: self.recent.line(i), appearance=note)
                     for i in range(RecentDevices.limit)), gap=1),
            gap=10,
        ))
        settings = Page("Configurações", icon="settings", layout=Column(
            Field("name", "Nome do computador", default=socket.gethostname()[:32], remember=True,
                  enabled=idle, appearance=Appearance(width=310, height=30, font_size=14)),
            Label("Acesso pela conta", appearance=section),
            Field("allow", "Permitir acesso ao monitor 1 pela mesma conta",
                  checkbox=True, remember=True, enabled=idle, appearance=choice),
            Field("direct", "Conexão direta · sem aprovação local", checkbox=True,
                  default=False, remember=True, enabled=idle, appearance=choice),
            Field("full", "Permitir controle total · mouse e teclado", checkbox=True,
                  remember=True, enabled=idle, appearance=choice),
            Label("Transmissão", appearance=section),
            Row(Field("resolution", "Resolução máxima", ("960×540", "1280×720", "1920×1080"),
                      default="1920×1080", remember=True, enabled=idle, appearance=entry),
                Field("quality", "Qualidade de cor", ("Econômica", "Equilibrada", "Original"),
                      default="Original", remember=True, enabled=idle, appearance=entry),
                Field("fps", "FPS", ("10", "20", "30"),
                      default="30", remember=True, enabled=idle, appearance=entry),
                min_width=120, weights=(3, 3, 1)),
            button("Aplicar", "check", self.apply_settings, idle, 200, main=True),
            Label(lambda s: self.settings_notice, appearance=note),
            gap=8,
        ))
        self.settings_notice = "Acesso desativado. Aplique as opções antes de disponibilizar o PC."
        pages = (account, settings, page) if account_first else (page, account, settings)
        theme = Theme(background="#f5f8fc", surface="#ffffff", ink="#182e46", muted="#52647a",
                      line="#d5dfea", accent="#1863bf", highlight="#e3efff", disabled="#edf1f6",
                      field_radius=5, field_elevation=0)
        super().__init__(App("PyMTiger Remote", *pages, hover_ms=0, sidebar=True, theme=theme))
        if profile:
            try:
                record = profile.read()
            except (OSError, ValueError):
                self.saved = True
                self.status = "Falha ao ler o login. Clique em Sair para apagá-lo."
                return
            if record:
                self.saved = True
                server, email, _ = record["login"]
                self.identity = (server, email)
                self.recent = RecentDevices(record.get("recent", ()))
                self.session.state.update(server=server, email=email)
                self.apply_settings(self.session.state, record["settings"], save=False)
                self.session.reset()
                if record.get("offering") and self.settings.get("allow") and self.settings.get("direct"):
                    self.offering = True
                    self.offer(None, None)
                else:
                    self.list_devices(None, None)

    def apply_settings(self, state, fields, *, save=True):
        if save and self.saved:
            try:
                self.profile.save(self.saved_login(), fields, self.recent.names)
            except (OSError, ValueError) as exc:
                raise ValueError("Não foi possível salvar as permissões.") from exc
        self.settings = dict(fields)
        state.update(fields)
        self.settings_notice = ("Acesso desativado." if not fields.get("allow") else
                                "Conexão direta • volta a ficar disponível após desconexão." if fields.get("direct") else
                                "Aprovação local a cada conexão.")

    def saved_login(self):
        record = self.profile.read()
        if not record or tuple(record["login"][:2]) != self.identity:
            raise ValueError("Login alterado. Entre novamente.")
        return record["login"]

    def reconnect(self):
        if self.account:
            self.account.close()
        self.account = Account(*self.saved_login())
        self.connected_at = time.monotonic()

    def background(self, action, *, authenticated=False, pairing=False, retry=None):
        if self.task:
            return
        self.account_task = True
        self.pairing = pairing
        self.error = None
        self.cancel.clear()
        self.status = "Conectando…"

        def run():
            while not self.cancel.is_set():
                try:
                    if authenticated and self.saved and (
                            not self.account or time.monotonic() - self.connected_at >= 780):
                        self.reconnect()
                    if not self.cancel.is_set():
                        action()
                    return
                except Exception as exc:
                    if self.account:
                        self.account.close()
                        self.account = None
                    if (not retry or not self.offering or isinstance(exc, PermissionError)
                            or not isinstance(exc, (OSError, EOFError, Unavailable))):
                        self.error = exc
                        return
                    if isinstance(exc, BlockingIOError):
                        retry.delay = 60

                    def waiting(delay):
                        self.status = f"Offline • nova tentativa em {delay}s • Cancelar espera para parar"
                    if not retry.wait(self.cancel, waiting):
                        return
                    self.status = "Reconectando…"
        self.task = threading.Thread(target=run)
        self.frame_ms = 100
        self.shimmer = True
        self.task.start()

    def register(self, state, fields):
        self.login(state, fields, True)

    def login(self, state, fields, register=False):
        server, email, password = (fields[k] for k in ("server", "email", "password"))
        self.session.values["password"] = ""
        self.revealed_password = None
        state["server"] = server
        state["email"] = email

        def signin():
            self.account = Account(server, email, password, register=register)
            self.connected_at = time.monotonic()
            self.identity = (server, email)
            if self.profile:
                self.profile.save((server, email, password), self.settings)
                self.saved = True
            self.update_list()
        self.background(signin)

    def logout(self, state, fields):
        if self.profile:
            try:
                self.profile.clear()
            except OSError as exc:
                raise ValueError("Não foi possível apagar o login salvo.") from exc
        self.saved = False
        self.offering = False
        self.identity = None
        self.recent = RecentDevices()
        self.next_check = None
        self.history_warning = ""
        if self.account:
            self.account.close()
        self.account = None
        self.devices = ""
        self.codes = []
        state.update(allow=False, direct=False, full=False, email="")
        self.session.values.update(email="", password="", allow=False, direct=False, full=False)
        self.settings = {}
        self.settings_notice = "Aplique as opções para permitir o acesso."
        self.status = "Conta desconectada."

    def update_list(self):
        devices = self.account.devices()
        self.codes = self.recent.update(devices, self.codes[0] if self.codes else None)
        self.next_check = None
        self.show_device()
        self.status = self.history_warning or "Conectado • " + self.settings_notice

    def remember_device(self, name):
        self.recent.remember(name)
        if self.saved and self.profile:
            try:
                self.profile.save(self.saved_login(), self.settings, self.recent.names)
                self.history_warning = ""
            except (OSError, ValueError):
                self.history_warning = "Não foi possível salvar o histórico neste PC."

    def show_device(self):
        self.devices = ""
        if self.codes:
            code, name = self.codes[0]
            self.devices = f"Destino • {name} ({code})   |   {len(self.codes)} disponível(is)"

    def next_device(self, state, fields):
        self.codes.append(self.codes.pop(0))
        self.show_device()

    def list_devices(self, state, fields):
        self.background(self.update_list, authenticated=True)

    def join(self, state, fields):
        if not self.codes:
            return
        code, name = self.codes[0]

        def start():
            self.view = self.account.connect(self.directory / secrets.token_hex(8), code)
            self.view.on_connected = lambda: self.remember_device(name)
        self.background(start, authenticated=True, pairing=True)

    def set_offering(self, enabled):
        if self.offering == enabled:
            return
        if self.profile and self.saved:
            self.profile.save(self.saved_login(), self.settings, self.recent.names, offering=enabled)
        self.offering = enabled

    def offer(self, state, fields):
        if self.task:
            return
        options = self.settings
        if not options.get("allow"):
            raise ValueError("Em Configurações, permita o acesso e clique em Aplicar.")
        self.set_offering(bool(self.saved and options.get("direct")))
        retry = OfferRetry() if self.offering else None

        def start():
            screens = monitors()
            if not screens:
                raise Unavailable("Nenhum monitor disponível.")
            monitor = Monitor(screens[0])
            monitor.max_size = tuple(map(int, options["resolution"].split("×")))
            monitor.set_color_depth({"Econômica": 4, "Equilibrada": 6, "Original": 8}[options["quality"]])
            session = AccountSession.desktop(monitor, control=options["full"])
            session.supervised = not options.get("direct", False)
            if retry:
                session.on_availability = self.set_offering

            def ready(code):
                if retry:
                    retry.ready()
                self.status = f"Disponível • {code} • " + ("supervisionado" if session.supervised
                                                        else "direto • Cancelar espera para parar")
            self.view = self.account.share(self.directory / secrets.token_hex(8),
                                           options["name"], session, ready, int(options["fps"]))
            self.view.return_on_disconnect = self.saved and not session.supervised
        self.background(start, authenticated=True, pairing=True, retry=retry)

    def supervisor(self, state, fields):
        target = fields["target"]
        if target:
            try:
                address(target, True)
            except ValueError:
                raise ValueError("Informe um IPv4 privado ou deixe o campo vazio.") from None
        state.update(fields)
        self.start(False, False, target)

    def host(self, state, fields):
        state.update(fields)
        self.start(True, fields.get("control", False))

    def start(self, host, allow, target=""):
        if self.task is not None:
            return
        self.account_task = False
        self.cancel.clear()
        self.error = None
        self.notice = "Aguardando o supervisor…" if host else "Procurando o supervisionado…"
        if target:
            self.notice = f"Conectando a {target}…"
        self.task = threading.Thread(target=self.connect, args=(host, allow, target))
        self.task.start()

    def connect(self, host, allow, target):
        try:
            session = None
            if host:
                monitor = Monitor(monitors()[0])
                session = RemoteSession.desktop(monitor, control=allow)
                ips = local_ips()
                if ips and not self.cancel.is_set():
                    self.notice = "Aguardando supervisor • IPs locais " + ", ".join(ips)
            conn, ip = discover(host, self.cancel, direct=target)
            with conn:
                if not self.cancel.is_set():
                    self.notice = "Conexão estabelecida. Preparando a sessão segura…"
                    self.view = pair(conn, ip, self.directory / secrets.token_hex(8), session)
        except Exception as exc:
            self.error = exc

    def cancel_attempt(self, state, fields):
        self.cancel.set()
        if self.account and self.account_task:
            self.account.close()
        self.set_offering(False)
        self.notice = "Cancelando…"

    def refresh(self, *, reuse=False):
        if self.task is not None and not self.task.is_alive():
            self.task.join()
            self.task = None
            if self.account_task and (self.error or self.cancel.is_set()):
                self.codes.clear()
                self.show_device()
                self.recent.available = None
                self.next_check = None
            if self.cancel.is_set():
                if self.view:
                    self.view.endpoint.close()
                    self.view.worker.join(6)
                    self.view = None
                self.notice = "Tentativa cancelada. Escolha um papel para tentar novamente."
                self.status = self.notice
                if self.account_task and self.account:
                    self.account.close()
                    self.account = None
                if self.saved and self.account_task and self.pairing:
                    self.list_devices(None, None)
            elif self.error is not None:
                self.set_offering(False)
                self.notice = f"Falha ao conectar. {self.error}"
                self.status = self.notice
                if self.saved and not self.account:
                    self.status = "Use Atualizar para reconectar ou Sair para trocar o login. " + str(self.error)
                    if (self.account_task and not self.pairing and isinstance(self.error, (OSError, EOFError))
                            and not isinstance(self.error, PermissionError)):
                        delay = 60 if isinstance(self.error, BlockingIOError) else 10
                        self.next_check = time.monotonic() + delay
                        self.status = f"Offline • nova consulta em {delay}s."
            elif self.view:
                self.window_command = "finish" if getattr(self, "tray", None) else "close"
            reuse = False
        polling = self.next_check is not None and (self.saved or self.account is not None) and not self.view
        if polling and not self.task and time.monotonic() >= self.next_check:
            self.list_devices(None, None)
            reuse = False
        super().refresh(reuse=reuse)
        self.draw_border()
        self.frame_ms = 100 if self.task else 1000
        self.shimmer = self.task is not None or polling


def abrir():
    with tempfile.TemporaryDirectory() as temp:
        profile = RemoteProfile() if sys.platform == "win32" else None
        selector = Seletor(Path(temp), account_first=True, profile=profile)
        if sys.platform == "win32":
            from pymtiger.win32_tray import Tray
            selector.tray = Tray("PyMTiger Remote")
        tray = getattr(selector, "tray", None)
        try:
            while True:
                show_window(selector)
                if (selector.task is not None or not selector.view or selector.cancel.is_set()
                        or (tray and tray.exiting)):
                    break
                if tray:
                    selector.view.tray = tray
                show_window(selector.view)
                if tray and tray.exiting:
                    break
                selector.view.endpoint.close()
                selector.view.worker.join(6)
                renew = (selector.view.return_on_disconnect is True
                         and selector.view.remote.can_reoffer
                         and not selector.view.worker.is_alive())
                if selector.offering and not renew:
                    selector.set_offering(False)
                selector.view = None
                selector.notice = "Sessão encerrada. Você pode iniciar outra conexão."
                if selector.account_task:
                    # O pareamento transferiu a conexão da conta para a sessão.
                    selector.account.close()
                    selector.account = None
                    selector.codes.clear()
                    selector.recent.available = None
                    selector.show_device()
                    selector.status = "Sessão encerrada. Entre novamente."
                    if (selector.saved and renew and selector.settings.get("allow")
                            and selector.settings.get("direct")):
                        selector.offer(None, None)
                    elif selector.saved:
                        selector.list_devices(None, None)
        finally:
            selector.cancel.set()
            if selector.account:
                selector.account.close()
            if selector.task:
                selector.task.join()
            if selector.account:
                selector.account.close()
            if selector.view:
                selector.view.endpoint.close()
                selector.view.worker.join(6)


if __name__ == "__main__":
    abrir()
