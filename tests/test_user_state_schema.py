from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from pymtiger.user_state import UserState


class UserStateSchemaTests(unittest.TestCase):
    def test_initial_schema_and_reopen(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "state.db"
            UserState(path)
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute("PRAGMA user_version").fetchone(), (1,))
                with db:
                    db.execute("INSERT INTO account_state VALUES ('u', 7, '{}')")
                UserState(path)
                self.assertEqual(db.execute("SELECT * FROM account_state").fetchall(),
                                 [("u", 7, "{}")])

    def test_foreign_and_future_databases_are_preserved(self):
        for version in (0, 2):
            with self.subTest(version=version), TemporaryDirectory() as folder:
                path = Path(folder) / "state.db"
                with closing(sqlite3.connect(path)) as db:
                    with db:
                        db.execute("CREATE TABLE other (value TEXT)")
                        db.execute("INSERT INTO other VALUES ('original')")
                        db.execute(f"PRAGMA user_version = {version}")
                    before = list(db.iterdump())
                    with self.assertRaises(ValueError):
                        UserState(path)
                    self.assertEqual(db.execute("PRAGMA user_version").fetchone(), (version,))
                    self.assertEqual(list(db.iterdump()), before)
