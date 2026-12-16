"""Execute python -m tools.conferir_orbita com o extra qt instalado."""
import re
import sys
from pathlib import Path
from threading import Thread
from urllib.request import ProxyHandler, build_opener

from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

from exemplo_orbita import criar_tela


def conferir(url, root, app):
    client = build_opener(ProxyHandler({}))
    with client.open(url, timeout=5) as response:
        html = response.read().decode()
    paths = re.findall(r'<button formaction="([^"]+)"', html)
    actions = dict(zip(app.actions, paths, strict=True))
    steps = [
        ("inicio", (), "108 GB"),
        ("giro", ("Girar 30°",), "Giro 30°"),
        ("arcos", ("Página",), "Ocupação em arcos"),
        ("volumes", ("Página",), "86 GB"),
        ("torres", ("Página",), "Capacidade por volume"),
        ("ontem", ("Período",), "137 GB"),
        ("retrato", ("Retrato",), "72%"),
        ("malha", ("Malha", "Perspectiva"), "137 GB"),
        ("distribuicao", ("Página", "Malha", "Perspectiva"), "163 GB"),
        ("fatias", ("Retrato", "Período"), "192 GB"),
    ]
    for name, controls, expected in steps:
        for control in controls:
            with client.open(url + actions[control], data=b"", timeout=5) as response:
                html = response.read().decode()
        if expected not in html:
            raise RuntimeError(f"{name} sem {expected}")
        output = root / f"orbita-{name}.png"
        svg = html[html.index("<svg"):html.rindex("</svg>") + 6]
        if name == "inicio":
            initial_faces = re.findall(r"<polygon[^>]+>", svg)
        elif name == "giro" and re.findall(r"<polygon[^>]+>", svg) == initial_faces:
            raise RuntimeError("Girar 30° não alterou a cena inicial")
        renderer = QSvgRenderer(svg.encode())
        if not renderer.isValid():
            raise ValueError(f"SVG inválido em {name}")
        image = QImage(app.width, app.height, QImage.Format_ARGB32)
        image.fill(0)
        with QPainter(image) as painter:
            renderer.render(painter)
        if not image.save(str(output)):
            raise OSError(output)
        print(output.name, expected)


def main():
    platform = "windows" if sys.platform == "win32" else "offscreen"
    gui = QGuiApplication(["orbita", "-platform", platform])
    root = Path(".test-env").resolve()
    root.mkdir(exist_ok=True)
    app = criar_tela()
    with app.server() as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            conferir(f"http://127.0.0.1:{server.server_port}", root, app)
        finally:
            server.shutdown()
            thread.join()


if __name__ == "__main__":
    main()
