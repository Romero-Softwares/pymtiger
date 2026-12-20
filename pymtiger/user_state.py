"""Estado JSON por identidade WSGI, com controle otimista de versão."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3


class UserState:
    def __init__(self, path):
        self.path = Path(path).resolve()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                if db.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone():
                    raise ValueError("Use um banco dedicado à aplicação.")
                db.execute("CREATE TABLE account_state (user TEXT PRIMARY KEY, "
                           "revision INTEGER NOT NULL, payload TEXT NOT NULL)")
                db.execute("PRAGMA user_version = 1")
            elif version != 1:
                raise ValueError("Versão do banco incompatível.")
            db.execute("SELECT user, revision, payload FROM account_state LIMIT 0")

    def bind(self, session, user):
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT revision, payload FROM account_state WHERE user=?",
                             (user,)).fetchone()
        revision = 0
        if row:
            revision, payload = row
            session.state = json.loads(payload)
            session.reset()

        self.resume(session, user, revision)

    def resume(self, session, user, revision):
        session._user_revision = revision

        def save(state):
            nonlocal revision
            payload = json.dumps(state, allow_nan=False)
            try:
                with closing(sqlite3.connect(self.path)) as db, db:
                    if revision:
                        result = db.execute(
                            "UPDATE account_state SET payload=?, revision=revision+1 "
                            "WHERE user=? AND revision=?", (payload, user, revision))
                    else:
                        result = db.execute(
                            "INSERT OR IGNORE INTO account_state VALUES (?, 1, ?)", (user, payload))
                    if result.rowcount != 1:
                        raise ValueError("Dados alterados em outra sessão. Reabra a página.")
            except sqlite3.Error:
                raise OSError("Banco indisponível.") from None
            revision += 1
            session._user_revision = revision

        session._save_state = save
