"""Copia o módulo escolhido, as fontes e os recursos do PyMTiger."""
from pathlib import Path
import shutil
import sys


def bundle(name, target):
    mobile = Path(__file__).resolve().parent.parent
    source = mobile / f"{name}.py"
    if (not name.isidentifier() or name == "pymtiger" or source.is_symlink()
            or not source.is_file()):
        raise ValueError("Escolha um módulo .py de exemplos/mobile")
    library = mobile.parents[1] / "pymtiger"
    target.mkdir(parents=True, exist_ok=True)
    for path in [*library.rglob("*.py"), *(library / "assets").glob("pymtiger.*")]:
        dest = target / "pymtiger" / path.relative_to(library)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, dest)
    shutil.copyfile(source, target / f"{name}.py")
    (target / "entry.txt").write_text(name, encoding="utf-8")


if __name__ == "__main__":
    bundle(sys.argv[1], Path(sys.argv[2]))
