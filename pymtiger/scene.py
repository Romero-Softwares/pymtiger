"""Malhas com faces anti-horárias vistas de fora. Y para cima, câmera em +Z."""
from dataclasses import dataclass
from functools import cached_property
from math import cos, sin, radians, tau, isfinite, hypot
from re import fullmatch

from .core import DARK
from .drawing import Drawing
from .effects import Material3D
from .process import fit


def _vector(point):
    x, y, z = point
    if not all(map(isfinite, (x, y, z))):
        raise ValueError("Coordenadas inválidas")
    return x, y, z


@dataclass(frozen=True)
class Mesh:
    vertices: tuple
    faces: tuple
    sphere_radius: float | None = None

    def __post_init__(self):
        points = tuple(map(_vector, self.vertices))
        faces = tuple(map(tuple, self.faces))
        if not faces or any(len(set(face)) < 3 or any(
                type(i) is not int or not 0 <= i < len(points) for i in face) for face in faces):
            raise ValueError("Faces inválidas")
        object.__setattr__(self, "vertices", points)
        object.__setattr__(self, "faces", faces)

    @cached_property
    def _optical_triangles(self):
        from .optics import _topology
        return _topology(self)

    @classmethod
    def box(cls, width=1, height=1, depth=1):
        if min(_vector((width, height, depth))) <= 0:
            raise ValueError("Dimensões inválidas")
        x, y, z = width/2, height/2, depth/2
        return cls([(a, b, c) for c in (-z, z)
                    for a, b in ((-x,-y), (x,-y), (x,y), (-x,y))],
                   [(3,2,1,0), (4,5,6,7), (0,1,5,4), (2,3,7,6),
                    (1,2,6,5), (3,0,4,7)])

    @classmethod
    def sector(cls, inner=.55, outer=1, height=.25, *, start=0, sweep=90, segments=36):
        """Setor anular em XZ, de +X para +Z, com ângulos em graus."""
        _vector((inner, outer, height))
        if not 0 < inner < outer or height <= 0:
            raise ValueError("Exige 0 < inner < outer e altura positiva")
        if not isfinite(start) or not 0 < sweep <= 360 or type(segments) is not int or segments < 3:
            raise ValueError("Use início finito, abertura em (0, 360] e pelo menos 3 segmentos")
        closed = sweep == 360
        vertices, faces = [], []
        half = height / 2
        for i in range(segments if closed else segments + 1):
            angle = radians(start % 360 + i * sweep / segments)
            for r, y in ((inner, -half), (outer, -half), (outer, half), (inner, half)):
                vertices.append((r*cos(angle), y, r*sin(angle)))
        for i in range(segments):
            a, b = 4*i, (4*i+4) % len(vertices)
            for j in range(4):
                k = (j+1) % 4
                faces.append((a+j, a+k, b+k, b+j))
        if not closed:
            faces.extend([(3, 2, 1, 0), tuple(range(4*segments, 4*segments+4))])
        return cls(vertices, faces)

    @classmethod
    def extrude(cls, outline, depth=1):
        """Extruda um polígono estritamente convexo em XY, centrado em Z."""
        points = tuple((x, y) for x, y in outline)
        n = len(points)
        if n < 3 or not isfinite(depth) or depth <= 0:
            raise ValueError("Use três ou mais pontos e profundidade positiva")
        # Cada aresta deve deixar todos os outros pontos do mesmo lado.
        direction = None
        for i, (x, y) in enumerate(points):
            j = (i + 1) % n
            dx, dy = points[j][0] - x, points[j][1] - y
            for k, (u, v) in enumerate(points):
                if k in (i, j):
                    continue
                cross = dx * (v-y) - dy * (u-x)
                if not isfinite(cross) or not cross or (
                        direction is not None and direction != (cross > 0)):
                    raise ValueError("Contorno deve ser estritamente convexo e sem repetições")
                direction = cross > 0
        if not direction:
            points = points[::-1]
        faces = [tuple(reversed(range(n))), tuple(range(n, 2*n))]
        for i in range(n):
            j = (i + 1) % n
            faces.append((i, j, j+n, i+n))
        return cls([(x, y, z) for z in (-depth/2, depth/2) for x, y in points], faces)

    @classmethod
    def lathe(cls, profile, segments=24):
        """Gira pares (raio, altura) de baixo para cima, fechando as bases."""
        profile = tuple((r, y) for r, y in profile)
        if type(segments) is not int or segments < 3 or len(profile) < 2:
            raise ValueError("Use pelo menos dois pontos e três segmentos")
        points, faces, rings = [], [], []
        for i, (r, y) in enumerate(profile):
            if (not isfinite(r) or not isfinite(y) or r < 0
                    or (r == 0 and i not in (0, len(profile)-1))
                    or (i and y <= profile[i-1][1])):
                raise ValueError("Use alturas crescentes e raios positivos no interior")
            start = len(points)
            count = segments if r else 1
            rings.append(range(start, start + count))
            points.extend((r*cos(tau*j/segments), y, r*sin(tau*j/segments))
                          for j in range(count))
        if len(points) < 3:
            raise ValueError("Perfil sem volume")
        if len(rings[0]) > 1:
            faces.append(rings[0])
        if len(rings[-1]) > 1:
            faces.append(reversed(rings[-1]))
        for lower, upper in zip(rings, rings[1:]):
            for j in range(segments):
                k = (j+1) % segments
                if len(lower) == 1:
                    faces.append((lower[0], upper[j], upper[k]))
                elif len(upper) == 1:
                    faces.append((lower[j], upper[0], lower[k]))
                else:
                    faces.append((lower[j], upper[j], upper[k], lower[k]))
        return cls(points, faces)

    @classmethod
    def torus(cls, radius=1, tube=.2, segments=36, sides=12, *, sweep=360):
        """Anel ou arco fechado nas pontas, de +X para +Z, em graus."""
        if not 0 < sweep <= 360:
            raise ValueError("Abertura deve estar entre 0 (exclusivo) e 360 graus")
        if (not isfinite(radius) or not 0 < tube < radius
                or any(type(n) is not int or n < 3 for n in (segments, sides))):
            raise ValueError("Use 0 < tube < radius e pelo menos três divisões por eixo")
        vertices, faces = [], []
        count = segments if sweep == 360 else segments + 1
        for i in range(count):
            a = radians(sweep)*i/segments
            start, following = i*sides, ((i+1) % count)*sides
            for j in range(sides):
                b = tau*j/sides
                r = radius + tube*cos(b)
                vertices.append((r*cos(a), tube*sin(b), r*sin(a)))
                k = (j+1) % sides
                if i < segments:
                    faces.append((start+j, start+k, following+k, following+j))
        if sweep < 360:
            faces.append(reversed(range(sides)))
            faces.append(range(segments*sides, count*sides))
        return cls(vertices, faces)

    @classmethod
    def sphere(cls, radius=.5, segments=24, rings=12):
        if not isfinite(radius) or radius <= 0 or type(rings) is not int or rings < 2:
            raise ValueError("Raio positivo e pelo menos duas faixas")
        profile = [(0, -radius)]
        for i in range(1, rings):
            angle = tau*i/(2*rings)
            profile.append((radius*sin(angle), -radius*cos(angle)))
        mesh = cls.lathe([*profile, (0, radius)], segments)
        return cls(mesh.vertices, mesh.faces, radius)

    @classmethod
    def cylinder(cls, radius=.5, height=1, segments=24):
        if (type(segments) is not int or segments < 3
                or min(_vector((radius, height, 1))) <= 0):
            raise ValueError("Cilindro inválido")
        return cls.lathe([(radius, -height/2), (radius, height/2)], segments)


