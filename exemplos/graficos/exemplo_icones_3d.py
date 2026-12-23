"""Gera o catálogo vetorial com os símbolos em relevo."""
from pathlib import Path

from pymtiger import Drawing, ICON_NAMES, Icon3D
from pymtiger.svg import render


def gallery():
    colors = ("#38d6bd", "#5eaaff", "#b397ff", "#ff829e", "#ffb653")
    height = 144 + ((len(ICON_NAMES)+8)//9)*130
    canvas = Drawing(1320, height)
    canvas.rect(0, 0, 1320, height, "#091120")
    canvas.text(42, 74, "PyMTiger   /   Ícones 3D", "#f4f8ff", 40, weight=700)
    canvas.text(1278, 70, f"{len(ICON_NAMES)} símbolos", colors[0], 22, "end")
    for i, name in enumerate(ICON_NAMES):
        row, col = divmod(i, 9)
        x, y = 30 + col*140, 108 + row*130
        canvas.rect(x, y, 132, 122, "#15233a", 16)
        canvas.icon(x+30, y+9, Icon3D(name), colors[row % len(colors)], 72)
        canvas.text(x+66, y+104, name, "#dfebff", 16, "middle")
    return canvas


if __name__ == "__main__":
    path = Path(__file__).resolve().parents[2] / "docs" / "icones-3d.svg"
    path.write_text(render(gallery(), font="Segoe UI"), encoding="utf-8")
