"""Gera a documentação pública a partir do pacote local, sem importar o servidor."""
import argparse
import ast
from datetime import datetime
import importlib
import inspect
import json
from pathlib import Path
import re
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pymtiger import Drawing, MovingAverage
from pymtiger.svg import render

VERSION = re.search(r'^version = "([^"]+)"', (ROOT / "pyproject.toml").read_text("utf8"), re.M)[1]
PORTAL = ROOT / "portal"
SOURCE = ROOT / "pymtiger"


def describe(name, obj):
    item = dict(name=name, doc=inspect.getdoc(obj) or "", params=[], signature="")
    try:
        sig = inspect.signature(obj)
    except (TypeError, ValueError):
        return item
    params = list(sig.parameters.values())
    if params and params[0].name in ("self", "cls"):
        params.pop(0)
    item["signature"] = re.sub(r" at 0x[0-9a-fA-F]+", "", str(sig.replace(parameters=params)))
    for p in params:
        default = None if p.default is p.empty else re.sub(r" at 0x[0-9a-fA-F]+", "", repr(p.default))
        item["params"].append(dict(name=p.name, kind=p.kind.name, default=default,
                                   type="" if p.annotation is p.empty else inspect.formatannotation(p.annotation)))
    return item


def catalog():
    examples = {}
    for file in sorted((ROOT / "exemplos").rglob("exemplo_*.py")):
        for node in ast.walk(ast.parse(file.read_text("utf-8-sig"))):
            if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("pymtiger"):
                for key in node.names:
                    examples.setdefault((node.module, key.name), set()).add(file.relative_to(ROOT).as_posix())
    modules = []
    for file in sorted(SOURCE.rglob("*.py")):
        if file.stem.startswith("_") and file.stem != "__init__":
            continue
        path = file.relative_to(ROOT).with_suffix("")
        name = ".".join(path.parts).removesuffix(".__init__")
        module = importlib.import_module(name)
        symbols = []
        for key, obj in inspect.getmembers(module):
            if key.startswith("_") or not (inspect.isclass(obj) or inspect.isfunction(inspect.unwrap(obj))):
                continue
            if obj.__module__ != name and key not in getattr(module, "__all__", ()):
                continue
            item = describe(key, obj)
            refs = examples.get((name, key), set())
            if getattr(sys.modules["pymtiger"], key, None) is obj:
                refs = refs | examples.get(("pymtiger", key), set())
            item["examples"] = sorted(refs)[:4]
            item["methods"] = []
            item["class"] = inspect.isclass(obj)
            if item["class"]:
                for k, method in inspect.getmembers(obj):
                    if k.startswith("_"):
                        continue
                    if isinstance(method, property):
                        item["methods"].append(dict(name=k, doc=method.__doc__ or "", signature=" • propriedade", params=[]))
                    elif inspect.isfunction(inspect.unwrap(method)) or inspect.ismethod(method):
                        item["methods"].append(describe(k, method))
            symbols.append(item)
        guide = ROOT / "docs" / f"{name}.md"
        modules.append(dict(name=name, doc=inspect.getdoc(module) or "", symbols=symbols,
                            guide=guide.read_text("utf8") if guide.is_file() else "",
                            source=file.relative_to(ROOT).as_posix()))
    return sorted(modules, key=lambda m: m["name"])


def chart(window):
    drawing = Drawing(440, 154)
    for y in range(22, 150, 30):
        drawing.segment(10, y, 430, y, "#334255", 1, True)
    avg = MovingAverage(window)
    raw, smooth = [], []
    for i, v in enumerate([28, 42, 30, 72, 49, 56, 37, 74, 98, 70, 85, 54, 66, 38, 64, 91, 73, 112, 99, 124]):
        x = 11 + 22 * i
        raw.append((x, 145 - v))
        smooth.append((x, 145 - avg.add(v)))
    for seq, color in [(raw, "#8c9ef8"), (smooth, "#5de5be")]:
        drawing.line(seq, color, 3)
        drawing.circle(*seq[-1], 5, color)
    return render(drawing, font="Arial")


ROUTES = '''
# Portal PyMTiger
from fastapi.staticfiles import StaticFiles
_portal = Path(__file__).resolve().parent / "pymtiger_docs"

@app.get("/api/pymtiger/modulos")
def pymtiger_modulos():
    return FileResponse(_portal / "modulos.json", media_type="application/json")

app.mount("/pymtiger", StaticFiles(directory=str(_portal), html=True, check_dir=False), name="pymtiger")
# Fim do portal PyMTiger
'''


def integrate(routes):
    anchor = b"install_remote_control_api(app)"
    if b"# Portal PyMTiger" not in routes:
        if routes.count(anchor) != 1 or b"/pymtiger" in routes:
            raise ValueError("Confira as rotas do servidor antes de integrar.")
        routes = routes.replace(anchor, anchor + b"\n" + ROUTES.encode())
    compile(routes, "routes.py", "exec")
    return routes


def install(server, output):
    target = server / "routes.py"
    old = target.read_bytes()
    updated = integrate(old)
    if updated != (output / "routes.py").read_bytes():
        raise ValueError("As rotas mudaram durante a geração. Gere o pacote novamente.")
    dest = server / "pymtiger_docs"
    backup = output.parent / "backups" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    backup.mkdir(parents=True)
    shutil.copy2(target, backup / "routes.py")
    if dest.exists():
        shutil.copytree(dest, backup / dest.name)
    dest.mkdir(exist_ok=True)
    for file in (output / dest.name).iterdir():
        if file.is_file():
            temp = dest / (file.name + ".tmp")
            shutil.copyfile(file, temp)
            temp.replace(dest / file.name)
    if updated != old:
        if target.read_bytes() != old:
            raise ValueError("O servidor foi alterado durante a cópia.")
        temp = target.with_suffix(".py.tmp")
        temp.write_bytes(updated)
        temp.replace(target)
    print("Backup:", backup)


def build(server, output):
    routes = integrate((server / "routes.py").read_bytes())
    modules = catalog()
    folder = output / "pymtiger_docs"
    folder.mkdir(parents=True, exist_ok=True)
    for asset in ("index.html", "portal.js", "style.css"):
        shutil.copyfile(PORTAL / asset, folder / asset)
    shutil.copyfile(SOURCE / "assets/pymtiger.png", folder / "tigre.png")
    for n in (2, 4, 8):
        (folder / f"media{n}.svg").write_text(chart(n), encoding="utf8")
    data = dict(version=VERSION, modules=modules)
    (folder / "modulos.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf8")
    (output / "routes.py").write_bytes(routes)
    print(output, VERSION, len(modules), "módulos")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--instalar", action="store_true")
    parser.add_argument("--server", type=Path, default=ROOT.parent / "M231Pro/server")
    args = parser.parse_args()
    package = ROOT / "dist/portal/server"
    build(args.server, package)
    if args.instalar:
        install(args.server, package)
