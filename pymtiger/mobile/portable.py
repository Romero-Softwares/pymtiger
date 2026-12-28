"""Aplicativo portátil de módulo único com interface web local."""
from pathlib import Path
import secrets
from tempfile import TemporaryDirectory
from zipfile import ZipFile


def build_pyz(module):
    """Empacota o módulo sem executar o código do usuário durante o build."""
    parts = module.split(".")
    if not all(part.isidentifier() for part in parts):
        raise ValueError("Informe um módulo Python local")
    path = Path(*parts).with_suffix(".py").resolve()
    if not path.is_relative_to(Path.cwd().resolve()):
        raise ValueError("Módulo fora do projeto")
    source = path.read_bytes()
    try:
        compile(source, str(path), "exec")
    except SyntaxError as error:
        raise ValueError(str(error)) from error

    package = Path(__file__).resolve().parents[1]
    output = Path("build/portable") / f"{module}.pyz"
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as directory:
        archive = Path(directory) / output.name
        with ZipFile(archive, "w") as bundle:
            bundle.writestr("__main__.py", (
                "from pymtiger.mobile.portable import serve\n"
                "import _tiger_app\n"
                f"serve(_tiger_app, {module!r})\n"
            ))
            bundle.writestr("_tiger_app.py", source)
            for item in sorted(package.rglob("*.py")):
                if item.resolve().is_relative_to(package):
                    bundle.write(item, item.relative_to(package.parent).as_posix())
            for ext in ("svg", "png", "ico"):
                asset = package / "assets" / f"pymtiger.{ext}"
                bundle.write(asset, f"pymtiger/assets/{asset.name}")
        return archive.replace(output)


def serve(module, name):
    from argparse import ArgumentParser
    from wsgiref.simple_server import WSGIRequestHandler, make_server

    parser = ArgumentParser()
    parser.add_argument("--data", type=Path, default=Path.home() / ".pymtiger" / name)
    args = parser.parse_args()
    if hasattr(module, "app"):
        app = module.app
    elif callable(getattr(module, "create_app", None)):
        args.data.mkdir(parents=True, exist_ok=True)
        app = module.create_app(args.data)
    else:
        parser.error("Defina app ou create_app(data_dir) no módulo")
    handler = app.wsgi()
    prefix = "/" + secrets.token_urlsafe(24)

    class LocalRequest(WSGIRequestHandler):
        def log_request(self, *args):
            # Evita registrar o endereço privado em cada acesso.
            pass

    def local(env, start):
        if env.get("HTTP_HOST") != host or env["PATH_INFO"] != prefix + "/":
            start("404 Not Found", [("Content-Type", "text/plain")])
            return [b""]
        env["SCRIPT_NAME"], env["PATH_INFO"] = prefix, "/"
        return handler(env, start)

    with make_server("127.0.0.1", 0, local, handler_class=LocalRequest) as server:
        host = f"127.0.0.1:{server.server_port}"
        print(f"http://{host}{prefix}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
