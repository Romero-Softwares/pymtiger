"""Acabamentos independentes de janela. Ângulos em graus, no sentido horário."""
from dataclasses import dataclass
from math import cos, sin, radians, hypot, isfinite
from .colors import mix


def _unit(value):
    if not 0 <= value <= 1:
        raise ValueError("Use um valor entre 0 e 1")


@dataclass(frozen=True)
class Gradient:
    colors: tuple
    angle: float = 90
    radial: bool = False
    opacity: float = 1

    def __post_init__(self):
        object.__setattr__(self, "colors", tuple(self.colors))
        if len(self.colors) < 2 or not isfinite(self.angle):
            raise ValueError("Informe duas ou mais cores e um ângulo finito")
        for color in self.colors:
            mix(color, color, 0)
        _unit(self.opacity)

    def stops(self):
        return [(i/(len(self.colors)-1), c, self.opacity) for i, c in enumerate(self.colors)]


@dataclass(frozen=True)
class Tint:
    color: str = "#ffffff"
    opacity: float = .35

    def __post_init__(self):
        mix(self.color, self.color, 0)
        _unit(self.opacity)


@dataclass(frozen=True)
class SoftTint(Tint):
    opacity: float = .15
    blur: int = 6

    def __post_init__(self):
        super().__post_init__()
        if type(self.blur) is not int or not 0 <= self.blur <= 32:
            raise ValueError("Desfoque entre 0 e 32")


@dataclass(frozen=True)
class Glow(SoftTint):
    color: str = "#32ddff"
    opacity: float = .65
    blur: int = 10


@dataclass(frozen=True)
class Bloom:
    """Espalha a luz das camadas anteriores acima do limiar de luminância."""
    threshold: float = .7
    blur: int = 6
    intensity: float = 1

    def __post_init__(self):
        _unit(self.threshold)
        if type(self.blur) is not int or not 0 <= self.blur <= 32:
            raise ValueError("Desfoque entre 0 e 32")
        if not 0 <= self.intensity <= 8:
            raise ValueError("Intensidade entre 0 e 8")


@dataclass(frozen=True)
class InnerShadow(SoftTint):
    color: str = "#000000"
    opacity: float = .55


class Glass(SoftTint):
    """Desfoca as camadas anteriores antes de aplicar a tonalidade."""


@dataclass(frozen=True)
class LiquidGlass(Glass):
    blur: int = 1
    strength: float = 12

    def __post_init__(self):
        super().__post_init__()
        if not 0 <= self.strength <= 128:
            raise ValueError("Deslocamento entre 0 e 128")


class Gloss(Tint):
    angle = 90
    radial = False

    def stops(self):
        return [(0, self.color, self.opacity), (.52, self.color, 0)]


@dataclass(frozen=True)
class PointerGloss(Gloss):
    center: tuple = (.5, .5)
    radial = True

    def __post_init__(self):
        super().__post_init__()
        x, y = self.center
        _unit(x)
        _unit(y)
        object.__setattr__(self, "center", (x, y))

    def stops(self):
        return [(0, self.color, self.opacity), (1, self.color, 0)]


@dataclass(frozen=True)
class Metal(Gradient):
    colors: tuple = ("#54677a", "#edf6ff", "#8a9eae", "#405368", "#bfcddb")
    angle: float = 78


@dataclass(frozen=True)
class Shimmer(Tint):
    phase: float = .5
    angle: float = 15
    period: float | None = None
    radial = False

    def __post_init__(self):
        super().__post_init__()
        _unit(self.phase)
        if self.period is not None and (not isfinite(self.period) or self.period <= 0):
            raise ValueError("Período deve ser positivo")
        if not isfinite(self.angle):
            raise ValueError("Ângulo inválido")

    def stops(self):
        center = self.phase*1.4 - .2
        positions = sorted({0, 1, *(t for t in (center-.2, center, center+.2) if 0 < t < 1)})
        return [(t, self.color, self.opacity*max(0, 1-abs(t-center)*5)) for t in positions]


@dataclass(frozen=True)
class Reflection:
    """Espelha a área imediatamente acima do destino."""
    opacity: float = .45

    def __post_init__(self):
        _unit(self.opacity)


