"""Sessões WSGI em SQLite no mesmo host, com estado JSON."""
from collections import OrderedDict
from contextlib import closing, contextmanager
import json
from pathlib import Path
import sqlite3
from time import time

from .ui import Dialog, MessageBox, Session


FIELDS = ("index", "offset", "values", "state", "message", "error", "toast",
          "toast_seconds", "_pending")


def encode(session):
    data = {key: getattr(session, key) for key in FIELDS}
    data["notifications"] = list(session.notifications)
    data["undo"] = list(session._undo_states)
    data["redo"] = list(session._redo_states)
    data["revision"] = getattr(session, "_user_revision", None)
    dialog = session.dialog
    if dialog:
        if dialog.on_confirm is not None or dialog.border is not None:
            raise ValueError("session_db exige diálogos sem callback ou borda personalizada.")
        data["dialog"] = [isinstance(dialog, MessageBox), dialog.title, dialog.message,
                          dialog.buttons, dialog.icon]
    return json.dumps(data, allow_nan=False)


def decode(web, user, payload):
    data = json.loads(payload)
    session = Session(web.app)
    for key in FIELDS:
        setattr(session, key, data[key])
    session.notifications.extend(data["notifications"])
    session._undo_states.extend(data["undo"])
    session._redo_states.extend(data["redo"])
    if "dialog" in data:
        box, title, message, buttons, icon = data["dialog"]
        session.dialog = (MessageBox(title, message, icon) if box else
                          Dialog(title, message, tuple(buttons), icon=icon))
    if web.user_state:
        name = user[0] if web.accounts is not None else user
        web.user_state.resume(session, name, data["revision"])
    if web.app.setup:
        web.app.setup(session)
    return session


class SessionStore:
    def __init__(self, path, web):
        if web.app.storage:
            raise ValueError("session_db exige aplicação sem storage.")
        self.path = Path(path).resolve()
        self.web = web
        mode = "accounts" if web.accounts is not None else "remote" if web.require_user else "public"
        config = json.dumps([mode, str(web.user_state.path) if web.user_state else None,
                             str(Path(web.accounts.path).resolve()) if web.accounts is not None else None,
                             web.app.title, [p.title for p in web.app.pages]])
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if not db.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone():
                db.execute("CREATE TABLE mt_web_v1(cookie TEXT, config TEXT)")
                db.execute("INSERT INTO mt_web_v1 VALUES (?, ?)", (web.cookie, config))
                db.execute("CREATE TABLE sessions(sid TEXT PRIMARY KEY, touched REAL, "
                           "issued REAL, token TEXT, identity TEXT, payload TEXT)")
                db.execute("CREATE INDEX by_time ON sessions(touched)")
            if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                              "AND name='mt_web_v1'").fetchone():
                raise ValueError("Use um banco exclusivo para session_db.")
            row = db.execute("SELECT cookie FROM mt_web_v1 WHERE config=?", (config,)).fetchone()
            if not row:
                raise ValueError("Configuração incompatível com session_db.")
            self.cookie = row[0]

    @contextmanager
    def transaction(self, sid):
        # Um POST consome seu token antes de outro processo poder reutilizá-lo.
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            now = time()
            db.execute("DELETE FROM sessions WHERE touched <= ?", (now - self.web.idle_timeout,))
            row = db.execute("SELECT touched, issued, token, identity, payload "
                             "FROM sessions WHERE sid=?", (sid,)).fetchone()
            sessions = OrderedDict()
            if row:
                touched, issued, token, identity, payload = row
                user = json.loads(identity)
                if isinstance(user, list):
                    user = tuple(user)
                # Só restaurar a sessão após validar identidade e token.
                sessions[sid] = touched, payload, token, user, issued
            yield sessions, now
            if row and sid not in sessions:
                db.execute("DELETE FROM sessions WHERE sid=?", (sid,))
            for key, (touched, session, token, user, issued) in sessions.items():
                if isinstance(session, str):
                    continue
                db.execute("INSERT OR REPLACE INTO sessions VALUES (?, ?, ?, ?, ?, ?)",
                           (key, touched, issued, token, json.dumps(user), encode(session)))
            db.execute("DELETE FROM sessions WHERE rowid IN (SELECT rowid FROM sessions "
                       "ORDER BY touched DESC, rowid DESC LIMIT -1 OFFSET ?)", (self.web.max_sessions,))
