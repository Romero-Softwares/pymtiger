import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree
from exemplos.interface.exemplo_galeria import app
from pymtiger.native_ui import Window
from pymtiger.ui import (Action, App, DatePicker, FilePicker, ImageView, Page,
                         Slider, TextArea, Toast)
from pymtiger.web import render


class Gallery(unittest.TestCase):
    def test_layout(self):
        v = Window(app)
        for width in (300, 720, 1200):
            v.resize(width, 640)
            ElementTree.fromstring(v.svg)
            for i in range(8):
                x, y, w, h = v.boxes["f", i]
                self.assertLessEqual(x+w, width)
                self.assertGreater(h, 0)
        html = render(v.session, "x")
        for item in ("textarea", "range", "progress", "radio", "switch", "details"):
            self.assertIn(item, html)

    def test_edit(self):
        v = Window(App("X", Page("X", fields=(TextArea("t", "T"),))))
        v.key("Tab")
        for key in ("ç", "Return", "α", "Ctrl+a", "Ctrl+x"):
            v.key(key)
        self.assertEqual(v.session.values["t"], "")
        v.key("Ctrl+v")
        self.assertEqual(v.session.values["t"], "ç\nα")
        v.key("Ctrl+z")
        self.assertEqual(v.session.values["t"], "")
        v.key("Ctrl+y")
        v.key("Left", True)
        v.key("x")
        self.assertEqual(v.session.values["t"], "ç\nx")

    def test_drop(self):
        page = Page("A", fields=(TextArea("src", "A", default="Olá"), TextArea("dst", "B")))
        v = Window(App("X", page))
        for i in range(2):
            x, y, _, _ = v.boxes["f", i]
            v.pointer(x+10, y+10, None, i == 0)
        self.assertEqual(v.session.values["dst"], "Olá")
        v.key("Ctrl+z")
        self.assertEqual(v.session.values["dst"], "")

    def test_utf8(self):
        from pymtiger.x11 import Event, lookup_text

        class Input:
            def Xutf8LookupString(self, ic, event, buf, size, symbol, status):
                text = ("日本🎵" * 10).encode()
                if len(text) > size:
                    status._obj.value = -1
                else:
                    status._obj.value = 2
                    buf.value = text
                return len(text)

        self.assertEqual(lookup_text(Input(), 1, Event()), "日本🎵" * 10)

    def test_menu(self):
        v = Window(app)
        v.activate("bar", 0)
        v.refresh()
        v.key("Down")
        v.key("Return")
        self.assertTrue(v.session.toast)
        v.toast_until = -1
        self.assertTrue(v.expire())
        v.context_menu(80, 100)
        v.key("Down")
        v.key("Return")
        self.assertEqual(v.session.dialog.title, "PyMTiger")
        v.key("Escape")
        self.assertIsNone(v.session.dialog)

    def test_click(self):
        v = Window(app)
        for i in (0, 1, 2, 4, 5):
            x, y, w, h = v.boxes["f", i]
            before = v.session.values.copy()
            for down in (True, False):
                v.pointer(x+w-10, y+h-10, None, down)
            self.assertNotEqual(before, v.session.values, i)
        self.assertEqual(v.session.values["volume"], "100")

    def test_date(self):
        v = Window(App("X", Page("X", fields=(DatePicker("d", "D", default="2024-01-31"),))))
        x, y, w, _ = v.boxes["f", 0]
        for down in (True, False):
            v.pointer(x+w-18, y+15, None, down)
        self.assertEqual(v.session.values["d"], "2024-02-29")
        v.key("Right")
        self.assertEqual(v.session.values["d"], "2024-03-01")
        with self.assertRaises(ValueError):
            DatePicker("d", "D", default="2023-02-29")

    def test_storage(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"data.json"
            def save(state, values):
                state.update(values)
                return Toast("OK")
            slider = Slider("n", "N", step=10, remember=True)
            demo = App("X", Page("X", fields=(slider,), actions=(Action("OK", save),)), storage=path)
            s = demo.session()
            s.submit("a0", {"n": "13"})
            self.assertTrue(s.error)
            self.assertFalse(path.exists())
            s.submit("a0", {"n": "20"})
            self.assertEqual(demo.session().state, {"n": "20"})
            self.assertEqual(demo.session().values["n"], "20")

    def test_vector(self):
        from pymtiger.ui import VectorView
        item = VectorView("logo", "Marca", lambda d, x, y, w, h:
                          d.circle(x+w//2, y+h//2, 40, "#123abc"))
        view = Window(App("X", Page("X", fields=(item,))))
        self.assertIn(b"#123abc", view.svg)
        self.assertIn("#123abc", render(view.session, "t"))

    def test_image_and_files(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"x.ppm"
            path.write_text("P3\n2 1\n255\n255 0 0 0 255 0")
            f = FilePicker("file", "Arquivo", tmp)
            self.assertEqual(f.options, ("x.ppm",))
            with self.assertRaises(ValueError):
                f.validate("../x.ppm")
            v = Window(App("X", Page("X", fields=(f, ImageView("img", "Imagem", path)))))
            self.assertIn(b"#ff0000", v.svg)
            self.assertIn("#00ff00", render(v.session, "x"))
