import base64
import csv
import hashlib
import importlib.util
import io
import os
import re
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

    def test_no_native_hosts(self):
        blocked = {".java", ".jar", ".class", ".dex", ".gradle", ".kt", ".c", ".h",
                   ".cpp", ".m", ".so", ".dll", ".pyd", ".aar", ".apk", ".aab"}
        with zipfile.ZipFile(self.wheel) as wheel, tarfile.open(self.sdist) as source:
            for name in wheel.namelist() + source.getnames():
                self.assertNotIn(Path(name).suffix.lower(), blocked, name)
                self.assertFalse(name.endswith("/android/runtime.py"), name)

    def test_wheel_inventory_and_hashes(self):
        with zipfile.ZipFile(self.wheel) as wheel:
            record, = (name for name in wheel.namelist() if name.endswith(".dist-info/RECORD"))
            rows = list(csv.reader(io.StringIO(wheel.read(record).decode("utf-8"))))
            self.assertCountEqual([row[0] for row in rows], wheel.namelist())
            self.assertEqual(len(set(wheel.namelist())), len(rows))
            for name, digest, size in rows:
                if name == record:
                    self.assertEqual((digest, size), ("", ""))
                    continue
                content = wheel.read(name)
                sha256 = base64.urlsafe_b64encode(hashlib.sha256(content).digest())
                self.assertEqual(digest, "sha256=" + sha256.rstrip(b"=").decode(), name)
                self.assertEqual(int(size), len(content), name)

    def test_offline_install_and_public_api(self):
        if importlib.util.find_spec("ensurepip") is None:
            self.skipTest("Python sem ensurepip para instalar pip no ambiente isolado")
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
                          "tests/test_roteiro_ciclo.py", "tools/validar_roteiro.py",
                          "tests/test_validar_roteiro.py", ".test-env", "dados", "saidas"):
                self.assertFalse((source / local).exists(), local)
            for doc in source.rglob("*.md"):
                for link in re.findall(r"\]\(([^)]+)\)", doc.read_text("utf-8")):
                    if link.startswith(("https://", "http://", "#")):
                        continue
                    target = (doc.parent / link.partition("#")[0]).resolve()
                    self.assertTrue(target.is_relative_to(source) and target.exists(), (doc, link))
            for name in ("MANIFEST.in", "docs/api.md", "tools/conferir_pacote.py",
                         "tests/test_distribution.py", "app.py",
                         "exemplos/mobile/temas.py",
                         "exemplos/mobile/galeria.json",
                         "exemplos/mobile/ios/project.json",
                         "tools/validar_android.py",
                         "exemplos/mobile/android/src/main/python/painel.py",
                         "exemplos/mobile/android/src/main/python/campo.py",
                         "pymtiger/mobile/dev.py",
                         "exemplos/mobile/android/src/app/AndroidManifest.xml"):
                self.assertTrue((source / name).is_file(), name)
            # O Gradle copia os módulos do aplicativo para a árvore de build.
            generated = Path("exemplos/mobile/android/build")
            self.assertFalse((source / generated).exists())
            examples = [path for path in (backend.ROOT / "exemplos").rglob("exemplo_*.py")
                        if not path.is_relative_to(backend.ROOT / generated)]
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
