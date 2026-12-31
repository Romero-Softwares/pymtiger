"""Portable, validated editing of explicitly exposed dataclass properties."""
from collections.abc import Mapping
from dataclasses import dataclass, fields, is_dataclass, replace


_EDITOR_KEY = "pymtiger.editor"
_KINDS = {
    "boolean": bool,
    "integer": int,
    "text": str,
    "choice": str,
}


@dataclass(frozen=True)
class PropertySpec:
    """A property exposed to an editor, with its current value and constraints."""

    name: str
    label: str
    kind: str
    value: object
    choices: tuple = ()
    editable: bool = True


class PropertyEditor:
    """Describe and update opted-in dataclass properties without mutating them.

    A successful update returns a new instance. Dataclass validation still runs,
    so a value that passes the editor's type checks can also be rejected by the
    component's own ``__post_init__`` rules.
    """

    def __init__(self, target):
        if isinstance(target, type) or not is_dataclass(target):
            raise TypeError("O editor exige uma instância de dataclass.")
        self.target = target

    def properties(self):
        """Return properties explicitly marked for editing on the component."""
        from .ui import Column, Row, Tooltip

        result = []
        for item in fields(self.target):
            descriptor = item.metadata.get(_EDITOR_KEY)
            if descriptor is None:
                continue
            if (not isinstance(descriptor, tuple) or len(descriptor) != 3 or
                    descriptor[1] not in _KINDS):
                raise TypeError(f"Metadados de edição inválidos em {item.name}.")
            label, kind, choices = descriptor
            if not isinstance(label, str) or not isinstance(choices, tuple):
                raise TypeError(f"Metadados de edição inválidos em {item.name}.")
            value = getattr(self.target, item.name)
            if item.name == "tooltip" and isinstance(value, Tooltip):
                value = value.text
            expected = _KINDS[kind]
            editable = type(value) is expected
            if choices and editable and value not in choices:
                editable = False
            if isinstance(self.target, Row):
                editable = editable and item.name in ("gap", "min_width")
            elif isinstance(self.target, Column):
                editable = editable and item.name == "gap"
            result.append(PropertySpec(item.name, label, kind, value, choices, editable))
        return tuple(result)

    def form_fields(self, prefix="property"):
        """Build regular UI fields for the editable properties.

        The returned fields use the shared component model, so existing native
        and web renderers can display and edit them without a designer window.
        """
        from .ui import Field

        if not isinstance(prefix, str) or not prefix.isidentifier() or prefix.startswith("_"):
            raise ValueError("Prefixo de propriedade inválido.")
        result = []
        for spec in self.properties():
            if not spec.editable:
                continue
            default = str(spec.value) if spec.kind == "integer" else spec.value
            result.append(Field(
                f"{prefix}_{spec.name}", spec.label,
                options=spec.choices if spec.kind == "choice" else (),
                checkbox=spec.kind == "boolean",
                default=default,
            ))
        return tuple(result)

    def update_from(self, values, prefix="property"):
        """Apply submitted values from :meth:`form_fields` to a new instance."""
        if not isinstance(values, Mapping):
            raise TypeError("Os valores do formulário devem ser um mapeamento.")
        if not isinstance(prefix, str) or not prefix.isidentifier() or prefix.startswith("_"):
            raise ValueError("Prefixo de propriedade inválido.")
        changes = {}
        for spec in self.properties():
            if not spec.editable:
                continue
            key = f"{prefix}_{spec.name}"
            if key not in values:
                continue
            value = values[key]
            if spec.kind == "integer" and type(value) is str:
                try:
                    value = int(value, 10)
                except ValueError as exc:
                    raise ValueError(f"Valor inteiro inválido para {spec.name}.") from exc
            changes[spec.name] = value
        return self.update(**changes)

    def update(self, **changes):
        """Return a validated replacement with one or more opted-in values."""
        if not changes:
            return self.target
        exposed = {item.name: item for item in self.properties()}
        for name, value in changes.items():
            spec = exposed.get(name)
            if spec is None:
                raise ValueError(f"Propriedade não editável: {name}.")
            if not spec.editable:
                raise ValueError(f"Propriedade indisponível para edição: {name}.")
            if type(value) is not _KINDS[spec.kind]:
                raise TypeError(f"Tipo inválido para {name}.")
            if spec.choices and value not in spec.choices:
                raise ValueError(f"Opção inválida para {name}.")
        from .ui import Column, Row

        if isinstance(self.target, Row):
            return Row(*self.target.children,
                       gap=changes.get("gap", self.target.gap),
                       min_width=changes.get("min_width", self.target.min_width),
                       weights=self.target.weights)
        if isinstance(self.target, Column):
            return Column(*self.target.children,
                          gap=changes.get("gap", self.target.gap))
        if "tooltip" in changes:
            from .ui import Tooltip
            if isinstance(self.target.tooltip, Tooltip):
                changes["tooltip"] = replace(self.target.tooltip, text=changes["tooltip"])
        return replace(self.target, **changes)
