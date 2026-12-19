"""Contas locais administradas pelo operador, em arquivo SQLite dedicado."""
from contextlib import closing
from hashlib import pbkdf2_hmac
from secrets import compare_digest, token_bytes, token_hex
import sqlite3
from time import time


def _derive(password, salt):
    return pbkdf2_hmac("sha256", password.encode(), salt, 600_000)


class Accounts:
    def __init__(self, path):
        self.path = path
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS mt_accounts (
                name TEXT PRIMARY KEY, salt BLOB NOT NULL, digest BLOB NOT NULL,
                revision TEXT NOT NULL, failures INTEGER DEFAULT 0, until REAL DEFAULT 0)""")

    def set_password(self, name, password):
        if not name.strip() or len(name) > 128 or not 15 <= len(password) <= 1024:
            raise ValueError("Confira a conta e use senha de 15 a 1024 caracteres")
        salt = token_bytes(16)
        digest = _derive(password, salt)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT OR REPLACE INTO mt_accounts(name,salt,digest,revision) VALUES(?,?,?,?)",
                       (name, salt, digest, token_hex(16)))

    def revoke(self, name):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE mt_accounts SET revision=? WHERE name=?", (token_hex(16), name))

    def valid(self, identity):
        with closing(sqlite3.connect(self.path)) as db:
            return bool(db.execute("SELECT 1 FROM mt_accounts WHERE name=? AND revision=?",
                                   identity).fetchone())

    def login(self, name, password):
        if len(name) > 128 or len(password) > 1024:
            return None
        with closing(sqlite3.connect(self.path)) as db, db:
            row = db.execute("SELECT salt,digest,revision FROM mt_accounts WHERE name=?",
                             (name,)).fetchone()
            digest = _derive(password, row[0] if row else bytes(16))
            if not row:
                return None
            db.execute("BEGIN IMMEDIATE")
            failures, until = db.execute("SELECT failures,until FROM mt_accounts WHERE name=?",
                                         (name,)).fetchone()
            identity = name, row[2]
            now = time()
            if until > now:
                return None
            if compare_digest(row[1], digest):
                changed = db.execute("UPDATE mt_accounts SET failures=0,until=0 "
                                     "WHERE name=? AND revision=?", identity)
                return identity if changed.rowcount else None
            failures = 1 if until else failures + 1
            db.execute("UPDATE mt_accounts SET failures=?,until=? WHERE name=? AND revision=?",
                       (failures, now + 300 if failures >= 5 else 0, *identity))
            return None
