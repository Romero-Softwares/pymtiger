"""Modelos externos e renderização física opcional com Mitsuba 3."""
from math import isfinite, pi
from pathlib import Path
from tempfile import TemporaryDirectory

from .scene import Mesh, Material3D, _rotate


def load_mesh(path, trimesh):
    """Importa geometria OBJ ou glTF 2 com transformações de cena aplicadas."""
    path = Path(path)
    if path.suffix.lower() not in (".obj", ".gltf", ".glb"):
        raise ValueError("Use OBJ, glTF ou GLB")
    mesh = trimesh.load_scene(path, process=False, allow_remote=False).to_mesh()
    return Mesh(mesh.vertices.tolist(), mesh.faces.tolist())


def tween(start, end, fraction):
    """Interpolação suave de vetores para posição, rotação, escala ou câmera."""
    if not 0 <= fraction <= 1:
        raise ValueError("Fração fora de [0, 1]")
    weight = fraction ** 2 * (3 - 2 * fraction)
    return tuple(a + (b - a) * weight for a, b in zip(start, end, strict=True))


def _rgb(color, gain=1):
    return {"type": "rgb", "value": [gain * (int(color[i:i+2], 16) / 255) ** 2.2
                                     for i in (1, 3, 5)]}


def _obj(model, path):
    rotate = _rotate(model.rotation)
    with path.open("w", encoding="ascii") as out:
        for vertex in model.mesh.vertices:
            local = rotate(tuple(x * s for x, s in zip(vertex, model.scale)))
            print("v", *(a + b for a, b in zip(local, model.position)), file=out)
        first = 1
        for face in model.mesh.faces:
            # Projeção local pelo plano dominante de cada face.
            a, b, c = [model.mesh.vertices[i] for i in face[:3]]
            u, v = [[x - y for x, y in zip(point, a)] for point in (b, c)]
            axis = max(range(3), key=lambda i: abs(u[i-2]*v[i-1] - u[i-1]*v[i-2]))
            for i in face:
                p = model.mesh.vertices[i]
                print("vt", p[axis-2], p[axis-1], file=out)
            for j in range(1, len(face) - 1):
                print("f", *(f"{face[k]+1}/{first+k}" for k in (0, j, j+1)), file=out)
            first += len(face)


def render(scene, mi, *, hdri=None, textures=None, radius=.25, width=640, height=400, spp=32):
    """Renderiza em RGB linear com luzes esféricas. Escolha a variante Mitsuba antes."""
    if radius <= 0 or not isfinite(radius) or min(width, height, spp) < 1:
        raise ValueError("Parâmetros de renderização inválidos")
    transform = mi.ScalarTransform4f
    rotate = _rotate((scene.pitch, scene.yaw, 0))
    camera = tuple(rotate(axis)[2] * (scene.distance or 5)
                   for axis in ((1, 0, 0), (0, 1, 0), (0, 0, 1)))
    data = {"type": "scene", "integrator": {"type": "path"},
            "sensor": {"type": "perspective", "fov": 50,
                       "to_world": transform.look_at(origin=camera, target=(0, 0, 0), up=(0, 1, 0)),
                       "film": {"type": "hdrfilm", "width": width, "height": height}}}
    if hdri:
        data["sky"] = {"type": "envmap", "filename": str(Path(hdri).resolve())}
    for i, light in enumerate(scene.lights):
        data[f"light{i}"] = {"type": "sphere", "center": list(light.position), "radius": radius,
                             "emitter": {"type": "area", "radiance": _rgb(
                                 light.color, light.intensity / (pi * radius ** 2))}}
    with TemporaryDirectory() as tmp:
        for i, model in enumerate(scene.models):
            path = Path(tmp) / f"{i}.obj"
            _obj(model, path)
            m = model.material or Material3D()
            texture = (textures or {}).get(i)
            base = ({"type": "bitmap", "filename": str(Path(texture).resolve())}
                    if texture else _rgb(model.color))
            data[f"model{i}"] = {"type": "obj", "filename": str(path),
                                 "bsdf": {"type": "principled", "base_color": base,
                                          "metallic": float(m.metallic),
                                          "roughness": float(m.roughness),
                                          "eta": float(m.ior), "spec_trans": float(m.transmission)}}
        return mi.render(mi.load_dict(data), spp=spp)
