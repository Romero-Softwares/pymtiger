"""Seletor de perfis do laboratório Remote."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from pymtiger.native_ui import Window, show_window
from pymtiger.ui import Action, App, Column, Dialog, Field, Label, Page, Row

from pymtiger.remote.transport import address
from .certificados import issue


FILES = {
    "host": ("ca.pem", "host.pem", "host.key", "viewer.pem"),
    "viewer": ("ca.pem", "viewer.pem", "viewer.key"),
}


def provision(folder, ip):
    address(ip, True)
    folder.mkdir(mode=0o700)
    with tempfile.TemporaryDirectory() as tmp:
        batch = Path(tmp) / "lab"
        issue(batch, ip)
        for role, names in FILES.items():
            target = folder / role
            target.mkdir(mode=0o700)
            for name in names:
                shutil.copy(batch / name, target / name)


def command(role, folder, ip, port, monitor=None, editor=True, control=False):
    address(ip, True)
    if not 1 <= port <= 65535:
        raise ValueError("Porta fora do intervalo de 1 a 65535.")
    for name in FILES[role]:
        if not (folder / name).is_file():
            raise ValueError(f"Falta {name} na pasta selecionada para {role}.")
    args = [sys.executable]
    if not getattr(sys, "frozen", False):
        args.extend(["-m", "exemplos.remote.assistencia"])
    args.extend([role, "--certs", str(folder), "--port", str(port)])
    if ip != "127.0.0.1":
        args.extend(["--lan", ip])
    if role == "host":
        args.extend(["--synthetic"] if monitor is None else ["--monitor", str(monitor)])
        if monitor is not None and control:
            args.append("--control")
        elif editor:
            args.append("--editor")
    return args


class Painel(Window):
    height = 740
    frame_ms = 300

    def key(self, name, shift=False):
        if name == "Return" and self.focus and self.focus[0] == "f" and not self.session.dialog and self.open is None:
            return
        super().key(name, shift)

    refining = True

    def __init__(self, role=None):
        self.jobs = []
        self.temporary = None
        self.notice = "Imagem e controle exigem autorizações separadas."
        self.sources = ["Imagem sintética"]
        if sys.platform == "win32":
            from pymtiger.remote.windows import monitors
            try:
                self.sources.extend(f"Monitor {i} • {m[1:]}" for i, m in enumerate(monitors()))
            except (OSError, RuntimeError):
                self.notice = "Captura indisponível. Use a imagem sintética."
        roles = (role,) if role else FILES
        super().__init__(App("PyMTiger Remote", *(self.profile(r) for r in roles),
                             hover_ms=0, page_ms=0))

    def profile(self, role):
        host = role == "host"
        idle = lambda state: not self.jobs
        def launch(mode):
            def start(state, fields):
                state.update(fields)
                return self.run_mode(mode, role, state)
            return start

        controls = []
        if host:
            controls.extend([
                Field("source", "Imagem compartilhada", tuple(self.sources),
                      default=self.sources[min(1, len(self.sources)-1)], remember=True),
                Field("editor", "Permitir editor descartável",
                      checkbox=True, default=True, remember=True),
                Field("control", "Monitor real • permitir pedidos de mouse e teclado em vez do editor",
                      checkbox=True, default=False),
                Action("Gerar pastas host e viewer", launch("generate"), enabled=idle),
            ])
        return Page("Supervisionado" if host else "Supervisão", layout=Column(
            Action("Abrir os dois perfis neste computador", launch("local"), enabled=idle),
            Label("Teste local • usa a fonte selecionada" if host else "Teste local • monitor padrão, sem controle do Windows"),
            Row(Field("ip", "IPv4 do supervisionado", default="127.0.0.1", remember=True),
                Field("port", "Porta TCP", default="48630", remember=True)),
            Field(role, f"Pasta {role}" + (" ou pasta privada para gerar o lote" if host else ""),
                  remember=True),
            *controls,
            Action("Criar convite" if host else "Conectar com convite", launch("single"), enabled=idle),
            Label(lambda state: self.notice),
        ), summary=lambda state: "Compartilhar com aprovação local" if host else "Acompanhar uma sessão via TLS")

    def run_mode(self, mode, role, state, confirmed=False):
        ip = state["ip"]
        try:
            monitor = None
            if mode == "local" or (role == "host" and mode == "single"):
                source = state.get("source", self.sources[min(1, len(self.sources)-1)])
                if source != self.sources[0]:
                    monitor = self.sources.index(source) - 1
                    if not confirmed:
                        return Dialog("Compartilhar monitor", f"{source} ficará visível após aprovação. Continuar?",
                                      on_confirm=lambda s, f: self.run_mode(mode, role, s, True))
            options = monitor, state.get("editor", True), state.get("control", False)
            if mode == "local":
                self.temporary = tempfile.TemporaryDirectory()
                path = Path(self.temporary.name) / "lab"
                provision(path, "127.0.0.1")
                commands = [command(r, path / r, "127.0.0.1", int(state["port"]), *options) for r in FILES]
            else:
                if not state[role]:
                    raise ValueError("Informe o caminho da pasta de credenciais.")
                path = Path(state[role]).expanduser().resolve()
                if mode == "generate":
                    provision(path / "Remote", ip)
                    state[role] = str(path / "Remote" / role)
                    return "Lote válido por um dia. Transfira somente Remote/viewer por canal seguro."
                commands = [command(role, path, ip, int(state["port"]), *options)]
            for args in commands:
                self.jobs.append(subprocess.Popen(args, cwd=Path(__file__).resolve().parents[2]))
            self.notice = "Sessão aberta. Feche as janelas da sessão para repetir."
        except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
            raise ValueError(str(exc)) from exc
        finally:
            if not self.jobs and self.temporary:
                self.temporary.cleanup()
                self.temporary = None

    def refresh(self, *, reuse=False):
        if self.jobs and all(job.poll() is not None for job in self.jobs):
            failed = any(job.returncode for job in self.jobs)
            self.jobs.clear()
            if self.temporary:
                self.temporary.cleanup()
                self.temporary = None
            self.notice = "Falha na sessão. Confira o terminal." if failed else "Sessão finalizada."
        super().refresh(reuse=reuse)
        self.shimmer = bool(self.jobs)


def abrir(role=None):
    panel = Painel(role)
    try:
        show_window(panel)
    finally:
        for job in panel.jobs:
            job.wait()
        if panel.temporary:
            panel.temporary.cleanup()
