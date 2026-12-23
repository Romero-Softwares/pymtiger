"""Teste opcional de teclado em Chromium sem janela e com perfil temporário."""
import os
import unittest
from contextlib import contextmanager
from threading import Thread
from wsgiref.simple_server import make_server

if __package__:
    from .test_layout import bilingual_table
    from .test_web_mount import paged_app
else:
    from test_layout import bilingual_table
    from test_web_mount import paged_app


@unittest.skipUnless(os.getenv("PYMTIGER_TEST_BROWSER"), "Requer Playwright e navegador")
class BrowserKeyboardTests(unittest.TestCase):
    @contextmanager
    def panel(self, app):
        from playwright.sync_api import sync_playwright

        web = app.wsgi()

        def mounted(env, respond):
            if env["PATH_INFO"] != "/painel/":
                respond("404 Not Found", [])
                return []
            env.update(SCRIPT_NAME="/painel", PATH_INFO="/")
            return web(env, respond)

        with make_server("127.0.0.1", 0, mounted) as server, sync_playwright() as pw:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                browser = pw.chromium.launch(channel=os.environ["PYMTIGER_TEST_BROWSER"])
                page = browser.new_page()
                page.goto(f"http://127.0.0.1:{server.server_port}/painel/")

                try:
                    yield page
                finally:
                    browser.close()
            finally:
                server.shutdown()
                thread.join(2)

    def test_paging_focus_and_tab_order(self):
        from playwright.sync_api import expect

        with self.panel(paged_app()) as page:
            def tab(command):
                page.keyboard.press("Tab")
                expect(page.locator(f'button[value="{command}"]')).to_be_focused()

            tab("p0")
            tab("p1")
            tab("next")
            heading = page.locator("#mt-range")
            for rows, controls in (("3 a 4", ["prev", "next"]), ("5 a 5", ["prev"]),
                                   ("3 a 4", ["prev"]), ("1 a 2", ["next"])):
                page.keyboard.press("Enter")
                expect(heading).to_have_text(f"Linhas {rows} de 5")
                expect(heading).to_be_focused()
                expect(heading).to_be_in_viewport()
                expect(heading).to_have_css("outline-style", "solid")
                expect(heading).to_have_css("outline-width", "2px")
                for command in controls:
                    tab(command)

    def test_accessible_range_after_language_change(self):
        from playwright.sync_api import expect

        with self.panel(bilingual_table()) as page:
            for command, lang, title in (
                ("a0", "en", "Rows 1 to 2 of 5"),
                ("next", "en", "Rows 3 to 4 of 5"),
                ("next", "en", "Rows 5 to 5 of 5"),
                ("a0", "pt-BR", "Linhas 1 a 2 de 5"),
            ):
                page.locator(f'button[value="{command}"]').press("Enter")
                expect(page.get_by_role("heading", level=3, name=title, exact=True)).to_be_focused()
                expect(page.locator("html")).to_have_attribute("lang", lang)
                expect(page.locator("#mt-table")).to_have_accessible_description(title)
