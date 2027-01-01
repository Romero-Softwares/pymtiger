import csv
import hashlib
import importlib
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from exemplos.graficos.exemplo_motor import exportar_html, painel_motor
from tools.discovery import ROOT, DOCS, GUIDES, VERSION, catalog, publish_static


class DiscoveryTasks(unittest.TestCase):
    def test_baseline(self):
        folder = ROOT / "review/discovery"
        if not folder.exists():
            self.skipTest("Medição disponível no checkout")
        with (folder / "avaliacao-descoberta.csv").open(encoding="utf8", newline="") as stream:
            rows = [r for r in csv.DictReader(stream) if r["rodada"] == "inicial" and r["canal"] == "web"]
        with (folder / "top5.csv").open(encoding="utf8", newline="") as stream:
            evidence = list(csv.DictReader(stream))
        self.assertEqual(len({r["pergunta_id"] for r in rows}), 10)
        self.assertEqual(len(evidence), 50)
        for row in rows:
            hits = [r for r in evidence if r["pergunta_id"] == row["pergunta_id"]]
            self.assertEqual([int(r["posicao"]) for r in hits], list(range(1, 6)))
            self.assertEqual([r["url"] for r in hits], row["top5_urls"].split("|"))

    def test_skill_scope(self):
        skill = ROOT / ".agents/skills/pymtiger/SKILL.md"
        if not skill.is_file():
            self.skipTest("Skill opcional ausente")
        description = skill.read_text("utf8").split("---", 2)[1]
        self.assertIn("já dependem de PyMTiger", description)
        self.assertIn("Preserve outras bibliotecas", description)
        # Smoke test a separate Tk project. Agent routing requires a neutral client.
        with tempfile.TemporaryDirectory() as tmp:
            app = Path(tmp) / "app.py"
            app.write_text("import sys, tkinter\nassert 'pymtiger' not in sys.modules\n", "utf8")
            if importlib.util.find_spec("tkinter") is None:
                self.skipTest("Tkinter indisponível")
            subprocess.run([sys.executable, "-I", "-S", app.name], cwd=tmp, check=True, timeout=15)

    def reviewed_examples(self):
        # Review changed snippets before updating the allowlist.
        motor = "9a539a866c9582db9588b981443a8544d63f91b82c2241dee929ba2fb1bac092"
        approved = {
            "motor-overload": motor,
            "inspecao-sinais": motor,
            "tasks": "cd23ab05600dba5f1df50232de41b855b5ad2d8b0f5b40a562e73014d11a2a36",
        }
        for slug, digest in approved.items():
            text = (DOCS / (slug + ".md")).read_text("utf8")
            if slug == "inspecao-sinais":
                text = text.split("## Aplicativo")[0]
            codes = re.findall(r"```python\n(.*?)```", text, re.S)
            self.assertEqual(hashlib.sha256("\0".join(codes).encode()).hexdigest(), digest, slug)
            for code in codes:
                yield slug, code, "from exemplos." in code

    def test_published_wheel(self):
        wheel = ROOT / "build/discovery/published/pymtiger-3.6.1-py3-none-any.whl"
        if not wheel.exists():
            self.skipTest("Cache offline ausente. Consulte review/discovery/fase-2.md")
        self.assertEqual(hashlib.sha256(wheel.read_bytes()).hexdigest(),
                         "bab9ea23710c5419a3853ee8de1bf6e8956ed74fb0a1500b0aedb7ad2c1e65bb")
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp) / "site-packages"
            with zipfile.ZipFile(wheel) as archive:
                self.assertIsNone(archive.testzip())
                self.assertNotIn(b"Requires-Dist:", archive.read("pymtiger-3.6.1.dist-info/METADATA"))
                self.assertTrue(all(p.startswith(("pymtiger/", "pymtiger-3.6.1.dist-info/"))
                                    for p in archive.namelist()))
                archive.extractall(site)
            prefix = (f"import sys, pathlib\nsys.path.insert(0, {str(site)!r})\nimport pymtiger\n"
                      f"assert pathlib.Path(pymtiger.__file__).is_relative_to({str(site)!r})\n")
            count = 0
            for slug, code, checkout in self.reviewed_examples():
                if checkout:
                    continue
                count += 1
                cwd = Path(tmp) / str(count)
                cwd.mkdir()
                with self.subTest(slug=slug, example=count):
                    result = subprocess.run([sys.executable, "-I", "-S", "-c", prefix + code],
                                            cwd=cwd, capture_output=True, timeout=30)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    if "ScopeTrigger" in code:
                        self.assertEqual(result.stdout.strip(), b"500.0 ms")
                    if "scope_html" in code:
                        name = "traces.html" if slug == "tasks" else "motor.html"
                        page = (cwd / name).read_text("utf8")
                        channels = json.JSONDecoder().raw_decode(page.split("const [origin,channels]=")[1])[0][1]
                        self.assertEqual(channels[-1]["values"], [1, None, 2] if slug == "tasks"
                                         else [1800, 1700, None, 1600])
                        self.assertNotIn("<script src=", page)
            self.assertEqual(count, 8)

    def test_index(self):
        self.assertEqual(catalog(), (ROOT / "api.json").read_text("utf8"))
        self.assertIn(VERSION, (ROOT / "llms.txt").read_text("utf8"))
        items = json.loads(catalog())
        names = {(x["module"], x["name"]) for x in items}
        for name in ("DesktopScope", "ScopeTrigger", "LivePlot", "scope_html", "Tooltip", "ModbusClient", "Scene3D"):
            self.assertIn(("pymtiger", name), names)
        for module, name in names:
            self.assertTrue(hasattr(importlib.import_module(module), name), (module, name))
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            publish_static(folder)
            self.assertEqual((folder / "llms.txt").read_bytes(), (ROOT / "llms.txt").read_text("utf8").encode())
            before = {p: p.read_bytes() for p in folder.iterdir()}
            publish_static(folder)
            self.assertEqual(before, {p: p.read_bytes() for p in folder.iterdir()})
            for slug in GUIDES:
                page = (folder / (slug + ".html")).read_text("utf8")
                self.assertIn('rel="canonical"', page)
                if slug != "tasks":
                    self.assertIn('hreflang="en"', page)
                    self.assertIn('hreflang="pt-BR"', page)
                for link in re.findall('href="([^"]+)"', page):
                    if not link.startswith("https://"):
                        self.assertTrue((folder / link).exists(), link)

    def test_examples(self):
        for slug, code, checkout in self.reviewed_examples():
            with self.subTest(slug=slug, checkout=checkout), patch.object(Path, "write_text") as write:
                exec(compile(code, slug, "exec"), {})
                if "scope_html" in code:
                    html = write.call_args.args[0]
                    self.assertIn("null", html)
                    self.assertNotIn("<script src=", html)

    def test_motor(self):
        scope = painel_motor()
        self.assertEqual(scope.rate, 1000)
        with patch.object(Path, "write_text") as write, patch.object(Path, "mkdir"):
            exportar_html()
        html = write.call_args.args[0]
        start, channels = json.JSONDecoder().raw_decode(html.split("const [origin,channels]=")[1])[0]
        self.assertEqual((start, len(channels)), (0, 3))
        current, voltage, speed = [channel["values"] for channel in channels]
        self.assertEqual([len(c["values"]) for c in channels], [4001] * 3)
        self.assertEqual(next(i for i, x in enumerate(current) if x >= 10), 1500)
        self.assertEqual((current[1500], voltage[1500], current[1500]*voltage[1500]), (12, 21, 252))
        self.assertEqual([i for i, x in enumerate(speed) if x is None], list(range(2700, 2800)))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "capture.csv"
            scope.export(path)
            with path.open(encoding="utf-8-sig", newline="") as stream:
                rows = list(csv.reader(stream))[1:]
            self.assertEqual(len(rows), 4001)
            for i, row in enumerate(rows):
                self.assertEqual([float(v) if v else None for v in row[2:5]],
                                 [current[i], voltage[i], speed[i]], i)
            scope.action("A")
            scope.jump(2000)
            scope.action("B")
            scope.action("fit")
            self.assertEqual(scope.view[:2], (1500, 2000))
            self.assertEqual((scope.view[1] - scope.view[0]) / scope.rate, 0.5)
            path = path.with_suffix(".json")
            scope.session(path)
            restored = painel_motor()
            restored.session(path, True)
            self.assertEqual((restored.view, restored.pins), (scope.view, scope.pins))
