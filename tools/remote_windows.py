"""Empacota o exemplo para Windows com PyInstaller isolado em build/remote-deps."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", default="dist/Remote", type=Path)
    output = ROOT / parser.parse_args().output_dir
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    entry = build / "PyMTiger-Remote.py"
    entry.write_text("""import sys
from exemplos.remote.rede import abrir

if __name__ == '__main__':
    if sys.argv[1:] == ['--autoteste']:
        from exemplos.remote.autoteste import verificar
        verificar('host')
        verificar('viewer')
    else:
        abrir()
""", encoding="utf-8")
    icon = ROOT / "pymtiger/assets/pymtiger.ico"
    env = dict(os.environ, PYINSTALLER_CONFIG_DIR=str(build / "remote-cache"),
               PYTHONPATH=os.pathsep.join((str(build / "remote-deps"), str(ROOT))))
    subprocess.run([
        sys.executable, "-m", "PyInstaller", "--icon", icon,
        "--add-data", f"{icon}{os.pathsep}pymtiger/assets",
        "--exclude-module", "tkinter", "--exclude-module", "cryptography",
        "--exclude-module", "cffi", "--onefile", "--windowed", "--noconfirm",
        "--log-level", "WARN", "--specpath", build, "--distpath", output, entry,
    ], cwd=ROOT, env=env, check=True)
    for guide in ("exemplos/remote/LEIA-ME.txt", "docs/remote-contas.md"):
        shutil.copy2(ROOT / guide, output)


if __name__ == "__main__":
    main()
