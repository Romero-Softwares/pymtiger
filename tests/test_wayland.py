import os
import struct
import unittest
from unittest.mock import Mock, patch
from pymtiger.editing import Editor
from pymtiger.wayland_direct import (Keyboard, Outputs, TextInput, Touch, encode, pixel_size,
                                     resize_edge, shortcut, surrounding)

from pymtiger.native_ui import Window
from pymtiger.ui import App, Page, Field, Slider
from pymtiger.wayland import dispatch, show


class WaylandTest(unittest.TestCase):
    def setUp(self):
        self.view = Window(App("PyMTiger", Page("Página", (Field("nome", "Nome"),))))

    @patch("pymtiger.wayland_direct.socket.MSG_CTRUNC", 8, create=True)
    @patch("pymtiger.wayland_direct.socket.CMSG_SPACE", lambda size: size+16, create=True)
    def test_wire_disconnect_and_fresh_connection(self):
        from pymtiger.wayland_direct import Wire
        sock = Mock()
        sock.recvmsg.side_effect = [(b"abc", [], 0, None), (b"", [], 0, None)]
        wire = Wire(sock)
        self.assertEqual(list(wire.events()), [])
        with self.assertRaises(ConnectionError):
            list(wire.events())
        wire.fds.append(45)
        with patch("pymtiger.wayland_direct.os.close") as close:
            wire.close()
            wire.close()
            close.assert_called_once_with(45)
        self.assertFalse(wire.pending)
        fresh = Mock()
        fresh.recvmsg.return_value = struct.pack("=II", 2, 8 << 16), [], 0, None
        self.assertEqual(list(Wire(fresh).events()), [(2, 0, b"")])

    @patch("pymtiger.wayland_direct.socket.MSG_CTRUNC", 8, create=True)
    @patch("pymtiger.wayland_direct.socket.SCM_RIGHTS", 1, create=True)
    @patch("pymtiger.wayland_direct.socket.CMSG_SPACE", lambda size: size+16, create=True)
    def test_truncated_control_message_closes_received_descriptors(self):
        from pymtiger.wayland_direct import Wire, socket
        sock = Mock()
        rights = (socket.SOL_SOCKET, socket.SCM_RIGHTS, struct.pack("=ii", 41, 42))
        sock.recvmsg.return_value = struct.pack("=II", 2, 8 << 16), [rights], 8, None
        wire = Wire(sock)
        with patch("pymtiger.wayland_direct.os.close") as close:
            with self.assertRaises(ConnectionError):
                list(wire.events())
            wire.close()
            wire.close()
            self.assertCountEqual([call.args[0] for call in close.call_args_list], [41, 42])
        self.assertFalse(wire.pending)
        self.assertFalse(wire.fds)

    def test_touch_scroll_outside_text_area(self):
        from pymtiger.ui import TextArea
        field = TextArea("doc", "Documento", default="a\nb\nc\nd\ne\nf\ng")
        v = Window(App("Teste", Page("A", (field,)), pixel_font=True))
        x, y, _, h = v.boxes["f", 0]
        touch = Touch()
        touch.event(v, 0, struct.pack("=IIIiii", 1, 0, 1, 4, (x+10)*256, (y+8)*256))
        touch.event(v, 2, struct.pack("=Iiii", 1, 4, (x+10)*256, (y+h+1)*256))
        self.assertEqual((v.anchor, v.cursor), (0, 10))
        v.expire()
        touch.event(v, 1, struct.pack("=IIi", 2, 2, 4))
        self.assertEqual((v.anchor, v.cursor), (0, 12))
        self.assertIsNone(v.text_drag)

    def test_touch_drag_cancel(self):
        v = self.view
        v.session.values["nome"] = "abcdefghij"
        x, y, _, _ = v.boxes["f", 0]
        touch = Touch()
        touch.event(v, 0, struct.pack("=IIIiii", 1, 0, 1, 4, (x+12)*256, (y+10)*256))
        touch.event(v, 2, struct.pack("=Iiii", 1, 4, (x+60)*256, (y+10)*256))
        self.assertGreater(v.cursor, 0)
        touch.event(v, 4, b"")
        self.assertIsNone(v.text_drag)
        self.assertIsNone(v.pressed)

    def test_missing_sdl(self):
        with patch("pymtiger.wayland.bindings", side_effect=OSError), patch(
            "pymtiger.wayland_direct.show", return_value="shm"
        ) as direct:
            self.assertEqual(show(self.view, once=True), "shm")
            direct.assert_called_once_with(self.view, once=True)

    def test_events(self):
        self.view.set_focus(("f", 0))
        dispatch(self.view, struct.pack("=I8x32s", 0x303, "ação".encode()), None)
        self.assertEqual(self.view.session.values["nome"], "ação")
        dispatch(self.view, struct.pack("=I16xiH", 0x300, 8, 0), None)
        self.assertEqual(self.view.session.values["nome"], "açã")
        dispatch(self.view, struct.pack("=I8xB3xii", 0x200, 6, 550, 360), None)
        self.assertEqual(self.view.width, 550)
        self.assertFalse(dispatch(self.view, struct.pack("=I", 0x100), None))

    def test_fractional(self):
        self.view.resize(801, 602)
        self.assertEqual(pixel_size(self.view, 150), (1001, 753))
        self.assertEqual(pixel_size(self.view, 120), (801, 602))

    def test_outputs(self):
        outputs = Outputs()
        wire = Mock()
        outputs.names[50] = 8, 3
        outputs.scales.update({7: 1, 8: 1})
        outputs.event(wire, 8, 3, (2,), 6)
        self.assertEqual(outputs.scale(), 120)
        for output in (7, 8):
            outputs.event(wire, 6, 0, (output,), 6)
        self.assertEqual(outputs.scale(), 240)
        outputs.preferred = 150
        self.assertEqual(outputs.scale(), 150)
        outputs.preferred = None
        outputs.event(wire, 6, 1, (8,), 6)
        self.assertEqual(outputs.scale(), 120)
        outputs.event(wire, 6, 0, (8,), 6)
        outputs.event(wire, 2, 1, (50,), 6)
        wire.send.assert_called_once_with(8, 0)
        self.assertEqual(outputs.scale(), 120)

    def test_touch(self):
        view = Mock(width=800, height=600)
        touch = Touch()
        touch.event(view, 0, struct.pack("=IIIiii", 1, 2, 3, 4, 256, 512))
        view.pointer.assert_called_once_with(1, 2, (800, 600), True)
        touch.event(view, 1, struct.pack("=IIi", 1, 2, 5))
        touch.event(view, 2, struct.pack("=Iiii", 1, 4, 768, 1024))
        touch.event(view, 1, struct.pack("=IIi", 1, 2, 4))
        view.pointer.assert_called_with(3, 4, (800, 600), False)
        touch.event(view, 0, struct.pack("=IIIiii", 1, 2, 3, 4, 256, 512))
        touch.event(view, 4, b"")
        self.assertIsNone(view.pressed)
        self.assertEqual(view.pointer.call_count, 3)

    def test_multitouch_sliders(self):
        fields = (Slider("a", "A"), Slider("b", "B"))
        view = Window(App("Teste", Page("Tela", fields)))
        touch = Touch()
        for i in (0, 1):
            x, y, w, h = view.boxes["f", i]
            touch.event(view, 0, struct.pack("=IIIiii", 1, 2, 3, i, (x+5)*256, (y+h//2)*256))
        for i in (0, 1):
            x, y, w, h = view.boxes["f", i]
            touch.event(view, 2, struct.pack("=Iiii", 2, i, (x+w*(3-i)//4)*256, (y+h//2)*256))
        values = view.session.values
        self.assertGreater(int(values["a"]), int(values["b"]))
        self.assertGreater(int(values["b"]), 0)
        touch.event(view, 1, struct.pack("=IIi", 1, 2, 0))
        self.assertEqual(view.pressed, ("f", 1))
        touch.event(view, 4, b"")
        touch.event(view, 1, struct.pack("=IIi", 1, 2, 1))
        self.assertFalse(touch.contacts)
        self.assertIsNone(view.pressed)

    def test_multitouch_single_activation(self):
        view = self.view
        touch = Touch()
        x, y, w, h = view.boxes["f", 0]
        with patch.object(view, "activate") as activate:
            for i in (1, 2):
                touch.event(view, 0, struct.pack("=IIIiii", 1, 2, 3, i, (x+w//2)*256, (y+h//2)*256))
            for i in (2, 1):
                touch.event(view, 1, struct.pack("=IIi", 1, 2, i))
            activate.assert_called_once_with("f", 0)

    def test_multitouch_frame(self):
        view = self.view
        touch = Touch()
        gestures = []
        view.session.on(view.session.page, "pinch", lambda s, p, v: gestures.append(v))
        with patch.object(view, "wheel") as wheel:
            for i, x in ((7, 100), (9, 200)):
                touch.event(view, 0, struct.pack("=IIIiii", 1, 2, 3, i, x*256, 10*256))
            for i, x in ((7, 50), (9, 250)):
                touch.event(view, 2, struct.pack("=Iiii", 2, i, x*256, 5*256))
            touch.event(view, 3, b"")
            touch.event(view, 3, b"")
            wheel.assert_called_once_with(5)
            self.assertEqual(gestures, [(150, 5, 2.0)])

    def test_edges(self):
        view = self.view
        self.assertEqual(resize_edge(view, 1, 1), 5)
        self.assertEqual(resize_edge(view, view.width-1, view.height-1), 10)
        self.assertEqual(resize_edge(view, 50, 50), 0)
        view.maximized = True
        self.assertEqual(resize_edge(view, 1, 1), 0)

    def test_context(self):
        text, p, q = surrounding("á"*3000+"🐯"+"字"*3000, 3000, 3001)
        self.assertLessEqual(len(text.encode()), 4000)
        self.assertEqual(text.encode()[p:q].decode(), "🐯")
        self.assertEqual(surrounding("á"*3000, 3000, 0), ("", 0, 0))

    def test_stale_context_after_field_shrinks(self):
        for cursor, anchor in ((-1, None), (1, -1), (4, None), (0, 4), (4, 0)):
            with self.subTest(cursor=cursor, anchor=anchor):
                self.assertEqual(surrounding("abc", cursor, anchor), ("", 0, 0))

    def test_reverse_selection_at_byte_limit(self):
        selected = "🐯" * 1000
        self.assertEqual(surrounding("a" + selected + "z", 1001, 1),
                         (selected, 4000, 0))

    def test_ime_focus_round_trip_in_one_socket_read(self):
        from pymtiger import wayland_direct as direct

        view = self.view
        view.set_focus(("f", 0))
        wire = Mock()
        wire.allocate.side_effect = iter(range(4, 30))
        globals_ = ("wl_compositor", "xdg_wm_base", "wl_shm", "wl_seat",
                    "zwp_text_input_manager_v3")
        registry = [(2, 0, encode(i) + encode(name) + encode(1))
                    for i, name in enumerate(globals_, 1)]
        # IDs 4–8 são as interfaces. A sincronização cria superfície, shell,
        # janela e IME (9–12). O anúncio do assento cria o teclado (13).
        events = registry + [
            (3, 0, b""), (7, 0, encode(2)), (12, 0, encode(9)),
            (12, 3, encode("antigo")),
            (13, 3, bytes(16)), (13, 3, bytes(16)),
            (12, 5, encode(1)), (12, 3, encode("novo")), (12, 5, encode(3)),
            (11, 1, b""),
        ]
        wire.events.side_effect = [events]
        keys = iter(("Ctrl+k", "Escape"))
        keyboard = Mock()
        keyboard.event.side_effect = lambda v, op, args: v.key(next(keys))
        with patch.dict(os.environ, WAYLAND_DISPLAY=os.path.abspath("mock-wayland")), \
                patch.object(direct.socket, "AF_UNIX", 1, create=True), \
                patch.object(direct.socket, "socket"), \
                patch.object(direct, "Wire", return_value=wire), \
                patch.object(direct, "Keyboard", return_value=keyboard), \
                patch.object(direct, "render_bindings", return_value=()), \
                patch.object(direct, "select", return_value=([1], [], [])), \
                patch("pymtiger.atspi.attach", return_value=None):
            direct.show(view)
        self.assertEqual(view.session.values["nome"], "novo")
        wire.events.assert_called_once()
        wire.close.assert_called_once()

    def test_palette_suspends_ime_and_rejects_late_commit_after_escape(self):
        view = self.view
        view.set_focus(("f", 0))
        ime = TextInput(Mock(), 5, 6)
        ime.event(view, 0, encode(10))
        original = ime.serial
        ime.event(view, 2, encode("ni") + bytes(8))
        ime.event(view, 5, encode(original))
        self.assertEqual(view.preedit, "ni")
        ime.event(view, 3, encode("你"))
        view.key("Ctrl+k")
        ime.event(view, 5, encode(original))
        self.assertEqual(view.session.values["nome"], "")
        ime.sync(view)
        self.assertIsNone(ime.field)
        self.assertEqual(view.preedit, "")
        with patch("pymtiger.wayland_direct.subprocess.run") as run:
            shortcut(view, "Ctrl+v", False)
            run.assert_not_called()
        view.key("Escape")
        ime.sync(view)
        ime.event(view, 3, encode("旧"))
        ime.event(view, 5, encode(original))
        self.assertEqual(view.session.values["nome"], "")
        ime.event(view, 3, encode("新"))
        ime.event(view, 5, encode(ime.serial))
        self.assertEqual(view.session.values["nome"], "新")

    def test_composed_key_targets_palette_instead_of_focused_field(self):
        view = self.view
        view.set_focus(("f", 0))
        view.key("Ctrl+k")
        keyboard = Mock(held=None, state=1, compose=True)
        keyboard.api.xkb_state_key_get_one_sym.return_value = ord("a")
        keyboard.api.xkb_keysym_to_utf32.return_value = ord("a")
        keyboard.api.xkb_state_mod_name_is_active.return_value = False
        keyboard.compose_key.return_value = "á"
        Keyboard.event(keyboard, view, 3, (1, 0, 30, 1))
        self.assertEqual(view.palette, "á")
        self.assertEqual(view.session.values["nome"], "")
        view.key("Escape")
        Keyboard.event(keyboard, view, 3, (2, 0, 30, 1))
        self.assertEqual(view.session.values["nome"], "á")

    def test_ime_switch_cancels_pending_delete_across_serial_wrap(self):
        view = Window(App("Campos", Page("Tela", (
            Field("a", "A", default="🐯"), Field("b", "B", default="ação")))))
        view.set_focus(("f", 0))
        view.cursor = 1
        ime = TextInput(Mock(), 5, 6)
        ime.serial = 0xfffffffe
        ime.event(view, 0, encode(10))
        ime.event(view, 4, encode(4) + encode(0))
        ime.event(view, 3, encode("antigo"))
        view.set_focus(("f", 1))
        view.cursor = 4
        ime.sync(view)
        self.assertEqual(ime.serial, 1)
        ime.event(view, 5, encode(0xffffffff))
        self.assertEqual((view.session.values["a"], view.session.values["b"]), ("🐯", "ação"))
        ime.event(view, 3, encode("!"))
        ime.event(view, 5, encode(1))
        self.assertEqual(view.session.values["b"], "ação!")

    def test_ime_search_context_tracks_fields_and_suspends_on_buttons(self):
        view = self.view
        view.set_focus(("f", 0))
        view.session.values["nome"] = "documento privado"
        view.key("Ctrl+f")
        wire = Mock()
        ime = TextInput(wire, 5, 6)
        ime.event(view, 0, encode(10))
        query_serial = ime.serial
        ime.event(view, 2, encode("ni") + bytes(8))
        ime.event(view, 5, encode(query_serial))
        self.assertEqual(view.search.preedit, "ni")
        ime.event(view, 3, encode("你"))
        ime.event(view, 5, encode(query_serial))
        wire.send.assert_any_call(ime.id, 3, "你", 3, 3)
        view.key("Tab")
        ime.sync(view)
        ime.event(view, 3, encode("antigo"))
        ime.event(view, 5, encode(query_serial))
        ime.event(view, 3, encode("🐯"))
        ime.event(view, 5, encode(ime.serial))
        wire.send.assert_any_call(ime.id, 3, "🐯", 4, 4)
        view.key("Tab")
        ime.sync(view)
        self.assertIsNone(ime.field)
        self.assertNotIn("documento privado", repr(wire.send.call_args_list))
        self.assertEqual(view.search.session.values, {"query": "你", "replacement": "🐯"})
        self.assertEqual(view.session.values["nome"], "documento privado")

    def test_reopened_search_does_not_accept_previous_ime_batch(self):
        view = self.view
        view.set_focus(("f", 0))
        view.key("Ctrl+f")
        ime = TextInput(Mock(), 5, 6)
        ime.event(view, 0, encode(10))
        old = ime.serial
        ime.event(view, 3, encode("anterior"))
        view.key("Escape")
        view.key("Ctrl+f")
        ime.event(view, 5, encode(old))
        self.assertEqual(view.search.session.values["query"], "")
        ime.sync(view)
        ime.event(view, 3, encode("nova"))
        ime.event(view, 5, encode(ime.serial))
        self.assertEqual(view.search.session.values["query"], "nova")

    def test_ime_replace(self):
        view = self.view
        view.set_focus(("f", 0))
        view.session.values["nome"] = "aç🐯z"
        view.cursor = 2
        wire = Mock()
        ime = TextInput(wire, 5, 6)
        ime.event(view, 0, encode(10))
        wire.send.assert_any_call(ime.id, 3, "aç🐯z", 3, 3)
        ime.sync(view)
        self.assertEqual(ime.serial, 1)
        ime.event(view, 4, encode(1)+encode(0))
        ime.event(view, 5, encode(1))
        self.assertEqual(view.session.values["nome"], "aç🐯z")
        ime.event(view, 4, encode(2)+encode(4))
        ime.event(view, 3, encode("é"))
        ime.event(view, 5, encode(1))
        self.assertEqual(view.session.values["nome"], "aéz")
        view.key("Ctrl+z")
        self.assertEqual(view.session.values["nome"], "aç🐯z")
        self.assertEqual(view.cursor, 2)
        ime.sync(view)
        wire.send.assert_any_call(ime.id, 4, 1)

    def test_delete_around_selection(self):
        view = self.view
        view.set_focus(("f", 0))
        view.session.values["nome"] = "xábc🐯y"
        view.cursor, view.anchor = 2, 4
        ime = TextInput(Mock(), 5, 6)
        ime.event(view, 0, encode(10))
        ime.event(view, 4, encode(2)+encode(4))
        ime.event(view, 5, encode(1))
        self.assertEqual(view.session.values["nome"], "xbcy")
        self.assertEqual((view.cursor, view.anchor), (1, 3))

    @unittest.skipUnless(os.getenv("PYMTIGER_TEST_WAYLAND") == "1", "Wayland")
    @patch.dict(os.environ, LC_ALL="C.UTF-8")
    def test_dead_keys(self):
        keyboard = Keyboard()
        with keyboard.resources:
            ctx = keyboard.api.xkb_context_new(0)
            self.assertTrue(ctx)
            keyboard.resources.callback(keyboard.api.xkb_context_unref, ctx)
            keyboard.load_compose(ctx)
            self.assertEqual(keyboard.compose_key(0xfe51), "")
            self.assertEqual(keyboard.compose_key(ord("a")), "á")
            self.assertIsNone(keyboard.compose_key(ord("a")))

    def test_composition(self):
        view = self.view
        view.set_focus(("f", 0))
        ime = TextInput(Mock(), 5, 6)
        ime.event(view, 0, encode(10))
        ime.event(view, 2, encode("ni")+bytes(8))
        ime.event(view, 5, encode(1))
        self.assertIn("ni", view.marked(""))
        self.assertEqual(view.session.values["nome"], "")
        ime.event(view, 3, encode("你好"))
        ime.event(view, 5, encode(1))
        self.assertEqual(view.session.values["nome"], "你好")
        ime.event(view, 3, encode("x"))
        ime.event(view, 1, encode(10))
        ime.event(view, 5, encode(1))
        self.assertEqual(view.session.values["nome"], "你好")
        view.key("Ctrl+z")
        self.assertEqual(view.session.values["nome"], "")

    @patch.object(Editor, "clipboard", "")
    @patch("pymtiger.wayland_direct.subprocess.run")
    def test_clipboard(self, run):
        self.view.set_focus(("f", 0))
        run.return_value.stdout = "ação".encode()
        shortcut(self.view, "Ctrl+v", False)
        self.view.key("Ctrl+a")
        shortcut(self.view, "Ctrl+x", False)
        self.assertEqual(run.call_args.kwargs["input"], "ação".encode())
        self.assertEqual(self.view.session.values["nome"], "")
        run.side_effect = FileNotFoundError
        shortcut(self.view, "Ctrl+v", False)
        self.assertEqual(self.view.session.values["nome"], "ação")

    @unittest.skipUnless(os.getenv("PYMTIGER_TEST_WAYLAND") == "1", "Wayland")
    def test_present(self):
        mode = show(self.view, once=True)
        print("Wayland:", mode)
        self.assertIn(mode, ("accelerated", "software", "shm"))
