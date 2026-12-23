"""Painel de capacidade com dados locais simulados."""
import argparse

from pymtiger import AdaptiveRow, Card, Column, Mesh, Progress, Scene3D, Screen, Table
from pymtiger import Gradient
from exemplos.graficos.exemplo_acabamento import PAPEL, acabamento, polir


def criar_tela():
    volumes = ("Projetos", "Mídia", "Backups")
    colors = ("#008797", "#ed591d", "#bb1451")
    samples = {"Hoje": (86, 64, 42), "Ontem": (60, 72, 31)}
    scene = Scene3D("01    /    Ocupação por volume", pitch=23, distance=6)
    rings = [scene.add(Mesh.torus(), position=(0, i-1, 0), color=color, wire_color=color)
             for i, color in enumerate(colors)]
    radial = Scene3D("02    /    Ocupação em arcos", pitch=62, yaw=0, distance=6)
    arcs = [radial.add(Mesh.torus(), color=color, wire_color=color, rotation=(0, 90, 0))
            for color in colors]

    towers = Scene3D("03    /    Capacidade por volume", pitch=18, yaw=-18, distance=8)
    shares = Scene3D("04    /    Participação no uso", pitch=41, yaw=0, distance=6)
    slices = [shares.add(Mesh.sector(), color=color, wire_color=color) for color in colors]
    scenes = (scene, radial, towers, shares)
    profile = [(-.45, -.25), (0, -.42), (.45, -.25), (.45, .25), (0, .42), (-.45, .25)]
    prism = Mesh.extrude(profile)
    for i in range(3):
        for level, thickness, tint in ((-.05, .1, "#506080"), (2.52, .04, "#c0d5ef")):
            towers.add(prism, rotation=(-90, 0, 0), scale=(1, 1, thickness),
                       position=((i-1)*1.25, level, 0), color=tint, wire_color=tint)
    bars = [towers.add(prism, rotation=(-90, 0, 0), color=color, wire_color=color)
            for color in colors]

    def update(day):
        start = 0
        for part, used in zip(slices, samples[day]):
            sweep = 351 * used / sum(samples[day])
            part.mesh = Mesh.sector(.76, 1.5, .42, start=start, sweep=sweep)
            start += sweep + 3
        for i, (bar, used) in enumerate(zip(bars, samples[day])):
            height = used / 40
            bar.scale = (1, 1, height)
            bar.position = ((i-1)*1.25, height/2, 0)
        for ring, used in zip(rings, samples[day]):
            ring.mesh = Mesh.torus(.4 + used/100, .13)
        for i, arc in enumerate(arcs):
            arc.mesh = Mesh.torus(1.45 - .38*i, .145, segments=48,
                                  sweep=360*samples[day][i]/100)

    def usage():
        return samples[period.value]

    polir(scene)
    meters = [Progress(label, lambda i=i: usage()[i]/100, color=colors[i], effects=PAPEL)
              for i, label in enumerate(volumes)]
    total = Card("ESPAÇO LIVRE", lambda: f"{300-sum(usage())} GB", "300 GB de capacidade", effects=PAPEL)
    table = Table(("Volume", "Usado", "Livre"),
                  lambda: [(name, f"{n} GB", f"{100-n} GB") for name, n in zip(volumes, usage())])
    summary = Column(total, *meters, weights=(1.5, 1, 1, 1))
    breakdown = Column(
        Card("ESPAÇO USADO", lambda: f"{sum(usage())} GB", "Participação por volume"),
        *(Progress(label, lambda i=i: usage()[i]/sum(usage()), color=colors[i])
          for i, label in enumerate(volumes)), weights=(1.5, 1, 1, 1))
    app = Screen("Órbita / Armazenamento", {
        "Visão geral": AdaptiveRow(scene, summary, weights=(3, 2)),
        "Arcos": AdaptiveRow(radial, summary, weights=(3, 2)),
        "Volumes": table,
        "Torres": AdaptiveRow(towers, summary, weights=(3, 2)),
        "Distribuição": AdaptiveRow(shares, breakdown, weights=(3, 2)),
    })
    piscina = Gradient(("#ffffff", "#aaf4ef", "#47cfda"), 35)
    acabamento(app, piscina, "#005862", "#103c42")
    status = "Simulação / 100 GB cada"
    angle = 0
    app.status = f"{status} / Giro 0°"
    period = app.selector("Período", samples, update)
    update(period.value)

    def perspective(on):
        for view, distance in zip(scenes, (6, 6, 8, 6)):
            view.distance = distance if on else None

    def wireframe(on):
        for view in scenes:
            view.wireframe = on

    def portrait(on):
        app.width, app.height = (480, 920) if on else (1000, 560)

    def rotate():
        nonlocal angle
        angle = (angle + 30) % 360
        app.status = f"{status} / Giro {angle}°"
        for view in scenes:
            view.yaw = (view.yaw + 30) % 360

    app.toggle("Perspectiva", perspective, checked=True)
    app.toggle("Malha", wireframe)
    app.toggle("Retrato", portrait)
    app.button("Girar 30°", rotate)
    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--backend", default="browser", choices=("browser", "pc", "qt", "x11"))
    criar_tela().run(backend=parser.parse_args().backend)
