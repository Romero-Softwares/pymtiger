"""Empacotamento Android a partir da raiz dos fontes."""
import os
import json
from tempfile import TemporaryDirectory
from pathlib import Path
import re
import shutil
import subprocess
from zipfile import BadZipFile, ZipFile


def _check_apk_abi(archive, abi):
    # ELF64 little-endian, e_machine conforme a tabela da System V ABI.
    machine = {"arm64-v8a": 183, "x86_64": 62}[abi]
    found = False
    for entry in archive.infolist():
        name = entry.filename
        if not name.startswith("lib/") or not name.endswith(".so"):
            continue
        with archive.open(entry) as stream:
            header = stream.read(64)
        if (not name.startswith(f"lib/{abi}/") or name.count("/") != 2
                or len(header) != 64 or not header.startswith(b"\x7fELF\x02\x01")
                or int.from_bytes(header[18:20], "little") != machine):
            raise RuntimeError(f"Arquitetura inesperada em {name}. Esperado {abi}.")
        found = True
    if not found:
        raise RuntimeError(f"Arquitetura {abi} sem bibliotecas nativas no APK.")


def _profile(path):
    path = Path(path)
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or data.keys() - {
        "app", "application_id", "name", "version_code", "version_name", "icon", "background"
    }:
        raise ValueError("Configuração Android inválida ou com campos desconhecidos.")
    for key, pattern in {
        "app": r"[A-Za-z_]\w*(\.[A-Za-z_]\w*)*",
        "application_id": r"[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+",
        "name": r"[\w .-]{1,60}",
        "version_name": r"[0-9][A-Za-z0-9.+_-]{0,39}",
        "background": r"#[a-fA-F0-9]{6}",
    }.items():
        if key in ("background", "version_name") and key not in data:
            continue
        value = data.get(key)
        if not isinstance(value, str) or not value.strip() or not re.fullmatch(pattern, value):
            raise ValueError(f"Campo Android inválido: {key}")
    code = data.setdefault("version_code", 1)
    if type(code) is not int or not 1 <= code <= 2100000000:
        raise ValueError("version_code inválido")
    if "icon" in data:
        if not isinstance(data["icon"], str):
            raise ValueError("icon deve indicar um PNG")
        icon = (path.parent / data["icon"]).resolve()
        if not icon.is_relative_to(Path.cwd().resolve()) or icon.suffix.lower() != ".png":
            raise ValueError("Use um PNG do projeto em icon")
        with icon.open("rb") as stream:
            header = stream.read(24)
        if (not header.startswith(b"\x89PNG\r\n\x1a\n") or header[12:16] != b"IHDR"
                or header[16:20] != header[20:24] or not 1 <= int.from_bytes(header[16:20], "big") <= 4096):
            raise ValueError("icon deve ser PNG quadrado de até 4096 pixels")
        data["icon"] = icon
    return data


def _branding(project, directory, profile):
    res = Path(directory).resolve() / "res"
    shutil.copytree(project / "src/main/res", res)
    if "icon" in profile:
        shutil.copyfile(profile["icon"], res / "drawable-nodpi/tiger_logo.png")
    if "background" in profile:
        launch = res / "values/launch.xml"
        launch.write_text(launch.read_text("utf8").replace("#101D32", profile["background"]), "utf8")
    return [f"-PtigerRes={res}", "-PtigerName=" + profile["name"],
            "-PtigerId=" + profile["application_id"], f"-PtigerCode={profile['version_code']}",
            "-PtigerVersion=" + profile.get("version_name", "1.0")]


def android_project():
    host = os.getenv("PYMTIGER_ANDROID_HOST")
    return Path(host).expanduser().resolve() if host else Path("exemplos/mobile/android")


