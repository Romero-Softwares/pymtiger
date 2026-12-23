import doctest
from pathlib import Path
import unittest


def load_tests(loader, tests, pattern):
    docs = Path(__file__).resolve().parents[1] / "docs"
    for name in ("captura-continua.md", "api.md"):
        tests.addTests(doctest.DocFileSuite(str(docs / name), module_relative=False, encoding="utf-8"))
    return tests
