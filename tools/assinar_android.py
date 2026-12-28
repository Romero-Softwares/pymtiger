"""Assinatura local do PyMTiger Mobile no Windows."""
import argparse
import getpass
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from pymtiger.mobile.build import build_android


def preparar():
    java = Path(os.getenv("JAVA_HOME") or
                Path(os.environ["ProgramFiles"]) / "Android/Android Studio/jbr")
    os.environ["JAVA_HOME"] = str(java)
    cache = Path(os.getenv("GRADLE_USER_HOME") or Path.home() / ".gradle")
    gradle = next(cache.glob("wrapper/dists/gradle-8.7-*/*/gradle-8.7/bin/gradle.bat"), None)
    paths = [str(java / "bin")]
    if gradle:
        paths.append(str(gradle.parent))
    os.environ["PATH"] = os.pathsep.join(paths + [os.environ["PATH"]])
    sdk = Path(os.getenv("ANDROID_HOME") or os.getenv("ANDROID_SDK_ROOT") or ".")
    signer = sdk / "build-tools/34.0.0/apksigner.bat"
    for file in (Path("chave.keystore"), signer, sdk / "platforms/android-35/android.jar",
                 java / "bin/keytool.exe", java / "bin/jarsigner.exe"):
        if not file.is_file():
            raise RuntimeError(f"Arquivo ausente: {file}")
    if not shutil.which("gradle"):
        raise RuntimeError("Gradle 8.7 ausente do PATH e do cache.")
    return signer


def conferir(pacote, signer, esperado):
    if pacote.suffix == ".apk":
        cmd = [signer, "verify", "--print-certs", pacote]
        padrao = r"Signer #\d+ certificate SHA-256 digest:\s*([a-fA-F0-9]{64})"
    else:
        cmd = ["keytool", "-J-Duser.language=en", "-printcert", "-jarfile", pacote]
        padrao = r"SHA256:\s*([a-fA-F0-9:]{95})"
    texto = subprocess.check_output(cmd).decode(errors="replace")
    hashes = [s.replace(":", "").lower() for s in re.findall(padrao, texto)]
    if hashes != [esperado]:
        raise RuntimeError(f"Certificado inesperado ou nao identificado em {pacote}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="Conferir ambiente sem assinar")
    args = parser.parse_args()
    signer = preparar()
    if args.check:
        print("Keystore e ferramentas localizados. Nenhuma senha solicitada.")
        return
    if not sys.stdin.isatty():
        raise RuntimeError("Abra assinar_android.bat em um console interativo.")
    alias = "merotecdev"
    print("PyMTiger Mobile - APK ARM64 e AAB de producao | Alias:", alias)
    senha = getpass.getpass("Senha de chave.keystore: ")
    if not senha:
        raise RuntimeError("Senha vazia. Operacao cancelada.")
    chave = getpass.getpass("Senha da chave (Enter para usar a mesma): ") or senha
    with tempfile.TemporaryDirectory(prefix="pymtiger-") as pasta:
        if Path(pasta).resolve().is_relative_to(Path.cwd().resolve()):
            raise RuntimeError("Configure TEMP fora do projeto.")
        store = shutil.copyfile("chave.keystore", Path(pasta) / "chave.keystore")
        os.environ.update(PYMTIGER_KEYSTORE=str(store), PYMTIGER_KEY_ALIAS=alias,
                          PYMTIGER_STORE_PASSWORD=senha, PYMTIGER_KEY_PASSWORD=chave)
        cert = subprocess.check_output(["keytool", "-exportcert", "-keystore", store,
                                        "-alias", alias, "-storepass:env", "PYMTIGER_STORE_PASSWORD"])
        esperado = hashlib.sha256(cert).hexdigest()
        print("Gerando APK ARM64...", flush=True)
        apk = build_android("apk", release=True, abi="arm64-v8a", signing_build=True)
        conferir(apk, signer, esperado)
        print("Gerando AAB...", flush=True)
        aab = build_android("aab", release=True, signing_build=True)
        conferir(aab, signer, esperado)
    destino = Path("dist/release")
    destino.mkdir(parents=True, exist_ok=True)
    for pacote in (apk, aab):
        print("Verificado:", shutil.copy2(pacote, destino))
    print("SHA-256 do certificado:", esperado)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.CalledProcessError, KeyboardInterrupt, EOFError) as erro:
        sys.exit(f"Assinatura interrompida: {erro}")
