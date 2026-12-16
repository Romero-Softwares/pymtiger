import unittest

from pymtiger.drawing import Drawing
from pymtiger.svg import render
from pymtiger.x11 import visible_frame


class RegionTest(unittest.TestCase):
    def test_layers_and_blur(self):
        frame = Drawing(400, 300)
        frame.rect(0, 0, 400, 300, "#ffffff")
        frame.shadow(60, 10, 30, 30, blur=5)
        frame.overlay(200, 10, 10, 10, "#000000", .5)
        frame.rect(93, 10, 5, 30, None, stroke="#000000", thickness=8)
        frame.text(10, 20, "Texto comprido", "#000000")
        frame.shadow(20, 150, 50, 50)
        result = visible_frame(frame, (100, 15, 120, 30))
        self.assertEqual(result.commands, [frame.commands[i] for i in (0, 1, 3, 4)])
        self.assertEqual(len(frame.commands), 6)

    def test_gradient_svg_size(self):
        frame = Drawing(400, 640)
        frame.gradient(0, 0, 400, 640, "#000000", "#ffffff")
        small = visible_frame(frame, (0, 301, 400, 319))
        self.assertLess(len(render(small)), len(render(frame)) // 10)
        self.assertIs(visible_frame(frame, (0, 0, 400, 640)), frame)

    def test_external_references(self):
        frame = Drawing(400, 300)
        frame.rect(0, 0, 10, 10, "#ffffff")
        frame.append("<style>rect {stroke: red}</style>")
        self.assertIs(visible_frame(frame, (100, 100, 110, 110)), frame)
