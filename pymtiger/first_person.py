"""Câmera em primeira pessoa e projeção de mapas de células quadradas."""
from math import atan2, ceil, cos, floor, hypot, inf, radians, sin, tan


class Camera:
    """Cada ponto é uma passagem. Os demais caracteres representam paredes."""

    def __init__(self, rows, x, y, angle=0.0):
        self.rows = tuple(rows)
        self.x, self.y, self.angle = x, y, angle
        self.pitch = 0.0
        if not self.free(x, y):
            raise ValueError("Posição inicial bloqueada")

    def look(self, yaw, pitch):
        self.angle += yaw
        # Mantém os cantos da imagem no semiplano frontal dos raios.
        limit = radians(50)
        self.pitch = min(limit, max(-limit, self.pitch + pitch))

    def tile(self, x, y):
        if 0 <= y < len(self.rows) and 0 <= x < len(self.rows[y]):
            return self.rows[y][x]
        return "#"

    def free(self, x, y):
        return all(self.tile(floor(x + dx), floor(y + dy)) == "."
                   for dx in (-.18, .18) for dy in (-.18, .18))

    def move(self, forward, right=0):
        """Subpassos evitam atravessar paredes e permitem deslizar nas laterais."""
        steps = max(1, ceil(hypot(forward, right) / .15))
        c, s = cos(self.angle), sin(self.angle)
        dx = (forward * c - right * s) / steps
        dy = (forward * s + right * c) / steps
        for _ in range(steps):
            if self.free(self.x + dx, self.y):
                self.x += dx
            if self.free(self.x, self.y + dy):
                self.y += dy

    def ray(self, offset, *, visited=None):
        """Percorre a grade até atingir uma face. Retorna profundidade e face."""
        c, s = cos(self.angle), sin(self.angle)
        dx, dy = c - s * offset, s + c * offset
        x, y = floor(self.x), floor(self.y)
        sx, sy = (1 if dx > 0 else -1), (1 if dy > 0 else -1)
        ux, uy = abs(1 / dx) if dx else inf, abs(1 / dy) if dy else inf
        tx = (x + (sx > 0) - self.x) / dx if dx else inf
        ty = (y + (sy > 0) - self.y) / dy if dy else inf
        while True:
            if visited is not None:
                visited.add((x, y))
            vertical = tx < ty
            if vertical:
                distance = tx
                tx += ux
                x += sx
            else:
                distance = ty
                ty += uy
                y += sy
            if self.tile(x, y) != ".":
                return distance, (x, y, vertical)

    def walls(self, width, height, *, visited=None):
        """Agrupa raios da mesma face em um trapézio para desenho vetorial."""
        focal = max(width * .65, height * .65)
        # A borda mais próxima do teto ou piso abrange mais células.
        front = focal*cos(self.pitch) - height/2*abs(sin(self.pitch))
        span = atan2(width/2, front)
        def edge(i):
            return width/2 + focal*tan((2*i/count - 1)*span)

        count = max(1, min(480, width))
        depth, face = self.ray(tan((1/count - 1)*span), visited=visited)
        left = edge(0)
        first = last = focal / (2 * depth)
        for i in range(1, count):
            depth, hit = self.ray(tan(((2*i + 1)/count - 1)*span), visited=visited)
            half = focal / (2 * depth)
            if hit != face:
                yield face, left, edge(i), first, last
                left, first, face = edge(i), half, hit
            last = half
        yield face, left, edge(count), first, last

    def projector(self, width, height):
        """Projeta polígonos convexos (x, y, z), com piso em 0 e teto em 1."""
        c, s = cos(self.angle), sin(self.angle)
        focal = .65 * max(width, height)
        cp, sp = cos(self.pitch), sin(self.pitch)
        near = .03

        def project(vertices):
            points = []
            for x, y, z in vertices:
                dx, dy = x - self.x, y - self.y
                depth, down = dx*c + dy*s, .5 - z
                points.append((dy*c - dx*s, down*cp + depth*sp, depth*cp - down*sp))
            if not points or all(d < near for _, _, d in points):
                return ()
            # Recorte antes da divisão para faces que cruzam a câmera.
            result = []
            a, b, depth = points[-1]
            for u, v, d in points:
                if (depth < near) != (d < near):
                    t = (near - depth) / (d - depth)
                    result.append((width/2 + focal*(a + t*(u-a))/near,
                                   height/2 + focal*(b + t*(v-b))/near))
                if d >= near:
                    result.append((width/2 + focal*u/d, height/2 + focal*v/d))
                a, b, depth = u, v, d
            if (max(x for x, _ in result) < 0 or min(x for x, _ in result) > width
                    or max(y for _, y in result) < 0 or min(y for _, y in result) > height):
                return ()
            return result

        return project
