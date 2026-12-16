import struct
import unittest
import zlib
from pathlib import Path
from tempfile import TemporaryDirectory

from pymtiger.accessibility import announcement
from pymtiger.native_ui import Window, dialog_lines
from pymtiger.png import decode
from pymtiger.pixel_font import fit, measure, spans
from pymtiger.ui import App, Page, Field, FilePicker, ImageView, Tabs, TreeView


class NativeExtensions(unittest.TestCase):
    def test_long_editor_line(self):
        view = Window(App("Teste", Page("Página"), pixel_font=True))
        text = "abc\n" + "W" * 90 + "fim\nxyz"
        view.cursor = text.index("fim")
        for view.anchor, marker in ((None, "│"), (0, "⟧"), (len(text), "⟦")):
            lines = view.visible_editor(text, 72, 15).split("\n")
            self.assertIn(marker, fit(lines[1], 72, 15))
            self.assertEqual(len(lines), 3)

    def test_proportional(self):
        self.assertLess(measure("iii", 16), measure("WWW", 16))
        self.assertNotEqual(spans("a"), spans("A"))
        self.assertEqual(measure("ã", 16), measure("ã", 16))
        for width in range(100):
            self.assertLessEqual(measure(fit("Wi. ação!", width, 16), 16), width)

    def test_dialog_no_loss(self):
        text = "W" * 150 + "ação"
        lines = list(dialog_lines(text, 100, fit))
        self.assertEqual("".join(lines), text)
        self.assertTrue(all(measure(line, 15) <= 100 for line in lines))

    def test_editor_newlines_and_redo(self):
        field = Field("id", "Nome")
        view = Window(App("Teste", Page("Página", (field,))))
        view.set_focus(("f", 0))
        view.edit(field, "Drop", False, False, "A\r\nB\rC")
        view.key("Ctrl+z")
        view.key("Delete")
        view.key("Ctrl+y")
        self.assertEqual(view.session.values["id"], "A B C")

    def test_pixel(self):
        self.assertNotEqual(spans("ã"), spans("a"))
        self.assertEqual(measure("ação", 16), 48)
        self.assertEqual(fit("ação", 36, 16), "aç…")
        view = Window(App("Teste", Page("Página"), pixel_font=True))
        self.assertNotIn(b"<text", view.svg)
        self.assertIn(b"<rect", view.svg)

    def test_focus(self):
        view = Window(App("Teste", Page("Página", (Field("campo", "Nome", default="privado"),))))
        view.set_focus(("f", 0))
        self.assertEqual(announcement(view), "Nome, campo de texto")

    def test_tree_and_tabs(self):
        tree = TreeView("tree", "Destino", ("A/B", "C"), default="A")
        tabs = Tabs("tab", "Tema", ("Um", "Dois"), content={"Dois": "segundo"}, default="Um")
        view = Window(App("Teste", Page("Página", (tree, tabs))))
        view.set_focus(("f", 0))
        view.key("Left")
        self.assertEqual(view.boxes["f", 0][3], 64)
        view.key("Down")
        self.assertEqual(view.session.values["tree"], "C")
        view.set_focus(("f", 1))
        view.key("Right")
        self.assertIn(b"segundo", view.svg)

    def test_png_and_subdirectory(self):
        def chunk(tag, value):
            return struct.pack(">I", len(value)) + tag + value + struct.pack(">I", zlib.crc32(tag+value))

        with TemporaryDirectory() as tmp:
            path = Path(tmp, "arte", "a.png")
            path.parent.mkdir()
            data = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0))
                    + chunk(b"IDAT", zlib.compress(bytes((4, 255, 0, 0, 255)))) + chunk(b"IEND", b""))
            path.write_bytes(data)
            with self.assertRaises(ValueError):
                decode(b"X" + data[1:])
            with self.assertRaises(ValueError):
                decode(data[:8] + chunk(b"tEXt", b"key\0value") + data[8:])
            self.assertEqual(FilePicker("a", "A", tmp, recursive=True).options, ("arte/a.png",))
            self.assertEqual(ImageView("a", "A", path).pixels, (("#ff0000",),))
            path.write_bytes(data[:-1])
            with self.assertRaises(ValueError):
                ImageView("a", "A", path)
