"""Estúdio de joias. Execute diretamente ou use --png joia.png para exportar."""
import argparse
from math import cos, pi, sin
from pathlib import Path

from pymtiger import Light3D, Material3D, Mesh, Scene3D
from pymtiger.png import png


def pulseira():
    cena = Scene3D("Maré • Ouro e cristal", yaw=0, pitch=33, distance=5.6,
                   lights=[Light3D((-3, 4, 2), "#ffe7ca", 78),
                           Light3D((2, 2, -3), "#bcefff", 48),
                           Light3D((3, 3, 4), "#ffefdc", 18)])
    ouro = "#ffbd61", Material3D(metallic=1, roughness=.16)
    perola = "#fff1dc", Material3D(roughness=.27, reflectivity=.17)
    cristal = "#32dfcd", Material3D(transmission=.89, roughness=.11, ior=1.54)
    onix = "#0b2530", Material3D(roughness=.2, reflectivity=.08)
    cena.add(Mesh.box(40, .1, 40), position=(0, -.35, 0), color="#132331",
             material=Material3D(roughness=.48, reflectivity=.12))

    # O comprimento da corda entre centros equivale ao diâmetro da conta.
    quantidade = 24
    raio = .30 / sin(pi / quantidade)
    conta = Mesh.sphere(.30)
    for i in range(quantidade):
        angulo = 2 * pi * i / quantidade - .25
        cor, material = (cristal, ouro, perola, onix, perola, ouro)[i % 6]
        cena.add(conta, position=(raio * sin(angulo), 0, raio * cos(angulo) - .65),
                 color=cor, material=material)
    return cena


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--png", type=Path)
    parser.add_argument("--cpu", action="store_true")
    parser.add_argument("--largura", type=int, default=960)
    args = parser.parse_args()
    largura = args.largura
    altura = round(largura * .625)
    cena = pulseira()
    opcoes = dict(width=largura, height=altura, bounces=6,
                  driver="cpu" if args.cpu else "auto")
    if args.png:
        pixels = cena.render_pc(**opcoes)
        args.png.write_bytes(png(largura, altura, pixels))
    else:
        cena.show_pc(**opcoes)
