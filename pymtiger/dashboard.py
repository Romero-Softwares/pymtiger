from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock
from pathlib import Path
from secrets import token_urlsafe
from select import select
from time import monotonic
import webbrowser

from .borders import check_border
from .controls import Toggle
from .core import DARK
from .drawing import Drawing
from .svg import render
from .widgets import Instrument
from .process import Selector, fit


_REFRESH = """<noscript><meta http-equiv="refresh" content="1"></noscript>
<script>
async function refreshBoard() {
  try {
    const response = await fetch("/", {cache: "no-store"});
    if (!response.ok) throw Error(response.status);
    const page = new DOMParser().parseFromString(await response.text(), "text/html");
    if (page.querySelector("svg script")) return location.reload();
    for (const selector of ["body > svg", "body > form", "head > style"]) {
      const current = document.querySelector(selector);
      const next = page.querySelector(selector);
      if (!current || !next || current.isEqualNode(next)) continue;
      const focus = Array.from(current.children).indexOf(document.activeElement);
      current.replaceWith(next);
      if (focus >= 0) next.children[focus]?.focus({preventScroll:true});
    }
    document.title = page.title;
    document.getElementById("connection").textContent = "";
  } catch (error) {
    document.getElementById("connection").textContent = "Falha na atualização";
  } finally {
    setTimeout(refreshBoard, 1000);
  }
}
setTimeout(refreshBoard, 1000);
</script>"""


