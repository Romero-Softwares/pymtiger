"""Sinuca plana em metros e segundos, com bolas de mesma massa."""
from dataclasses import dataclass
from math import hypot, isfinite

WIDTH, HEIGHT = 2.54, 1.27
RADIUS = 0.028575
POCKETS = tuple((x, y) for x in (0, WIDTH / 2, WIDTH) for y in (0, HEIGHT))
STEP = 1 / 480


@dataclass
class Ball:
    number: int
    x: float
    y: float
    vx: float = 0
    vy: float = 0

    def __post_init__(self):
        if type(self.number) is not int or self.number < 0:
            raise ValueError("Número de bola inválido")
        if any(type(value) not in (int, float) or not isfinite(value)
               for value in (self.x, self.y, self.vx, self.vy)):
            raise ValueError("Estado da bola deve conter valores finitos")


def collide(a, b):
    dx, dy = b.x - a.x, b.y - a.y
    distance = hypot(dx, dy)
    if distance >= 2 * RADIUS:
        return
    nx, ny = (dx / distance, dy / distance) if distance else (1, 0)
    correction = RADIUS - distance / 2
    a.x -= nx * correction
    a.y -= ny * correction
    b.x += nx * correction
    b.y += ny * correction
    approach = (a.vx - b.vx) * nx + (a.vy - b.vy) * ny
    if approach > 0:
        impulse = approach * (1 + .96) / 2
        a.vx -= impulse * nx
        a.vy -= impulse * ny
        b.vx += impulse * nx
        b.vy += impulse * ny


class Table:
    def __init__(self):
        self.balls = [Ball(0, WIDTH / 4, HEIGHT / 2)]
        for row in range(3):
            for j in range(row + 1):
                self.balls.append(Ball(len(self.balls), WIDTH * .72 + row * .050,
                                       HEIGHT / 2 + (j - row / 2) * .058))
        self.shots = self.fouls = 0
        self._remaining = 0.0

    @property
    def moving(self):
        return any(b.vx or b.vy for b in self.balls)

    @property
    def won(self):
        return not self.moving and not any(b.number for b in self.balls)

    def shoot(self, vx, vy):
        if type(vx) not in (int, float) or type(vy) not in (int, float):
            return False
        speed = hypot(vx, vy)
        if self.moving or self.won or not isfinite(speed) or speed <= 0:
            return False
        cue = self.balls[0]
        scale = min(1, 5 / speed)
        cue.vx, cue.vy = vx * scale, vy * scale
        self.shots += 1
        return True

    def advance(self, seconds):
        """Limita a recuperação após pausas da janela a 250 ms."""
        if (type(seconds) not in (int, float)
                or not isfinite(seconds) or seconds < 0):
            raise ValueError("Intervalo inválido")
        if not self.moving:
            self._remaining = 0.0
            return
        self._remaining += min(seconds, .25)
        while self._remaining + 1e-12 >= STEP:
            if not self.moving:
                self._remaining = 0
                break
            self._remaining -= STEP
            self._step()
        if not self.moving:
            self._remaining = 0.0

    def _step(self):
        for b in self.balls.copy():
            b.x += b.vx * STEP
            b.y += b.vy * STEP
            if any(hypot(b.x - x, b.y - y) < .056 for x, y in POCKETS):
                self.balls.remove(b)
                if not b.number:
                    self.fouls += 1
                continue
            speed = hypot(b.vx, b.vy)
            if speed:
                drag = max(0, 1 - .34 * STEP / speed)
                b.vx *= drag
                b.vy *= drag
        for i, a in enumerate(self.balls):
            for b in self.balls[i + 1:]:
                collide(a, b)
        for b in self.balls:
            if b.x < RADIUS or b.x > WIDTH - RADIUS:
                b.vx = (.8 if b.x < RADIUS else -.8) * abs(b.vx)
                b.x = max(RADIUS, min(WIDTH - RADIUS, b.x))
            if b.y < RADIUS or b.y > HEIGHT - RADIUS:
                b.vy = (.8 if b.y < RADIUS else -.8) * abs(b.vy)
                b.y = max(RADIUS, min(HEIGHT - RADIUS, b.y))
        if not self.moving and (not self.balls or self.balls[0].number):
            # Sete posições distintas para no máximo seis obstáculos.
            for i in range(7):
                x, y = WIDTH / 4 + i * .13, HEIGHT / 2
                if all(hypot(b.x - x, b.y - y) > 2 * RADIUS for b in self.balls):
                    self.balls.insert(0, Ball(0, x, y))
                    break
