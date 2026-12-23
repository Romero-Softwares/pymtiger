"""Execute python -m exemplos.cenas.exemplo_sinuca. Arraste para trás e solte."""
from math import hypot
from random import Random

from pymtiger.billiards import POCKETS, RADIUS, WIDTH, Table
from pymtiger.drawing import Drawing
from pymtiger.game import GameWindow

COLORS = ("fffbed", "ffbf27", "4277ed", "f34638", "ae66ea", "ff7928", "31cf90")


class Game(GameWindow):
    def __init__(self):
        self.reset()
        self.board = None
        super().__init__("PyMTiger   /   Sinuca · Seis bolas", 1000, 630)

    def reset(self):
        self.table = Table()
        self.paused = False
        self.cancel_aim()

    def cancel_aim(self):
        self.origin = None
        self.aim = (0, 0)

    @property
    def playing(self):
        return not self.paused and self.table.moving

    def update(self, seconds):
        self.table.advance(seconds)

    def on_key(self, name, shift):
        if name.lower() == "r":
            self.reset()
        elif name.lower() == "p":
            self.paused = not self.paused
            self.cancel_aim()

    def on_pointer(self, x, y, down):
        if down:
            if not (self.paused or self.table.moving or self.table.won):
                self.origin = x, y
        elif self.on_move(x, y):
            dx, dy = self.aim
            self.cancel_aim()
            if hypot(dx, dy) >= 4:
                self.table.shoot(dx / 40, dy / 40)

    def on_move(self, x, y):
        if self.origin is None:
            return False
        self.aim = ((self.origin[0] - x) / self.scale, (self.origin[1] - y) / self.scale)
        return True

    def position(self, x, y):
        return (self.width / 2 + (900 * x / WIDTH - 450) * self.scale,
                self.height / 2 + (900 * y / WIDTH - 200) * self.scale)

    def background_board(self):
        c = Drawing(self.width, self.height)
        s = self.scale
        left, top = self.position(0, 0)
        c.rect(0, 0, self.width, self.height, "#101919")
        c.text(left-20*s, top-73*s, "SINUCA   /   SEIS BOLAS", "#efc988", max(1, round(20*s)))
        for pad, color in [(38, "#37211a"), (34, "#9b6241"), (30, "#68402d"),
                           (20, "#271b18"), (16, "#154e43"), (4, "#278071")]:
            c.rect(left-pad*s, top-pad*s, (900+2*pad)*s, (450+2*pad)*s, color, pad*s)
        c.gradient(left, top, max(1, round(900*s)), max(1, round(450*s)),
                   "#167968", "#08534c")
        rng = Random(42)
        for _ in range(450):
            c.circle(left+rng.random()*900*s, top+rng.random()*450*s, .6*s, "#17685e")
        for pocket in POCKETS:
            x, y = self.position(*pocket)
            for radius, color in [(24, "#bc8f57"), (22, "#342924"), (20, "#080d0d")]:
                c.circle(x, y, radius*s, color)
        c.text(self.width/2, top+495*s,
               "Arraste para trás e solte para bater     •     P   Pausa     •     R   Reiniciar",
               "#c1d6ce", max(1, round(15*s)), "middle")
        return c

    def draw(self, frame):
        if self.board is None or (self.board.width, self.board.height) != (self.width, self.height):
            self.scale = max(.001, min(self.width / 1000, self.height / 630))
            self.board = self.background_board()
            self.cancel_aim()
        frame.group(0, 0, self.board)
        s, t = self.scale, self.table
        dx, dy = self.aim
        power = hypot(dx, dy)
        status = "Pausa" if self.paused else "Mesa limpa!" if t.won else "Encaçape as seis coloridas"
        if power:
            status = f"Força {min(100, round(power / 2))}%"
        left, top = self.position(0, 0)
        frame.text(left+920*s, top-73*s, f"{status}      Tacadas  {t.shots}      Faltas  {t.fouls}",
                   "#f4efe1", max(1, round(16*s)), "end")
        r = RADIUS * 900 / WIDTH * s
        for b in t.balls:
            x, y = self.position(b.x, b.y)
            if power and not b.number:
                length = 150*s/power
                frame.segment(x, y, x+length*dx, y+length*dy, "#ffffff", dashed=True)
            frame.circle(x+2*s, y+3*s, r+s, "#103a34")
            rgb = bytes.fromhex(COLORS[b.number])
            for i in range(9):
                color = "#" + "".join(f"{int(v * (.46 + .067*i)):02x}" for v in rgb)
                frame.circle(x-i*.32*s, y-i*.38*s, r-i*.8*s, color)
            frame.circle(x-4*s, y-5*s, 1.7*s, "#ffffff")


if __name__ == "__main__":
    Game().run()
