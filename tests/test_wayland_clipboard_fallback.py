import subprocess
import unittest
from unittest.mock import patch

from pymtiger.editing import Editor
from pymtiger.native_ui import Window
from pymtiger.ui import App, Field, Page
from pymtiger.wayland_direct import shortcut


class WaylandClipboardFallbackTests(unittest.TestCase):
    def setUp(self):
        self.previous_clipboard = Editor.clipboard
        Editor.clipboard = ""
        self.view = Window(App("PyMTiger", Page("Página", (Field("nome", "Nome"),))))
        self.view.set_focus(("f", 0))

    def tearDown(self):
        Editor.clipboard = self.previous_clipboard

    def test_failed_cut_and_paste_keep_selection_in_document_and_search(self):
        v = self.view
        v.session.values["nome"] = "ação 🐯"
        Editor.clipboard = "anterior"
        for search in (False, True):
            if search:
                v.key("Ctrl+f")
            editor = v.search or v
            field = "query" if search else "nome"
            v.key("Ctrl+a")
            selection = editor.anchor, editor.cursor
            with patch("pymtiger.wayland_direct.subprocess.run", side_effect=[
                    subprocess.CalledProcessError(1, "wl-copy"),
                    subprocess.TimeoutExpired("wl-paste", 1)]) as run:
                for command, error in (("Ctrl+x", "Falha ao copiar"), ("Ctrl+v", "Falha ao ler")):
                    shortcut(v, command, False)
                    self.assertIn(error, editor.status if search else v.session.message)
                    self.assertEqual(editor.session.values[field], "ação 🐯")
                    self.assertEqual((editor.anchor, editor.cursor), selection)
                    self.assertEqual(Editor.clipboard, "anterior")
                    self.assertIsNone(editor.system_copy)
                    self.assertIsNone(editor.system_paste)
                self.assertEqual(run.call_count, 2)

    def test_missing_utilities_keep_internal_cut_and_paste(self):
        v = self.view
        v.session.values["nome"] = "ação 🐯"
        v.key("Ctrl+a")
        with patch("pymtiger.wayland_direct.subprocess.run", side_effect=FileNotFoundError):
            shortcut(v, "Ctrl+x", False)
            self.assertEqual(v.session.values["nome"], "")
            self.assertEqual(Editor.clipboard, "ação 🐯")
            shortcut(v, "Ctrl+v", False)
            self.assertEqual(v.session.values["nome"], "ação 🐯")

    def test_failed_system_copy_keeps_unicode_internal_clipboard(self):
        value = "ação 🐯"
        self.view.session.values["nome"] = value
        self.view.cursor = len(value)

        with patch("pymtiger.wayland_direct.subprocess.run",
                   side_effect=[OSError("wl-copy unavailable"),
                                FileNotFoundError("wl-paste unavailable")]):
            shortcut(self.view, "Ctrl+a", False)
            shortcut(self.view, "Ctrl+c", False)
            self.assertEqual(Editor.clipboard, value)

            self.view.session.values["nome"] = ""
            self.view.cursor = 0
            self.view.anchor = None
            shortcut(self.view, "Ctrl+v", False)

        self.assertEqual(self.view.session.values["nome"], value)


if __name__ == "__main__":
    unittest.main()
