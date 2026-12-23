"""Sala ao entardecer. Execute python -m exemplos.graficos.exemplo_sala --png sala.png."""
import argparse
from pathlib import Path

from pymtiger import Light3D, Material3D, Mesh, Scene3D
from pymtiger.png import png


def sala(amostras=1):
    # Medidas em metros. O piso está em y = -1 e a câmera olha para a origem.
    # Distribuir a mesma energia por vários pontos suaviza a penumbra.
    luzes = []
    for i in range(amostras):
        u = (i + .5) / amostras - .5
        v = ((i * 5) % amostras + .5) / amostras - .5
        luzes.append(Light3D((-9, 4 + v, 5 + u * .8), "#ffda9c", 690 / amostras))
        luzes.append(Light3D((1 + u * 2, 1.8, 2 + v), "#dceaff", 26 / amostras))
    luzes.append(Light3D((1.62, .42, -.85), "#ffb35e", 3))
    cena = Scene3D("Sala ao entardecer", yaw=0, pitch=10, distance=3.2, lights=luzes)
    fosco = Material3D(roughness=.92, reflectivity=0, gloss=.1)
    madeira = Material3D(roughness=.58, reflectivity=.035)
    latao = Material3D(metallic=.88, roughness=.32)
    nogueira, bronze = "#783e25", "#d59245"

    def bloco(tamanho, centro, cor, material=fosco, giro=(0, 0, 0)):
        cena.add(Mesh.box(*tamanho), position=centro, color=cor,
                 material=material, rotation=giro)

    # A luz principal atravessa a divisória ripada à esquerda.
    bloco((10, .1, 9), (0, -1.05, 1), "#b98a62", madeira)
    bloco((10, 4, .1), (0, 1, -1.55), "#efe1cb")
    bloco((10, .09, .035), (0, -.955, -1.48), nogueira, madeira)
    for i in range(12):
        bloco((.12, 3.6, .09), (-2.18, .8, -1.4 + i * .36), nogueira, madeira)
    bloco((3.7, .02, 2.18), (0, -.99, .26), "#d6bfa4")

    # Sofá modular com encostos inclinados e base recuada.
    bloco((2.48, .18, .78), (-.24, -.91, -.95), nogueira, madeira)
    for x in (-1.01, -.24, .53):
        bloco((.76, .27, .88), (x, -.685, -.94), "#27605b")
        bloco((.76, .57, .23), (x, -.28, -1.24), "#326963", giro=(-9, 0, 0))
    for x in (-1.51, 1.03):
        bloco((.22, .5, .91), (x, -.57, -.96), "#245751")

    # Quadro em relevo com um disco de terracota.
    bloco((1.68, 1.04, .045), (-.24, .72, -1.47), nogueira, madeira)
    bloco((1.62, .98, .025), (-.24, .72, -1.44), "#f6e7cb")
    cena.add(Mesh.cylinder(.345, .016, 48), position=(-.46, .75, -1.417),
             rotation=(90, 0, 0), color="#bd4627", material=fosco)
    bloco((.37, .65, .025), (.19, .665, -1.415), "#19383a")

    # Luminária de piso com cúpula de vidro leitoso.
    bloco((.36, .04, .36), (1.62, -.98, -1.04), bronze, latao)
    bloco((.026, 1.18, .026), (1.62, -.37, -1.04), bronze, latao)
    cena.add(Mesh.sphere(.205), position=(1.62, .42, -1.04), color="#fff0cc",
             material=Material3D(transmission=.58, roughness=.32))

    # Mesa de centro, livros e vaso de cerâmica torneado.
    for x in (-.61, .61):
        bloco((.075, .32, .56), (x, -.82, .32), nogueira, madeira)
    bloco((1.58, .065, .72), (0, -.6275, .32), nogueira, madeira)
    bloco((.46, .05, .31), (-.36, -.57, .35), "#e4d8b5")
    bloco((.4, .045, .28), (-.35, -.5225, .35), "#ac4524", giro=(0, -12, 0))
    perfil = [(.095, 0), (.145, .09), (.15, .17), (.12, .24),
              (.055, .3), (.055, .38)]
    cena.add(Mesh.lathe(perfil, 24), position=(.42, -.595, .28),
             color="#214447", material=Material3D(roughness=.23))
    return cena


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--png", type=Path)
    parser.add_argument("--largura", type=int, default=960)
    args = parser.parse_args()
    if args.largura < 16:
        parser.error("Use uma largura de pelo menos 16 pixels.")
    largura, altura = args.largura, round(args.largura * 9 / 16)
    ambiente = sala(amostras=12 if args.png else 1)
    if args.png:
        pixels = ambiente.render_pc(width=largura, height=altura, bounces=3)
        args.png.write_bytes(png(largura, altura, pixels))
    else:
        ambiente.show_pc(width=largura, height=altura, bounces=3)
