"""Execute python -m tools.conferir_orbita."""
import re
from xml.etree import ElementTree
from pathlib import Path
from threading import Thread
from urllib.request import ProxyHandler, build_opener

from exemplos.cenas.exemplo_orbita import criar_tela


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
        output = root / f"orbita-{name}.svg"
        svg = html[html.index("<svg"):html.rindex("</svg>") + 6]
        if name == "inicio":
            initial_faces = re.findall(r"<polygon[^>]+>", svg)
        elif name == "giro" and re.findall(r"<polygon[^>]+>", svg) == initial_faces:
            raise RuntimeError("Girar 30° não alterou a cena inicial")
        ElementTree.fromstring(svg)
        output.write_text(svg, encoding="utf-8")
        print(output.name, expected)


def main():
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
