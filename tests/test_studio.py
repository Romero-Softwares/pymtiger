from unittest import TestCase
from xml.etree import ElementTree as ET

from exemplos.cenas.exemplo_studio import criar_tela
from pymtiger import Card, Dashboard, Mesh, Row, Scene3D, Screen, Table, Tank, Signal
from pymtiger.desktop import Desktop


class StudioTest(TestCase):
    def test_demo(self):
        app = criar_tela()
        original = app.svg()
        for action in ("Separar", "Paleta", "Malha"):
            app.actions[action]()
            self.assertNotEqual(original, app.svg())
            ET.fromstring(app.svg())
            app.actions[action]()
            self.assertEqual(original, app.svg())
        app.actions["Girar 45°"]()
        self.assertIn("13°", app.svg())
        self.assertNotEqual(original, app.svg())
        desktop = Desktop(app)
        desktop.key("Tab")
        desktop.key("Return")
        self.assertIn("32 peças", desktop.svg.decode())
        self.assertNotIn("<polygon", app.svg())
        app.navigation.select("Modelo")
        self.assertIn("13°", app.svg())

    def test_mesh(self):
        scene = Scene3D(yaw=0, pitch=0)
        model = scene.add(Mesh.box())
        board = Dashboard("Cena", scene)
        self.assertEqual(board.svg().count("<polygon"), 1)
        model.rotation = (30, 45, 0)
        self.assertEqual(board.svg().count("<polygon"), 3)
        scene.wireframe = True
        self.assertIn('fill="none"', board.svg())
        scene.add(Mesh.cylinder(), position=(2, 0, 0))
        root = ET.fromstring(board.svg())
        for face in root.findall(".//{*}polygon"):
            for point in face.get("points").split():
                x, y = map(float, point.split(","))
                self.assertTrue(0 <= x <= 360 and 0 <= y <= 250)

    def test_depth(self):
        scene = Scene3D(yaw=0, pitch=0)
        triangle = Mesh([(0,0,0), (1,0,0), (0,1,0)], [(0,1,2)])
        scene.add(triangle, color="#ff0000", position=(0,0,1))
        scene.add(triangle, color="#0000ff")
        polygons = ET.fromstring(Dashboard("Z", scene).svg()).findall(".//{*}polygon")
        self.assertEqual(len(polygons), 2)
        self.assertTrue(polygons[-1].get("fill").endswith("0000"))

    def test_layout(self):
        app = Screen("A", Row(Card("X", lambda: "<&>"), Table(["A"], [[1]]),
                              weights=(1, 2), gap=12))
        self.assertIn("&lt;&amp;&gt;", app.svg())
        self.assertEqual(app.drawing().commands[3].args[2], 316)
        tank = Tank(Signal("Teste", "L", 0, 10))
        ET.fromstring(Screen("B", Row(tank, Scene3D())).svg())

    def test_invalid(self):
        with self.assertRaises(ValueError):
            Mesh([(0,0,0)], [(0,1,2)])
        with self.assertRaises(ValueError):
            Mesh.cylinder(segments=2)
        with self.assertRaises(ValueError):
            Row(Card("A", 1), weights=[0])
        with self.assertRaises(ValueError):
            Screen("A", Table(["A"], [[1,2]])).svg()
