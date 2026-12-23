import re
import unittest
from xml.etree import ElementTree
import zlib

from pymtiger import DARK, Dashboard, Drawing, Heatmap, Histogram, LivePlot, Scene3D, Signal
from pymtiger.colors import mix
from pymtiger.plot_export import render_pdf, render_png
from pymtiger.png import decode
from pymtiger.svg import render


class PlotExportTests(unittest.TestCase):
    def assert_same_image(self, frame):
        width, height, rgb = decode(render_png(frame))
        self.assertEqual((width, height), (frame.width, frame.height))
        pdf = render_pdf(frame)
        self.assertTrue(pdf.startswith(b"%PDF-1.4\n"))
        self.assertTrue(pdf.endswith(b"%%EOF\n"))
        xref = int(pdf.rsplit(b"startxref\n", 1)[1].splitlines()[0])
        lines = pdf[xref:].splitlines()
        self.assertEqual(lines[:3], [b"xref", b"0 6", b"0000000000 65535 f "])
        self.assertEqual(lines[8:10], [b"trailer", b"<< /Size 6 /Root 1 0 R >>"])
        offsets = [int(row[:10]) for row in lines[3:8]] + [xref]
        objects = {}
        for number, (start, end) in enumerate(zip(offsets, offsets[1:]), 1):
            obj = pdf[start:end]
            self.assertTrue(obj.startswith(b"%d 0 obj\n" % number))
            self.assertTrue(obj.endswith(b"\nendobj\n"))
            objects[number] = obj
        self.assertIn(b"/Pages 2 0 R", objects[1])
        self.assertIn(b"/Kids [3 0 R]", objects[2])
        self.assertIn(b"/MediaBox [0 0 %d %d]" % (width, height), objects[3])
        self.assertIn(b"/Contents 4 0 R", objects[3])
        self.assertIn(b"/Im0 5 0 R", objects[3])
        self.assertIn(b"/Width %d /Height %d" % (width, height), objects[5])
        self.assertIn(b"/DeviceRGB", objects[5])
        self.assertIn(b"/FlateDecode", objects[5])
        streams = {}
        for number in (4, 5):
            header, data = objects[number].split(b"\nstream\n", 1)
            length = int(re.search(rb"/Length (\d+)", header)[1])
            self.assertEqual(data[length:], b"\nendstream\nendobj\n")
            streams[number] = data[:length]
        self.assertIn(b"%d 0 0 %d 0 0 cm\n/Im0 Do" % (width, height), streams[4])
        self.assertEqual(zlib.decompress(streams[5]), rgb)

        def pixel(x, y):
            pos = 3 * (y * width + x)
            return "#" + rgb[pos:pos+3].hex()
        return pixel

    def test_heatmap_snapshot_keeps_order_and_gap_after_new_batch(self):
        plot = LivePlot("Tensão", "V", 0, 10, capacity=4)
        heat = Heatmap(plot, 2, 2)
        plot.extend([1, 3, 0, 10])
        plot.extend([None, 5])
        frame = heat.drawing()
        plot.extend([10, 10, 10, 10])

        pixel = self.assert_same_image(frame)
        self.assertEqual(pixel(100, 90), heat.low_color)
        self.assertEqual(pixel(260, 90), heat.high_color)
        self.assertEqual(pixel(100, 160), DARK.panel)
        self.assertEqual(pixel(260, 160), mix(heat.low_color, heat.high_color, .5))
        self.assertIn("3/4 amostras", render(frame, DARK.font))
        self.assertEqual(self.assert_same_image(heat.drawing())(100, 160), heat.high_color)

    def test_single_pixel_cells_still_show_their_values(self):
        plot = LivePlot("Campo", "V", 0, 10, capacity=4096)
        plot.extend([0, 10] * 2048)
        heat = Heatmap(plot, 64, 64)
        pixel = self.assert_same_image(heat.drawing())
        self.assertEqual(pixel(21, 58), heat.low_color)
        self.assertEqual(pixel(26, 58), heat.high_color)

    def test_selected_curve_keeps_isolated_point_gap_and_dashed_cursor(self):
        plot = LivePlot("A", "V", 0, 10, capacity=8)
        plot.extend([9, 0, None, 5, 5, 8])
        plot.view.select(1, 5)
        plot.view.probe(2)
        frame = plot.drawing()
        pixel = self.assert_same_image(frame)
        self.assertEqual(pixel(20, 196), DARK.secondary)
        self.assertEqual(pixel(100, 170), DARK.panel)
        self.assertNotEqual(pixel(126, 61), DARK.panel)
        self.assertEqual(pixel(126, 66), DARK.panel)
        self.assertNotEqual(pixel(280, 128), DARK.panel)
        self.assertIn("#2", render(frame, DARK.font))
        self.assertEqual((plot.view.bounds, plot.view.cursor), ((1, 5), 2))

    def test_dashboard_translates_histogram_and_surface(self):
        signal = Signal("Campo", "V", 0, 10)
        for value in (None, 5, 5, 5, 5, 5, 5, 5, 5):
            signal.push(value)
        scene = Scene3D("Superfície")
        scene.add(Heatmap(signal, 3, 3).mesh())
        frame = Dashboard("Campo", Histogram(signal, bins=2), scene, columns=2).drawing()
        pixel = self.assert_same_image(frame)
        self.assertEqual(pixel(16+80, 72+150), DARK.panel)
        self.assertEqual(pixel(16+260, 72+150), DARK.accent)
        svg = ElementTree.fromstring(render(frame, DARK.font))
        polygons = svg.findall(".//{*}polygon")
        self.assertEqual(len(polygons), 3)
        for polygon in polygons:
            points = [pair.split(",") for pair in polygon.get("points").split()]
            x, y = (round(sum(map(float, axis)) / len(points)) for axis in zip(*points))
            self.assertEqual(pixel(392+x, 72+y), polygon.get("fill"))

    def test_wide_pdf_fits_page_without_discarding_pixels(self):
        pdf = render_pdf(Drawing(28800, 20))
        self.assertIn(b"/MediaBox [0 0 14400 10]", pdf)
        self.assertIn(b"14400 0 0 10 0 0 cm", pdf)
        self.assertIn(b"/Width 28800 /Height 20", pdf)

    def test_invalid_size_and_unsupported_commands_fail_explicitly(self):
        for export in (render_png, render_pdf):
            for size in ((0, 1), (True, 2), (2001, 2000)):
                with self.assertRaises(ValueError):
                    export(Drawing(*size))
            frame = Drawing(12, 10)
            frame.add("effect", 0, 0, 5, 5, 0, None)
            with self.assertRaisesRegex(ValueError, "effect"):
                export(frame)
