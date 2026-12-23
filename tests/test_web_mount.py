from html.parser import HTMLParser
from io import BytesIO
import re
import unittest
from unittest.mock import Mock
from urllib.parse import urlencode, urljoin

from pymtiger.ui import App, DataTable, Page


def paged_app():
    table = DataTable(("ID",), lambda _: [(i,) for i in range(1, 6)], page_size=2)
    return App("PyMTiger", Page("Lista", table=table), Page("Resumo"))


class PanelMarkup(HTMLParser):
    """Ordem no HTML enviado pelo WSGI, sem simular o foco do navegador."""

    def __init__(self, html):
        super().__init__()
        self.elements = []
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "button" or attrs.get("id") in ("mt-range", "mt-table"):
            self.elements.append(attrs)


class WebMountTests(unittest.TestCase):
    prefix = "/apps/produção #1".encode("utf-8").decode("latin-1")
    root = "/apps/produ%C3%A7%C3%A3o%20%231/"

    def setUp(self):
        self.app = paged_app()
        self.web = self.app.wsgi()
        self.cookie = ""

    def request(self, status, path="/", **fields):
        data = urlencode(fields).encode()
        env = {"SCRIPT_NAME": self.prefix, "PATH_INFO": path, "wsgi.url_scheme": "https",
               "REQUEST_METHOD": "POST" if fields else "GET", "HTTP_COOKIE": self.cookie,
               "CONTENT_LENGTH": str(len(data)), "wsgi.input": BytesIO(data)}
        response = []
        html = b"".join(self.web(env, lambda s, h: response.extend([s, dict(h)]))).decode()
        self.assertEqual(response[0], status)
        headers = response[1]
        if "Set-Cookie" in headers:
            self.cookie = headers["Set-Cookie"].split(";")[0]
        return headers, html

    def test_missing_slash_redirects_before_starting_session(self):
        headers, _ = self.request("302 Found", path="")
        self.assertEqual(headers["Location"], self.root)
        self.assertNotIn("Set-Cookie", headers)
        self.request("404 Not Found", path="/outra")

    def test_paging_and_navigation_keep_mount_and_session(self):
        _, html = self.request("200 OK")
        action = re.search(r'<form method="post" action="([^"]+)"', html)[1]
        self.assertEqual(urljoin(self.root, action), self.root)
        for command, fragment, content in (("next", "#mt-range", "<td>3</td>"),
                                           ("p1", "", "<h2>Resumo</h2>")):
            token = re.search(r'name="_token" value="([^"]+)"', html)[1]
            headers, _ = self.request("303 See Other", _cmd=command, _token=token)
            self.assertEqual(headers["Location"], self.root + fragment)
            _, html = self.request("200 OK")
            self.assertIn(content, html)

    def assert_panel_markup(self, html, controls):
        elements = PanelMarkup(html).elements
        self.assertEqual([e.get("value", e.get("id")) for e in elements],
                         ["p0", "p1", "mt-range", "mt-table", *controls])
        for element in elements:
            self.assertNotIn("autofocus", element)
            if element.get("id") == "mt-range":
                self.assertEqual(element.get("tabindex"), "-1")
            elif element.get("id") == "mt-table":
                self.assertNotIn("tabindex", element)
            else:
                self.assertNotIn("disabled", element)
                self.assertEqual(element.get("tabindex", "0"), "0")
            if element.get("value") in controls:
                self.assertEqual(element.get("aria-controls"), "mt-table")
                self.assertEqual(element.get("aria-describedby"), "mt-range")

    def test_painel_range_and_controls_after_repeated_paging(self):
        self.prefix = "/painel"
        _, html = self.request("200 OK")
        self.assert_panel_markup(html, ["next"])
        self.assertIn(f'#mt-range:focus{{outline:2px solid {self.app.theme.accent};', html)
        for command, first, last, controls in (
            ("next", 3, 4, ["prev", "next"]),
            ("next", 5, 5, ["prev"]),
            ("prev", 3, 4, ["prev", "next"]),
            ("prev", 1, 2, ["next"]),
        ):
            with self.subTest(command=command, first=first):
                token = re.search(r'name="_token" value="([^"]+)"', html)[1]
                headers, _ = self.request("303 See Other", _cmd=command, _token=token)
                self.assertEqual(headers["Location"], "/painel/#mt-range")
                _, html = self.request("200 OK")
                self.assertIn('<div id="mt-range" role="heading" aria-level="3" tabindex="-1">'
                              f'Linhas {first} a {last} de 5</div>', html)
                self.assertEqual(re.findall(r"<td>(\d+)</td>", html),
                                 [str(i) for i in range(first, last + 1)])
                self.assert_panel_markup(html, controls)

    def test_login_retry_and_logout_keep_mount(self):
        accounts = Mock()
        accounts.login.side_effect = [None, ("ana", 1)]
        accounts.valid.return_value = True
        self.web = self.app.wsgi(accounts=accounts)
        self.request("200 OK")
        _, denied = self.request("403 Forbidden", _login=self.cookie.split("=")[1])
        retry = re.search(r'<a href="([^"]+)"', denied)[1]
        self.assertEqual(urljoin(self.root, retry), self.root)
        self.request("200 OK")
        headers, _ = self.request("303 See Other", _login=self.cookie.split("=")[1])
        self.assertEqual(headers["Location"], self.root)
        _, html = self.request("200 OK")
        token = re.search(r'name="_token" value="([^"]+)"', html)[1]
        headers, _ = self.request("303 See Other", _logout=1, _token=token)
        self.assertEqual(headers["Location"], self.root)
        self.assertIn("Max-Age=0", headers["Set-Cookie"])
