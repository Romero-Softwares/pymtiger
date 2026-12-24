from pathlib import Path
import unittest


class ScriptsPythonTest(unittest.TestCase):
    def test_automacao_sem_powershell(self):
        tools = Path(__file__).resolve().parents[1] / "tools"
        for nome in ("roteiro_local.py", "roteiro_terminal.py"):
            self.assertTrue((tools / nome).is_file(), nome)
        scripts = sorted(
            str(path.relative_to(tools))
            for path in tools.rglob("*")
            if path.suffix.lower() in {".ps1", ".psm1", ".psd1"} and path.is_file()
        )
        self.assertEqual(scripts, [])
