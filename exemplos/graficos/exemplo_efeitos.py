"""Execute python -m exemplos.graficos.exemplo_efeitos para abrir a janela local."""
from pathlib import Path
from pymtiger import (DARK, Drawing, Glass, Gloss, Glow, Gradient, InnerShadow,
                     Material3D, Mesh, Metal, Reflection, Scene3D, Shimmer)
from pymtiger.svg import render


def desenho():
    d = Drawing(960, 544)
    d.effect(0, 0, 960, 544, Gradient(("#fffdf4", "#fff1d8", "#ffbc87"), 35))
    d.text(44, 54, "Materiais e luz", "#461d12", 30)
    d.text(916, 51, "PyMTiger    /    2D + 3D", "#75381d", 16, "end")
    d.circle(116, 147, 65, "#ff8124")
    d.circle(274, 194, 82, "#e82127")
    d.circle(381, 140, 43, "#00bbae")
    d.effect(44, 109, 412, 134, (Glass(color="#871c0f", opacity=.64, blur=10), Gloss(opacity=.21)), 22)
    d.text(70, 164, "Vidro fosco", "#ffffff", 26)
    d.text(70, 200, "Desfoque e translucidez", "#ffffff", 16)
    d.effect(44, 314, 412, 71, (Metal(("#92999d", "#ffffff", "#e3e7eb", "#abb2b8", "#ffffff")), InnerShadow()), 16)
    d.text(250, 357, "Metal", "#0a1930", 21, "middle")
    d.effect(500, 88, 416, 398, Gradient(("#fffffb", "#ed8444"), radial=True), 24)
    scene = Scene3D(pitch=43, yaw=24, transparent=True)
    scene.add(Mesh.torus(1, .38, 72, 32), color="#ff5908",
              material=Material3D(gloss=.95, reflectivity=.45))
    obj = Drawing(390, 290)
    scene.paint(obj, DARK, 0, 0, 390, 290, None)
    d.group(513, 85, obj)
    d.effect(535, 289, 346, 75, Reflection(.35))
    d.text(708, 462, "Reflexo e brilho especular", "#522006", 18, "middle")
    d.effect(44, 419, 412, 64, (Glow(color="#ff7a35"), Gradient(("#a50d22", "#d82d12"), 0),
                               Shimmer(period=2.4)), 16)
    d.text(250, 458, "Luz em movimento", "#ffffff", 19, "middle")
    return d


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--svg", action="store_true")
    if not parser.parse_args().svg:
        desenho().show_pc("Materiais e luz")
    else:
        Path("efeitos.svg").write_text(render(desenho(), DARK.font), encoding="utf-8")
