"""Confira a instalação em um ambiente limpo com python -I tools/conferir_pacote.py."""

from importlib.metadata import distribution
from pathlib import Path
import tomllib

import pymtiger


def main():
    root = Path(__file__).resolve().parents[1]
    project = tomllib.loads((root / "pyproject.toml").read_text("utf-8"))["project"]
    dist = distribution(project["name"])
    assert dist.version == project["version"], dist.version
    assert not dist.requires, dist.requires
    assert not dist.metadata.get_all("Provides-Extra")
    package = Path(pymtiger.__file__).resolve().parent
    assert package != root / "pymtiger", "Importação feita a partir do código local"
    for source in (root / "pymtiger").glob("*.py"):
        assert (package / source.name).read_bytes() == source.read_bytes(), source.name

    # Exercita a primeira ação documentada sem iniciar o servidor web.
    readme = (root / "README.md").read_text("utf-8")
    example = readme.split("```python\n", 1)[1].split("```", 1)[0]
    namespace = {"__name__": "exemplo"}
    exec(compile(example, "README.md", "exec"), namespace)
    session = namespace["app"].session()
    session.submit("a0", {"nome": "Ana"})
    assert session.message == "Olá, Ana!", session.message
    print("PyMTiger", dist.version, "OK")


if __name__ == "__main__":
    main()
