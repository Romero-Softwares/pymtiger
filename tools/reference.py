"""Gera o índice público com python -m tools.reference."""
from inspect import getdoc, isclass, isfunction, signature
from pathlib import Path
import re

import backend
import pymtiger
from pymtiger import connectors, insights, studio, offline, ui
from pymtiger.mobile import hardware


def describe(name, obj):
    try:
        args = str(signature(obj))
    except (TypeError, ValueError):
        args = ""
    args = re.sub(r" at 0x[0-9a-fA-F]+", "", args)
    doc = (getdoc(obj) or "").split("\n")[0]
    return f"- `{name}{args}`" + (" — " + doc if doc and not doc.startswith(name + "(") else "")


def main():
    lines = ["# API " + backend.config()["version"], "", "Assinaturas públicas e descrições disponíveis no código. "
             "Veja também o [guia de uso](v1.md)."]
    for module in (pymtiger, ui, connectors, insights, studio, offline, hardware):
        lines.extend(["", "## " + module.__name__, ""])
        names = getattr(module, "__all__", None)
        if names is None:
            names = [k for k, v in vars(module).items() if not k.startswith("_")
                     and getattr(v, "__module__", None) == module.__name__]
        for name in sorted(names):
            obj = getattr(module, name)
            lines.append(describe(name, obj) if callable(obj) else f"- `{name}`")
            if isclass(obj):
                for key in sorted(dir(obj)):
                    if key.startswith("_") or key == "show_qt":
                        continue
                    method = getattr(obj, key)
                    if isfunction(method) or hasattr(method, "__func__") or isinstance(method, property):
                        lines.append("    " + describe(key, method))
    Path("docs/api.md").write_text("\n".join(lines) + "\n", "utf8")


if __name__ == "__main__":
    main()
