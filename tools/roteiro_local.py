"""Executor local do roteiro no Windows."""
from contextlib import contextmanager
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / ".test-env" / "roteiro"
PYTHON = ROOT / ".venv" / "Scripts" / "python.exe"


@contextmanager
def lock(directory):
    import msvcrt

    directory.mkdir(parents=True, exist_ok=True)
    with (directory / "run.lock").open("a+b") as stream:
        stream.seek(0)
        try:
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        except PermissionError:
            yield False
        else:
            yield True  # Fechar o arquivo libera a trava mesmo se o ciclo falhar.


def codex():
    configured = os.getenv("CODEX_EXE") or shutil.which("codex.exe")
    if configured:
        return Path(configured).resolve(strict=True)
    import winreg

    key = r"Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel\Repository\Packages"
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as packages:
        for index in range(winreg.QueryInfoKey(packages)[0]):
            name = winreg.EnumKey(packages, index)
            if name.startswith("OpenAI.Codex_"):
                with winreg.OpenKey(packages, name) as package:
                    folder = winreg.QueryValueEx(package, "PackageRootFolder")[0]
                cli = Path(folder) / "app/resources/codex.exe"
                if cli.is_file():
                    return cli
    raise FileNotFoundError("Defina CODEX_EXE com o caminho do codex.exe")


def main():
    with lock(STATE) as acquired:
        if not acquired or (STATE / "pausa").exists():
            return
        for path in (ROOT / "ROTEIRO.md", ROOT / "pymtiger/__init__.py",
                     ROOT / "pyproject.toml", PYTHON):
            if not path.is_file():
                raise FileNotFoundError(path)
        subprocess.run([PYTHON, "-X", "utf8", "tools/roteiro_ciclo.py", codex()],
                       cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
