import unittest
import csv
from io import StringIO
from xml.etree import ElementTree as ET

from pymtiger import Dashboard, Heatmap, Signal
from pymtiger.colors import mix
from pymtiger.core import DARK
from pymtiger.drawing import Drawing
from pymtiger.scene import Scene3D


class HeatmapTests(unittest.TestCase):
    def test_matrix_preserves_gaps_and_left_pads_unfilled_cells(self):
        signal = Signal("Temperatura", "°C", 0, 10, capacity=6)
        for value in (1, None, 5, 10):
            signal.push(value)

        self.assertEqual(Heatmap(signal, 2, 3).matrix(),
                         ((None, None, 1.0), (None, 5.0, 10.0)))

    def test_cells_map_to_scale_and_keep_missing_sample_empty(self):
        signal = Signal("Campo", "V", 0, 10, capacity=4)
        for value in (0, 5, None, 10):
            signal.push(value)
        heatmap = Heatmap(signal, 2, 2)
        parts = Drawing(360, 250)

        heatmap.draw(parts, DARK, DARK.accent, "10,0", 0)
        cells = [command.args for command in parts.commands if command.operation == "rect"]

        self.assertEqual(len(cells), 4)
        self.assertEqual([cell[4] for cell in cells],
                         [heatmap.low_color, mix(heatmap.low_color, heatmap.high_color, .5),
                          None, heatmap.high_color])
        self.assertTrue(all(cell[6] == DARK.line for cell in cells))

    def test_matrix_tracks_the_rolling_signal_history(self):
        signal = Signal("Campo", "V", 0, 10, capacity=4)
        heatmap = Heatmap(signal, 2, 2)
        for value in (1, 2, 3, 4, 5, None):
            signal.push(value)

        self.assertEqual(heatmap.matrix(), ((3.0, 4.0), (5.0, None)))
        self.assertIn('3/4 amostras', heatmap.svg())

    def test_dashboard_svg_contains_heatmap(self):
        signal = Signal("Campo", "V", 0, 10, capacity=4)
        signal.push(0)
        heatmap = Heatmap(signal, 2, 2)

        svg = Dashboard("Mapa", heatmap).svg()

        self.assertIn("1/4 amostras", svg)
        self.assertIn(heatmap.low_color, svg)

    def test_surface_mesh_uses_signal_height_and_upward_faces(self):
        signal = Signal("Campo", "V", 0, 10, capacity=4)
        for value in (0, 5, 10, 2):
            signal.push(value)

        mesh = Heatmap(signal, 2, 2).mesh(height_scale=2)

        self.assertEqual(mesh.faces, ((0, 2, 3, 1),))
        self.assertEqual([point[1] for point in mesh.vertices], [0, 1, 2, .4])

    def test_extreme_scale_keeps_colors_and_mesh_heights_in_sync(self):
        signal = Signal("Campo", "V", -1e308, 1e308)
        for value in (-1.5e308, 0, 1e308, 1.5e308):
            signal.push(value)
        heatmap = Heatmap(signal, 2, 2)
        parts = Drawing(360, 250)
        heatmap.draw(parts, DARK, DARK.accent, "", 0)
        colors = [cmd.args[4] for cmd in parts.commands if cmd.operation == "rect"]
        low, high = heatmap.low_color, heatmap.high_color
        self.assertEqual(colors, [low, mix(low, high, .5), high, high])
        self.assertEqual([p[1] for p in heatmap.mesh(2).vertices], [0, 1, 2, 2])

    def test_surface_mesh_does_not_bridge_gaps(self):
        signal = Signal("Campo", "V", 0, 10, capacity=9)
        for value in (None, 1, 2, 3, 4, 5, 6, 7, 8):
            signal.push(value)

        mesh = Heatmap(signal, 3, 3).mesh()

        self.assertEqual(len(mesh.vertices), 8)
        self.assertEqual(len(mesh.faces), 3)

    def test_surface_mesh_renders_through_scene3d_with_gap_open(self):
        signal = Signal("Campo", "V", 0, 10, capacity=9)
        for value in (None, 5, 5, 5, 5, 5, 5, 5, 5):
            signal.push(value)
        scene = Scene3D("Superfície")
        scene.add(Heatmap(signal, 3, 3).mesh())

        svg = ET.fromstring(Dashboard("Mapa", scene).svg())

        self.assertEqual(len(svg.findall(".//{*}polygon")), 3)

    def test_surface_mesh_needs_two_dimensions_and_positive_scale(self):
        signal = Signal("Campo", "V", 0, 10)
        self.assertIsNone(Heatmap(signal, 1, 4).mesh())
        self.assertIsNone(Heatmap(signal, 2, 2).mesh())
        for scale in (0, -1, float("inf"), True):
            with self.subTest(scale=scale):
                with self.assertRaises(ValueError):
                    Heatmap(signal, 2, 2).mesh(scale)

    def test_csv_preserves_matrix_order_and_writes_gaps_as_empty_cells(self):
        signal = Signal("Campo", "V", 0, 10, capacity=6)
        for value in (1, None, 5, 10):
            signal.push(value)
        heatmap = Heatmap(signal, 2, 3)

        rows = list(csv.reader(StringIO(heatmap.csv())))

        self.assertEqual(rows, [
            ["row", "0", "1", "2"],
            ["0", "", "", "1.0"],
            ["1", "", "5.0", "10.0"],
        ])

    def test_write_csv_supports_headerless_streaming(self):
        signal = Signal("Campo", "V", 0, 10, capacity=2)
        signal.push(4)
        heatmap = Heatmap(signal, 1, 2)
        output = StringIO(newline="")

        heatmap.write_csv(output, header=False)

        self.assertEqual(list(csv.reader(StringIO(output.getvalue()))),
                         [["0", "", "4.0"]])

    def test_invalid_dimensions_and_colors_are_rejected(self):
        signal = Signal("Campo", "V", 0, 10)

        for rows, columns in ((0, 2), (2, 65), (True, 2), (1.5, 2)):
            with self.subTest(rows=rows, columns=columns):
                with self.assertRaises(ValueError):
                    Heatmap(signal, rows, columns)
        with self.assertRaises(ValueError):
            Heatmap(signal, 2, 2, low_color="blue")


if __name__ == "__main__":
    unittest.main()