@dataclass
class Model:
    mesh: Mesh
    position: tuple
    color: str
    rotation: tuple
    wire_color: str | None = None
    scale: tuple = (1, 1, 1)
    material: Material3D | None = None


def _scale(value):
    factors = _vector(value)
    if min(factors) <= 0:
        raise ValueError("A escala deve ser positiva em todos os eixos")
    return factors


def _rotate(angles):
    a, b, c = map(radians, _vector(angles))
    ca, sa, cb, sb, cc, sc = cos(a), sin(a), cos(b), sin(b), cos(c), sin(c)

    def transform(point):
        x, y, z = point
        x, z = cb*x + sb*z, cb*z - sb*x
        y, z = ca*y - sa*z, ca*z + sa*y
        return cc*x - sc*y, sc*x + cc*y, z
    return transform


def _normal(points):
    # Normal de Newell, inclusive para polígonos com vértices colineares.
    a = b = c = 0
    for i, (x, y, z) in enumerate(points):
        u, v, w = points[i-1]
        a += v*z - w*y
        b += w*x - u*z
        c += u*y - v*x
    return a, b, c


@dataclass(frozen=True)
class Light3D:
    position: tuple = (-3, 5, 4)
    color: str = "#ffffff"
    intensity: float = 90

    def __post_init__(self):
        object.__setattr__(self, "position", _vector(self.position))
        if not fullmatch("#[0-9a-fA-F]{6}", self.color):
            raise ValueError("Cor exige #RRGGBB")
        if not isfinite(self.intensity) or self.intensity < 0:
            raise ValueError("Intensidade inválida")


