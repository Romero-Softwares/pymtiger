import tempfile
import unittest
from pathlib import Path

from exemplos.remote.certificados import openssl
from exemplos.remote.painel import command, provision
from pymtiger.remote.transport import context


class PanelTests(unittest.TestCase):
    @unittest.skipUnless(openssl(), "Requer OpenSSL")
    def test_profiles(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "lab"
            ip = "127.0.0.1"
            provision(path, ip)
            with self.assertRaises(FileExistsError):
                provision(path, ip)
            for role in ("host", "viewer"):
                folder = path / role
                self.assertEqual(list(folder.glob("*.key")), [folder / (role + ".key")])
                context(folder / "ca.pem", folder / (role + ".pem"),
                        folder / (role + ".key"), role == "host")
                args = command(role, folder, ip, 48630)
                self.assertEqual("--editor" in args, role == "host")
                self.assertEqual("--synthetic" in args, role == "host")
                self.assertNotIn("--lan", args)
            args = command("host", path / "host", "192.168.1.20", 48630, 0, False)
            self.assertIn("--monitor", args)
            self.assertIn("--lan", args)
            self.assertNotIn("--editor", args)

    def test_invalid_settings(self):
        for ip, port in (("0.0.0.0", 48630), ("127.0.0.1", 65536), ("127.0.0.1", 0)):
            with self.assertRaises(ValueError):
                command("viewer", Path("."), ip, port)
