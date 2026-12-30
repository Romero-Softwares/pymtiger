"""Execute no diretório que contém o routes.py do servidor."""
import ast
import shutil
import sys
import tempfile
from pathlib import Path


BLOCK = """if __package__:
    from .pymtiger_remote_api import install_pymtiger_remote_api
else:
    from pymtiger_remote_api import install_pymtiger_remote_api

install_pymtiger_remote_api(app)

"""


def integrate(raw):
    source = raw.decode("utf-8-sig")
    tree = ast.parse(source)
    nodes = tree.body
    calls = [node for node in nodes if isinstance(node, ast.Expr)
             and ast.unparse(node.value) == "install_pymtiger_remote_api(app)"]
    if len(calls) == 1 and any(
        isinstance(node, ast.ImportFrom) and node.module == "pymtiger_remote_api"
        for node in ast.walk(tree)
    ):
        return raw
    if "install_pymtiger_remote_api" in source or "/api/pymtiger/remote" in source:
        raise ValueError("Possível conflito ou integração parcial em routes.py.")
    main = nodes[-1] if nodes else None
    if not (isinstance(main, ast.If) and ast.unparse(main.test) == "__name__ == '__main__'"
            and any(isinstance(node, ast.Assign) and isinstance(node.value, ast.Call)
                    and ast.unparse(node.value.func) == "FastAPI"
                    and any(ast.unparse(t) == "app" for t in node.targets)
                    for node in nodes[:-1])):
        raise ValueError("Esperado app = FastAPI() e bloco __main__ no final de routes.py.")
    lines = raw.splitlines(keepends=True)
    newline = b"\r\n" if b"\r\n" in raw else b"\n"
    lines.insert(main.lineno - 1, BLOCK.encode().replace(b"\n", newline))
    updated = b"".join(lines)
    compile(updated, "routes.py", "exec")
    return updated


def install(folder, package):
    routes = folder / "routes.py"
    adapter = folder / "pymtiger_remote_api.py"
    original = routes.read_bytes()
    updated = integrate(original)
    module = (package / adapter.name).read_bytes()
    compile(module, adapter.name, "exec")
    if adapter.exists() and adapter.read_bytes() != module:
        raise ValueError("Adaptador diferente já existe. Compare as versões antes de instalar.")
    if updated != original:
        backup = folder / "routes.py.antes-pymtiger.bak"
        with backup.open("xb") as file:
            file.write(original)
        print("Backup:", backup)
    if not adapter.exists():
        with adapter.open("xb") as file:
            file.write(module)
    if updated != original:
        with tempfile.TemporaryDirectory(dir=folder) as temp:
            staged = Path(temp) / routes.name
            staged.write_bytes(updated)
            shutil.copymode(routes, staged)
            if routes.read_bytes() != original:
                raise ValueError("routes.py mudou durante a instalação. Confira o backup.")
            staged.replace(routes)
    print("Registro presente em routes.py. Confira o ambiente e reinicie o serviço.")


if __name__ == "__main__":
    try:
        if sys.version_info < (3, 10):
            raise ValueError("Use Python 3.10 ou superior.")
        import fastapi
        from pymtiger.remote.bridge import BridgeCore, receive, send

        install(Path.cwd(), Path(__file__).resolve().parent)
    except (OSError, ValueError, ImportError, SyntaxError) as error:
        sys.exit(f"Instalação interrompida: {error}")
