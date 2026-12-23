"""Gera uma galeria SVG com todos os estilos de borda."""
from pathlib import Path

from pymtiger import Border, Card, Grid, Screen
from pymtiger.borders import STYLES


def gallery():
    cards = []
    for i, style in enumerate(STYLES):
        border = Border(style, color="#22d3ee", width=6 if style == "double" else 3,
                        radius=26 if style == "rounded" else 10,
                        colors=("#22d3ee", "#a78bfa", "#fb7185") if style == "gradient" else ())
        cards.append(Card(f"Estilo {i+1:02}", style, border=border))
    return Screen("Bordas da PyMTiger", Grid(*cards, columns=3, gap=24),
                  width=960, height=820)


if __name__ == "__main__":
    folder = Path("docs/galeria")
    folder.mkdir(parents=True, exist_ok=True)
    gallery().save(str(folder / "bordas.svg"))
