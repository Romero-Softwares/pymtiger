import subprocess
import sys
import unittest
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from exemplo_analytics import amostras, painel
from pymtiger import Sample, SampleArchive, read_samples


class ArchiveTests(unittest.TestCase):
    def test_storage(self):
        first = Sample(1, None, "á", "bad")
        last = Sample(2, 0, "á", "uncertain")
        with TemporaryDirectory() as folder:
            path = Path(folder) / "history.db"
            with SampleArchive(path) as archive:
                self.assertEqual(archive.append([last, first, Sample(1, 2, "b")]), 3)
                self.assertEqual(archive.append([Sample(1, 3, "á")]), 0)
            with SampleArchive(path) as archive:
                self.assertEqual(archive.sources(), ["b", "á"])
                self.assertEqual(list(archive.read("á")), [first, last])
                self.assertEqual(list(archive.read("á", start=1, end=2)), [first])
                self.assertEqual(list(archive.read("missing")), [])
                for end in (0, float("nan")):
                    with self.assertRaises(ValueError):
                        list(archive.read("á", start=1, end=end))

    def test_rollback(self):
        data = StringIO("timestamp,value,source,quality\n1,2,x,good\n2,3,x,error\n")
        with SampleArchive(":memory:") as archive:
            archive.append([Sample(0, 1, "x")])
            with self.assertRaisesRegex(ValueError, "linha 3"):
                archive.append(read_samples(data))
            self.assertEqual(list(archive.read("x")), [Sample(0, 1, "x")])

    def test_demo(self):
        script = Path(__file__).resolve().parents[1] / "exemplo_analytics.py"
        with TemporaryDirectory() as folder:
            def run(*args):
                subprocess.run([sys.executable, str(script), "--svg", *args],
                               cwd=folder, check=True, timeout=15, stdout=subprocess.PIPE)

            run("--db", "demo.db", "--demo")
            run("--db", "demo.db", "--start", "10", "--end", "30",
                "--source", "sensor-1", "--export", "slice.csv")
            svg = Path(folder) / "analytics.svg"
            expected = svg.read_bytes()
            run("--db", "copy.db", "--csv", "slice.csv")
            self.assertEqual(svg.read_bytes(), expected)
            with SampleArchive(Path(folder) / "copy.db") as archive:
                self.assertEqual(list(archive.read("sensor-1")), list(amostras())[10:30])
