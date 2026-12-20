from pathlib import Path

from pymtiger import (Drawing, Gradient, Light3D, LiquidGlass, Material3D,
                     Mesh, PointerGloss, Scene3D)
from pymtiger.svg import render


def studio():
    scene = Scene3D("Estúdio de materiais", yaw=-8, pitch=14, distance=6,
                    lights=[Light3D((-3, 4, 3), "#fff3dc", 95),
                            Light3D((3, 2, -2), "#9affcd", 60)])
    scene.add(Mesh.box(7, .15, 5), position=(0, -.85, 0), color="#93928b",
              material=Material3D(roughness=.28, reflectivity=.34))
    scene.add(Mesh.sphere(.77), position=(-.92, 0, 0), color="#fff5e8",
              material=Material3D(metallic=1, roughness=.14))
    scene.add(Mesh.sphere(.77), position=(.85, 0, .18), color="#ebffff",
              material=Material3D(transmission=.98, roughness=.1, ior=1.48))
    scene.add(Mesh.box(.75, 1.55, .7), position=(.58, 0, -1.35),
              rotation=(0, 23, 0), color="#f52416",
              material=Material3D(reflectivity=.02))
    return scene


def glass_drawing():
    d = Drawing(640, 260)
    d.effect(0, 0, 640, 260, Gradient(("#fff39d", "#ff792e", "#cc1125"), 22))
    for x in range(0, 640, 25):
        d.segment(x, 0, x+95, 260, "#ffe8af", 3)
    d.effect(85, 45, 470, 170, (LiquidGlass(color="#fff7dc", opacity=.55, strength=28), PointerGloss()), 36)
    d.text(320, 141, "Liquid Glass", "#5c160d", 32, "middle")
    return d


def glass():
    return render(glass_drawing(), "Arial")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--vidro", action="store_true")
    modes.add_argument("--web", action="store_true")
    modes.add_argument("--cpu", action="store_true", help="Usar o driver 3D por software")
    args = parser.parse_args()
    if args.web:
        Path("estudio.html").write_text(studio().html(animate=True), encoding="utf8")
        Path("vidro.svg").write_text(glass(), encoding="utf8")
    elif args.vidro:
        glass_drawing().show_pc("Liquid Glass")
    else:
        studio().show_pc(animate=True, driver="cpu" if args.cpu else "auto")
