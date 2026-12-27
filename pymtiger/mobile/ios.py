"""Exportação local de um aplicativo iOS já integrado ao Xcode."""
from pathlib import Path
import plistlib
import re
import subprocess
from tempfile import TemporaryDirectory
from xml.parsers.expat import ExpatError
from zipfile import BadZipFile, ZipFile

from .dev import doctor


def _plist(data, name):
    try:
        value = plistlib.loads(data)
    except (ValueError, plistlib.InvalidFileException, ExpatError) as error:
        raise ValueError(f"{name} inválido") from error
    if not isinstance(value, dict):
        raise ValueError(f"{name} inválido")
    return value


def _verify_ipa(path):
    with ZipFile(path) as package:
        names = package.namelist()
        manifests = [n for n in names if re.fullmatch(r"Payload/[^/]+\.app/Info\.plist", n)]
        if len(manifests) != 1 or package.testzip():
            raise RuntimeError("IPA incompleto ou corrompido")
        manifest = manifests[0]
        root = manifest.removesuffix("Info.plist")
        info = _plist(package.read(manifest), "Info.plist")
        executable = info.get("CFBundleExecutable")
        if (not isinstance(executable, str) or not executable or "/" in executable
                or not info.get("CFBundleIdentifier")):
            raise RuntimeError("Metadados do aplicativo ausentes no IPA")
        for member in (root + executable, root + "_CodeSignature/CodeResources"):
            if member not in names or not package.getinfo(member).file_size:
                raise RuntimeError(f"IPA incompleto: {member}")


def _xcode(*args):
    try:
        subprocess.run(["xcodebuild", *args], check=True, timeout=1800)
    except subprocess.TimeoutExpired as error:
        raise RuntimeError(f"Tempo esgotado em xcodebuild {args[0]}") from error
    except subprocess.CalledProcessError as error:
        raise RuntimeError(f"xcodebuild {args[0]} falhou (código {error.returncode})") from error


def build_ipa(project, scheme, export_options):
    """Arquiva para aparelho e devolve o caminho do único IPA exportado."""
    project = Path(project).resolve()
    flag = {".xcodeproj": "-project", ".xcworkspace": "-workspace"}.get(project.suffix)
    if not flag or not project.is_dir():
        raise ValueError("Informe um diretório .xcodeproj ou .xcworkspace existente")
    if not scheme.strip() or scheme.startswith("-"):
        raise ValueError("Esquema Xcode inválido")
    options = _plist(Path(export_options).read_bytes(), "ExportOptions.plist")
    if options.get("destination", "export") != "export":
        raise ValueError("Somente exportação local (destination=export) é permitida")
    options["destination"] = "export"
    missing = [key for key, ok in doctor("ios").items() if not ok and key != "SDK iphonesimulator"]
    if missing:
        raise RuntimeError("Requisitos iOS ausentes: " + ", ".join(missing))

    output = Path("build/ios")
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output) as directory:
        work = Path(directory).resolve()
        archive = str(work / "App.xcarchive")
        export = work / "export"
        plist = work / "ExportOptions.plist"
        plist.write_bytes(plistlib.dumps(options))
        _xcode("archive", flag, str(project), "-scheme", scheme, "-configuration", "Release",
               "-destination", "generic/platform=iOS", "-archivePath", archive)
        _xcode("-exportArchive", "-archivePath", archive, "-exportPath", str(export),
               "-exportOptionsPlist", str(plist))
        packages = list(export.glob("*.ipa"))
        if len(packages) != 1 or not packages[0].is_file() or packages[0].is_symlink():
            raise RuntimeError("Esperado exatamente um IPA na exportação do Xcode")
        artifact = packages[0]
        try:
            _verify_ipa(artifact)
        except BadZipFile as error:
            raise RuntimeError("IPA inválido") from error
        return artifact.replace(output / artifact.name)
