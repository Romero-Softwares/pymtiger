from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import roteiro_local, roteiro_terminal


class RoteiroLocalTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    @unittest.skipUnless(sys.platform == "win32", "Trava do Windows")
    def test_exclusao_e_liberacao(self):
        with roteiro_local.lock(self.root) as first:
            self.assertTrue(first)
            with roteiro_local.lock(self.root) as second:
                self.assertFalse(second)
        with roteiro_local.lock(self.root) as third:
            self.assertTrue(third)

    @unittest.skipUnless(sys.platform == "win32", "Executor do Windows")
    def test_pausa(self):
        pause = self.root / "pausa"
        pause.touch()
        with patch.object(roteiro_local, "STATE", self.root), patch.object(
                roteiro_local, "codex") as cli:
            roteiro_local.main()
            cli.assert_not_called()
        self.assertTrue(pause.exists())

    def test_consulta(self):
        (self.root / "20260101-010000-000.log").write_text("antigo", "utf-16")
        latest = self.root / "20260101-010001-000.log"
        latest.write_text("".join(f"ação {i}\n" for i in range(45)), "utf-16")
        with redirect_stdout(StringIO()) as output:
            roteiro_terminal.monitor(self.root, once=True)
        self.assertEqual(output.getvalue().splitlines(),
                         [f"[Roteiro] {latest.name}"] + [f"ação {i}" for i in range(5, 45)])
