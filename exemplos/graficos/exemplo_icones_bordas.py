"""Gera a prancha vetorial de ícones e bordas com a própria PyMTiger."""
from pathlib import Path

from pymtiger import Border
from pymtiger.borders import STYLES
from pymtiger.drawing import Drawing
from pymtiger.icons import ICON_NAMES
from pymtiger.svg import render


def gallery():
    labels = (
        "Contínua", "Tracejada", "Pontilhada", "Dupla", "Arredondada",
        "Gradiente", "Neon", "Vidro", "Metálica", "Rebaixada",
        "Elevada", "Sulco", "Crista", "Animada", "Sem borda",
    )
    accents = ("#56e4d4", "#91baff", "#c5a2ff", "#ffab88", "#ff91bb")
    canvas = Drawing(1536, 1080)
    canvas.rect(0, 0, 1536, 1080, "#091120")
    canvas.text(62, 62, "PyMTiger", accents[0], 25, weight=700)
    canvas.text(60, 128, "Ícones e bordas", "#f4f8ff", 54, weight=700)
    canvas.text(1476, 121, f"{len(ICON_NAMES)} ícones   /   {len(STYLES)} estilos",
                "#b7c6e1", 25, "end", 500)
    for i, (style, label) in enumerate(zip(STYLES, labels, strict=True)):
        x, y = 60 + i % 3 * 482, 181 + i // 3 * 171
        color = accents[i // 3]
        radius = 44 if style == "rounded" else 17
        border = Border(style, color=color, radius=radius,
                        width=8 if style in ("double", "groove", "ridge") else 4,
                        colors=accents if style == "gradient" else (),
                        glow=10 if style == "neon" else 0)
        canvas.rect(x, y, 452, 138, "#15233a", radius)
        canvas.border(x, y, 452, 138, border, phase=0.32)
        canvas.text(x + 29, y + 50, label, "#f5f8ff", 26, weight=700)
        canvas.text(x + 423, y + 49, style, "#b4c5e0", 20, "end", 400)
        for j, name in enumerate(ICON_NAMES[i * 9:i * 9 + 9]):
            canvas.icon(x + 28 + j * 46, y + 78, name, color, 28)
    return canvas


if __name__ == "__main__":
    path = Path(__file__).resolve().parents[2] / "docs" / "icones-bordas.svg"
    path.write_text(render(gallery(), font="Segoe UI"), encoding="utf-8")