def build_android(kind, release=False, offline=False, *, campo=False, abi=None, app=None,
                  config=None, signing_build=False):
    profile = None
    if config is not None:
        if app is not None or campo:
            raise ValueError("Use --config sem --app ou --campo")
        profile = _profile(config)
        app = profile["app"]
    if app is not None:
        if campo or not re.fullmatch(r"[a-zA-Z_]\w*(\.[a-zA-Z_]\w*)*", app, re.ASCII):
            raise RuntimeError("Use --app com um módulo Python válido e sem --campo.")
        source = Path(*app.split(".")).with_suffix(".py")
        if not source.is_file() or not source.resolve().is_relative_to(Path.cwd().resolve()):
            raise RuntimeError(f"Módulo --app ausente na raiz dos fontes: {source}")
    if abi is not None and (kind != "apk" or abi not in ("arm64-v8a", "x86_64")):
        raise RuntimeError("Use --abi somente com APK e escolha arm64-v8a ou x86_64.")
    if kind not in ("apk", "aab"):
        raise ValueError("Formato Android inválido")
    project = android_project()
    if not (project / "build.gradle").is_file():
        raise RuntimeError("Defina PYMTIGER_ANDROID_HOST para a pasta exemplos/mobile/android "
                           "do repositório completo da PyMTiger.")
    env = os.environ.copy()
    env["PYMTIGER_LIBRARY_DIR"] = str(Path(__file__).resolve().parents[1])
    env["PYMTIGER_APP_DIR"] = str(Path.cwd().resolve())
    sdk = env.get("ANDROID_HOME") or env.get("ANDROID_SDK_ROOT")
    if not sdk or not (Path(sdk) / "platforms/android-34/android.jar").is_file():
        raise RuntimeError("Configure ANDROID_HOME com a plataforma Android 34.")
    env["ANDROID_HOME"] = str(Path(sdk).resolve())
    gradle = shutil.which("gradle")
    if not gradle:
        raise RuntimeError("Adicione Gradle 8.7 ao PATH e configure JAVA_HOME para JDK 21.")
    keys = ("PYMTIGER_KEYSTORE", "PYMTIGER_STORE_PASSWORD",
            "PYMTIGER_KEY_ALIAS", "PYMTIGER_KEY_PASSWORD")
    if release:
        missing = [key for key in keys if not env.get(key)]
        if missing:
            raise RuntimeError("Assinatura ausente. Defina " + ", ".join(missing))
        store = Path(env[keys[0]]).resolve()
        if not store.is_file() or store.is_relative_to(Path.cwd().resolve()):
            raise RuntimeError("PYMTIGER_KEYSTORE deve apontar para um arquivo fora do projeto.")
        env[keys[0]] = str(store)
    else:
        for key in keys:
            env.pop(key, None)

    variant = "release" if release else "debug"
    task, folder, manifest = (
        ("assemble", "apk", "AndroidManifest.xml") if kind == "apk"
        else ("bundle", "bundle", "base/manifest/AndroidManifest.xml")
    )
    command = [gradle, task + variant.title()]
    output = project / "build"
    if campo:
        command.append("-Pcampo")
        output /= "campo"
    if app:
        command.append(f"-PappModule={app}")
        output /= "app"
    if signing_build:
        command.extend(["-PpymtigerSigningBuild", "--max-workers=1"])
        output /= "signing"
    if abi:
        command.append(f"-PpymtigerAbi={abi}")
        output /= abi
    if release:
        command.extend(["--no-daemon", "-PpymtigerSign=true"])
    if offline:
        command.append("--offline")
        # No Windows, os.environ converte os nomes das propriedades Gradle
        # para maiúsculas. Passe a opção com a grafia original pela CLI.
        aapt2 = Path(env["ANDROID_HOME"]) / "build-tools/34.0.0" / (
            "aapt2.exe" if os.name == "nt" else "aapt2"
        )
        if aapt2.is_file():
            command.append(f"-Pandroid.aapt2FromMavenOverride={aapt2}")
    if profile:
        with TemporaryDirectory(dir=project) as directory:
            command.extend(_branding(project, directory, profile))
            result = subprocess.run(command, cwd=project, env=env)
    else:
        result = subprocess.run(command, cwd=project, env=env)
    if result.returncode:
        raise RuntimeError(f"Gradle falhou (código {result.returncode}). Confira o log acima.")
    artifact = output / "outputs" / folder / variant / f"PyMTigerMobile-{variant}.{kind}"
    if not artifact.is_file():
        raise RuntimeError(f"Artefato ausente em {artifact}")
    try:
        with ZipFile(artifact) as archive:
            if abi:
                _check_apk_abi(archive, abi)
            if manifest not in archive.namelist() or archive.testzip():
                raise RuntimeError(f"Pacote incompleto em {artifact}")
            if release and kind == "aab" and not any(
                name.startswith("META-INF/") and name.endswith((".RSA", ".DSA", ".EC"))
                for name in archive.namelist()
            ):
                raise RuntimeError("AAB de release sem assinatura.")
    except BadZipFile as error:
        raise RuntimeError(f"Pacote inválido em {artifact}") from error
    if release and kind == "apk":
        verifier = shutil.which("apksigner", path=str(Path(sdk) / "build-tools/34.0.0"))
        if not verifier or subprocess.run([verifier, "verify", str(artifact)]).returncode:
            raise RuntimeError("Falha ao verificar o APK com apksigner. Confira Build Tools 34.0.0 e assinatura.")
    if release and kind == "aab":
        java_home = env.get("JAVA_HOME")
        search = str(Path(java_home) / "bin") if java_home else None
        verifier = shutil.which("jarsigner", path=search)
        if not verifier or subprocess.run([verifier, "-verify", str(artifact)]).returncode:
            raise RuntimeError("Falha ao verificar o AAB com jarsigner. Confira o JDK e a assinatura.")
    return artifact
