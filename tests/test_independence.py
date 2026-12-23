import socket
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import backend
from pymtiger._bus import Bus


class IndependenceTests(unittest.TestCase):
    def test_project(self):
        self.assertEqual(backend.config()["name"], "pymtiger")
        self.assertTrue(backend.sources())

    def test_python_310_keeps_the_same_project_metadata(self):
        project = backend.config()
        with patch.object(backend.sys, "version_info", (3, 10)):
            parsed = backend.config()
        self.assertIn("Documentation", parsed["urls"])
        self.assertEqual(parsed, project)

    def test_reject_external_imports_and_extras(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(backend, "ROOT", Path(tmp)):
            root = Path(tmp)
            (root / "backend.py").touch()
            (root / "pymtiger").mkdir()
            source = root / "pymtiger" / "example.py"
            for code in ("import os, third_party", "from third_party import API",
                         "importlib.import_module('third_party')"):
                source.write_text(code, "utf-8")
                with self.assertRaises(ValueError):
                    backend.sources()
            manifest = Path(__file__).resolve().parents[1] / "pyproject.toml"
            for extra in ('[project.optional-dependencies]\nextra = ["third_party"]',
                          '[dependency-groups]\ntest = ["third_party"]'):
                (root / "pyproject.toml").write_text(manifest.read_text("utf-8") + extra, "utf-8")
                with self.assertRaises(ValueError):
                    backend.config()

    def test_accessibility_messages(self):
        left, right = socket.socketpair()
        with left, right:
            sender, receiver = Bus.__new__(Bus), Bus.__new__(Bus)
            sender.sock, sender.serial = left, 0
            receiver.sock, receiver.buffer = right, bytearray()
            children = [(":1.2", "/root/child"), (":1.2", "/root/next")]
            props = [("Name", ("s", "Página")), ("ChildCount", ("i", 2))]
            sender.send(2, {5: ("u", 7)}, "a(so)a{sv}", children, props)
            sender.send(4, {3: ("s", "StateChanged")}, "siiva{sv}", "focused", 1, 0, ("s", ""), [])
            kind, serial, fields, wire = receiver.receive(1)
            self.assertEqual((kind, serial, fields[5]), (2, 1, 7))
            self.assertEqual(wire.get("a(so)"), children)
            self.assertEqual(dict(wire.get("a{sv}")), {"Name": "Página", "ChildCount": 2})
            kind, serial, fields, wire = receiver.receive(1)
            self.assertEqual((kind, serial, fields[3]), (4, 2, "StateChanged"))
            self.assertEqual(wire.get("s"), "focused")
