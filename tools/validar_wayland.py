"""Execute python3 -m tools.validar_wayland em uma sessão Wayland com AT-SPI.

Use Ctrl+A, Ctrl+X, Tab, Ctrl+V e Shift+Tab, aguardando o foco em cada campo.
Com wl-clipboard instalado, o recorte substitui a área de transferência da sessão.
"""
import os
import shutil
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from threading import Event
from time import monotonic

from pymtiger._bus import accessibility_bus
from pymtiger.atspi import ACCESS, BASE, PROPS, ROOT
from pymtiger.editing import Editor
from pymtiger.native_ui import Window
from pymtiger.ui import App, Field, Page
from pymtiger.wayland_direct import show


TEXT = "ação 🐯"
LABELS = ("Origem", "Destino")


def observe(stop):
    """Consulte a janela pelo barramento, independentemente do estado do editor."""
    with ExitStack() as stack:
        bus = accessibility_bus(stack)
        dbus = "org.freedesktop.DBus"
        while not stop.wait(.1):
            apps, = bus.call("org.a11y.atspi.Registry", ROOT, ACCESS, "GetChildren")
            for owner, path in apps:
                pid, = bus.call(dbus, "/org/freedesktop/DBus", dbus,
                                "GetConnectionUnixProcessID", "s", owner)
                if pid == os.getpid():
                    break
            else:
                continue
            break
        else:
            return
        children, = bus.call(owner, path, ACCESS, "GetChildren")
        fields = [(owner, f"{BASE}/p0_f_{i}") for i in range(2)]
        for field, label in zip(fields, LABELS):
            if field not in children or bus.call(*field, PROPS, "Get", "ss", ACCESS, "Name") != (label,):
                raise RuntimeError(f"Campo AT-SPI inesperado em {label}")
        print("AT-SPI conectado, nomes dos campos confirmados.", flush=True)
        for index in (0, 1, 0):
            while not stop.wait(.08):
                state, = bus.call(*fields[index], ACCESS, "GetState")
                if state[0] & (1 << 12):
                    print("Foco AT-SPI em", LABELS[index], flush=True)
                    break
            else:
                return
        return True


class Finished(Exception):
    pass


class Probe(Window):
    cut = pasted = returned = False

    def key(self, name, shift=False):
        super().key(name, shift)
        if (name == "Ctrl+x" and self.focus == ("f", 0)
                and not self.session.values["src"] and Editor.clipboard == TEXT):
            self.cut = True
            if self.external:
                # Uma colagem interna não pode passar pelo teste do compositor.
                Editor.clipboard = ""
            print("Recorte confirmado.", flush=True)
        if (name == "Ctrl+v" and self.focus == ("f", 1)
                and self.cut and self.session.values["dst"] == TEXT):
            self.pasted = True
            print("Colagem Unicode confirmada.", flush=True)
        if name == "Tab" and shift and self.pasted and self.focus == ("f", 0):
            self.returned = True

    def expire(self):
        if self.observer.done() and self.observer.result() and self.returned:
            raise Finished
        if monotonic() > self.deadline:
            raise TimeoutError("Sequência de teclado e foco incompleta.")
        return super().expire()


def main():
    os.environ["PYMTIGER_ATSPI"] = "1"
    view = Probe(App("PyMTiger Wayland", Page("Ctrl+A, Ctrl+X, Tab, Ctrl+V, Shift+Tab", (
        Field("src", LABELS[0], default=TEXT), Field("dst", LABELS[1])))))
    view.set_focus(("f", 0))
    view.refresh()
    copy, paste = shutil.which("wl-copy"), shutil.which("wl-paste")
    if bool(copy) != bool(paste):
        raise SystemExit("O par wl-copy e wl-paste está incompleto.")
    view.external = bool(copy)
    if not view.external:
        print("Sem o par wl-copy e wl-paste. Validação do sistema indisponível.", flush=True)
    stop = Event()
    with ThreadPoolExecutor(1) as pool:
        view.deadline = monotonic() + 120
        view.observer = pool.submit(observe, stop)
        try:
            show(view)
        except TimeoutError as exc:
            raise SystemExit(str(exc)) from exc
        except Finished:
            if not view.external:
                raise SystemExit("Verificação parcial. Falta confirmar a área do sistema.")
            print("Teclado, foco AT-SPI e área de transferência confirmados.")
        else:
            raise SystemExit("Janela fechada antes da conclusão.")
        finally:
            stop.set()


if __name__ == "__main__":
    main()
