"""Eventos de teclado Wayland sem compositor, SDL2 ou barramento de sessão."""
import ctypes
import struct
import unittest
from unittest.mock import Mock, patch

from pymtiger.atspi import BASE, attach, snapshot
from pymtiger.editing import Editor
from pymtiger.native_ui import Window
from pymtiger.ui import App, Field, Page
from pymtiger.wayland import dispatch
from pymtiger.wayland_direct import Keyboard


class WaylandInputTests(unittest.TestCase):
    def setUp(self):
        self.text = "ação 🐯"
        field = Field("doc", "Documento", default=self.text)
        self.view = Window(App("Teste", Page("Página", (field,))))
        self.view.set_focus(("f", 0))
        self.view.key("Ctrl+a")
        self.api = Mock()
        clipboard = patch.object(Editor, "clipboard", "anterior")
        clipboard.start()
        self.addCleanup(clipboard.stop)

    def ctrl(self, char):
        data = struct.pack("=I16xiH", 0x300, ord(char), 0x40)
        self.assertTrue(dispatch(self.view, data, self.api))

    def focus(self, gained):
        data = struct.pack("=I8xB", 0x200, 12 if gained else 13)
        self.assertTrue(dispatch(self.view, data, self.api))

    def test_sdl_failed_cut_and_null_paste_preserve_selection(self):
        self.api.SDL_SetClipboardText.return_value = -1
        self.api.SDL_GetClipboardText.return_value = None
        for key, message in (("x", "Falha ao copiar"), ("v", "Falha ao ler")):
            self.ctrl(key)
            self.assertIn(message, self.view.session.message)
            self.assertEqual(self.view.session.values["doc"], self.text)
            self.assertEqual((self.view.anchor, self.view.cursor), (0, len(self.text)))
            self.assertEqual(Editor.clipboard, "anterior")
        self.api.SDL_SetClipboardText.assert_called_once_with(self.text.encode())
        self.api.SDL_free.assert_not_called()

    def test_sdl_search_cut_and_paste_only_edit_query(self):
        self.ctrl("f")
        search = self.view.search
        self.api.SDL_SetClipboardText.return_value = -1
        self.ctrl("x")
        self.assertIn("Falha ao copiar", search.status)
        self.assertEqual(search.session.values["query"], self.text)
        self.api.SDL_SetClipboardText.return_value = 0
        self.ctrl("x")
        self.assertEqual(search.session.values["query"], "")
        self.assertEqual(Editor.clipboard, self.text)
        buf = ctypes.create_string_buffer("café 🐯".encode())
        self.api.SDL_GetClipboardText.return_value = ctypes.addressof(buf)
        self.ctrl("v")
        self.api.SDL_free.assert_called_once_with(ctypes.addressof(buf))
        self.assertEqual(search.session.values["query"], "café 🐯")
        self.assertEqual(self.view.session.values["doc"], self.text)
        self.assertIsNone(search.system_copy)
        self.assertIsNone(search.system_paste)

    def test_sdl_empty_paste_does_not_erase_selection(self):
        buf = ctypes.create_string_buffer(b"")
        self.api.SDL_GetClipboardText.return_value = ctypes.addressof(buf)
        self.ctrl("v")
        self.api.SDL_free.assert_called_once_with(ctypes.addressof(buf))
        self.assertEqual(self.view.session.values["doc"], self.text)
        self.assertEqual((self.view.anchor, self.view.cursor), (0, len(self.text)))

    def test_sdl_rejects_cut_that_would_truncate_at_nul(self):
        self.view.session.values["doc"] = "antes\0depois"
        self.ctrl("a")
        self.ctrl("x")
        self.api.SDL_SetClipboardText.assert_not_called()
        self.assertEqual(self.view.session.values["doc"], "antes\0depois")
        self.assertEqual(Editor.clipboard, "anterior")

    def test_sdl_palette_does_not_export_background_selection_or_read_clipboard(self):
        self.ctrl("k")
        for key in "cxv":
            self.ctrl(key)
        self.assertEqual(self.api.mock_calls, [])
        self.assertEqual(Editor.clipboard, "anterior")
        self.assertEqual(self.view.session.values["doc"], self.text)

    def test_sdl_focus_restores_atspi_search_without_delayed_input(self):
        self.ctrl("f")
        self.focus(True)
        bus = Mock()
        bus.call.return_value = (("bus", "/root"),)
        bus.receive.return_value = None
        with patch.dict("os.environ", PYMTIGER_ATSPI="1"), \
                patch("pymtiger._bus.accessibility_bus", return_value=bus):
            update = attach(self.view, None)
        self.focus(False)
        update()
        self.ctrl("x")
        dispatch(self.view, struct.pack("=I8x32s", 0x303, b"late"), self.api)
        self.assertEqual(self.api.mock_calls, [])
        self.assertEqual(self.view.search.session.values["query"], self.text)
        self.focus(True)
        update()
        events = [(c.args[1][1][1], c.args[3], c.args[4]) for c in bus.send.call_args_list]
        path = f"{BASE}/p0_search_0"
        self.assertEqual(events, [(path, "focused", 0), (path, "focused", 1)])
        self.assertNotIn(self.text, repr(snapshot(self.view)))

    def test_direct_keyboard_leave_and_enter_restore_document_focus(self):
        keyboard = Keyboard.__new__(Keyboard)
        keyboard.api = Mock()
        keyboard.state, keyboard.compose, keyboard.rate = 1, None, 0
        keyboard.api.xkb_state_key_get_one_sym.return_value = ord("a")
        keyboard.api.xkb_keysym_to_utf32.return_value = ord("a")
        keyboard.api.xkb_state_mod_name_is_active.return_value = False
        path = f"{BASE}/p0_f_0"
        keyboard.event(self.view, 2, ())
        keyboard.event(self.view, 3, (1, 0, 30, 1))
        self.assertFalse(snapshot(self.view)[path][2] & (1 << 12))
        self.assertEqual(self.view.session.values["doc"], self.text)
        keyboard.event(self.view, 1, ())
        self.assertTrue(snapshot(self.view)[path][2] & (1 << 12))
        keyboard.event(self.view, 3, (2, 0, 30, 1))
        self.assertEqual(self.view.session.values["doc"], "a")

    @patch("pymtiger.wayland_direct.subprocess.run")
    def test_direct_cut_tab_paste_tracks_focus_and_ignores_late_shortcut(self, run):
        view = Window(App("Teste", Page("Página", (
            Field("src", "Origem", default=self.text), Field("dst", "Destino")))))
        view.set_focus(("f", 0))
        keyboard = Keyboard.__new__(Keyboard)
        keyboard.api = Mock()
        keyboard.state, keyboard.compose, keyboard.rate = 1, None, 0
        keyboard.api.xkb_keysym_to_utf32.side_effect = lambda symbol: symbol

        def press(symbol, modifier=None):
            keyboard.api.xkb_state_key_get_one_sym.return_value = symbol
            keyboard.api.xkb_state_mod_name_is_active.side_effect = (
                lambda state, name, flags: name == modifier)
            keyboard.event(view, 3, (1, 0, 15, 1))
            keyboard.event(view, 3, (2, 0, 15, 0))

        def focused():
            return [path for path, (_, _, state) in snapshot(view).items() if state & (1 << 12)]

        keyboard.event(view, 1, ())
        press(ord("a"), b"Control")
        press(ord("x"), b"Control")
        self.assertEqual(run.call_args.kwargs["input"], self.text.encode())
        self.assertEqual(view.session.values["src"], "")
        press(0xff09)  # Tab
        self.assertEqual(focused(), [f"{BASE}/p0_f_1"])
        keyboard.event(view, 2, ())
        self.assertEqual(focused(), [])
        press(ord("v"), b"Control")
        self.assertEqual(run.call_count, 1)
        self.assertEqual(view.session.values["dst"], "")
        keyboard.event(view, 1, ())
        Editor.clipboard = "outra seleção"
        run.return_value.stdout = self.text.encode()
        press(ord("v"), b"Control")
        self.assertEqual(run.call_args.args[0][0], "wl-paste")
        self.assertEqual(view.session.values["dst"], self.text)
        press(0xfe20, b"Shift")  # ISO_Left_Tab
        self.assertEqual(focused(), [f"{BASE}/p0_f_0"])
        self.assertNotIn(self.text, repr(snapshot(view)))
