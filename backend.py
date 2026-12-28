"""Geração local das distribuições da PyMTiger (PEP 517)."""
import ast
import base64
import csv
import hashlib
import io
import sys
import tarfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def config():
    source = (ROOT / "pyproject.toml").read_text("utf-8")
    if sys.version_info >= (3, 11):
        import tomllib
        data = tomllib.loads(source)
    else:
        # Python 3.10: somente o subconjunto usado no manifesto deste projeto.
        from configparser import ConfigParser
        parser = ConfigParser(interpolation=None)
        parser.optionxform = str  # Preserve a capitalização dos rótulos de Project-URL.
        parser.read_string(source.replace("\n]", "\n    ]"))
        data = {section: {key: ast.literal_eval(value.replace("{name =", "{'name':"))
                          for key, value in parser.items(section)} for section in parser.sections()}
        data["project"]["urls"] = data.pop("project.urls")
    project = data["project"]
    if (data["build-system"] != {"requires": [], "build-backend": "backend", "backend-path": ["."]}
            or set(data) != {"build-system", "project"}
            or set(project) != {"name", "version", "authors", "license", "license-files",
                                "description", "requires-python", "readme", "keywords",
                                "classifiers", "urls"}):
        raise ValueError("Manifesto inesperado ou dependência declarada")
    return project


def sources():
    files = sorted((ROOT / "pymtiger").rglob("*.py"))
    for path in [ROOT / "backend.py", *files]:
        for node in ast.walk(ast.parse(path.read_bytes())):
            if isinstance(node, ast.Import):
                names = [item.name for item in node.names]
            elif isinstance(node, ast.ImportFrom) and not node.level:
                names = [node.module]
            elif isinstance(node, ast.Call) and (
                    getattr(node.func, "id", "") in ("__import__", "import_module")
                    or getattr(node.func, "attr", "") in ("__import__", "import_module")):
                raise ValueError(f"{path}:{node.lineno}: importação dinâmica")
            else:
                continue
            for name in names:
                if path in (ROOT / "backend.py", ROOT / "pymtiger/mobile/build.py") and name == "tomllib":
                    continue  # Importação condicional apenas no Python 3.11+
                if name.split(".")[0] not in sys.stdlib_module_names | {"pymtiger"}:
                    raise ValueError(f"{path}:{node.lineno}: importação externa {name}")
    files.extend(ROOT / "pymtiger" / "assets" / f"pymtiger.{ext}"
                 for ext in ("svg", "png", "ico"))
    return files


def metadata(project):
    p = project
    lines = ["Metadata-Version: 2.4", "Name: " + p["name"], "Version: " + p["version"],
             "Summary: " + p["description"], "Author: " + p["authors"][0]["name"],
             "Requires-Python: " + p["requires-python"], "License-Expression: " + p["license"],
             "License-File: LICENSE", "Keywords: " + ",".join(p["keywords"]),
             "Description-Content-Type: text/markdown"]
    lines.extend("Classifier: " + item for item in p["classifiers"])
    lines.extend(f"Project-URL: {key}, {url}" for key, url in p["urls"].items())
    return ("\n".join(lines) + "\n\n" + (ROOT / p["readme"]).read_text("utf-8")).encode()


def build_wheel(wheel_directory, config_settings=None, metadata_directory=None):
    project = config()
    files = sources()
    prefix = "pymtiger-" + project["version"]
    info = prefix + ".dist-info/"
    filename = prefix + "-py3-none-any.whl"
    record = io.StringIO()
    writer = csv.writer(record)
    with zipfile.ZipFile(Path(wheel_directory) / filename, "w", zipfile.ZIP_DEFLATED) as wheel:
        def add(name, data):
            digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()
            writer.writerow([name, "sha256=" + digest, len(data)])
            wheel.writestr(name, data)

        for path in files:
            add(path.relative_to(ROOT).as_posix(), path.read_bytes())
        add(info + "METADATA", metadata(project))
        add(info + "licenses/LICENSE", (ROOT / "LICENSE").read_bytes())
        add(info + "WHEEL", b"Wheel-Version: 1.0\nGenerator: pymtiger\nRoot-Is-Purelib: true\nTag: py3-none-any\n")
        writer.writerow([info + "RECORD", "", ""])
        wheel.writestr(info + "RECORD", record.getvalue())
    return filename


def sdist_files():
    """Lê o subconjunto include/exclude usado pelo MANIFEST.in do projeto."""
    files = set(sources())
    manifest = ROOT / "MANIFEST.in"
    files.add(manifest)
    for line in manifest.read_text("utf-8").splitlines():
        fields = line.partition("#")[0].split()
        if not fields:
            continue
        action, *patterns = fields
        if action not in ("include", "exclude") or not patterns:
            raise ValueError(f"Diretiva inválida em MANIFEST.in: {line}")
        for pattern in patterns:
            paths = ROOT.glob(pattern)
            if action == "include":
                files.update(path for path in paths if path.is_file())
            else:
                files.difference_update(paths)
    return sorted(files)


def build_sdist(sdist_directory, config_settings=None):
    project = config()
    files = sdist_files()
    prefix = "pymtiger-" + project["version"]
    filename = prefix + ".tar.gz"
    with tarfile.open(Path(sdist_directory) / filename, "w:gz") as archive:
        for path in files:
            archive.add(path, prefix + "/" + path.relative_to(ROOT).as_posix())
        data = metadata(project)
        entry = tarfile.TarInfo(prefix + "/PKG-INFO")
        entry.size = len(data)
        archive.addfile(entry, io.BytesIO(data))
    return filename


if __name__ == "__main__":
    output = ROOT / "dist"
    output.mkdir(exist_ok=True)
    print(build_sdist(output))
    print(build_wheel(output))
