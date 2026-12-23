"""Catálogo de peças modeladas com perfis de revolução."""
import argparse
from math import cos, sin, tau

from pymtiger import Card, Column, Grid, Mesh, Scene3D, Screen
from pymtiger import Gradient
from exemplos.graficos.exemplo_acabamento import PAPEL, acabamento, polir


def criar_tela():
    scenes, tiles = [], []
    base = [(.64, 0), (.68, .08), (.68, .18), (.57, .25), (.58, .31),
            (.51, .38), (.38, .46), (.30, .64)]
    pieces = [
        ("Peão", "8 por lado", "#e42f24", [(.21, 1), (.37, 1.07), (.32, 1.16)]),
        ("Torre", "2 por lado", "#fff3d6", [(.34, 1.4), (.51, 1.52), (.51, 1.77)]),
        ("Dama", "1 por lado", "#057246", [(.20, 1.46), (.44, 1.55), (.45, 1.65),
                                           (.28, 1.71), (.51, 2.10), (.39, 2.16)])
    ]
    for index, (name, detail, color, profile) in enumerate(pieces, 1):
        scene = Scene3D(f"0{index}    /    {name}", pitch=12)
        scene.add(Mesh.lathe(base + profile, 32), color=color)
        if name == "Torre":
            for i in range(6):
                a = tau*i/6
                scene.add(Mesh.box(.21, .23, .24), color=color,
                          position=(.38*cos(a), 1.885, .38*sin(a)), rotation=(0, -60*i, 0))
        else:
            radius = .36 if name == "Peão" else .18
            scene.add(Mesh.sphere(radius), color=color,
                      position=(0, profile[-1][1] + radius, 0))
        scenes.append(scene)
        polir(scene)
        tiles.append(Column(scene, Card("CONJUNTO", name, detail, effects=PAPEL), weights=(3, 1)))

    app = Screen("Gambito    /    Coleção de xadrez", Grid(*tiles, columns=3), height=620)
    jardim = Gradient(("#fcf8e7", "#e2efd5", "#93c7a4"), 74)
    acabamento(app, jardim, "#075137", "#153c2d")
    app.status = "Estudo de formas    /    Série 01"

    angles = {"Perfil": 12, "Elevada": 38, "Topo": 90}

    def view(mode):
        for scene in scenes:
            scene.pitch = angles[mode]

    def wireframe(active):
        for scene in scenes:
            scene.wireframe = active

    app.selector("Vista", angles, view)
    app.toggle("Malha", wireframe)
    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--backend", default="browser", choices=("browser", "pc", "qt", "x11"))
    criar_tela().run(backend=parser.parse_args().backend)
