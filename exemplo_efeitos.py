"""Execute python exemplo_efeitos.py para abrir a janela local."""
from pathlib import Path
from pymtiger import (DARK, Drawing, Glass, Gloss, Glow, Gradient, InnerShadow,
                     Material3D, Mesh, Metal, Reflection, Scene3D, Shimmer)
from pymtiger.svg import render


def desenho():
    d = Drawing(960, 544)
    d.effect(0, 0, 960, 544, Gradient(("#101a34", "#0a1122", "#151937"), 35))
    d.text(44, 54, "Materiais e luz", "#f8fbff", 30)
    d.text(916, 51, "PyMTiger    /    2D + 3D", "#9db3d0", 16, "end")
    d.circle(116, 147, 65, "#145bf3")
    d.circle(274, 194, 82, "#923dec")
    d.circle(381, 140, 43, "#15bbce")
    d.effect(44, 109, 412, 134, (Glass(blur=10), Gloss(opacity=.21)), 22)
    d.text(70, 164, "Vidro fosco", "#ffffff", 26)
    d.text(70, 200, "Desfoque e translucidez", "#ffffff", 16)
    d.effect(44, 314, 412, 71, (Metal(), InnerShadow()), 16)
    d.text(250, 357, "Metal", "#0a1930", 21, "middle")
    d.effect(500, 88, 416, 398, Gradient(("#23436b", "#101729"), radial=True), 24)
    scene = Scene3D(pitch=34, yaw=12, transparent=True)
    scene.add(Mesh.torus(1, .38, 72, 32), color="#34cbd6",
              material=Material3D(gloss=.95, reflectivity=.45))
    obj = Drawing(390, 290)
    scene.paint(obj, DARK, 0, 0, 390, 290, None)
    d.group(513, 85, obj)
    d.effect(535, 289, 346, 75, Reflection(.35))
    d.text(708, 462, "Reflexo e brilho especular", "#c2d8f2", 18, "middle")
    d.effect(44, 419, 412, 64, (Glow(), Gradient(("#00617b", "#074054"), 0),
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
