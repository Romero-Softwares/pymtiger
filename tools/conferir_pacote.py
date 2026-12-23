"""Confira a instalação em um ambiente limpo com python -I tools/conferir_pacote.py."""

from importlib.metadata import distribution
from pathlib import Path
from runpy import run_path
import sysconfig

import pymtiger


def main():
    root = Path(__file__).resolve().parents[1]
    # O backend também lê o manifesto no Python 3.10, sem alterar sys.path.
    project = run_path(str(root / "backend.py"))["config"]()
    dist = distribution(project["name"])
    assert dist.version == project["version"], dist.version
    assert not dist.requires, dist.requires
    assert not dist.metadata.get_all("Provides-Extra")
    package = Path(pymtiger.__file__).resolve().parent
    assert package != root / "pymtiger", "Importação feita a partir do código local"
    assert package == Path(sysconfig.get_path("purelib")).resolve() / "pymtiger", package
    assert package == Path(dist.locate_file("pymtiger")).resolve(), package
    for source in (root / "pymtiger").rglob("*.py"):
        relative = source.relative_to(root / "pymtiger")
        assert (package / relative).read_bytes() == source.read_bytes(), relative
    for name in pymtiger.__all__:
        getattr(pymtiger, name)

    # Limita a execução ao tutorial local, sem abrir portas ou dispositivos.
    readme = (root / "README.md").read_text("utf-8")
    tutorial = readme.split("\n## Instalação e primeiro aplicativo\n", 1)[1].split("\n## ", 1)[0]
    example = tutorial.split("```python\n", 1)[1].split("```", 1)[0]
    namespace = {"__name__": "exemplo"}
    exec(compile(example, "README.md", "exec"), namespace)
    session = namespace["app"].session()
    session.submit("a0", {"nome": "Ana"})
    assert session.message == "Olá, Ana!", session.message
    print("PyMTiger", dist.version, "OK")


if __name__ == "__main__":
    main()
