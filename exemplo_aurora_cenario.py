"""Cenário vetorial da Estação Aurora."""
from functools import lru_cache
from math import cos, floor, sin

from pymtiger.colors import mix


def panel(paint, left, bottom, right, top, color):
    paint([(left, bottom), (right, bottom), (right, top), (left, top)], color)


def wall(paint, tile, window, seed):
    def box(*args):
        panel(paint, *args)

    box(0, 0, 1, 1, "#101b29")
    for i, color in enumerate(("#233442", "#384f60", "#506779", "#637b89",
                               "#718896", "#8197a1", "#627887", "#344958")):
        box(.035, .1+i*.1, .965, .2+i*.1, color)
    for x in (.015, .935):
        box(x, .07, x+.05, .94, "#1e3040")
        box(x, .07, x+.009, .94, "#839ba8")
        for y in (.14, .81):
            box(x+.018, y, x+.034, y+.017, "#0d1926")
    box(.055, .04, .945, .052, "#70e0e6")
    box(.08, .92, .92, .938, "#465969")
    if tile == "G":
        for x, color in ((.09, "#352632"), (.13, "#c16c27"), (.16, "#ffb638"),
                         (.19, "#fff5ac"), (.23, "#f9a432"), (.26, "#693823")):
            box(x, 0, 1-x, 1-x, color)
        for i in range(9):
            box(.27, i*.08, .73, i*.08+.018, "#ffc75a")
    elif window:
        box(.07, .19, .93, .88, "#152433")
        box(.085, .205, .915, .865, "#adc4cc")
        box(.095, .22, .905, .855, "#243849")
        # Céu ao entardecer e silhuetas de duas cadeias de montanhas.
        for i in range(24):
            t = i / 23
            color = "#%02x%02x%02x" % (round(255-201*t), round(196-89*t), round(127+38*t))
            box(.12, .43+i*.016, .88, .447+i*.016, color)
        for layer, color in enumerate(("#966f78", "#414b63")):
            for i in range(8):
                x = .12+i*.095
                peak = .48 + ((i*17+seed*7+layer*3) % 11)*.012 - layer*.065
                paint([(x, .39), (x+.047, peak), (x+.095, .39)], color)
        box(.12, .25, .88, .425, "#293c51")
        for i in range(12):
            x = .12+i*.062
            y = .32 + ((i*7+seed) % 9)*.015
            box(x, .25, x+.053, y, "#172b40")
            for j in range(3):
                box(x+.009, y-.023-j*.022, x+.032, y-.016-j*.022, "#ffcc83")
        for x in (.32, .65):
            box(x, .245, x+.022, .818, "#152536")
            box(x, .245, x+.004, .818, "#f9cc98")
        box(.12, .63, .88, .647, "#213446")
        box(.065, .18, .935, .203, "#e4bb8e")
    else:
        for x in (.11, .51):
            box(x, .2, x+.38, .83, "#243746")
            box(x+.009, .21, x+.37, .82, "#617888")
            # Aço escovado com horizonte escuro e reflexo frio do teto.
            stops = ("#263648", "#52687a", "#314457", "#8199a7", "#465e70")
            for i in range(20):
                j, t = divmod(i, 5)
                box(x+.014, .22+i*.0295, x+.36, .22+(i+1)*.0295,
                    mix(stops[j], stops[j+1], t/5))
            box(x+.014, .72, x+.36, .728, "#839dac")
            for i in range(6):
                box(x+.06, .28+i*.024, x+.31, .291+i*.024, "#1b2c3b")
            box(x+.04, .63, x+.12, .65, "#f5b259")
            box(x+.04, .59, x+.24, .6, "#afc1c4")


@lru_cache(maxsize=256)
def wall_mesh(bx, by, vertical, tile, window, seed):
    polygons = []

    def face(points, color):
        polygons.append((tuple((bx if vertical else bx+u,
                                by+u if vertical else by, z) for u, z in points), color))

    wall(face, tile, window, seed)
    return tuple(polygons)


# Peitoris metálicos dentro da margem de colisão de 0,18 da câmera.
SILLS = ((3.065, 1.004, .18, 3.935, 1.15, .203),
         (7.065, 7.85, .18, 7.935, 7.996, .203))


def sill_faces(bounds):
    x, y, z, right, back, top = bounds
    bottom = ((x,y,z), (right,y,z), (right,back,z), (x,back,z))
    upper = tuple((a,b,top) for a,b,_ in bottom)
    yield upper, "#839dac"
    yield bottom[::-1], "#35455c"
    for i in range(4):
        yield (bottom[i-1], bottom[i], upper[i], upper[i-1]), "#617888"


def station_faces(camera):
    """Faces em coordenadas do mapa, com altura no último eixo."""
    for bounds in SILLS:
        yield from sill_faces(bounds)
    for y, row in enumerate(camera.rows):
        for x, cell in enumerate(row):
            if cell != ".":
                continue
            if x == 0 or row[x-1] != ".":
                end = x + 1
                while end < len(row) and row[end] == ".":
                    end += 1
                for z, color in ((0, "#35455c"), (1, "#101d2a")):
                    yield ((x,y,z), (end,y,z), (end,y+1,z), (x,y+1,z)), color
            layers = [(0, .004, "#485b74"), (1, .019, "#273948")]
            if (x+y) % 2 == 0:
                layers.extend(((1, .11, "#324958"), (1, .17, "#476373"),
                               (1, .22, "#17232f"), (1, .25, "#89bdca"),
                               (1, .27, "#e2ffff")))
            for i, (z, margin, color) in enumerate(layers):
                a, b = margin, 1-margin
                height = z - i*.0002 if z else .0001
                yield tuple((x+u,y+v,height) for u,v in ((a,a),(a,b),(b,b),(b,a))), color
            for dx, dy in ((0,-1), (0,1), (-1,0), (1,0)):
                tile = camera.tile(x+dx, y+dy)
                if tile == ".":
                    continue
                window = bool(dy and y+dy in (0, len(camera.rows)-1) and tile == "#")
                faces = wall_mesh(x+(dx>0), y+(dy>0), bool(dx), tile, window, x+y)
                # Separação mínima entre acabamentos para evitar cintilação.
                for i, (points, color) in enumerate(faces):
                    offset = i*.00004
                    yield tuple((a-dx*offset,b-dy*offset,z) for a,b,z in points), color