@dataclass(frozen=True)
class Material3D:
    gloss: float = .7
    reflectivity: float = .25
    shininess: float = 32
    sky: str = "#c3e6ff"
    ground: str = "#162338"
    metallic: float = 0
    roughness: float = .35
    transmission: float = 0
    ior: float = 1.5

    def __post_init__(self):
        for value in (self.metallic, self.roughness, self.transmission):
            _unit(value)
        if not 1 <= self.ior <= 4:
            raise ValueError("Índice de refração entre 1 e 4")
        _unit(self.gloss)
        _unit(self.reflectivity)
        if not isfinite(self.shininess) or self.shininess <= 0:
            raise ValueError("Expoente especular deve ser positivo")
        mix(self.sky, self.ground, 0)

    def shade(self, color, a, b, c):
        length = hypot(a, b, c)
        x, y, z = a/length, b/length, c/length
        # Reflexão do ambiente pela normal da face e brilho de Blinn-Phong.
        environment = mix(self.ground, self.sky, min(1, max(0, .5+y*z)))
        half = (-.4*x + .8*y + 1.44*z)/hypot(.4, .8, 1.44)
        highlight = min(1, max(0, half))**self.shininess
        return mix(mix(color, environment, self.reflectivity), "#ffffff", self.gloss*highlight)


def axis(angle, w, h):
    dx, dy = cos(radians(angle)), sin(radians(angle))
    span = abs(dx)*w + abs(dy)*h
    return dx*span, dy*span


def layers(effects):
    if effects is None:
        return ()
    return effects if isinstance(effects, (tuple, list)) else (effects,)


def apply(frame, x, y, w, h, effects, radius=0, fill=None, stroke=None, thickness=1):
    if not all(map(isfinite, (x, y, w, h, radius))) or min(w, h) <= 0 or radius < 0:
        raise ValueError("Geometria inválida")
    items = layers(effects)
    if not all(isinstance(e, (Gradient, SoftTint, Gloss, Reflection, Shimmer, Bloom)) for e in items):
        raise TypeError("Efeito 2D inválido")
    radius = min(radius, w/2, h/2)
    for e in items:
        if isinstance(e, Glow):
            frame.shadow(round(x), round(y), round(w), round(h), e.color,
                         e.opacity, round(radius), e.blur)
    glass = any(isinstance(e, Glass) for e in items)
    if fill and not glass:
        frame.rect(x, y, w, h, fill, radius, stroke, thickness)
    for e in items:
        if isinstance(e, Glow):
            continue
        if isinstance(e, Glass):
            if e.blur or isinstance(e, LiquidGlass):
                frame.add("effect", x, y, w, h, radius, e)
            frame.overlay(x, y, w, h, e.color, e.opacity, radius)
        elif isinstance(e, Bloom) and (not e.intensity or e.threshold == 1):
            continue
        elif isinstance(e, Reflection):
            frame.add("effect", x, y+h, w, h, radius, e)
        else:
            frame.add("effect", x, y, w, h, radius, e)


def button_style(effects, *, cursor=None):
    """Converte os acabamentos de controles HTML para CSS."""
    images, shadows, rules = [], [], []
    if cursor:
        rules.append("cursor:" + cursor)
    for e in layers(effects):
        if isinstance(e, (Glow, InnerShadow)):
            inset = "inset " if isinstance(e, InnerShadow) else ""
            shadows.append(f"{inset}0 0 {e.blur*2}px {e.color}{round(255*e.opacity):02x}")
        elif isinstance(e, Glass):
            rules.extend([f"backdrop-filter:blur({e.blur}px)",
                          f"background-color:{e.color}{round(255*e.opacity):02x}"])
        elif isinstance(e, Reflection):
            rules.append(f"-webkit-box-reflect:below 0 linear-gradient(transparent,#000000{round(e.opacity*255):02x})")
        elif isinstance(e, (Gradient, Gloss, Shimmer)):
            stops = ",".join(f"{c}{round(255*a):02x} {t*100:g}%" for t, c, a in e.stops())
            mode = "radial-gradient(ellipse closest-side" if e.radial else f"linear-gradient({e.angle+90:g}deg"
            images.insert(0, f"{mode},{stops})")
        else:
            raise TypeError("Efeito HTML inválido")
    if images:
        rules.append("background-image:" + ",".join(images))
    if shadows:
        rules.append("box-shadow:" + ",".join(shadows))
    return ' style="' + ";".join(rules) + '"' if rules else ""
