"""Execute python -m exemplos.cenas.exemplo_primeira_pessoa e encontre o portal dourado."""
from functools import lru_cache
from itertools import groupby
from math import cos, exp, hypot, pi, sin

from exemplos.cenas.exemplo_aurora_cenario import SILLS, station, station_faces
from pymtiger.drawing import Command, Drawing
from pymtiger.first_person import Camera
from pymtiger.game import FrameMonitor, GameWindow


# Rugosidade e fração metálica por acabamento. Luzes preservam a cor emissiva.
MATERIALS = {
    "#35455c": (.38, .15), "#485b74": (.32, .15),
    "#617888": (.36, .85), "#839dac": (.28, .9), "#839ba8": (.31, .8),
    "#c16c27": (.35, .9), "#ffb638": (.27, .85), "#adc4cc": (.22, .05),
    "#70e0e6": (-1, 0), "#e2ffff": (-1, 0), "#fff5ac": (-1, 0),
}


MAP = (
    "#############",
    "#.....#....G#",
    "###.#.#.###.#",
    "#...#...#...#",
    "#.#######.#.#",
    "#...#.....#.#",
    "#.#.#.#####.#",
    "#.#.........#",
    "#############",
)


WINDOW_MASKS = tuple(
    sum(1 << x for x, tile in enumerate(MAP[edge]) if tile == "#" and MAP[inside][x] == ".")
    for edge, inside in ((0, 1), (-1, -2))
)


@lru_cache(maxsize=4)
def _minimap_background(u):
    layer = Drawing(17*u, 13*u)
    layer.rect(u, u, 15*u, 11*u, "#091523", u)
    for y, row in enumerate(MAP):
        x = 0
        for cell, cells in groupby(row):
            length = len(list(cells))
            if cell != ".":
                color = "#ffcf62" if cell == "G" else "#476079"
                layer.rect((2+x)*u, (2+y)*u, length*u, u, color)
            x += length
    return tuple(layer.commands)


