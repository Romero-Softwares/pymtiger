"""Contratos de distribuição e execução sem pacotes de terceiros."""
import ast
import hashlib
from pathlib import Path
import ssl
import sys
import tempfile
import unittest
from unittest.mock import patch

from pymtiger.remote.credentials import issue


class IndependenceTests(unittest.TestCase):
    def test_imports(self):
        root = Path(__file__).resolve().parents[1]
        allowed = sys.stdlib_module_names | {"pymtiger", "exemplos"}
        for directory in ("pymtiger/remote", "exemplos/remote"):
            for path in (root / directory).glob("*.py"):
                for node in ast.walk(ast.parse(path.read_text("utf-8-sig"))):
                    if isinstance(node, ast.Import):
                        names = [alias.name for alias in node.names]
                    elif isinstance(node, ast.ImportFrom) and not node.level:
                        names = [node.module]
                    else:
                        continue
                    for name in names:
                        self.assertIn(name.split(".")[0], allowed, path)

    def test_credentials_without_process(self):
        with tempfile.TemporaryDirectory() as tmp, patch("subprocess.Popen", side_effect=AssertionError):
            folder = Path(tmp) / "lab"
            fingerprint = issue(folder, "127.0.0.1")
            self.assertEqual({p.name for p in folder.iterdir()},
                             {"ca.pem", "viewer.pem", "host.pem", "viewer.key", "host.key"})
            der = ssl.PEM_cert_to_DER_cert((folder / "viewer.pem").read_text("ascii"))
            self.assertEqual(fingerprint, hashlib.sha256(der).hexdigest())
            with self.assertRaises(FileExistsError):
                issue(folder, "127.0.0.1")

    @unittest.skipUnless(sys.platform == "win32", "Shell do Windows")
    def test_desktop_without_process(self):
        from contextlib import ExitStack
        from pymtiger.remote import drop

        with ExitStack() as stack, patch("subprocess.Popen", side_effect=AssertionError):
            drop.ole.CoInitializeEx(None, 0)
            stack.callback(drop.c.windll.ole32.CoUninitialize)
            self.assertTrue(drop._folder(stack, 0, True, None).is_dir())
