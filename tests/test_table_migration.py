import doctest
import json
import tempfile
import unittest
from io import StringIO
from pathlib import Path

from pymtiger import LivePlot
from pymtiger.migration import dumps_table, export_csv, import_csv, loads_table, migrate_table


CSV_1 = '\ufeffindex,"T,°C",V\r\n42,-0.0,\r\n45,5e-324,1.7976931348623157e308\r\n'
JSON_2 = """{"schema":"pymtiger.table","version":2,"channels":["T,°C","V"],
             "rows":[[42,[-0.0,null]],[45,[5e-324,1.7976931348623157e308]]]}"""


class TableMigrationTests(unittest.TestCase):
    def test_versioned_fixtures_round_trip_through_legacy_reader(self):
        original = import_csv(StringIO(CSV_1, newline=""))
        self.assertEqual(original, loads_table(JSON_2))
        decoded = loads_table(dumps_table(original))
        self.assertEqual(decoded.channels, ("T,°C", "V"))
        rows = LivePlot.read_table(StringIO(export_csv(decoded)), decoded.channels,
                                   allow_gaps=True)
        restored = tuple(rows)
        self.assertEqual(restored, ((42, (-0.0, None)), (45, (5e-324, 1.7976931348623157e308))))
        self.assertEqual(restored[0][1][0].hex(), "-0x0.0p+0")

    def test_live_export_and_large_index(self):
        a = LivePlot("A", "V", 0, 10)
        a.extend([None, 0.1])
        start = 2**53 + 1
        csv = LivePlot.table_csv({"A\r\nV": a}, index_offset=start)
        document = loads_table(dumps_table(import_csv(StringIO(csv, newline=""))))
        self.assertEqual(document.channels, ("A\r\nV",))
        self.assertEqual(document.rows, ((start, (None,)), (start + 1, (0.1,))))

    def test_empty_table_preserves_header(self):
        document = import_csv(StringIO("index,B,A\n"))
        self.assertEqual(export_csv(loads_table(dumps_table(document))), "index,B,A\r\n")

    def test_new_file_only_and_original_bytes_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, target = Path(tmp) / "old.csv", Path(tmp) / "new.json"
            source.write_bytes(CSV_1.encode())
            self.assertEqual(migrate_table(source, target), loads_table(JSON_2))
            saved = target.read_bytes()
            self.assertEqual(json.loads(saved), json.loads(JSON_2))
            for existing in (source, target):
                with self.assertRaises(FileExistsError):
                    migrate_table(source, existing)
            self.assertEqual(source.read_bytes(), CSV_1.encode())
            self.assertEqual(target.read_bytes(), saved)

    def test_bad_csv_never_creates_destination(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, target = Path(tmp) / "old.csv", Path(tmp) / "new.json"
            for bad in ("index,A,A\n", "index,A,B\n1,2", 'index,A\n1,2\n2,"',
                        "index,A\n1,2\n1,3", "index,A\n0,1\n1,inf", JSON_2):
                with self.subTest(bad=bad):
                    source.write_bytes(bad.encode())
                    with self.assertRaises(ValueError):
                        migrate_table(source, target)
                    self.assertFalse(target.exists())
                    self.assertEqual(source.read_bytes(), bad.encode())

    def test_reject_unknown_truncated_or_ambiguous_json(self):
        changes = (
            dict(version=3), dict(version=2.0), dict(schema="other"), dict(extra=1),
            dict(channels=["A", "A"]), dict(channels="AB"), dict(rows=[[0]]),
            dict(rows=[[True, [1, 2]]]), dict(rows=[[-1, [1, 2]]]),
            dict(rows=[[0, [1]]]), dict(rows=[[0, [True, 2]]]),
            dict(rows=[[0, [2**53 + 1, 2]]]), dict(rows=[[0, [float("nan"), 2]]]),
            dict(rows=[[2, [1, 2]], [1, [1, 2]]]),
        )
        base = json.loads(JSON_2)
        invalid = [JSON_2[:-1], JSON_2.replace('"version":2', '"version":1,"version":2')]
        invalid.extend(json.dumps(base | change) for change in changes)
        for bad in invalid:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                loads_table(bad)

    def test_guide_example(self):
        guide = Path(__file__).resolve().parents[1] / "docs" / "migracao-2.0.md"
        result = doctest.testfile(str(guide), module_relative=False, encoding="utf-8")
        self.assertGreater(result.attempted, 0)
        self.assertEqual(result.failed, 0)
