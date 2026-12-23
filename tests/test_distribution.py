import os
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

import backend


class DistributionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.output = Path(tmp.name).resolve()
        cls.wheel = cls.output / backend.build_wheel(cls.output)
        cls.sdist = cls.output / backend.build_sdist(cls.output)

    def test_offline_install_and_public_api(self):
        checker = backend.ROOT / "tools" / "conferir_pacote.py"
        env = dict(os.environ, PIP_CONFIG_FILE=os.devnull)

        def run(*args):
            result = subprocess.run(args, cwd=self.output, env=env, capture_output=True,
                                    text=True, errors="replace", timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

        for kind, archive in (("wheel", self.wheel), ("sdist", self.sdist)):
            with self.subTest(package=archive.name):
                target = self.output / kind
                run(sys.executable, "-I", "-m", "venv", target)
                python = target / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
                pip = (python, "-I", "-m", "pip", "--isolated", "--disable-pip-version-check",
                       "--no-cache-dir")
                run(*pip, "install", "--no-index", "--no-deps", archive)
                run(*pip, "check")
                run(python, "-I", checker)

    def test_wheel_rebuilt_from_sdist_matches_direct_build(self):
        prefix = "pymtiger-" + backend.config()["version"]
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp).resolve()
            wheel = self.wheel
            source = output / prefix
            with tarfile.open(self.sdist, "r:gz") as archive:
                for member in archive:
                    target = (output / member.name).resolve()
                    self.assertTrue(member.isfile() and target.is_relative_to(source), member.name)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(archive.extractfile(member).read())

            for local in ("ROTEIRO.md", "docs/roteiro-local.md", "tools/roteiro_ciclo.py",
                          "tests/test_roteiro_ciclo.py"):
                self.assertFalse((source / local).exists(), local)
            for name in ("MANIFEST.in", "docs/api.md", "tools/conferir_pacote.py",
                         "tests/test_distribution.py", "app.py"):
                self.assertTrue((source / name).is_file(), name)
            examples = list((backend.ROOT / "exemplos").rglob("exemplo_*.py"))
            self.assertTrue(examples)
            for example in examples:
                relative = example.relative_to(backend.ROOT)
                self.assertEqual((source / relative).read_bytes(), example.read_bytes(), relative)

            # Carrega apenas o backend extraído, sem site-packages nem PYTHONPATH.
            result = subprocess.run(
                [sys.executable, "-I", "-S", "-c",
                 "import sys; sys.path.insert(0, '.'); import backend; backend.build_wheel('.')"],
                cwd=source, capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            with zipfile.ZipFile(wheel) as direct, zipfile.ZipFile(source / wheel.name) as rebuilt:
                info = prefix + ".dist-info/"
                self.assertEqual(direct.read(info + "METADATA"), (source / "PKG-INFO").read_bytes())
                self.assertEqual(direct.read(info + "licenses/LICENSE"),
                                 (source / "LICENSE").read_bytes())
                self.assertCountEqual(direct.namelist(), rebuilt.namelist())
                for name in direct.namelist():
                    self.assertEqual(direct.read(name), rebuilt.read(name), name)
