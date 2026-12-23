"""Configurador de um controlador musical modular."""
import argparse

from pymtiger import Card, Column, Mesh, Row, Scene3D, Screen, Table
from pymtiger import Metal
from exemplos.graficos.exemplo_acabamento import PRATA, acabamento, polir


def criar_tela():
    scene = Scene3D("VISTA 01    /    Montagem modular", yaw=-32, pitch=42)
    caps = []
    for z in range(4):
        for x in range(4):
            pos = x-1.5, 0, z-1.5
            scene.add(Mesh.box(.98, .46, .98), position=pos, color="#55453e")
            if z == 0:
                scene.add(Mesh.cylinder(.32, .52), position=(pos[0], .50, pos[2]),
                          color="#f5f3ec")
            else:
                cap = scene.add(Mesh.box(.84, .22, .84), position=(pos[0], .36, pos[2]))
                caps.append(cap)

    palettes = {"Solar": ("#fff4cd", "#ff8517", "#e52d16"),
                "Oceano": ("#68fff1", "#60bcff", "#9984ff")}
    def recolor(name):
        for i, cap in enumerate(caps):
            cap.color = palettes[name][i//4]

    def rotate():
        scene.yaw = (scene.yaw + 45) % 360

    movable = [(m, m.position) for m in scene.models if m.position[1] > 0]

    def explode(enabled):
        for model, (x, y, z) in movable:
            model.position = (x, y + (.85 if enabled else 0), z)

    polir(scene)
    summary = Column(Card("MODELO", "Pulse 16", "Controlador MIDI", effects=PRATA),
                     Card("ACABAMENTO", lambda: finish.value, "12 pads  /  4 encoders", effects=PRATA),
                     Card("VISTA", lambda: f"{scene.yaw % 360}°", "Projeção ortográfica", effects=PRATA))
    parts = Table(("Componente", "Quantidade", "Material"),
                  [("Base", 16, "Alumínio"), ("Pad", 12, "Silicone"), ("Encoder", 4, "ABS")])
    board = Screen("Forma    /    Estúdio de produto",
                   {"Modelo": Row(scene, summary, weights=(2,1)),
                    "Peças": Column(parts, Card("TOTAL", "32 peças", "Série Pulse"), weights=(2,1))})
    cobre = Metal(("#ffc080", "#fff2da", "#ffab56", "#f68a36", "#ffdcac"), 32)
    acabamento(board, cobre, "#8a2a09", "#38261f")
    board.status = "Coleção 01     /     Instrumentos digitais"
    finish = board.selector("Paleta", palettes, recolor)
    recolor(finish.value)
    board.button("Girar 45°", rotate)
    board.toggle("Separar", explode)
    board.toggle("Malha", lambda active: setattr(scene, "wireframe", active))
    return board


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--backend", default="browser", choices=("browser", "pc", "qt", "x11"))
    criar_tela().run(backend=parser.parse_args().backend)
