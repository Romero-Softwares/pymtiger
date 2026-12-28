"""Ferramentas locais para desenvolvimento de apps compartilhados."""
import importlib.util
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import traceback


def _apple_output(*args):
    try:
        result = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                stdin=subprocess.DEVNULL, timeout=10, check=True,
                                encoding="utf-8", errors="replace")
    except (OSError, subprocess.SubprocessError):
        return ""
    return result.stdout.strip()


def doctor(target, release=False):
    if target == "ios":
        mac = sys.platform == "darwin"
        build = shutil.which("xcodebuild")
        run = shutil.which("xcrun")
        checks = {"macOS": mac, "xcodebuild": bool(build), "xcrun": bool(run)}
        checks["Xcode ativo"] = bool(mac and build and
                                      _apple_output(build, "-version").startswith("Xcode "))
        for name in ("iphoneos", "iphonesimulator"):
            path = mac and run and _apple_output(run, "--sdk", name, "--show-sdk-path")
            checks[f"SDK {name}"] = bool(path and Path(path).is_absolute() and Path(path).is_dir())
        return checks
    from .build import aapt2_path, android_project, has_platform, project_profile
    api = (project_profile() or {}).get("compile_sdk", 35)
    sdk = os.getenv("ANDROID_HOME") or os.getenv("ANDROID_SDK_ROOT")
    tools = Path(sdk) / "build-tools/34.0.0" if sdk else None
    java = os.getenv("JAVA_HOME")
    search = str(Path(java) / "bin") if java else None
    checks = {
        "build.gradle": (android_project() / "build.gradle").is_file(),
        f"Android {api}": has_platform(sdk, api),
        "aapt2": bool(sdk and aapt2_path(sdk, api).is_file()),
        "gradle": bool(shutil.which("gradle")),
        "javac": bool(shutil.which("javac", path=search)),
    }
    if api == 37:
        checks["Build Tools 34.0.0"] = bool(tools and tools.is_dir())
    if release:
        checks["apksigner"] = bool(tools and shutil.which("apksigner", path=str(tools)))
        checks["jarsigner"] = bool(shutil.which("jarsigner", path=search))
        store = os.getenv("PYMTIGER_KEYSTORE")
        checks["PYMTIGER_KEYSTORE"] = bool(store and Path(store).is_file()
                                          and not Path(store).resolve().is_relative_to(Path.cwd().resolve()))
        for key in ("PYMTIGER_KEY_ALIAS", "PYMTIGER_STORE_PASSWORD", "PYMTIGER_KEY_PASSWORD"):
            checks[key] = bool(os.getenv(key))
    return checks


def inspect_app(app):
    """Inventário sem avaliar consultas de tabela nem exportar estado."""
    pages = []
    for page in app.pages:
        items = page.layout.leaves() if page.layout else (*page.fields, *page.actions)
        controls = [{"type": type(item).__name__, "key": getattr(item, "key", None)}
                    for item in items]
        if page.table:
            controls.append({"type": "DataTable", "page_size": page.table.page_size})
        pages.append({"title": page.title, "controls": controls})
    return {"title": app.title, "bottom_nav": app.bottom_nav, "pages": pages}


def _restore_preview_sessions(old, new):
    """Recria sessões locais com os controles e callbacks do novo módulo."""
    from ..web import Web
    if not all(isinstance(web, Web) and not web.require_user and web.store is None
               for web in (old, new)) or old.app.storage != new.app.storage:
        return
    new.cookie = old.cookie
    for sid, (seen, previous, _, user, issued) in old.sessions.items():
        session = new.app.session()
        if not new.app.storage:
            for key, value in previous.state.items():
                if key in old.app.initial:
                    if key not in session.state or value == old.app.initial[key]:
                        continue
                if key in session.state and type(value) is not type(session.state[key]):
                    continue
                try:
                    copy = json.loads(json.dumps(value, allow_nan=False))
                    if type(copy) is type(value) and copy == value:
                        session.state[key] = copy
                except (TypeError, ValueError, RecursionError):
                    continue
        matches = [i for i, page in enumerate(new.app.pages)
                   if page.title == previous.page.title and session.is_enabled(page)]
        if len(matches) == 1:
            session.index = matches[0]
        session.reset()
        new.sessions[sid] = seen, session, secrets.token_urlsafe(), user, issued


class Preview:
    """Prévia local com recarga do módulo de entrada e inspeção visual."""
    def __init__(self, name, directory):
        if not all(part.isidentifier() for part in name.split(".")):
            raise ValueError("Informe um módulo Python local")
        self.path = Path(*name.split(".")).with_suffix(".py").resolve()
        if not self.path.is_relative_to(Path.cwd().resolve()):
            raise ValueError("Módulo fora do projeto")
        self.name = name
        self.directory = Path(directory) / name
        self.source = None
        self.failed_source = None
        self.error = ""
        self.reload()

    def reload(self, source=None):
        if source is None:
            source = self.path.read_bytes()
        if source == self.source:
            return
        spec = importlib.util.spec_from_file_location(self.name, self.path)
        module = importlib.util.module_from_spec(spec)
        previous = sys.modules.get(self.name)
        sys.modules[self.name] = module
        try:
            exec(compile(source, str(self.path), "exec"), module.__dict__)
            if hasattr(module, "app"):
                app = module.app
            else:
                self.directory.mkdir(parents=True, exist_ok=True)
                app = module.create_app(self.directory)
            handler = app.wsgi()
            if self.source is not None:
                _restore_preview_sessions(self.handler, handler)
        except BaseException:
            if previous is None:
                sys.modules.pop(self.name, None)
            else:
                sys.modules[self.name] = previous
            raise
        self.app, self.handler, self.source = app, handler, source
        self.revision = secrets.token_hex(12)

    def _refresh(self):
        source = None
        try:
            source = self.path.read_bytes()
            if source == self.failed_source:
                return
            self.reload(source)
        except (Exception, SystemExit) as exc:
            self.failed_source = source
            message = type(exc).__name__
            if isinstance(exc, SyntaxError):
                message += f" na linha {exc.lineno}"
            message += " — consulte o terminal"
            if source is not None or message != self.error:
                traceback.print_exc()
            self.error = message
        else:
            self.failed_source = None
            self.error = ""

    def __call__(self, env, start):
        if env["REQUEST_METHOD"] != "GET" or env["PATH_INFO"] not in ("/", "/__pymtiger_status"):
            return self.handler(env, start)
        self._refresh()
        if env["PATH_INFO"] == "/__pymtiger_status":
            start("200 OK", [("Content-Type", "application/json"), ("Cache-Control", "no-store")])
            return [json.dumps({"revision": self.revision, "error": self.error}).encode()]
        from .preview_ui import decorate
        return decorate(self.handler, env, start, self.revision)
