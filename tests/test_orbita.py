from collections import Counter
from unittest import TestCase
from xml.etree import ElementTree as ET

from exemplos.cenas.exemplo_orbita import criar_tela
from pymtiger import Mesh, Progress, Scene3D, Screen


class OrbitaTest(TestCase):
    def test_sector(self):
        for sweep, count in ((120, 26), (360, 24)):
            mesh = Mesh.sector(start=90, sweep=sweep, segments=6)
            self.assertEqual(len(mesh.faces), count)
            self.assertAlmostEqual(mesh.vertices[1][2], 1)
            edges = Counter((face[i-1], v) for face in mesh.faces for i, v in enumerate(face))
            for a, b in edges:
                self.assertEqual(edges[b, a], 1)
        for args in (dict(inner=0), dict(outer=.4), dict(height=-1), dict(sweep=0),
                     dict(start=float("nan")), dict(segments=2), dict(sweep=361)):
            with self.assertRaises(ValueError):
                Mesh.sector(**args)

    def test_distribution(self):
        app = criar_tela()
        app.navigation.select("Distribuição")
        today = app.svg()
        self.assertIn("192 GB", today)
        self.assertIn("45%", today)
        app.actions["Período"]()
        yesterday = app.svg()
        self.assertIn("163 GB", yesterday)
        self.assertIn("37%", yesterday)
        def polygons(svg):
            return [p.get("points") for p in ET.fromstring(svg).iter() if p.tag.endswith("}polygon")]
        self.assertNotEqual(polygons(today), polygons(yesterday))

    def test_local_scale(self):
        mesh = Mesh.box()
        view = Scene3D(distance=8)
        expected = Scene3D(distance=8)
        options = dict(rotation=(-90, 30, 0), position=(1, 0, 0))
        item = view.add(mesh, scale=(2, 1, 3), **options)
        expected.add(Mesh.box(2, 1, 3), **options)
        self.assertEqual(list(view._faces()), list(expected._faces()))
        item.scale = (1, 1, 1)
        self.assertNotEqual(list(view._faces()), list(expected._faces()))
        for factor in (0, -1, float("nan"), float("inf")):
            item.scale = (1, factor, 1)
            with self.assertRaises(ValueError):
                view.drawing()
            with self.assertRaises(ValueError):
                view.add(mesh, scale=item.scale)

    def test_wire_colors(self):
        app = criar_tela()
        app.actions["Malha"]()
        for page in ("Visão geral", "Arcos", "Torres", "Distribuição"):
            app.navigation.select(page)
            root = ET.fromstring(app.svg())
            strokes = {p.get("stroke") for p in root.iter() if p.tag.endswith("}polygon")}
            self.assertTrue({"#008797", "#ed591d", "#bb1451"} <= strokes)
        scene = Scene3D(wireframe=True)
        scene.add(Mesh.box(), wire_color="invalid")
        with self.assertRaises(ValueError):
            scene.drawing()

    def test_extrude(self):
        triangle = [(0, 0), (2, 0), (1, 1)]
        mesh = Mesh.extrude(triangle, 4)
        self.assertEqual(mesh, Mesh.extrude(triangle[::-1], 4))
        self.assertEqual({p[2] for p in mesh.vertices}, {-2, 2})
        self.assertEqual(len(mesh.faces), 5)
        edges = Counter((face[i-1], v) for face in mesh.faces for i, v in enumerate(face))
        for a, b in edges:
            self.assertEqual(edges[b, a], 1)
        for outline in (triangle[:2], triangle + [(0, 0)], [(0, 0), (2, 0), (1, .2), (0, 1)]):
            with self.assertRaises(ValueError):
                Mesh.extrude(outline)
        for depth in (0, -1, float("inf")):
            with self.assertRaises(ValueError):
                Mesh.extrude(triangle, depth)

    def test_towers(self):
        app = criar_tela()
        app.navigation.select("Torres")
        def labels():
            root = ET.fromstring(app.svg())
            return {node.text: (float(node.get("x")), float(node.get("y")))
                    for node in root.iter() if node.tag.endswith("}text")}
        wide = labels()
        title = "03    /    Capacidade por volume"
        self.assertGreater(wide["ESPAÇO LIVRE"][0], wide[title][0])
        app.actions["Retrato"]()
        narrow = labels()
        self.assertGreater(narrow["ESPAÇO LIVRE"][1], narrow[title][1] + 300)
        self.assertIn(app.title, narrow)
        self.assertIn(app.status, narrow)
        app.actions["Período"]()
        self.assertIn("137 GB", labels())
        before = app.svg()
        app.actions["Girar 30°"]()
        self.assertNotEqual(before, app.svg())
        for _ in range(11):
            app.actions["Girar 30°"]()
        self.assertEqual(before, app.svg())

    def test_dashboard(self):
        app = criar_tela()
        original = app.svg()
        self.assertIn("108 GB", original)
        for name in ("Perspectiva", "Malha", "Período"):
            app.actions[name]()
            ET.fromstring(app.svg())
            self.assertNotEqual(original, app.svg())
            app.actions[name]()
            self.assertEqual(original, app.svg())
        app.actions["Período"]()
        self.assertIn("137 GB", app.svg())
        self.assertIn("72%", app.svg())
        app.navigation.select("Volumes")
        self.assertIn("72 GB", app.svg())

    def test_arcs(self):
        app = criar_tela()
        app.actions["Página"]()
        self.assertIn("Ocupação em arcos", app.svg())
        app.actions["Período"]()
        self.assertIn("137 GB", app.svg())
        for angle in (0, -10, 361, float("nan")):
            with self.assertRaises(ValueError):
                Mesh.torus(sweep=angle)
        mesh = Mesh.torus(segments=9, sides=5, sweep=90)
        self.assertAlmostEqual(mesh.vertices[-5][0], 0)
        self.assertAlmostEqual(mesh.vertices[-5][2], 1.2)
        edges = Counter((face[i-1], v) for face in mesh.faces for i, v in enumerate(face))
        self.assertEqual(len(mesh.faces), 47)
        for a, b in edges:
            self.assertEqual(edges[b, a], 1)

    def test_closed_surface(self):
        mesh = Mesh.torus(segments=9, sides=5)
        edges = Counter((face[i-1], v) for face in mesh.faces for i, v in enumerate(face))
        self.assertEqual(len(edges), 45*4)
        for a, b in edges:
            self.assertEqual(edges[b, a], 1)
        with self.assertRaises(ValueError):
            Mesh.torus(1, 1)

    def test_camera(self):
        scene = Scene3D(distance=4, yaw=0, pitch=0)
        for z in (0, 1):
            scene.add(Mesh.box(), position=(0, 0, z))
        faces = list(scene._faces())
        self.assertEqual(len(faces), 2)
        self.assertGreater(abs(faces[1][1][0][0]), abs(faces[0][1][0][0]))
        scene.distance = 1.5
        with self.assertRaises(ValueError):
            scene.drawing()

    def test_progress(self):
        for value in (0, .5, 1):
            self.assertIn(f"{value:.0%}", Screen("A", Progress("B", value)).svg())
        for value in (-1, 2, float("nan")):
            with self.assertRaises(ValueError):
                Screen("A", Progress("B", value)).svg()