class Dashboard:
    def __init__(self, title, *widgets, columns=3, theme=DARK, effects=None, border=None):
        self.border = check_border(border)
        self.button_borders = {}
        self.effects = effects
        self.button_effects = {}
        if type(columns) is not int or columns < 1:
            raise ValueError("Número de colunas inválido")
        self.title = title
        self.widgets = list(widgets)
        self.columns = columns
        self.theme = theme
        self.status = ""
        self.actions = {}
        self._groups = []

    def group(self, title, *widgets):
        if not widgets:
            raise ValueError("Grupo vazio")
        self._groups.append((title, widgets))

    def selector(self, caption, options, on_change=None, *, initial=None):
        control = Selector(options, on_change, initial=initial)
        self.button(caption, control)
        return control

    def button(self, caption, callback, *, effects=None, border=None):
        self.button_borders[caption] = check_border(border)
        self.button_effects[caption] = effects
        self.actions[caption] = callback

    def toggle(self, caption, on_change=None, *, checked=False):
        control = Toggle(on_change, checked=checked)
        self.button(caption, control)
        return control

    def svg(self):
        return render(self.drawing(), self.theme.font)

    def drawing(self):
        t = self.theme
        groups = [(None, self.widgets), *self._groups]
        cols = min(self.columns, max(1, max(len(items) for _, items in groups)))
        width, height = 376*cols + 16, 88
        headings, tiles = [], []
        for name, items in groups:
            if name is not None:
                headings.append((height + 5, name))
                height += 36
            for index, widget in enumerate(items):
                row, col = divmod(index, cols)
                tiles.append((16 + 376*col, height - 16 + 266*row, widget))
            height += 266 * ((len(items) + cols - 1) // cols)
        frame = Drawing(width, height)
        frame.effect(0, 0, width, height, self.effects, fill=t.background)
        frame.text(18, 32, fit(self.title, width-36, 20), t.text, 20, weight=700)
        frame.text(18, 56, fit(self.status, width-36, 14), t.accent, 14, weight=400)
        for y, name in headings:
            frame.text(18, y, fit(name, width-36, 17), t.secondary, 17)
        for i, (x, y, widget) in enumerate(tiles):
            if getattr(type(widget), "svg", None) is Instrument.svg or not hasattr(widget, "svg"):
                tile = widget.drawing(t, key=i)
            else:
                tile = Drawing(360, 250)
                tile.append(widget.svg(t, key=i))
            frame.group(x, y, tile)
            if hasattr(tile, "cpu_probe_start"):
                if not hasattr(frame, "cpu_probes"):
                    frame.cpu_probes = {}
                    frame.cpu_intervals = []
                frame.cpu_intervals.append(getattr(tile, "cpu_interval", None))
                frame.cpu_probes[len(frame.commands) - 1] = (tile.cpu_curve_start, tile.cpu_probe_start)
            if hasattr(tile, "probe_start"):
                if not hasattr(frame, "probe_lengths"):
                    frame.probe_lengths = []
                frame.probe_lengths.append(len(tile.commands) - tile.probe_start)
        frame.border(0, 0, width, height, self.border)
        return frame

    def save(self, path):
        Path(path).write_text(self.svg(), encoding="utf-8")

    def html(self, token, refresh=False):
        t = self.theme
        def button(i, name, action):
            label = escape(name)
            if isinstance(action, Selector):
                label += " · " + escape(action.value)
            attrs = ""
            if isinstance(action, Toggle):
                attrs = f' aria-pressed="{str(action.checked).lower()}"'
                label += f' <span aria-hidden="true">· {action.state_text}</span>'
            from .effects import button_style
            style = button_style(self.button_effects.get(name))
            return f'<button formaction="/{token}/{i}"{attrs}{style}>{label}</button>'

        buttons = "".join(button(i, *item) for i, item in enumerate(self.actions.items()))
        borders = "".join(self.button_borders[name].css(f'button[formaction$="/{i}"]')
                          for i, name in enumerate(self.actions) if self.button_borders.get(name))
        svg = self.svg()
        reload = _REFRESH if refresh else ""
        # Scripts embutidos (como PointerGloss) precisam da carga normal da página.
        if refresh and "<script" in svg:
            reload = '<meta http-equiv="refresh" content="1">'
        return (f'<!doctype html><html lang="pt-BR"><meta charset="utf-8">{reload}'
                f'<title>{escape(self.title)}</title><style>'
                f'body{{background:{t.background};max-width:1200px;margin:1rem auto}}'
                'svg{width:100%;height:auto;display:block}form{margin:0 16px}'
                f'button{{background:{t.panel};color:{t.text};border:1px solid {t.line};'
                'border-radius:8px;padding:10px 16px;margin:4px;cursor:pointer;font:600 15px system-ui}'
                f'button[aria-pressed="true"]{{border-color:{t.accent}}}'
                f'button:hover,button:focus{{outline:2px solid {t.accent}}}{borders}</style>'
                f'<body><form method="post">{buttons}</form>'
                f'<div id="connection" role="status" style="color:{t.text}"></div>'
                f'{svg}</body></html>')

    def server(self, tick=None, *, port=0):
        board = self
        token = token_urlsafe()
        last = monotonic()
        state_lock = Lock()

        class Handler(BaseHTTPRequestHandler):
            timeout = 10

            def handle(self):
                # Navegadores podem abrir conexões antecipadas e nunca usá-las.
                # Depois do primeiro byte, mantenha o timeout normal do HTTP.
                if select([self.connection], [], [], self.timeout)[0]:
                    super().handle()

            def do_GET(self):
                nonlocal last
                if self.path == "/favicon.ico":
                    icon = (Path(__file__).parent / "assets" / "pymtiger.ico").read_bytes()
                    self.send_response(200)
                    self.send_header("Content-Type", "image/x-icon")
                    self.send_header("Content-Length", str(len(icon)))
                    self.end_headers()
                    self.wfile.write(icon)
                    return
                if self.path != "/":
                    return self.send_error(404)
                with state_lock:
                    if tick and monotonic() - last >= 0.95:
                        tick()
                        last = monotonic()
                    body = board.html(token, bool(tick)).encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(body)))
                try:
                    self.end_headers()
                    self.wfile.write(body)
                except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
                    # A navegação pode cancelar uma atualização ainda em trânsito.
                    self.close_connection = True

            def do_POST(self):
                for i, action in enumerate(board.actions.values()):
                    if self.path == f"/{token}/{i}":
                        with state_lock:
                            action()
                        self.send_response(303)
                        self.send_header("Location", "/")
                        self.end_headers()
                        return
                self.send_error(404)

        return ThreadingHTTPServer(("127.0.0.1", port), Handler)

    def run(self, tick=None, *, backend="browser", port=0, open_browser=True):
        if backend == "pc-gl":
            from .qt import run_gl
            return run_gl(self, tick)
        if backend in ("pc", "qt"):
            from .qt import run
            return run(self, tick)
        if backend == "x11":
            from .x11 import run
            return run(self, tick)
        if backend != "browser":
            raise ValueError("Use browser, pc, pc-gl ou x11")
        with self.server(tick, port=port) as server:
            url = f"http://127.0.0.1:{server.server_port}/"
            print(url, flush=True)
            if open_browser:
                webbrowser.open(url)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
