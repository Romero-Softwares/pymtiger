from inspect import signature
import re
import unittest
from pathlib import Path

import backend
import pymtiger


class ReleaseDocsTests(unittest.TestCase):
    def test_documented_release(self):
        root = Path(__file__).resolve().parents[1]
        version = backend.config()["version"]
        api = (root / "docs/api.md").read_text("utf-8")
        self.assertEqual(api.splitlines()[0], f"# API {version}")
        readme = (root / "README.md").read_text("utf-8")
        self.assertIn(f"dist/pymtiger-{version}-py3-none-any.whl", readme)
        self.assertIn(f"pip install pymtiger=={version}", readme)
        urls = backend.config()["urls"]
        self.assertEqual(urls["Documentation"], "https://merotec.online/pymtiger/")
        self.assertIn(f'[Documentação oficial]({urls["Documentation"]})', readme)
        self.assertIn(f"/blob/v{version}/docs/api.md", urls["API"])
        for url in re.findall(r'\]\(([^)]+)\)|src="([^"]+)"', readme):
            link = url[0] or url[1]
            self.assertTrue(link.startswith(("https://", "#")), link)
            if "Romero-Softwares/pymtiger/" in link:
                docs = "https://github.com/Romero-Softwares/pymtiger/blob/main/"
                if link == "https://raw.githubusercontent.com/Romero-Softwares/pymtiger/main/docs/galeria/fluxos.gif":
                    self.assertTrue((root / "docs/galeria/fluxos.gif").is_file())
                elif link.startswith(docs):
                    path = link.removeprefix(docs)
                    self.assertRegex(path, r"^(docs/[a-z_0-9-]+|CHANGELOG|CONTRIBUTING)\.md$")
                    self.assertTrue((root / path).is_file(), link)
                else:
                    self.assertIn(f"/v{version}/", link + "/", link)
        for obj in (pymtiger.SampleArchive, pymtiger.LivePlot.envelope):
            self.assertIn(f"`{obj.__name__}{signature(obj)}`", api)

        section = api.split("## pymtiger\n", 1)[1].split("\n## ", 1)[0]
        documented = {line.split("`")[1].split("(")[0]
                      for line in section.splitlines() if line.startswith("- `")}
        self.assertEqual(documented, set(pymtiger.__all__))