class Scene3D:
    def __init__(self, title="", *, yaw=-30, pitch=25, wireframe=False, distance=None,
                 transparent=False, lights=None):
        self.lights = [Light3D()] if lights is None else list(lights)
        self.transparent = transparent
        self.distance = distance
        self.title, self.models = title, []
        self.yaw, self.pitch, self.wireframe = yaw, pitch, wireframe

    def add(self, mesh, *, position=(0,0,0), color="#51dfc3", rotation=(0,0,0),
            wire_color=None, scale=(1, 1, 1), material=None):
        if material is not None and not isinstance(material, Material3D):
            raise TypeError("Use Material3D")
        model = Model(mesh, _vector(position), color, _vector(rotation), wire_color, _scale(scale), material)
        self.models.append(model)
        return model

    def show_pc(self, *, width=800, height=500, bounces=4, shadows=True, animate=False,
                driver="auto"):
        """Abre uma janela interativa com driver auto, opengl ou cpu."""
        from .pc import show
        return show(self, width, height, bounces, shadows, animate, driver=driver)

    def render_pc(self, *, width=320, height=200, bounces=4, shadows=True, phase=0.,
                  driver="auto", camera=None):
        """RGBA de baixo para cima. Camera de first_person usa o plano XZ e olhos em Y=0.5."""
        from .pc import show
        return show(self, width, height, bounces, shadows, False, capture=True,
                    phase=phase, driver=driver, camera=camera)

    def render_frames_pc(self, phases, *, width=320, height=200, bounces=4, shadows=True,
                         driver="auto", camera=None, on_frame=None):
        """Renderiza fases da luz em radianos com uma montagem da cena por lote.

        Retorna uma lista de bytes RGBA de baixo para cima, na ordem de entrada.
        Com on_frame(pixels), entrega cada quadro na mesma sessão e retorna None.
        As fases são materializadas, mas os pixels já entregues não ficam na lista.
        """
        from .pc import show
        return show(self, width, height, bounces, shadows, False, capture=True,
                    phases=iter(phases), driver=driver, camera=camera, on_frame=on_frame)

    def html(self, *, width=800, height=500, bounces=4, shadows=True, animate=False):
        """Página WebGL 2 autônoma com iluminação por pixel."""
        from .webgl import render
        return render(self, width, height, bounces, shadows, animate)

    @staticmethod
    def _camera_points(model, camera):
        rotate = _rotate(model.rotation)
        ox, oy, oz = _vector(model.position)
        sx, sy, sz = _scale(model.scale)
        for u, v, w in model.mesh.vertices:
            x, y, z = rotate((u*sx, v*sy, w*sz))
            yield camera((x+ox, y+oy, z+oz))

    def _orbit(self, yaw, pitch):
        """Mantém todos os modelos à frente da câmera durante o arraste."""
        from copy import copy
        view = copy(self)
        view.yaw, view.pitch = yaw, pitch
        if self.distance is not None:
            camera = _rotate((pitch, yaw, 0))
            nearest = max((z for model in self.models
                           for _, _, z in self._camera_points(model, camera)), default=0)
            view.distance = max(self.distance, nearest * 1.05)
        return view

    def _faces(self):
        camera = _rotate((self.pitch, self.yaw, 0))
        d = self.distance
        if d is not None and (not isfinite(d) or d <= 0):
            raise ValueError("Distância da câmera deve ser positiva e finita")
        for model in self.models:
            if not fullmatch("#[0-9a-fA-F]{6}", model.color) or (
                model.wire_color is not None and not fullmatch("#[0-9a-fA-F]{6}", model.wire_color)
            ):
                raise ValueError("Cor exige #RRGGBB")
            rgb = [int(model.color[i:i+2], 16) for i in (1,3,5)]
            points = list(self._camera_points(model, camera))
            if d is not None and any(z >= d for _, _, z in points):
                raise ValueError("Afaste a câmera para incluir o modelo inteiro")
            for face in model.mesh.faces:
                vertices = [points[i] for i in face]
                a, b, c = _normal(vertices)
                x, y, z = vertices[0]
                facing = c if d is None else c*(d-z) - a*x - b*y
                if facing <= 0:
                    continue
                if d is not None:
                    vertices = [(u/(d-w), v/(d-w), w) for u, v, w in vertices]
                light = .43 + .57 * max(0, (-.4*a + .8*b + .44*c) / hypot(a,b,c))
                color = "#" + "".join(f"{round(k*light):02x}" for k in rgb)
                if model.material:
                    color = model.material.shade(color, a, b, c)
                yield sum(p[2] for p in vertices)/len(vertices), vertices, color, model.wire_color

    def paint(self, frame, t, x, y, w, h, keys):
        if w < 80 or h < 100:
            raise ValueError("Cena exige pelo menos 80 × 100")
        if not self.transparent:
            frame.rect(x, y, w, h, t.panel, 14)
        frame.text(x+18, y+28, fit(self.title, w-36, 14), t.muted, 14)
        faces = sorted(self._faces(), key=lambda item: item[0])
        if not faces:
            return
        xs, ys, _ = zip(*(p for _, vertices, _, _ in faces for p in vertices))
        scale = min((w-44)/(max(xs)-min(xs)), (h-68)/(max(ys)-min(ys)))
        cx = x+w/2 - scale*(max(xs)+min(xs))/2
        cy = y+h/2+14 + scale*(max(ys)+min(ys))/2
        for _, vertices, color, wire_color in faces:
            points = tuple((cx+u*scale, cy-v*scale) for u,v,_ in vertices)
            frame.add("polygon", points, "none" if self.wireframe else color,
                      (wire_color or t.accent) if self.wireframe else color)

    def drawing(self, theme=DARK, key=0):
        frame = Drawing(360, 250)
        self.paint(frame, theme, 0, 0, 360, 250, None)
        return frame
