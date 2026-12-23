import unittest
from xml.etree import ElementTree

from exemplos.interface.exemplo_fontes import app
from pymtiger.native_ui import Window
from pymtiger.ui import App, Column, DisplayText, Label, Page
from pymtiger.web import render


class DisplayTextTest(unittest.TestCase):
    def test_gallery(self):
        window = Window(app)
        window.refresh()
        svg = window.svg.decode()
        nodes = ElementTree.fromstring(svg).findall(".//{*}text")
        html = render(window.session, "test")
        for item in app.pages[0].layout.children:
            self.assertIn(item.font[0], svg)
            self.assertIn(item.font[0], html)
            layers = [node for node in nodes if node.text == item.text
                      and node.get("font-size") == str(item.size)]
            self.assertEqual(len(layers), item.depth + 1)
            for offset, color in item.layers(window.session.theme):
                self.assertIn(color, svg)
                if offset:
                    self.assertIn(f"{offset}px {offset}px 0 {color}", html)

    def test_dynamic_and_spacing(self):
        title = DisplayText(lambda state: state["name"], family="Arial", depth=6, align="right")
        layout = Column(title, Label("Texto"), gap=5)
        boxes = []
        layout.arrange(0, 0, 500, boxes)
        self.assertEqual(boxes[1][2], title.height + 5)
        window = Window(App("A", Page("B", layout=layout), initial={"name": "<Olá>"}))
        window.refresh()
        self.assertIn('text-anchor="end"', window.svg.decode())
        for result in (window.svg.decode(), render(window.session, "test")):
            self.assertIn("&lt;Olá&gt;", result)
            self.assertNotIn("<Olá>", result)
            self.assertIn("Arial", result)

    def test_validation(self):
        for args in (dict(size=0), dict(depth=True), dict(depth=25), dict(style="bad"),
                     dict(align="bad"), dict(family="a';color:red"), dict(side="red")):
            with self.subTest(args=args), self.assertRaises(ValueError):
                DisplayText("A", **args)