class Game(GameWindow):
    target_fps = 60
    renderer = None
    bgra = False
    _scene_cache = None

    def render_size(self):
        return tuple(max(1, round(n * self.render_scale / 100))
                     for n in (self.width, self.height))

    def run_gl(self):
        import sys
        from pymtiger.game_gl import mesh_session
        from warnings import warn

        started = False

        def play(renderer):
            nonlocal started
            started = True
            self.renderer = renderer
            self.bgra = sys.platform == "win32"
            self.refresh()
            return self.run()

        try:
            return mesh_session(station_faces(self.camera), self.render_size(), play,
                                materials=MATERIALS)
        except (RuntimeError, OSError) as error:
            if started:
                raise
            warn(f"OpenGL indisponível ({error}). Usando modo vetorial.", RuntimeWarning)
            return self.run()
        finally:
            self._presentation.clear()
            self._scene_cache = None
            self.renderer = None
            self.bgra = False

    playing = False
    fast_polygons = True
    full_redraw = True
    capture_mouse = True
    control_keys = frozenset(("w", "a", "s", "d", "up", "down", "left", "right", "q", "e"))

    def __init__(self, *, lighting=False, pbr=False, reflections=True, stats=False,
                 render_scale=100):
        if not 1 <= render_scale <= 100:
            raise ValueError("Escala de renderização fora de 1 a 100")
        self.render_scale = render_scale
        self._presentation = {}
        self.lighting = lighting or pbr
        self.pbr = pbr
        self.reflections = reflections
        self.frame_monitor = FrameMonitor() if stats else None
        self.reset()
        super().__init__("PyMTiger   /   Estação Aurora", 960, 600)

    def reset(self):
        self.sun_phase = 0.
        self.camera = Camera(MAP, 1.5, 1.5)
        self.held = set()
        self.release_controls()
        self.won = False

    def release_controls(self):
        self.held.clear()
        self.velocity = (0.0, 0.0)
        self.drag = None
        self.playing = False
        self.last_tick = None
        self.shimmer = False

    def set_control(self, key, down):
        if self.won or down == (key in self.held):
            return
        if self.playing:
            self.refresh(reuse=True)
            if self.won:
                return
        if down:
            self.held.add(key)
        else:
            self.held.discard(key)
        if not self.held and not any(self.velocity):
            self.playing = self.shimmer = False
            self.last_tick = None
        elif not self.playing:
            self.playing = True
            self.refresh()

    def update(self, seconds):
        self.sun_phase = (self.sun_phase + seconds*pi/30) % (2*pi)
        keys = self.held
        dt = min(seconds, .05)
        turn = ("right" in keys or "e" in keys) - ("left" in keys or "q" in keys)
        tilt = ("up" in keys) - ("down" in keys)
        forward = ("w" in keys) - ("s" in keys)
        right = ("d" in keys) - ("a" in keys)
        self.camera.look(turn * 2.4 * dt, tilt * 1.6 * dt)
        speed = 2.2 / max(1, hypot(forward, right))
        # Integra a velocidade exponencial no intervalo inteiro do quadro.
        tau = .085 if forward or right else .05
        blend = 1 - exp(-dt / tau)
        vf, vr = self.velocity
        df = (forward * speed - vf) * blend
        dr = (right * speed - vr) * blend
        self.velocity = vf + df, vr + dr
        self.walk(forward * speed * dt - tau * df, right * speed * dt - tau * dr)
        if not (forward or right) and hypot(*self.velocity) < .01:
            self.velocity = (0.0, 0.0)
            if not keys:
                self.playing = self.shimmer = False
                self.last_tick = None

    def walk(self, forward, right):
        cam = self.camera
        cam.move(forward, right)
        self.won = (cam.x - 11.5) ** 2 + (cam.y - 1.5) ** 2 < .9 ** 2
        if self.won:
            self.release_controls()

    def on_key(self, name, shift):
        key = name.lower()
        if key == "escape":
            self.release_controls()
            self.window_command = "close"
        elif key == "r":
            self.reset()
        elif not self.won:
            cam = self.camera
            turn = (key in ("right", "e")) - (key in ("left", "q"))
            cam.look(turn * pi / 16, ((key == "up") - (key == "down")) * pi / 24)
            forward = (key == "w") - (key == "s")
            self.walk(.2 * forward, .2 * ((key == "d") - (key == "a")))

    def on_pointer(self, x, y, down):
        self.drag = (x, y) if down else None

    def on_move(self, x, y):
        if self.drag is None or self.won:
            return False
        px, py = self.drag
        self.drag = (x, y)
        return self.on_relative_move(x - px, y - py)

    def on_relative_move(self, dx, dy):
        if self.won or not (dx or dy):
            return False
        sensitivity = pi / max(1, self.width)
        self.camera.look(dx * sensitivity, -dy * sensitivity)
        return True

    def draw(self, frame):
        w, h = self.width, self.height
        mid = h / 2
        cam = self.camera
        scale = min(w / 960, h / 600)
        if self.renderer is not None:
            try:
                light = (cam.x, cam.y, .72, 3.2) if self.lighting else None
                # A janela e o HUD podem mudar sem alterar a cena 3D.
                sun = sin(self.sun_phase)
                slope = (.13 + .55*sun, 1. - .45*sun)
                key = (self.renderer.size, cam.x, cam.y, cam.angle, cam.pitch,
                       light, self.pbr, self.reflections, self.bgra, slope)
                cache = self._scene_cache
                if cache and cache[0] is self.renderer and cache[1] == key:
                    pixels = cache[2]
                else:
                    pixels = self.renderer.pixels(
                        cam, light=light, pbr=self.pbr, reflections=self.reflections,
                        bgra=self.bgra, wall_grid=MAP, window_masks=WINDOW_MASKS,
                        shadow_boxes=SILLS, window_slope=slope,
                        depth_prepass=self.pbr and self.bgra)
                    self._scene_cache = (self.renderer, key, pixels)
                args = (w, h, *self.renderer.size, pixels)
                if self.bgra:
                    frame.presentation_bitmap = self._presentation
                frame.commands.append(Command("framebuffer", args + (("BGRA",) if self.bgra else ())))
            except (RuntimeError, OSError) as error:
                from warnings import warn
                self._scene_cache = None
                self.renderer = None
                warn(f"Falha OpenGL ({error}). Usando modo vetorial.", RuntimeWarning)
        if self.renderer is None:
            station(frame, cam, w, h)
        frame.circle(w/2, mid, 4*scale, "#112033")
        frame.circle(w/2, mid, 2*scale, "#ffffff")
        self.minimap(frame, scale)
        if self.frame_monitor:
            stats = self.frame_monitor.summary()
            if stats:
                frame.rect(w-210*scale, 12*scale, 198*scale, 58*scale, "#091523", 8*scale)
                for i, line in enumerate(("{fps:.1f} FPS   p50 {p50:.1f} ms",
                                          "p95 {p95:.1f}   p99 {p99:.1f} ms")):
                    frame.text(w-111*scale, (35+21*i)*scale, line.format(**stats),
                               "#61e6df", max(1, round(14*scale)), "middle")
        label = "Portal alcançado!    R para jogar de novo" if self.won else "Encontre o portal dourado"
        frame.rect(w/2-190*scale, 18*scale, 380*scale, 44*scale, "#091523", 10*scale)
        frame.text(w/2, 46*scale, label, "#ffcf62", max(1, round(17*scale)), "middle")
        frame.rect(0, h-44*scale, w, 44*scale, "#091523")
        frame.text(w/2, h-17*scale, "WASD   Andar      •      Mouse ou setas   Olhar      •      R   Reiniciar      •      Esc   Sair",
                   "#d9effb", max(1, round(15*scale)), "middle")

    def minimap(self, frame, scale):
        u = 11 * scale
        frame.commands.extend(_minimap_background(u))
        cam = self.camera
        x, y = (2+cam.x)*u, (2+cam.y)*u
        frame.circle(x, y, .38*u, "#61e6df")
        frame.segment(x, y, x+u*cos(cam.angle), y+u*sin(cam.angle), "#61e6df", 2*scale)


def add_render_lead_argument(parser):
    parser.add_argument("--target-fps", type=int, choices=(60, 66), default=Game.target_fps,
                        help="Cadência de renderização no Win32 (padrão 60)")
    parser.add_argument("--render-lead-ms", type=int, choices=range(17), default=0,
                        help="Antecipar a preparação e esperar antes do BitBlt (Win32)")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    add_render_lead_argument(parser)
    parser.add_argument("--render-scale", type=int, choices=(50, 75, 100),
                        help="Resolução interna OpenGL em porcentagem por eixo")
    parser.add_argument("--gl", action="store_true", help="Usar malhas 3D e OpenGL")
    parser.add_argument("--light", action="store_true", help="Luz móvel com a câmera")
    parser.add_argument("--pbr", action="store_true", help="Luz móvel com materiais PBR")
    parser.add_argument("--no-reflections", action="store_true", help="Desligar reflexo do piso")
    parser.add_argument("--stats", action="store_true", help="FPS e percentis no Windows")
    options = parser.parse_args()
    game = Game(lighting=options.light, pbr=options.pbr,
                reflections=not options.no_reflections, stats=options.stats,
                render_scale=options.render_scale or 100)
    game.render_lead_ms = options.render_lead_ms
    game.target_fps = options.target_fps
    if options.gl or options.light or options.pbr or options.no_reflections or options.render_scale:
        game.run_gl()
    else:
        game.run()
