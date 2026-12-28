import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from urllib.parse import urlencode

from exemplos.mobile import leitura
from exemplos.mobile.ios.bundle import bundle
from pymtiger.mobile.ios_ui import IOSSession


class IOSHostTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.host = IOSSession(leitura, self.root)

    def test_form_and_navigation(self):
        form = urlencode(dict(_token=self.host.token, _cmd="a0", titulo="Ação & paz", lido="on"))
        self.assertIn("Livro adicionado", self.host.page(form))
        html = self.host.page(urlencode(dict(_token=self.host.token, _cmd="p1")))
        self.assertIn("Lido · Ação &amp; paz", html)

    def test_excess_fields_preserve_session(self):
        token = self.host.token
        form = urlencode(dict(_token=token, _cmd="a0", titulo="Um"))
        initial = self.host.page()
        self.assertEqual(self.host.page(form + "&x=" * 1022), initial)
        self.assertEqual(self.host.token, token)
        self.assertIn("Livro adicionado", self.host.page(form))

    def test_replay(self):
        form = urlencode(dict(_token=self.host.token, _cmd="a0", titulo="Um"))
        self.host.page(form)
        token = self.host.token
        self.host.page(form.replace("Um", "Outro"))
        self.assertEqual(self.host.token, token)
        self.assertEqual(self.host.session.state["livros"], {"Um": False})

    def test_factory(self):
        (self.root / "factory_ios.py").write_text(
            "from pymtiger.ui import App, Page\n"
            "def create_app(directory):\n"
            "    return App(directory.name, Page('Início'))\n", encoding="utf-8")
        sys.path.insert(0, str(self.root))
        self.addCleanup(sys.path.remove, str(self.root))
        self.addCleanup(sys.modules.pop, "factory_ios", None)
        import factory_ios
        host = IOSSession(factory_ios, self.root)
        self.assertTrue((self.root / "factory_ios").is_dir())
        self.assertIn("factory_ios", host.page())

    def test_invalid_module(self):
        for name in ("../app", "inexistente", "pymtiger"):
            with self.assertRaises(ValueError):
                bundle(name, self.root)

    def test_standalone_bundle(self):
        spec = Path(__file__).resolve().parents[1] / "exemplos/mobile/ios/project.json"
        target = json.loads(spec.read_text("utf-8"))["targets"]["Tiger"]
        bundle(target["settings"]["TIGER_MODULE"], self.root)
        code = """
import sys
from pathlib import Path
sys.path.append(str(Path.cwd()))
from pymtiger.mobile.ios_ui import IOSSession
from importlib import import_module
host = IOSSession(import_module(Path('entry.txt').read_text()), '.')
assert 'Minha biblioteca' in host.page()
"""
        subprocess.run([sys.executable, "-I", "-S", "-B", "-c", code],
                       cwd=self.root, check=True, timeout=20)
