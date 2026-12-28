"""Criação local de projetos PyMTiger."""
import argparse
from pathlib import Path

from .studio import Studio, run

_TEMPLATES = {
    "dashboard": """from pathlib import Path
from pymtiger import Signal, Dashboard, Gauge
from pymtiger.studio import Studio

signal = Signal("Carga", "%", 0, 100)
signal.push(65)
studio = Studio()
signals = {"carga": signal}
studio.editor("editor.html", signals)
path = Path("painel.json")
board = studio.dashboard(path, signals) if path.exists() else Dashboard("Operação", Gauge(signal))
board.run(lambda: None)
""",
    "3d": """from pymtiger import Scene3D, Mesh

scene = Scene3D("Estúdio", distance=4)
scene.add(Mesh.sphere())
scene.show_pc()
"""
}


def main():
    parser = argparse.ArgumentParser(prog="python -m pymtiger")
    commands = parser.add_subparsers(required=True, dest="action")
    new = commands.add_parser("new")
    new.add_argument("folder", type=Path)
    new.add_argument("--template", choices=_TEMPLATES, default="dashboard")
    commands.add_parser("plugins")
    doctor = commands.add_parser("doctor", help="Verificar ferramentas mobile")
    doctor.add_argument("platform", choices=("android", "ios"))
    doctor.add_argument("--release", action="store_true", help="Conferir assinatura Android")
    for action in ("inspect", "preview"):
        dev = commands.add_parser(action)
        dev.add_argument("module", help="Módulo Python local de confiança")
        dev.add_argument("--data", type=Path, default=Path("build/preview-data"))
        if action == "preview":
            dev.add_argument("--port", type=int, default=8000)
    build = commands.add_parser("build", help="Empacotar aplicativo Android ou iOS")
    build.add_argument("format", choices=("pyz", "apk", "aab", "ipa"),
                       help="pyz para Python e navegador local, apk/aab para Android ou ipa para iOS")
    build.add_argument("--project", type=Path, help="Projeto .xcodeproj ou .xcworkspace")
    build.add_argument("--scheme", help="Esquema compartilhado do Xcode")
    build.add_argument("--export-options", type=Path, help="ExportOptions.plist para IPA local")
    build.add_argument("--release", action="store_true", help="Exigir assinatura de release")
    build.add_argument("--offline", action="store_true", help="Usar o cache do Gradle")
    target = build.add_mutually_exclusive_group()
    target.add_argument("--campo", action="store_true", help="Empacotar Tiger Campo")
    target.add_argument("--config", type=Path, help="Perfil Android JSON ou pyproject.toml")
    target.add_argument("--app", metavar="MODULO", help="Módulo Python com app ou create_app(data_dir)")
    build.add_argument("--abi", choices=("arm64-v8a", "x86_64"), help="Limitar o APK a uma arquitetura")
    args = parser.parse_args()
    if args.action == "doctor":
        from .mobile.dev import doctor
        if args.platform == "ios" and args.release:
            parser.error("--release disponível apenas para Android")
        checks = doctor(args.platform, args.release)
        for name, ok in checks.items():
            print(f"{'OK' if ok else 'AUSENTE'}  {name}")
        if not all(checks.values()):
            raise SystemExit(1)
        return
    if args.action in ("inspect", "preview"):
        import json
        from wsgiref.simple_server import make_server
        from .mobile.dev import Preview, inspect_app
        try:
            preview = Preview(args.module, args.data)
            if args.action == "inspect":
                print(json.dumps(inspect_app(preview.app), indent=2))
                return
            if not 0 <= args.port <= 65535:
                parser.error("Porta inválida")
            with make_server("127.0.0.1", args.port, preview) as server:
                print(f"http://127.0.0.1:{server.server_port}/", flush=True)
                server.serve_forever()
        except (ValueError, OSError, ImportError, SyntaxError) as error:
            parser.error(str(error))
        return
    if args.action == "build":
        try:
            ios = (args.project, args.scheme, args.export_options)
            if args.format == "pyz":
                if not args.app or any((*ios, args.release, args.abi)):
                    parser.error("PYZ exige --app MODULO e aceita apenas --offline como opção adicional")
                from .mobile.portable import build_pyz
                print(build_pyz(args.app))
                return
            if args.format == "ipa":
                if not all(ios):
                    parser.error("IPA exige --project, --scheme e --export-options")
                if any((args.release, args.offline, args.campo, args.abi, args.app, args.config)):
                    parser.error("IPA usa Release e não aceita opções Android")
                from .mobile.ios import build_ipa
                print(build_ipa(*ios))
                return
            if any(value is not None for value in ios):
                parser.error("--project, --scheme e --export-options exigem IPA")
            from .mobile.build import build_android
            print(build_android(args.format, args.release, args.offline,
                                campo=args.campo, abi=args.abi, app=args.app, config=args.config))
        except (OSError, RuntimeError, ValueError) as error:
            parser.error(str(error))
        return
    if args.action == "plugins":
        for name in Studio().plugins():
            print(name)
        return
    args.folder.mkdir(parents=True)
    (args.folder / "app.py").write_text(_TEMPLATES[args.template], "utf8")


if __name__ == "__main__":
    run(main)
