from concurrent.futures import ThreadPoolExecutor
import http.client
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from urllib.parse import urlsplit
from zipfile import ZipFile

from pymtiger.mobile.portable import build_pyz


class PortableTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(directory.name)

    def test_invalid_source(self):
        with self.assertRaises(ValueError):
            build_pyz("../app")
        Path("demo.py").write_text("def broken(")
        with self.assertRaises(ValueError):
            build_pyz("demo")
        self.assertFalse(Path("build/portable/demo.pyz").exists())

    def test_isolated_app(self):
        Path("demo.py").write_text(
            "from pymtiger.ui import App, Page, Button\n"
            "def create_app(folder):\n"
            "    (folder / 'started').touch()\n"
            "    return App('PortableTest', Page('Home', actions=(Button('OK', lambda s, v: None),)))\n"
        )
        archive = build_pyz("demo")
        with ZipFile(archive) as bundle:
            self.assertIsNone(bundle.testzip())
            self.assertTrue(all(n.endswith(('.py', '.svg', '.png', '.ico'))
                                for n in bundle.namelist()))
        with subprocess.Popen([sys.executable, "-I", "-S", archive, "--data", "data"],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              text=True) as proc, ThreadPoolExecutor(1) as pool:
            try:
                url = urlsplit(pool.submit(proc.stdout.readline).result(15).strip())
                if not url.hostname:
                    self.fail(proc.communicate(timeout=3)[1])
                self.assertEqual(url.hostname, "127.0.0.1")
                self.assertTrue(Path("data/started").exists())
                for path, status in [("/", 404), (url.path, 200)]:
                    conn = http.client.HTTPConnection(url.hostname, url.port, timeout=5)
                    try:
                        conn.request("GET", path)
                        response = conn.getresponse()
                        body = response.read()
                        self.assertEqual(response.status, status)
                        if status == 200:
                            self.assertIn(b"PortableTest", body)
                    finally:
                        conn.close()
            finally:
                if proc.poll() is None:
                    proc.terminate()
                proc.wait(timeout=5)
