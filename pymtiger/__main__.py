"""Criação local de projetos PyMTiger."""
import argparse
from pathlib import Path

from .studio import Studio, run

_TEMPLATES = {
    "dashboard": """from pathlib import Path
from pymtiger import Signal, Dashboard, Gauge
from pymtiger.studio import Studio

signal = Signal("Carga", "%", 0, 100)
signal.push(65)
studio = Studio()
signals = {"carga": signal}
studio.editor("editor.html", signals)
path = Path("painel.json")
board = studio.dashboard(path, signals) if path.exists() else Dashboard("Operação", Gauge(signal))
board.run(lambda: None)
""",
    "3d": """from pymtiger import Scene3D, Mesh

scene = Scene3D("Estúdio", distance=4)
scene.add(Mesh.sphere())
scene.show_pc()
"""
}


def main():
    parser = argparse.ArgumentParser(prog="python -m pymtiger")
    commands = parser.add_subparsers(required=True, dest="action")
    new = commands.add_parser("new")
    new.add_argument("folder", type=Path)
    new.add_argument("--template", choices=_TEMPLATES, default="dashboard")
    commands.add_parser("plugins")
    args = parser.parse_args()
    if args.action == "plugins":
        for name in Studio().plugins():
            print(name)
        return
    args.folder.mkdir(parents=True)
    (args.folder / "app.py").write_text(_TEMPLATES[args.template], "utf8")


if __name__ == "__main__":
    run(main)
