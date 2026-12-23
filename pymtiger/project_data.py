"""Documento de projeto 2, independente do editor e do renderizador."""
from dataclasses import dataclass, replace
from pathlib import PureWindowsPath

from .level import Item, ordered


def check_relative(name):
    """Recusa também unidades e caminhos UNC ao ler um projeto fora do Windows."""
    if not name or "\0" in name or PureWindowsPath(name).anchor or ":" in name:
        raise ValueError(f"Use um caminho relativo ao projeto: {name!r}")


def _snapshot(item):
    if type(item) is not Item:
        raise ValueError("Item de cena inválido")
    for value in (item.name, item.kind, item.parent, item.color, item.clip,
                  item.model, item.texture, item.sound):
        if not isinstance(value, str):
            raise ValueError("Campo de texto inválido na cena")
    if not item.name.strip() or any(c not in "0123456789abcdefABCDEF" for c in item.color[1:]):
        raise ValueError("Nome ou cor inválida na cena")
    for name in (item.model, item.texture, item.sound):
        if name:
            check_relative(name)
            if ".." in PureWindowsPath(name).parts:
                raise ValueError(f"Referência fora da raiz do projeto: {name}")
    for vector in (item.position, item.rotation, item.size):
        if not isinstance(vector, (tuple, list)) or len(vector) != 3:
            raise ValueError("Transformação inválida")
    if any(type(n) not in (int, float) for n in
           (*item.position, *item.rotation, *item.size, item.mass, item.friction, item.bounce)):
        raise ValueError("Transformação ou física não numérica")
    return replace(item, position=tuple(item.position), rotation=tuple(item.rotation),
                   size=tuple(item.size))


@dataclass(frozen=True, init=False)
class ProjectDocument:
    """Cópia validada da cena. Os itens devolvidos podem ser editados pelo Studio."""

    schema = "pymtiger.project"
    version = 2
    _items: tuple[Item, ...]

    def __init__(self, items):
        try:
            snapshot = tuple(ordered(_snapshot(item) for item in items))
        except OverflowError as exc:
            raise ValueError("Número fora do intervalo da cena") from exc
        object.__setattr__(self, "_items", snapshot)

    @property
    def items(self):
        return tuple(replace(item) for item in self._items)

    @property
    def resources(self):
        """Referências diretas, sem duplicar arquivos compartilhados."""
        return tuple(sorted({name for item in self._items
                             for name in (item.model, item.texture, item.sound) if name}))
