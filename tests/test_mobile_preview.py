import base64
import hashlib
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch
from wsgiref.util import setup_testing_defaults

from pymtiger.mobile.dev import Preview


class PreviewTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(dir=".")
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "demo.py"
        self.code = "from pymtiger.ui import App, Page\napp = App('Demo', Page('First'))"
        self.path.write_text(self.code)
        name = self.path.parent.name + ".demo"
        self.addCleanup(sys.modules.pop, name, None)
        self.preview = Preview(name, folder.name)

    def request(self, path="/", handler=None, cookie=""):
        env = {"PATH_INFO": path, "HTTP_COOKIE": cookie}
        setup_testing_defaults(env)
        def start(status, headers):
            self.assertEqual(status, "200 OK")
            self.headers = dict(headers)
        return b"".join((handler or self.preview)(env, start))

    def status(self):
        return json.loads(self.request("/__pymtiger_status"))

    def test_script_policy_only_in_preview(self):
        page = self.request()
        script = re.search(rb'<script data-revision="([a-f0-9]+)">(.*?)</script>', page, re.S)
        policy = self.headers["Content-Security-Policy"]
        digest = base64.b64encode(hashlib.sha256(script[2]).digest()).decode()
        self.assertIn("'sha256-" + digest + "'", policy)
        self.assertIn("connect-src 'self'", policy)
        self.assertEqual(script[1].decode(), self.status()["revision"])
        self.assertNotIn(b"__pymtiger_status", self.request(handler=self.preview.app.wsgi()))
        self.assertNotIn(digest, self.headers["Content-Security-Policy"])

    def test_reload_keeps_isolated_state_and_rebuilds_pages(self):
        self.path.write_text(self.code.replace("Page('First')",
            "Page('First'), Page('Second'), initial=dict(count=0, label='old', removed=0)"))
        self.request()
        cookie = self.headers["Set-Cookie"].split(";")[0]
        sid = cookie.split("=", 1)[1]
        old = self.preview.handler
        _, session, token, _, _ = old.sessions[sid]
        session.submit("p1", {})
        session.state.update(count=4, removed=1, extra=[5], opaque=object())
        self.request()
        self.path.write_text(self.code.replace("Page('First')",
            "Page('New'), Page('First'), Page('Second'), initial=dict(count=0, label='new')"))
        self.status()
        self.request(cookie=cookie)
        sessions = self.preview.handler.sessions
        self.assertEqual(len(sessions), 2)
        _, current, fresh, _, _ = sessions[sid]
        self.assertNotEqual(fresh, token)
        self.assertIs(current.page, self.preview.app.pages[2])
        self.assertEqual(current.state, dict(count=4, label="new", extra=[5]))
        self.assertIsNot(current.state["extra"], session.state["extra"])
        self.assertEqual(next(iter(sessions.values()))[1].state["count"], 0)

    def test_recovery(self):
        initial = self.status()
        self.path.write_text("invalid code")
        with patch("traceback.print_exc") as log:
            failed = self.status()
            self.assertIn("SyntaxError", failed["error"])
            self.assertEqual(failed["revision"], initial["revision"])
            self.assertIn(b"First", self.request())
            log.assert_called_once()
        self.path.write_text(self.code)
        self.assertEqual(initial, self.status())
        self.path.write_text(self.code.replace("First", "Other"))
        updated = self.status()
        self.assertNotEqual(initial["revision"], updated["revision"])
        self.assertEqual(updated, self.status())
        self.assertIn(b"Other", self.request())
