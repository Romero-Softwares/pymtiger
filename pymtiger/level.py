"""Formato portátil do Studio 3D. Coordenadas em metros, Z para cima."""
from collections import deque
from dataclasses import asdict, dataclass, replace
import json
from math import isfinite
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED


@dataclass
class Item:
    name: str
    kind: str = "box"
    parent: str = ""
    position: tuple = (0, 0, .5)
    rotation: tuple = (0, 0, 0)
    size: tuple = (1, 1, 1)
    color: str = "#509ac7"
    mass: float = 0
    friction: float = .6
    bounce: float = .2
    model: str = ""
    texture: str = ""
    clip: str = ""
    sound: str = ""


def ordered(items):
    pending = list(items)
    names = set()
    while pending:
        for obj in pending.copy():
            if obj.parent and obj.parent not in names:
                continue
            if not obj.name or obj.name in names or obj.kind not in (
                    "box", "sphere", "npc", "light", "player", "music", "group"):
                raise ValueError("Nome repetido, vazio ou tipo inválido")
            if any(len(v) != 3 or not all(map(isfinite, v))
                   for v in (obj.position, obj.rotation, obj.size)):
                raise ValueError("Transformação inválida")
            if min(obj.size) <= 0 or not all(isfinite(v) and v >= 0 for v in
                                             (obj.mass, obj.friction, obj.bounce)):
                raise ValueError("Dimensões ou física inválidas")
            if len(obj.color) != 7 or not obj.color.startswith("#"):
                raise ValueError("Use #RRGGBB")
            bytes.fromhex(obj.color[1:])
            if obj.kind in ("box", "sphere", "player") and obj.parent:
                raise ValueError("Corpos físicos devem ficar na raiz")
            names.add(obj.name)
            pending.remove(obj)
            yield obj
        if pending and all(obj.parent not in names for obj in pending):
            raise ValueError("Hierarquia circular ou pai inexistente")


class SceneDocument:
    """Estado validado de cena com commits e desfazer, sem interface gráfica."""

    def __init__(self, items=()):
        self.items = list(ordered(items))
        self._history = []

    def commit(self, items):
        updated = list(ordered(items))
        self._history.append(self.items.copy())
        self.items = updated
        return self.items

    def load(self, items):
        updated = list(ordered(items))
        self.items = updated
        self._history.clear()
        return self.items

    def undo(self):
        if not self._history:
            return False
        self.items = self._history.pop()
        return True


def replace_item(items, current, updated):
    """Substitui um item e acompanha filhos diretos após renomear o pai."""
    if not any(obj.name == current.name for obj in items):
        raise ValueError("Item não pertence à cena")
    return [updated if obj.name == current.name
            else replace(obj, parent=updated.name) if obj.parent == current.name
            else obj for obj in items]


def drag_position(position, start, end):
    """Converte o deslocamento da planta em metros, preservando a altura."""
    x, y, z = position
    start_x, start_y = start
    end_x, end_y = end
    return x + (end_x - start_x) / 26, y - (end_y - start_y) / 26, z


def read(path):
    data = json.loads(Path(path).read_text(encoding="utf8"))
    items = []
    for row in data:
        for key in ("position", "rotation", "size"):
            if key in row:
                row[key] = tuple(row[key])
        items.append(Item(**row))
    return list(ordered(items))


def save(path, items):
    data = json.dumps([asdict(obj) for obj in ordered(items)], indent=2)
    Path(path).write_text(data, encoding="utf8")


def route(start, goal, blocked, limit=4096):
    """Busca em largura limitada. Retorna células sem incluir a origem."""
    if type(limit) is not int or limit < 1:
        raise ValueError("O limite da busca deve ser um inteiro positivo")
    queue = deque([start])
    previous = {start: None}
    while queue and len(previous) <= limit:
        x, y = here = queue.popleft()
        if here == goal:
            result = []
            while here != start:
                result.append(here)
                here = previous[here]
            return result[::-1]
        for cell in ((x+1, y), (x-1, y), (x, y+1), (x, y-1)):
            if cell not in blocked and cell not in previous:
                previous[cell] = here
                queue.append(cell)
    return []


def asset(root, name):
    path = (root / name).resolve()
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        raise ValueError(f"Recurso ausente ou fora do projeto: {name}")
    return path


def preview(items):
    """Converte os volumes da raiz para Scene3D, com Y para cima."""
    from .scene import Mesh, Scene3D
    scene = Scene3D("Studio 3D")
    for item in ordered(items):
        if item.parent or item.kind not in ("box", "sphere", "npc"):
            continue
        x, y, z = item.position
        w, d, h = item.size
        yaw, pitch, roll = item.rotation
        shape = Mesh.box() if item.kind == "box" else Mesh.sphere()
        scene.add(shape, position=(x, z, -y), scale=(w, h, d),
                  rotation=(pitch, yaw, -roll), color=item.color)
    return scene


def player_script():
    path = Path(__file__).resolve().parent.parent / "exemplos" / "cenas" / "exemplo_play3d.py"
    if not path.is_file():
        raise FileNotFoundError("Abra o Studio pela pasta do código-fonte com exemplo_play3d.py")
    return path


def export(scene, destination):
    """Inclui só os recursos referenciados. Prefira GLB autocontido."""
    scene = Path(scene).resolve()
    root = scene.parent
    files = set()
    for obj in read(scene):
        for name in (obj.texture, obj.model, obj.sound):
            if not name:
                continue
            if Path(name).is_absolute():
                raise ValueError("Use caminhos relativos")
            path = asset(root, name)
            files.add(path)
            if path.suffix.lower() == ".gltf":
                from urllib.parse import unquote
                data = json.loads(path.read_text(encoding="utf8"))
                for entry in data.get("buffers", []) + data.get("images", []):
                    uri = entry.get("uri")
                    if uri and not uri.startswith("data:"):
                        files.add(asset(root, path.parent.relative_to(root) / unquote(uri)))
    script = player_script()
    if Path(destination).resolve() in files | {scene, script}:
        raise ValueError("Destino sobrescreve a cena ou um recurso")
    with ZipFile(destination, "w", ZIP_DEFLATED) as archive:
        archive.write(scene, "game/scene.json")
        for path in sorted(files):
            if path.relative_to(root).as_posix().lower() == "scene.json":
                raise ValueError("Nome reservado")
            archive.write(path, "game/" + path.relative_to(root).as_posix())
        archive.writestr("requirements.txt", "panda3d-gltf==1.3.0\n")
        archive.write(script, "exemplo_play3d.py")
        archive.write(Path(__file__).resolve().parent.parent / "LICENSE", "LICENSE")
        archive.writestr("pymtiger/__init__.py", "")
        archive.write(__file__, "pymtiger/level.py")
        archive.writestr("play.py", "from pathlib import Path\nfrom exemplo_play3d import play\n"
                         "play(Path(__file__).parent / 'game/scene.json')\n")
