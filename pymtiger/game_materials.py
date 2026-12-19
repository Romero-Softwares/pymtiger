"""Materiais vetoriais para cenas em primeira pessoa com piso em z=0."""
from math import cos, sin, sqrt, tau

from .colors import mix


def _ring(n):
    return tuple((cos(tau*i/n), sin(tau*i/n)) for i in range(n))


_ROUND = _ring(36)
_SMALL = _ring(14)


def polished_sphere(frame, camera, width, height, x, y, radius, enamel=False):
    """Desenha a esfera, sua sombra e uma imagem virtual sob o piso.

    Chamar após desenhar o piso da célula, antes das paredes mais próximas.
    A iluminação usa um ambiente de estúdio aproximado em espaço de tela.
    """
    dx, dy = x-camera.x, y-camera.y
    c, s = cos(camera.angle), sin(camera.angle)
    front, side = dx*c+dy*s, dy*c-dx*s
    cp, sp = cos(camera.pitch), sin(camera.pitch)
    focal = .65*max(width, height)
    project = camera.projector(width, height)

    def image(reflected):
        down = .5 + radius if reflected else .5 - radius
        depth, vertical = front*cp-down*sp, down*cp+front*sp
        if depth <= radius:
            return
        # Limites das tangentes à esfera nos planos horizontal e vertical.
        k = depth*depth-radius*radius
        cx = width/2 + focal*side*depth/k
        cy = height/2 + focal*vertical*depth/k
        rx = focal*radius*sqrt(k+side*side)/k
        ry = focal*radius*sqrt(k+vertical*vertical)/k
        if cx+rx < 0 or cx-rx > width or cy+ry < 0 or cy-ry > height:
            return

        def oval(u, v, a, b, color):
            if reflected:
                v = -v
                color = mix(color, "#435671", .69)
            ring = _ROUND if a*rx > 18 else _SMALL
            points = [(cx+rx*(u+a*i), cy+ry*(v+b*j)) for i, j in ring]
            frame.polygon(points, color, color, .7)

        oval(0, 0, 1, 1, "#6895ad" if enamel else "#192c47")
        dark, light = ("#542d36", "#ba6054") if enamel else ("#293e60", "#a2bdd5")
        steps = 6 if reflected or rx < 25 else 18
        for i in range(steps):
            t = i/steps
            r = .97-.76*t
            oval(.02-.15*t, -.57*t, r, r, mix(dark, light, t))
        if not enamel:
            # Horizonte curvo e reflexo da luz fria na borda do metal.
            oval(0, .29, .91, .39, "#405577")
            oval(.73, .04, .21, .32, "#607f99")
        for u, v, tint in ((-.34, -.4, "#ffffff"), (.72, -.36, "#95f6ff"),
                           (.52, .61, "#fff6db")):
            for size, strength in ((.135, .2), (.09, .48), (.047, 1)):
                oval(u, v, size, size, mix(light, tint, strength))

    image(True)
    for scale, shade in ((1.18, "#31425c"), (.92, "#203149"), (.63, "#101c31")):
        points = project([(x+radius*scale*(u+.28), y+radius*scale*.78*v, 0)
                          for u, v in _SMALL])
        if points:
            frame.polygon(points, shade, shade, .7)
    image(False)
