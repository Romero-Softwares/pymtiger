import sys
import unittest

from pymtiger.native_ui import Window
from pymtiger.ui import App, Page, TextArea


class SearchTests(unittest.TestCase):
    def setUp(self):
        field = TextArea("doc", "Texto", default="a\u0301 a\na")
        self.view = Window(App("Teste", Page("Editor", (field,))))
        self.view.set_focus(("f", 0))
        self.view.cursor = 0
        self.view.key("Ctrl+f")

    def test_language_changes_while_open_without_translating_user_text(self):
        v = self.view
        v.resize(320, 430)
        v.key("a")
        v.key("Return")
        self.assertEqual(v.search.status, "Posição 4")
        v.session.set_language("en", {"Buscar": "Find", "Trocar por": "Replace with",
                                      "Anterior": "Previous", "Próxima": "Next",
                                      "Trocar": "Replace", "Todas": "All", "Fechar": "Close",
                                      "Posição {n}": "Position {n}",
                                      "Substituições realizadas: {n}": "{n} replaced",
                                      "a": "wrong", "b": "wrong"})
        v.refresh(reuse=True)
        for text in ("Find", "Replace with", "Previous", "Next", "Replace", "All",
                     "Close", "Position 4"):
            self.assertIn(text, v.svg.decode())
        self.assertNotIn("wrong", v.svg.decode())
        self.assertGreater(v.search.boxes[5][1], v.search.boxes[4][1])
        v.key("Tab")
        v.key("b")
        x, y, w, h = v.search.boxes[5]
        for down in (True, False):
            v.pointer(x + w//2, y + h//2, None, down)
        self.assertEqual(v.search.status, "2 replaced")
        self.assertEqual(v.session.values["doc"], "a\u0301 b\nb")
        v.session.set_language("pt-BR")
        self.assertEqual(v.search.status, "Substituições realizadas: 2")

    def test_translated_labels_fit_with_portable_font_metrics(self):
        from pymtiger.process import fit

        v = self.view
        v.search.fit = fit
        translations = {"Buscar": "Find", "Trocar por": "Replace with",
                        "Anterior": "Previous", "Próxima": "Next",
                        "Trocar": "Replace", "Todas": "All", "Fechar": "Close"}
        for language, labels in (("pt-BR", {}), ("en", translations)):
            v.session.set_language(language, labels)
            for width in (320, 416, 840):
                with self.subTest(language=language, width=width):
                    v.resize(width, 430)
                    svg = v.svg.decode()
                    for label in translations:
                        self.assertIn(f">{labels.get(label, label)}<", svg)
                    for shortcut in ("Enter busca ou troca", "Shift+Enter volta", "Esc fecha"):
                        self.assertIn(shortcut, svg)
                    boxes = v.search.boxes
                    self.assertEqual(boxes[0][0], boxes[1][0])
                    self.assertGreaterEqual(boxes[0][2], 130)
                    self.assertTrue(all(x >= 0 and x + w <= width for x, y, w, h in boxes))

    def test_clipboard_errors_are_visible_in_the_active_editor(self):
        v = self.view
        v.key("Escape")
        v.system_copy = lambda text: False
        v.system_paste = lambda: None
        v.session.set_language("en", {"Falha ao copiar para a área de transferência": "Copy failed",
                                      "Falha ao ler a área de transferência": "Paste failed"})
        v.key("Ctrl+f")
        v.key("x")
        v.key("Ctrl+a")
        v.key("Ctrl+x")
        self.assertIn("Copy failed", v.svg.decode())
        v.key("Ctrl+v")
        self.assertIn("Paste failed", v.svg.decode())
        self.assertEqual(v.search.session.values["query"], "x")
        self.assertFalse(v.session.message)
        v.key("Escape")
        v.key("Ctrl+a")
        v.key("Ctrl+x")
        self.assertEqual(v.session.message, "Copy failed")
        v.key("Ctrl+v")
        self.assertEqual(v.session.message, "Paste failed")
        self.assertTrue(v.session.error)
        self.assertEqual(v.session.values["doc"], "a\u0301 a\na")

    @unittest.skipUnless(sys.platform == "win32", "Win32")
    def test_win32_cut_requires_confirmation_in_both_editors(self):
        from unittest.mock import patch
        from pymtiger import win32_ui as win
        from pymtiger.editing import Editor

        v = self.view
        v.key("x")
        with patch.object(Editor, "clipboard", "anterior"):
            for editor, key in ((v.search, "query"), (v, "doc")):
                original = editor.session.values[key]
                v.key("Ctrl+a")
                selection = editor.anchor, editor.cursor
                with patch.object(win.user, "OpenClipboard", return_value=0):
                    for command in ("Ctrl+c", "Ctrl+x", "Ctrl+v"):
                        win._control_key(v, 123, command)
                        self.assertEqual(editor.session.values[key], original)
                        self.assertEqual((editor.anchor, editor.cursor), selection)
                        self.assertEqual(Editor.clipboard, "anterior")
                with patch.object(win, "clipboard_text", return_value=original) as copy:
                    win._control_key(v, 123, "Ctrl+x")
                    copy.assert_called_once_with(123, original)
                self.assertEqual(editor.session.values[key], "")
                self.assertEqual(Editor.clipboard, original)
                v.key("Ctrl+z")
                self.assertEqual(editor.session.values[key], original)
                self.assertIsNone(editor.system_copy)
                self.assertIsNone(editor.system_paste)
                Editor.clipboard = "anterior"
                v.key("Escape")

    @unittest.skipUnless(sys.platform == "win32", "Win32")
    def test_win32_failed_transfer_frees_buffer_before_returning(self):
        from unittest.mock import patch
        from pymtiger import win32_ui as win

        v = self.view
        v.key("x")
        v.key("Ctrl+a")
        with patch.object(win.user, "OpenClipboard", return_value=1) as opened, \
                patch.object(win.user, "EmptyClipboard", return_value=1), \
                patch.object(win.user, "SetClipboardData", return_value=None) as send, \
                patch.object(win.user, "CloseClipboard") as close, \
                patch.object(win.kernel, "GlobalFree", wraps=win.kernel.GlobalFree) as free:
            self.assertIsNone(win.clipboard_text(123, "a\0b"))
            win._control_key(v, 123, "Ctrl+x")
            opened.assert_called_once_with(123)
            free.assert_called_once_with(send.call_args.args[1])
            close.assert_called_once_with()
        self.assertEqual(v.search.session.values["query"], "x")
        self.assertIn("Falha ao copiar", v.search.status)

    def test_accessible_search_tracks_focus_and_status_without_text(self):
        from pymtiger.accessibility import announcement
        from pymtiger.atspi import snapshot

        v = self.view
        v.resize(320, 430)
        for char in "privado":
            v.key(char)
        v.key("Return")
        self.assertEqual(announcement(v), "Buscar, campo de texto Nenhuma ocorrência")
        v.session.set_language("en", {"Buscar": "Find", "Botão": "Button",
                                      "Fechar": "Close", "Nenhuma ocorrência": "No matches"})
        for i in range(7):
            nodes = list(snapshot(v).values())
            self.assertEqual([n[1][1] for n in nodes], ["entry"] * 2 + ["push button"] * 5)
            self.assertEqual(nodes[0][0], "Find")
            self.assertEqual([j for j, n in enumerate(nodes) if n[2] & 4096], [i])
            self.assertNotIn("privado", repr(nodes) + announcement(v))
            self.assertTrue(all(n[2] & (1 << 25) for n in nodes))
            v.key("Tab")
        v.key("Tab", True)
        self.assertEqual(announcement(v), "Button Close No matches")
        v.key("Return")
        self.assertEqual(announcement(v), "Texto, campo de texto")
        self.assertFalse(any("_search_" in p for p in snapshot(v)))

    def test_atspi_search_buttons_activate_and_reject_stale_requests(self):
        from unittest.mock import Mock, patch
        from pymtiger.atspi import ACTION, attach, snapshot

        v = self.view
        v.key("a")
        v.key("Tab")
        v.key("b")
        bus = Mock()
        bus.call.return_value = (("bus", "/root"),)
        with patch.dict("os.environ", PYMTIGER_ATSPI="1"), \
                patch("pymtiger._bus.accessibility_bus", return_value=bus):
            update = attach(v, None)
        paths = list(snapshot(v))
        requests = [(1, i, {1: paths[i], 2: ACTION, 3: "DoAction", 7: "client"}, {"i": 0})
                    for i in (5, 6, 5)]
        bus.receive.side_effect = [*requests, None]
        update()
        self.assertEqual(v.session.values["doc"], "a\u0301 b\nb")
        self.assertIsNone(v.search)
        self.assertEqual([call.args[-1] for call in bus.send.call_args_list], [True, True, False])

    @unittest.skipUnless(sys.platform == "win32", "UI Automation")
    def test_uia_search_focus_and_scaled_boxes(self):
        from unittest.mock import patch
        from pymtiger import uia

        v = self.view
        tree = uia.Tree(123)
        with patch.object(uia.user, "GetFocus", return_value=123), \
                patch.object(uia.user, "ClientToScreen"):
            for width, dpi in ((320, 120), (840, 192)):
                v.resize(width, 430)
                tree.update(v, dpi, announce=False)
                for i, path in enumerate(list(tree.nodes)[1:]):
                    tree.focus(v, tree.providers[path].number)
                    tree.update(v, dpi, announce=False)
                    self.assertEqual(v.search.index, i)
                    self.assertEqual(tree.nodes[path][3], tuple(n*dpi/96 for n in v.search.boxes[i]))
                    self.assertEqual([p for p, n in tree.nodes.items() if n[2] & 4096], [path])
                    self.assertEqual(v.focus, ("f", 0))
            v.key("Escape")
            tree.focus(v, tree.providers[path].number)
            self.assertIsNone(v.search)

    def test_dialog_atspi_returns_focus_to_document_and_rejects_search_action(self):
        from unittest.mock import Mock, patch
        from pymtiger.atspi import ACTION, BASE, attach, snapshot
        from pymtiger.ui import Dialog

        v = self.view
        v.key("a")
        v.key("Tab")
        bus = Mock()
        bus.call.return_value = (("bus", "/root"),)
        bus.receive.return_value = None
        with patch.dict("os.environ", PYMTIGER_ATSPI="1"), \
                patch("pymtiger._bus.accessibility_bus", return_value=bus):
            update = attach(v, None)
        v.session.dialog = Dialog("Salvar", "Continuar?")
        v.refresh()
        self.assertIsNone(v.search)
        self.assertEqual([n[0] for n in snapshot(v).values()], ["Cancelar", "Confirmar"])
        bus.receive.side_effect = [
            (1, 1, {1: f"{BASE}/p0_search_5", 2: ACTION, 3: "DoAction", 7: "client"}, {"i": 0}),
            (1, 2, {1: f"{BASE}/p0_d_0", 2: ACTION, 3: "DoAction", 7: "client"}, {"i": 0}),
            None, None]
        update()
        update()
        self.assertEqual(v.focus, ("f", 0))
        self.assertEqual(v.session.values["doc"], "a\u0301 a\na")
        events = [(c.args[1][1][1], c.args[4]) for c in bus.send.call_args_list
                  if c.args[0] == 4 and c.args[3] == "focused"]
        self.assertEqual(events, [(f"{BASE}/p0_search_1", 0), (f"{BASE}/p0_d_0", 1),
                                  (f"{BASE}/p0_d_0", 0), (f"{BASE}/p0_f_0", 1)])
        self.assertEqual([c.args[0] for c in bus.send.call_args_list if c.args[0] != 4], [3, 2])

    @unittest.skipUnless(sys.platform == "win32", "UI Automation")
    def test_dialog_uia_ignores_stale_focus_before_tree_update(self):
        from unittest.mock import patch
        from pymtiger import uia
        from pymtiger.atspi import BASE
        from pymtiger.ui import Dialog

        v = self.view
        tree = uia.Tree(123)
        with patch.object(uia.user, "GetFocus", return_value=123), \
                patch.object(uia.user, "ClientToScreen"), \
                patch.object(uia.uia, "UiaClientsAreListening", return_value=True), \
                patch.object(uia.uia, "UiaRaiseAutomationEvent") as event:
            tree.update(v, 120, announce=False)
            stale = tree.providers[f"{BASE}/p0_search_1"]
            v.session.dialog = Dialog("Salvar", "Continuar?")
            v.refresh()
            tree.focus(v, stale.number)
            self.assertEqual(v.focus, ("d", 0))
            tree.update(v, 120)
            button = tree.providers[f"{BASE}/p0_d_1"]
            v.session.dialog = Dialog("Continuar", "Abrir outro documento?")
            v.refresh()
            tree.focus(v, button.number)
            self.assertEqual(v.focus, ("d", 0))
            tree.update(v, 120)
            tree.focus(v, button.number)
            tree.update(v, 120)
            self.assertEqual(v.focus, ("d", 1))
            v.key("Escape")
            tree.focus(v, button.number)
            tree.update(v, 120)
            tree.update(v, 120)
            self.assertEqual(v.focus, ("f", 0))
            self.assertEqual(event.call_count, 3)
            field = tree.providers[f"{BASE}/p0_f_0"]
            event.assert_called_with(field.interfaces[uia.SIMPLE], uia.FOCUS_CHANGED)

    def test_dialog_chain_does_not_restore_disabled_editor(self):
        from pymtiger.ui import Dialog, MessageBox

        v = self.view
        v.session.dialog = Dialog("Salvar", "Continuar?")
        v.refresh()
        v.session.dialog = MessageBox("Aviso", "Documento bloqueado")
        v.set_enabled(v.session.page.fields[0], False)
        v.key("Return")
        self.assertIsNone(v.focus)
        self.assertIsNone(v.search)

    def test_dialog_changed_page_does_not_focus_another_document(self):
        from pymtiger.ui import MessageBox

        first = Page("A", (TextArea("a", "Texto"),))
        second = Page("B", (TextArea("b", "Texto"),))
        v = Window(App("Editor", first, second))
        v.set_focus(("f", 0))
        v.key("Ctrl+f")
        v.session.dialog = MessageBox("Aviso", "Página alterada")
        v.refresh()
        v.session.submit("d0", {})
        v.session.submit("p1", {})
        v.refresh()
        self.assertIs(v.session.page, second)
        self.assertIsNone(v.focus)
        self.assertIsNone(v.search)

    def test_search_has_only_one_caret_and_keeps_document_match_visible(self):
        from pymtiger.ui import Field

        for kind in (Field, TextArea):
            text = ("linha\n" * 8 if kind is TextArea else "") + "fim"
            v = Window(App("Teste", Page("Editor", (kind("doc", "Texto", default=text),))))
            v.set_focus(("f", 0))
            v.cursor = len(text)
            v.key("Ctrl+f")
            self.assertEqual(v.svg.decode().count("│"), 1)
            self.assertIn(">fim<", v.svg.decode())
            v.key("f")
            v.key("Return")
            self.assertIn("#1559bf", v.svg.decode())
            self.assertIn(">f<", v.svg.decode())
            v.key("Tab")
            v.key("Tab")
            self.assertNotIn("│", v.svg.decode())
            self.assertIn("#1559bf", v.svg.decode())
            self.assertIn(">f<", v.svg.decode())
            v.key("Escape")
            v.key("Right")
            self.assertNotIn("#1559bf", v.svg.decode())
            self.assertEqual(sum(c.operation == "rect" and c.args[2:4] in ((2, 19), (2, 20))
                                 for c in v.frame.commands), 1)

    def test_find(self):
        v = self.view
        v.key("a")
        v.key("Return")
        self.assertEqual((v.anchor, v.cursor), (3, 4))
        v.key("Return", True)
        self.assertEqual((v.anchor, v.cursor), (5, 6))
        v.key("Escape")
        v.key("Ctrl+h")
        v.key("b")
        v.key("Return")
        self.assertEqual(v.session.values["doc"], "a\u0301 a\nb")
        v.key("Escape")
        v.key("Ctrl+z")
        self.assertEqual(v.session.values["doc"], "a\u0301 a\na")

    def test_pointer_all(self):
        v = self.view
        for key in ("a", "Tab", "b"):
            v.key(key)
        x, y, w, h = v.search.boxes[5]
        for down in (True, False):
            v.pointer(x + w//2, y + h//2, (v.width, v.height), down)
        self.assertEqual(v.session.values["doc"], "a\u0301 b\nb")
        self.assertIn("2", v.search.status)
        v.key("Escape")
        v.key("Ctrl+z")
        self.assertEqual(v.session.values["doc"], "a\u0301 a\na")

    def test_empty_and_missing(self):
        v = self.view
        for key in ("Return", "x", "Return"):
            v.key(key)
        self.assertEqual(v.search.status, "Nenhuma ocorrência")
        self.assertFalse(v.history)
