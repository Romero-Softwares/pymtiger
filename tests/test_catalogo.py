from collections import Counter
from unittest import TestCase
from xml.etree import ElementTree as ET

from exemplos.cenas.exemplo_xadrez import criar_tela
from pymtiger import Card, Grid, Mesh, Screen


class CatalogoTest(TestCase):
    def test_closed_mesh(self):
        for mesh in (Mesh.sphere(1, 8, 4), Mesh.lathe([(0, 0), (1, 1)], 8),
                     Mesh.cylinder(1, 2, 8)):
            edges = Counter((face[i-1], v) for face in mesh.faces
                            for i, v in enumerate(face))
            for (a, b), count in edges.items():
                self.assertNotEqual(a, b)
                self.assertEqual(count, 1)
                self.assertEqual(edges[b, a], 1)
        self.assertEqual(len(Mesh.sphere(1, 8, 4).vertices), 26)

    def test_invalid(self):
        for profile in ([], [(0, 0), (0, 1)], [(1, 1), (1, 0)],
                        [(1, 0), (0, 1), (1, 2)], [(1, 0), (-1, 1)]):
            with self.assertRaises(ValueError):
                Mesh.lathe(profile)
        with self.assertRaises(ValueError):
            Mesh.sphere(rings=1)
        with self.assertRaises(ValueError):
            Grid(Card("A", "B"), columns=0)

    def test_grid(self):
        app = Screen("Grade", Grid(*(Card(str(i), i) for i in range(3)), gap=10))
        commands = app.drawing().commands
        self.assertEqual(commands[3].args[:4], (20, 78, 475, 226))
        self.assertEqual(commands[11].args[:4], (20, 314, 475, 226))

    def test_gallery(self):
        app = criar_tela()
        original = app.svg()
        for _ in range(2):
            app.actions["Vista"]()
            self.assertNotEqual(original, app.svg())
            ET.fromstring(app.svg())
        app.actions["Vista"]()
        app.actions["Malha"]()
        self.assertIn('fill="none"', app.svg())
        app.actions["Malha"]()
        self.assertEqual(original, app.svg())