def station(frame, camera, width, height):
    project = camera.projector(width, height)
    frame.rect(0, 0, width, height, "#101b29")

    def draw(vertices, color):
        points = project(vertices)
        if points:
            frame.polygon(points, color, color, .7)

    # Ao longo de cada raio a distância em células só aumenta.
    # Pintar de trás para frente oculta salas atrás de paredes sólidas.
    cx, cy = floor(camera.x), floor(camera.y)
    lights = []
    visible = set()
    walls = list(camera.walls(width, height, visited=visible))
    cells = [(abs(x-cx)+abs(y-cy), x, y) for x, y in visible]
    for distance, x, y in sorted(cells, reverse=True):

        def surface(z, color, margin=0):
            a, b = margin, 1-margin
            draw([(x+u, y+v, z) for u, v in ((a,a), (a,b), (b,b), (b,a))], color)

        surface(0, "#35455c")
        surface(0, "#485b74", .004)
        surface(1, "#101d2a")
        surface(1, "#273948", .019)
        if (x+y) % 2 == 0:
            for r, color in ((.11, "#324958"), (.17, "#476373"), (.22, "#17232f"),
                             (.25, "#89bdca"), (.27, "#e2ffff")):
                surface(1, color, r)
            # O reflexo das luminárias é desenhado depois dos ladrilhos.
            lights.append((x, y))

        for dx, dy in ((0,-1), (0,1), (-1,0), (1,0)):
            tile = camera.tile(x+dx, y+dy)
            if tile == ".":
                continue
            window = dy and y+dy in (0, len(camera.rows)-1) and tile == "#"
            bx, by = x+(dx > 0), y+(dy > 0)

            def ground(points, color):
                draw([(bx+u*abs(dy)-v*dx, by+u*abs(dx)-v*dy, 0)
                      for u, v in points], color)

            if window:
                # Faixas de sol interrompidas pelos montantes e pela travessa.
                for start, end in ((.12,.32), (.342,.65), (.672,.88)):
                    for a, b, color in ((.2,.33,"#bd9169"), (.33,.52,"#af8262"),
                                        (.52,.65,"#966f59"), (.68,.84,"#805f51")):
                        ground([(u+.13*v, v) for u,v in ((start,a),(end,a),(end,b),(start,b))], color)
            for v, color in ((.1,"#253848"), (.055,"#172736"), (.018,"#0e1926")):
                panel(ground, 0, 0, 1, v, color)
            if dx*(bx-camera.x) + dy*(by-camera.y) <= 0:
                continue

            # Evita projetar cada detalhe de paredes fora da tela.
            def vertex(u, z):
                return bx+u*abs(dy), by+u*abs(dx), z

            if not project([vertex(0, 0), vertex(1, 0), vertex(1, 1), vertex(0, 1)]):
                continue
            for vertices, color in wall_mesh(bx, by, bool(dx), tile, bool(window), x+y):
                draw(vertices, color)

            # O brilho se desloca na superfície conforme a posição da câmera.
            offset = camera.y-by if dx else camera.x-bx
            normal = abs(camera.x-bx if dx else camera.y-by)
            center = (.5*normal + .45*offset)/(normal+.45)
            if window:
                spans = ((.12,.32), (.342,.65), (.672,.88))
                low, high = .65, .815
                shades = ("#819bb1", "#acc1ce")
            elif tile != "G":
                spans = ((.124,.47), (.524,.87))
                low, high = .51, .58
                shades = ("#96abb6", "#c3d3d9")
            else:
                continue
            for left, right in spans:
                for radius, tint in zip((.035, .009), shades):
                    a, b = max(left, center-radius), min(right, center+radius)
                    if a < b:
                        draw([vertex(a, low), vertex(b, low),
                              vertex(b, high), vertex(a, high)], tint)

    for x, y in lights:
        for a, color in ((.15, "#526982"), (.22, "#607d94"), (.27, "#7895a8")):
            b = 1-a
            draw([(x+u, y+v, -1) for u,v in ((a,a),(a,b),(b,b),(b,a))], color)

    # Imagem virtual abaixo do piso. Cada faixa usa a profundidade da face visível.
    focal = .65 * max(width, height)
    c, s = cos(camera.angle), sin(camera.angle)

    def mirror(u, half, k):
        depth, side = focal/(2*half), (u-width/2)/(2*half)
        return (camera.x + depth*c - side*s, camera.y + depth*s + side*c, (1-k)/2)

    for (x, y, vertical), left, right, a, b in walls:
        gold = camera.tile(x, y) == "G"
        glass = not vertical and y in (0, len(camera.rows)-1)
        bands = [(1.08, 1.105, "#46707c")]
        if gold:
            bands += [(1.12, 1.45, "#a8743e"), (1.45, 1.8, "#78573e")]
        elif glass:
            bands += [(1.5, 1.82, "#635463"), (1.82, 2.05, "#916f61"),
                      (2.05, 2.24, "#75616a"), (2.3, 2.6, "#495b71")]
        for low, high, color in bands:
            draw([mirror(left,a,low), mirror(right,b,low),
                  mirror(right,b,high), mirror(left,a,high)], color)
