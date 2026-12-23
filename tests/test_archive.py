import os
import subprocess
import sys
import unittest
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from exemplos.dados.exemplo_analytics import amostras, painel
from pymtiger import Sample, SampleArchive, read_samples


class ArchiveTests(unittest.TestCase):
    def test_read_only_rejects_writes_and_never_creates_a_database(self):
        import sqlite3

        with TemporaryDirectory() as folder:
            path = Path(folder) / "nível #1 %25.db"
            with self.assertRaises(sqlite3.OperationalError):
                SampleArchive(path, read_only=True)
            self.assertFalse(path.exists())
            sample = Sample(1, 30, "LT01")
            with SampleArchive(path) as archive:
                archive.append([sample])
            original = path.read_bytes()
            with SampleArchive(path, read_only=True) as archive:
                self.assertEqual(list(archive.read("LT01")), [sample])
                with self.assertRaises(sqlite3.OperationalError):
                    archive.append([Sample(2, 35, "LT01")])
            self.assertEqual(path.read_bytes(), original)

    def test_read_aligned_preserves_missing_values_and_quality(self):
        from math import nextafter

        after = nextafter(1.5, 2)
        a = Sample(1, 0, "a")
        b = Sample(1, None, "b")
        bad = Sample(1.5, 8, "b", "bad")
        late = Sample(after, 7, "a", "uncertain")
        with SampleArchive(":memory:") as archive:
            archive.append([late, b, bad, a, Sample(0, 2, "a"), Sample(2, 3, "b"),
                            Sample(1.25, 1, "other")])
            rows = list(archive.read_aligned(iter(["b", "a", "c"]), start=1, end=2))
            self.assertEqual(rows, [
                (1, {"b": b, "a": a, "c": None}),
                (1.5, {"b": bad, "a": None, "c": None}),
                (after, {"b": None, "a": late, "c": None}),
            ])
            self.assertEqual(list(rows[0][1]), ["b", "a", "c"])
            self.assertEqual(list(archive.read_aligned("other")),
                             [(1.25, {"other": Sample(1.25, 1, "other")})])
            self.assertEqual(list(archive.read_aligned(("a", "b"), start=1, end=1)), [])
            self.assertEqual(list(archive.read_aligned(["c"])), [])

    def test_read_aligned_validates_sources_and_bounds(self):
        with SampleArchive(":memory:") as archive:
            for names in ([], ["a", "a"], ["a", 2], [["x"]]):
                with self.subTest(names=names), self.assertRaises(ValueError):
                    list(archive.read_aligned(names))
            for start in (float("inf"), 2):
                with self.assertRaises(ValueError):
                    list(archive.read_aligned(["a", "b"], start=start, end=1))

    def test_read_aligned_streams_and_closes_each_source_on_early_stop(self):
        from unittest.mock import patch

        seen, closed = [], []

        def readings(source, **limits):
            try:
                for i in range(1000):
                    seen.append((source, i))
                    yield Sample(i, 1, source)
            finally:
                closed.append(source)

        with SampleArchive(":memory:") as archive, patch.object(archive, "read", readings):
            rows = archive.read_aligned(["a", "b"])
            self.assertEqual(next(rows)[0], 0)
            self.assertEqual(len(seen), 4)
            rows.close()
            self.assertCountEqual(closed, ["a", "b"])

    def test_read_aligned_releases_cursors_on_source_error(self):
        import sqlite3
        from contextlib import closing
        from unittest.mock import patch

        with TemporaryDirectory() as folder:
            path = Path(folder) / "history.db"
            names = ("a", "b", "c")
            with SampleArchive(path) as archive, closing(sqlite3.connect(path, timeout=0)) as writer:
                archive.append(Sample(i, i, name) for i in range(5) for name in names)
                update = """UPDATE pymtiger_samples SET quality = ?
                            WHERE source = 'b' AND timestamp = 2"""
                with writer:
                    writer.execute(update, ("invalid",))

                # Mantenha os geradores vivos para que a coleta não mascare um vazamento.
                readers = [archive.read(name) for name in names]
                with patch.object(archive, "read", side_effect=readers):
                    rows = archive.read_aligned(names)
                    self.assertEqual(next(rows)[0], 0)
                    cursors = tuple(archive._readers)
                    self.assertEqual(len(cursors), len(names))
                    with self.assertRaisesRegex(ValueError, "qualidade inválida"):
                        list(rows)

                self.assertFalse(archive._readers)
                for cursor in cursors:
                    with self.assertRaises(sqlite3.ProgrammingError):
                        cursor.fetchone()
                with writer:
                    writer.execute(update, ("good",))
                self.assertEqual(list(archive.read_aligned(names, start=2, end=3)),
                                 [(2, {name: Sample(2, 2, name) for name in names})])

    def test_read_aligned_error_preserves_suspended_read(self):
        import sqlite3
        from contextlib import closing

        with TemporaryDirectory() as folder:
            path = Path(folder) / "history.db"
            with SampleArchive(path) as archive, closing(sqlite3.connect(path, timeout=0)) as writer:
                samples = [Sample(i, 10 + i, "a") for i in range(5)]
                archive.append(samples)
                archive.append(Sample(i, i, "b") for i in range(5))
                update = """UPDATE pymtiger_samples SET quality = ?
                            WHERE source = 'b' AND timestamp = 2"""
                with writer:
                    writer.execute(update, ("invalid",))

                # As duas leituras consultam "a" na mesma conexão, com cursores distintos.
                single = archive.read("a")
                self.assertEqual(next(single), samples[0])
                single_cursor, = archive._readers
                aligned = archive.read_aligned(("a", "b"))
                self.assertEqual(next(aligned)[0], 0)
                aligned_cursors = archive._readers - {single_cursor}
                self.assertEqual(len(aligned_cursors), 2)
                with self.assertRaisesRegex(ValueError, "qualidade inválida"):
                    next(aligned)

                self.assertEqual(archive._readers, {single_cursor})
                for cursor in aligned_cursors:
                    with self.assertRaises(sqlite3.ProgrammingError):
                        cursor.fetchone()
                self.assertEqual(list(single), samples[1:])
                self.assertFalse(archive._readers)
                with writer:
                    writer.execute(update, ("good",))

    def test_read_aligned_error_preserves_suspended_aligned_read(self):
        import sqlite3
        from contextlib import closing

        with TemporaryDirectory() as folder:
            path = Path(folder) / "history.db"
            with SampleArchive(path) as archive, closing(sqlite3.connect(path, timeout=0)) as writer:
                a = [Sample(i, 10 + i, "a") for i in range(5)]
                c = {i: Sample(i, 20 + i, "c", "uncertain") for i in (0, 2, 4)}
                archive.append(a)
                archive.append(c.values())
                archive.append(Sample(i, i, "b") for i in range(5))
                update = """UPDATE pymtiger_samples SET quality = ?
                            WHERE source = 'b' AND timestamp = 2"""
                with writer:
                    writer.execute(update, ("invalid",))

                suspended = archive.read_aligned(("a", "c"))
                self.assertEqual(next(suspended), (0, {"a": a[0], "c": c[0]}))
                suspended_cursors = archive._readers.copy()
                self.assertEqual(len(suspended_cursors), 2)
                failing = archive.read_aligned(("a", "b"))
                self.assertEqual(next(failing)[0], 0)
                failing_cursors = archive._readers - suspended_cursors
                self.assertEqual(len(failing_cursors), 2)
                with self.assertRaisesRegex(ValueError, "qualidade inválida"):
                    next(failing)

                self.assertEqual(archive._readers, suspended_cursors)
                for cursor in failing_cursors:
                    with self.assertRaises(sqlite3.ProgrammingError):
                        cursor.fetchone()
                self.assertEqual(list(suspended), [
                    (i, {"a": a[i], "c": c.get(i)}) for i in range(1, 5)
                ])
                self.assertFalse(archive._readers)
                with writer:
                    writer.execute(update, ("good",))

    def test_closing_suspended_aligned_read_after_error_unblocks_writer(self):
        import sqlite3
        from contextlib import closing

        with TemporaryDirectory() as folder:
            path = Path(folder) / "history.db"
            with SampleArchive(path) as archive, closing(sqlite3.connect(path, timeout=0)) as writer:
                archive.append(Sample(i, i, name) for i in range(5) for name in ("a", "b", "c"))
                update = """UPDATE pymtiger_samples SET quality = ?
                            WHERE source = 'b' AND timestamp = 2"""
                with writer:
                    writer.execute(update, ("invalid",))

                suspended = archive.read_aligned(("a", "c"))
                self.assertEqual(next(suspended)[0], 0)
                cursors = archive._readers.copy()
                self.assertEqual(len(cursors), 2)
                failing = archive.read_aligned(("a", "b"))
                self.assertEqual(next(failing)[0], 0)
                with self.assertRaisesRegex(ValueError, "qualidade inválida"):
                    next(failing)

                # A leitura suspensa ainda impede a confirmação da escrita.
                self.assertEqual(archive._readers, cursors)
                with self.assertRaisesRegex(sqlite3.OperationalError, "database is locked"):
                    with writer:
                        writer.execute(update, ("good",))

                suspended.close()
                self.assertFalse(archive._readers)
                for cursor in cursors:
                    with self.assertRaises(sqlite3.ProgrammingError):
                        cursor.fetchone()
                with writer:
                    writer.execute(update, ("good",))
                self.assertEqual(list(archive.read("b", start=2, end=3)), [Sample(2, 2, "b")])

    def test_first_invalid_sample_releases_previous_source_before_first_row(self):
        import sqlite3
        from contextlib import closing

        with TemporaryDirectory() as folder:
            path = Path(folder) / "history.db"
            with SampleArchive(path) as archive, closing(sqlite3.connect(path, timeout=0)) as writer:
                archive.append(Sample(i, i, name) for i in range(5) for name in ("a", "b"))
                update = "UPDATE pymtiger_samples SET quality = ? WHERE source = 'b' AND timestamp = 0"
                with writer:
                    writer.execute(update, ("invalid",))
                failing = archive.read_aligned(("a", "b"))
                with self.assertRaisesRegex(ValueError, "qualidade inválida"):
                    next(failing)
                self.assertFalse(archive._readers)
                with writer:
                    writer.execute(update, ("good",))
                self.assertEqual(len(list(archive.read_aligned(("a", "b")))), 5)

    def test_archive_close_releases_suspended_readers(self):
        import sqlite3
        from contextlib import closing

        with TemporaryDirectory() as folder:
            path = Path(folder) / "history.db"
            with SampleArchive(path) as archive:
                archive.append(Sample(i, i, name) for i in range(5) for name in ("a", "b"))
                single = archive.read("a")
                aligned = archive.read_aligned(["a", "b"])
                self.assertEqual(next(single), Sample(0, 0, "a"))
                self.assertEqual(next(aligned)[0], 0)

            # A escrita deve concluir sem aguardar a coleta dos geradores.
            with closing(sqlite3.connect(path, timeout=0)) as writer, writer:
                writer.execute("""
                    INSERT INTO pymtiger_samples (source, timestamp, value, quality)
                    VALUES ('a', 5, 5, 'good')
                """)
            single.close()
            aligned.close()
            with SampleArchive(path) as reopened:
                self.assertEqual(list(reopened.read("a", start=5)), [Sample(5, 5, "a")])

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
        root = Path(__file__).resolve().parents[1]
        env = dict(os.environ, PYTHONPATH=str(root))
        with TemporaryDirectory() as folder:
            def run(*args):
                subprocess.run([sys.executable, "-m", "exemplos.dados.exemplo_analytics", "--svg", *args],
                               cwd=folder, env=env, check=True, timeout=15, stdout=subprocess.PIPE)

            run("--db", "demo.db", "--demo")
            run("--db", "demo.db", "--start", "10", "--end", "30",
                "--source", "sensor-1", "--export", "slice.csv")
            svg = Path(folder) / "analytics.svg"
            expected = svg.read_bytes()
            run("--db", "copy.db", "--csv", "slice.csv")
            self.assertEqual(svg.read_bytes(), expected)
            with SampleArchive(Path(folder) / "copy.db") as archive:
                self.assertEqual(list(archive.read("sensor-1")), list(amostras())[10:30])
