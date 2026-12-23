import os
import unittest
from array import array
from unittest.mock import patch

from pymtiger.game_gl import mesh_buffers, mesh_session


def reference(faces, materials):
    data = array("f")
    for points, color in faces:
        rgb = tuple(v/255 for v in bytes.fromhex(color[1:]))
        for i in range(2, len(points)):
            for point in (points[0], points[i-1], points[i]):
                data.extend((*point, *rgb, *materials.get(color, (.65, 0.))))
    return data, None


class MeshBuffersTests(unittest.TestCase):
    def test_material_groups_preserve_order_and_pbr(self):
        from unittest.mock import Mock
        points = [(0, 0, 0), (1, 0, 0), (0, 1, 0)]
        faces = [(points, color) for color in ("#abcdef", "#ABCDEF", "#abcdef")]
        for roughness, count in ((.25, 3), (.75, 6)):
            materials = {"#abcdef": [.25, .8], "#ABCDEF": [roughness, .8]}
            palette = Mock(wraps=materials)
            vertices, indices = mesh_buffers(iter(faces), palette)
            self.assertEqual(palette.get.call_count, 2)
            self.assertEqual(len(vertices), count * 8)
            expanded = array("f")
            for i in indices:
                expanded.extend(vertices[i*8:i*8+8])
            self.assertEqual(expanded, reference(faces, materials)[0])

    def test_indirect_commands(self):
        import ctypes
        from unittest.mock import Mock
        from pymtiger.game_gl import MeshRenderer
        for indexed in (0, 2, 4):
            for instanced in (False, True):
                r = MeshRenderer.__new__(MeshRenderer)
                r.index_bytes, r.instanced = indexed, instanced
                r.instance_stride, r.count = 3, 9
                r.draw_args = (4, 9, 0x1403 if indexed == 2 else 0x1405, None)
                r._ranges = ((0, 3), (6, 6))
                r._commands, r._command_ranges = 1, None
                r.bind_buffer, r._multi_draw = Mock(), Mock()
                r.error = Mock(return_value=0)
                uploads = []
                def upload(target, size, address, usage):
                    uploads.append(array("I", ctypes.string_at(address, size)).tolist())
                r.buffer_data = upload
                r._draw_ranges()
                r.submitted = 0
                r._draw_ranges()
                extra = [0] if indexed else []
                expected = ([9, 1, 0, *extra, 0, 9, 2, 0, *extra, 2] if instanced else
                            [3, 1, 0, *extra, 0, 6, 1, 6, *extra, 0])
                self.assertEqual(uploads, [expected])
                self.assertEqual(r.submitted, 27 if instanced else 9)
                self.assertEqual(r._multi_draw.call_count, 2)
                r.offsets = array("f", range(12))
                r.error.side_effect = [0, 0x502]
                self.assertFalse(r._draw_ranges())
                self.assertIsNone(r._multi_draw)
                if instanced:
                    self.assertEqual(r._visible, r.offsets[:3] + r.offsets[6:])

    def test_dynamic_instances(self):
        from unittest.mock import Mock
        from pymtiger.game_gl import MeshRenderer, MeshInstance, _instance_data
        renderer = MeshRenderer.__new__(MeshRenderer)
        renderer.instanced = True
        renderer.instance_stride = 3
        renderer._bounds = ((0, 1),)*3
        renderer._pack = _instance_data
        renderer.set_instances([(0, 0, 0)]*3)
        renderer._uploaded = renderer.offsets
        renderer.bind_buffer = Mock()
        renderer.offset_buffer = 1
        renderer.buffer_sub_data = Mock()
        renderer._last_view = (1,)
        for invalid in ([MeshInstance()], [(1, 2, 3), (0, float("nan"), 0)]):
            with self.assertRaises(ValueError):
                renderer.update_instances(1, invalid)
        with self.assertRaises(IndexError):
            renderer.update_instances(2, [(1, 2, 3)]*2)
        self.assertEqual(renderer._last_view, (1,))
        self.assertFalse(any(renderer.offsets))
        for _ in range(2):
            renderer.update_instances(1, iter([(4, 5, 6)]))
        self.assertIsNone(renderer._last_view)
        self.assertEqual(renderer.blocks[1], (3, 3, 4, 5, 6, 5, 6, 7))
        renderer.buffer_sub_data.assert_called_once()
        self.assertEqual(renderer.buffer_sub_data.call_args.args[1:3], (12, 12))

    def test_affine_bounds(self):
        from math import pi
        from pymtiger.game_gl import MeshInstance, _affine_data
        data = array("f", [0]*8 + [1, 2, 3, 0, 0, 0, 0, 0])
        item = MeshInstance((4, 5, 6), (pi/2, pi/2, 0), (-2, 3, 4))
        values, boxes = _affine_data([item, (0, 0, 0)], data)
        self.assertEqual(len(values)*values.itemsize, 96)
        self.assertEqual(boxes[1][:2], (12, 12))
        for actual, expected in zip(boxes[0][2:], (4, -7, 6, 10, 5, 8)):
            self.assertAlmostEqual(actual, expected, delta=.00001)
        for bad in (MeshInstance(rotation=(0, float("nan"), 0)),
                    MeshInstance(scale=(1, 1, 1e100)), MeshInstance((0, 0))):
            with self.assertRaises(ValueError):
                _affine_data([bad], data)

    @unittest.skipUnless(os.getenv("PYMTIGER_TEST_GL") == "1", "OpenGL")
    def test_affine_pixels(self):
        from math import pi
        from types import SimpleNamespace
        from pymtiger.game_gl import MeshInstance
        camera = SimpleNamespace(x=0, y=0, angle=0, pitch=0)
        size = (160, 120)
        items = [(2, -.5, .25), (-3, 0, 0),
                 MeshInstance((2, .5, .5), (pi/2, 0, 0), (1, 1.5, .5))]
        for n in (3, 4):
            points = [(0, -.25, 0), (0, .25, 0), (0, .25, .5), (0, -.25, .5)][:n]
            color = "#ff8020"
            expanded = [([(2, y-.5, z+.25) for x, y, z in points], color),
                        ([(2, .5-.5*z, .5+1.5*y) for x, y, z in points], color)]
            expected = mesh_session(expanded, size, lambda r: r.pixels(camera, pbr=True))

            def compare(renderer):
                for cull in (False, True, True, False):
                    self.assertTrue(renderer.pixels(camera, pbr=True, culling=cull) == expected)
                    self.assertEqual(renderer.submitted, renderer.count*(2 if cull else 3))

                renderer.update_instances(2, [MeshInstance((-3, 0, 0))])
                self.assertTrue(renderer.pixels(camera, pbr=True) != expected)
                renderer.pixels(camera, culling=True)
                self.assertEqual(renderer.submitted, renderer.count)
                renderer.update_instances(2, items[2:])
                self.assertTrue(renderer.pixels(camera, pbr=True, culling=True) == expected)
                renderer.set_instances([])
                renderer.pixels(camera, culling=True)
                self.assertEqual(renderer.submitted, 0)
                renderer.set_instances(iter(items))
                self.assertTrue(renderer.pixels(camera, pbr=True) == expected)

            mesh_session([(points, color)], size, compare, instances=iter(items))
            with patch("pymtiger.game_gl.MeshRenderer._bind_multi_draw", return_value=None):
                mesh_session([(points, color)], size, compare, instances=items)

    def test_instance_bounds(self):
        from pymtiger.game_gl import _instance_data
        data = array("f", [0, -1, 2, 0, 0, 0, 0, 0, 1, 2, 3, 0, 0, 0, 0, 0])
        offsets, boxes = _instance_data(iter([(2, 3, -1), (0, 0, 0)]), data)
        self.assertEqual(len(offsets)*offsets.itemsize, 24)
        self.assertEqual(boxes, ((0, 3, 2, 2, 1, 3, 5, 2), (3, 3, 0, -1, 2, 1, 2, 3)))
        for bad in [(1, 2), (1, 2, float("nan")), (0, 0, 1e100)]:
            with self.assertRaises(ValueError):
                _instance_data([bad], data)

    @unittest.skipUnless(os.getenv("PYMTIGER_TEST_GL") == "1", "OpenGL")
    def test_instance_pixels(self):
        from types import SimpleNamespace
        camera = SimpleNamespace(x=0, y=0, angle=0, pitch=0)
        offsets = [(2, -.5, .25), (-2, 0, 0), (2, .5, .25)]
        size = (160, 120)
        for n in (3, 4):
            points = [(0, -.25, 0), (0, .25, 0), (0, .25, .5), (0, -.25, .5)][:n]
            faces = [(points, "#ff8020")]
            expanded = [([(x+a, y+b, z+d) for x, y, z in points], "#ff8020")
                        for a, b, d in offsets]
            def frame(renderer):
                return renderer.pixels(camera, pbr=True)

            expected = mesh_session(expanded, size, frame)
            blank = mesh_session(faces, size, frame, instances=[])
            self.assertTrue(expected != blank)

            def compare(renderer):
                for cull in (False, True, True, False):
                    self.assertTrue(renderer.pixels(camera, pbr=True, culling=cull) == expected)
                    self.assertEqual(renderer.submitted, renderer.count*(2 if cull else 3))
                camera.x = 10
                try:
                    self.assertTrue(renderer.pixels(camera, culling=True) == blank)
                    self.assertEqual(renderer.submitted, 0)
                finally:
                    camera.x = 0

            mesh_session(faces, size, compare, instances=iter(offsets))

    def test_frustum_ranges(self):
        from pymtiger.game_gl import _visible_ranges
        boxes = [
            (-2, 0, 0), (.01, 0, .5), (61, 0, .5), (1, 2, .5),
            (1, -2, .5), (1, 0, 2), (1, 0, -1), (1, 1, .5),
            (1, 0, .5), (-1, 0, .5),
        ]
        blocks = [(3*i, 3, *p, *p) for i, p in enumerate(boxes)]
        blocks.append((30, 3, -1, -4, -4, 2, 4, 4))
        ranges = _visible_ranges(blocks, (0, 0), (1, 0, 1, 0), (1, 1))
        self.assertEqual(list(ranges), [(21, 6), (30, 3)])

    @unittest.skipUnless(os.getenv("PYMTIGER_TEST_GL") == "1", "OpenGL")
    def test_culling_pixels(self):
        from exemplos.cenas.exemplo_primeira_pessoa import Game, MATERIALS, station_faces
        camera = Game().camera
        faces = list(station_faces(camera))

        def compare(renderer):
            for angle, pitch in ((0, 0), (1.4, .35), (3.14, -.45), (4.7, 0)):
                camera.angle, camera.pitch = angle, pitch
                expected = renderer.pixels(camera, pbr=True, culling=False)
                actual = renderer.pixels(camera, pbr=True, culling=True)
                self.assertTrue(actual == expected, (angle, pitch))
                self.assertTrue(renderer.pixels(camera, pbr=True, culling=True) == expected)
                self.assertLess(renderer.submitted, renderer.count)

        mesh_session(faces, (320, 200), compare, materials=MATERIALS)
        with patch("pymtiger.game_gl.mesh_buffers", reference):
            mesh_session(faces, (180, 240), compare, materials=MATERIALS)

    def test_fan_and_material_seams(self):
        points = [[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]]
        faces = [(points, "#abcdef"), (points, "#102030"), (points, "#abcdef")]
        materials = {"#abcdef": (.25, .8)}
        vertices, indices = mesh_buffers(iter(faces), materials)
        self.assertEqual(len(vertices), 8*8)
        self.assertEqual(indices.itemsize, 2)
        expanded = array("f")
        for i in indices:
            expanded.extend(vertices[i*8:i*8+8])
        self.assertEqual(expanded, reference(faces, materials)[0])

    def test_direct(self):
        for size in range(4):
            faces = [([(0, 0, 0), (1, 0, 0), (0, 1, 0)][:size], "#123456")]
            self.assertEqual(mesh_buffers(faces), reference(faces, {}))

    def test_index_width(self):
        for count, width in ((65536, 2), (65537, 4)):
            points = [(i, 0, 0) for i in range(count)]
            _, indices = mesh_buffers([(points, "#ffffff")])
            self.assertEqual(indices.itemsize, width)
            self.assertEqual(indices[-1], count-1)

    @unittest.skipUnless(os.getenv("PYMTIGER_TEST_GL") == "1", "OpenGL")
    def test_identical_pixels(self):
        from exemplos.cenas.exemplo_primeira_pessoa import Game, MATERIALS, station_faces
        camera = Game().camera
        faces = list(station_faces(camera))

        def frames(renderer):
            return (renderer.pixels(camera),
                    renderer.pixels(camera, light=(1.5, 1.5, .72, 3.2), pbr=True))

        with patch("pymtiger.game_gl.mesh_buffers", reference):
            expected = mesh_session(faces, (320, 200), frames, materials=MATERIALS)
        actual = mesh_session(faces, (320, 200), frames, materials=MATERIALS)
        self.assertTrue(actual and all(actual))
        self.assertTrue(actual == expected)
