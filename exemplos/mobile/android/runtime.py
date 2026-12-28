"""Prepara o CPython oficial e compila a ponte sem plugins Python do Gradle."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import sys
import tarfile
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parent
CACHE = ROOT.parents[2] / "build/tiger"
TARGETS = {
    "x86_64": ("x86_64", "01b813a6500a0408a5294883dec293ccd8aff1c8a906e4701aa097176c4b0cd0"),
    "arm64-v8a": ("aarch64", "7d4ee7897a964d7045a4f0938d19491583a5e747165d69ad25dfa038189e8ab4"),
}


def prepare(abi, out, ndk, offline):
    arch, digest = TARGETS[abi]
    name = f"python-3.14.11-{arch}-linux-android.tar.gz"
    archive = CACHE / name
    CACHE.mkdir(parents=True, exist_ok=True)
    if not archive.exists() and not offline:
        with urllib.request.urlopen("https://www.python.org/ftp/python/3.14.11/" + name,
                                    timeout=90) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(name)
        archive.write_bytes(data)
    if not archive.exists() or hashlib.sha256(archive.read_bytes()).hexdigest() != digest:
        raise ValueError(f"CPython ausente ou inválido em {archive}")
    libs = out / "jni" / abi
    libs.mkdir(parents=True, exist_ok=True)
    (out / "assets").mkdir(parents=True, exist_ok=True)
    headers = out / "headers" / abi
    with tarfile.open(archive) as source, zipfile.ZipFile(
            out / "assets" / (abi + ".zip"), "w") as dest, zipfile.ZipFile(
            out / (abi + "-stdlib.zip"), "w") as stdlib:
        for item in source:
            if not item.isfile():
                continue
            path = item.name.removeprefix("./").removeprefix("prefix/")
            if path.startswith("include/python3.14/"):
                target = headers / path
            elif path.startswith("lib/python3.14/"):
                if any(part in {"test", "tests", "__pycache__", "ensurepip", "idlelib"}
                       for part in path.split("/")):
                    continue
                if "/lib-dynload/" in path:
                    dest.writestr(path, source.extractfile(item).read())
                else:
                    stdlib.writestr(path.removeprefix("lib/python3.14/"),
                                    source.extractfile(item).read())
                continue
            elif path == "lib/libpython3.14.so" or path.endswith("_python.so"):
                target = libs / Path(path).name
            else:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(source.extractfile(item).read())
    with zipfile.ZipFile(out / "assets" / (abi + ".zip"), "a") as dest:
        dest.write(out / (abi + "-stdlib.zip"), "lib/python314.zip")
    platform = {"win32": "windows", "darwin": "darwin", "linux": "linux"}[sys.platform]
    clang = ndk / "toolchains/llvm/prebuilt" / (platform + "-x86_64") / "bin/clang"
    subprocess.run([str(clang) + (".exe" if platform == "windows" else ""),
                    f"--target={arch}-linux-android24", "-shared", "-fPIC", "-O2",
                    "-Wl,-z,max-page-size=16384", "-Wl,--no-undefined",
                    "-I", headers / "include/python3.14", ROOT / "bridge.c",
                    "-L", libs, "-lpython3.14", "-o", libs / "libtiger.so"], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("ndk", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("abis", nargs="+", choices=TARGETS)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    for abi in args.abis:
        prepare(abi, args.output, args.ndk, args.offline)
