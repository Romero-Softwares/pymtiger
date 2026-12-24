import json
import re
import unittest
from pathlib import Path

import backend


ROOT = Path(__file__).resolve().parents[1]


class DiscoveryDocsTests(unittest.TestCase):
    def test_source_distribution(self):
        files = {p.relative_to(ROOT).as_posix() for p in backend.sdist_files()}
        config = json.loads((ROOT / "context7.json").read_text("utf-8"))
        self.assertIn("docs", config["folders"])
        self.assertLessEqual({"llms.txt", "context7.json", "docs/english.md",
                              "docs/benchmarks.md", "tools/benchmark_telemetry.py"}, files)
        index = (ROOT / "llms.txt").read_text("utf-8")
        links = re.findall(r"\]\(([^)]+)\)", index)
        self.assertTrue(links)
        for link in links:
            self.assertIn(link.partition("/main/")[2], files)
        for guide in ("english.md", "benchmarks.md"):
            content = (ROOT / "docs" / guide).read_text("utf-8")
            for link in re.findall(r"\]\(([^)]+)\)", content):
                if not link.startswith("https://"):
                    path = (ROOT / "docs" / link).resolve()
                    self.assertIn(path.relative_to(ROOT).as_posix(), files)

    def test_english_examples(self):
        guide = (ROOT / "docs/english.md").read_text("utf-8")
        ui, signal = re.findall(r"```python\n(.*?)```", guide, re.S)
        namespace = {"__name__": "example"}
        exec(ui, namespace)
        self.assertEqual(namespace["greet"]({}, {"name": "Ada"}), "Hello, Ada!")
        exec(signal, namespace)
        values = [value for _, value in namespace["points"]]
        self.assertEqual((min(values), max(values)), (-2.0, 9.0))
