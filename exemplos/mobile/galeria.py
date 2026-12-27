"""Galeria técnica compartilhada entre Android, desktop e web."""
import sys

if __name__ == "__main__" and not __package__:
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]
    if (root / "pymtiger" / "ui.py").is_file():
        sys.path.insert(0, str(root))

from pymtiger import Drawing, Icon3D, Mesh, Picture, Scene3D, Slides
from pymtiger.effects import Glass, Gloss, Gradient
from pymtiger.ui import (App, Button, ButtonStyle, Column, ContextMenu, DARK, DataTable,
                         Field, ImageView, MenuBar, Page, SceneView, SlidesView, Tabs)


def colecao():
    deck = Slides(360, 220, interval=0)
    for n, (titulo, cor, fundo) in enumerate((
            ("Órbita", "#62efd9", "#144b64"),
            ("Aurora", "#ffbc88", "#66377a"),
            ("Eclipse", "#a8b8ff", "#263d8c")), 1):
        base = Drawing(360, 220)
        base.gradient(0, 0, 360, 220, "#0a142d", fundo, horizontal=True, steps=None)
        forma = Drawing(360, 220)
        for r in range(76, 18, -9):
            forma.circle(255, 105, r, cor)
            forma.circle(255 + n, 103, r - 3, fundo)
        texto = Drawing(360, 220)
        texto.text(20, 43, f"ESTUDO  0{n}  /  03", cor, 12)
        texto.text(18, 115, titulo, "#ffffff", 31)
        texto.text(20, 198, "‹    Toque nas laterais    ›", "#d6eaff", 13)
        deck.add(base, (forma, -9), (texto, 4))
    return deck


def salvar(estado, dados):
    estado.update(dados)
    return "Preferências salvas nesta sessão."


cena = Scene3D("Anel  /  malha sombreada")
cena.add(Mesh.torus(tube=.32), rotation=(35, 8, 0), color="#62efd9")
amostra = Picture(b"P3 3 2 255 10 20 45 20 75 100 98 239 217 38 61 140 102 55 122 255 188 136")
salvar_item = Button("Salvar", salvar, icon=Icon3D("save"), depth=5,
                     style=ButtonStyle("#126452", "#177763", "#0b483c"),
                     effects=(Gradient(("#096c62", "#194b8e"), angle=0), Gloss(opacity=.23)))
app = App(
    "PyMTiger  /  Galeria",
    Page("Estudos", icon=Icon3D("home"), layout=Column(
        SlidesView("deck", "Estudos de luz", colecao()),
        Tabs("painel", "Preferências", ("Ficha", "Paleta"), remember=True,
             content={"Ficha": Field("nome", "Nome do estudo", default="Órbita", remember=True),
                      "Paleta": ImageView("cores", "Cores da coleção", amostra)}),
        salvar_item,
    ), menus=MenuBar(Arquivo=(Button("Salvar ficha", salvar, icon="save"),))),
    Page("Cena 3D", icon=Icon3D("image"), layout=Column(
        SceneView("anel", "Anel 3D", cena, interactive=True),
        Button("Sobre a cena", lambda s, v: "Arraste o anel para girar ou use as setas. Home restaura a câmera.",
               icon=Icon3D("info"), effects=Glass("#193c64", .85)),
    ), context=ContextMenu(Button("Detalhes", lambda s, v: "36 segmentos · 12 lados"))),
    Page("Catálogo", icon=Icon3D("list"),
         table=DataTable(("Estudo", "Tom"), lambda s: (
             ("Órbita", "Turquesa"), ("Aurora", "Coral"), ("Eclipse", "Índigo")),
             page_size=2, paginate_desktop=True)),
    bottom_nav=True, theme=DARK, effects=Gradient(("#10192d", "#1b485b"), angle=45),
)


if __name__ == "__main__":
    app.run(sys.argv[1] if len(sys.argv) > 1 else "desktop")
