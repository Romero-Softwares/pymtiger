from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.parse import urlencode

from exemplos.interface.exemplo_comandos import app
from pymtiger.accounts import Accounts


def request(web, cookie="", user="ana", **fields):
    data = urlencode(fields).encode()
    env = {"PATH_INFO": "/", "REQUEST_METHOD": "POST" if fields else "GET",
           "REMOTE_USER": user, "HTTP_COOKIE": cookie, "wsgi.url_scheme": "https",
           "CONTENT_LENGTH": str(len(data)), "wsgi.input": BytesIO(data)}
    response = []
    body = b"".join(web(env, lambda s, h: response.extend([s, dict(h)]))).decode()
    return response[0][:3], response[1].get("Set-Cookie", "").split(";")[0], body


def token(html):
    return re.search(r'name="_token" value="([^"]+)"', html).group(1)


class SharedSessions(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "sessions.db"

    def test_process_roundtrip(self):
        web = app.wsgi(session_db=self.path)
        _, cookie, html = request(web)
        script = """
import sys
from tests.test_shared_sessions import app, request
web = app.wsgi(session_db=sys.argv[1])
print(request(web, sys.argv[2], _token=sys.argv[3], _cmd="a1", nome="Central")[0])
"""
        def post():
            child = subprocess.run([sys.executable, "-c", script, str(self.path), cookie, token(html)],
                                   check=True, capture_output=True, text=True, timeout=20)
            return child.stdout.strip()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = [pool.submit(post) for _ in range(2)]
            self.assertCountEqual([result.result() for result in results], ["303", "403"])
        self.assertEqual(request(web, cookie, _token=token(html), _cmd="a1")[0], "403")
        page = request(web, cookie)[2]
        self.assertIn("Central", page)
        self.assertIn("Conectado", page)
        self.assertIn("Simulação atualizada", page)

    def test_revision(self):
        options = dict(session_db=self.path, require_user=True, user_db=self.path.with_name("state.db"))
        first, second = app.wsgi(**options), app.wsgi(**options)
        _, a, html = request(first)
        _, b, stale = request(second)
        self.assertEqual(request(second, a, user="bia", _token=token(html), _cmd="a1")[0], "403")
        self.assertEqual(request(second, a, _token=token(html), _cmd="a1")[0], "303")
        self.assertEqual(request(first, b, _token=token(stale), _cmd="a1")[0], "409")
        self.assertEqual(request(first, b, _token=token(stale), _cmd="a1")[0], "403")

    def test_limits(self):
        options = dict(session_db=self.path, rotate_after=5, idle_timeout=10, max_sessions=2)
        a, b = app.wsgi(**options), app.wsgi(**options)
        with patch("pymtiger.web_sessions.time", return_value=0) as clock:
            _, old, html = request(a)
            clock.return_value = 5
            _, current, rotated = request(b, old)
            self.assertNotEqual(current, old)
            self.assertNotEqual(token(html), token(rotated))
            self.assertEqual(request(a, old, _token=token(html), _cmd="a1")[0], "403")
            request(a)
            _, last, page = request(b)
            self.assertEqual(request(a, current, _token=token(rotated), _cmd="a1")[0], "403")
            clock.return_value = 15
            self.assertEqual(request(a, last, _token=token(page), _cmd="a1")[0], "403")

    def test_accounts(self):
        accounts = Accounts(self.path.with_name("auth.db"))
        password = "senha local para teste"
        accounts.set_password("ana", password)
        a, b = (app.wsgi(session_db=self.path, accounts=accounts) for _ in range(2))
        _, challenge, _ = request(a)
        status, sid, _ = request(b, challenge, _login=challenge.split("=")[1],
                                 _name="ana", _password=password)
        self.assertEqual(status, "303")
        self.assertIn("Sair", request(a, sid)[2])
        accounts.revoke("ana")
        self.assertIn("Entrar", request(b, sid)[2])
        with self.assertRaises(ValueError):
            app.wsgi(session_db=self.path)
