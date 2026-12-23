import os
import unittest
from math import sqrt
from xml.etree import ElementTree

from exemplos.graficos.exemplo_optica import glass, studio
from pymtiger import Light3D, LiquidGlass, PointerGloss, Material3D, Mesh, Scene3D
from pymtiger.effect_pixels import paint
from pymtiger.native_ui import Window
from pymtiger.ui import Action, App, Page
from pymtiger.webgl import _geometry


class Optics(unittest.TestCase):
    u_shape = ((-2, -2), (2, -2), (2, 2), (1, 2),
               (1, -1), (-1, -1), (-1, 2), (-2, 2))
    tilted_u = dict(rotation=(45, 0, 90), scale=(1.2, .9, 1))

    def test_concave_face_keeps_notch_open_in_cpu_render(self):
        scene = Scene3D(yaw=0, pitch=0, distance=5, lights=[])
        options = dict(width=27, height=27, driver="cpu", bounces=0)
        sky = scene.render_pc(**options)
        scene.add(Mesh([(x, y, 0) for x, y in self.u_shape], [range(8)]))
        image = scene.render_pc(**options)

        def visible(x, y):
            offset = 4 * (27*y + x)
            return image[offset:offset+4] != sky[offset:offset+4]

        self.assertFalse(visible(13, 16))
        self.assertTrue(visible(4, 16))
        self.assertTrue(visible(22, 16))
        self.assertTrue(visible(13, 4))

    def _shadow_scene(self, *, split=False):
        scene = Scene3D(yaw=0, pitch=0, distance=13.5, lights=[])
        plane = [(-6, -6, 0), (6, -6, 0), (6, 6, 0), (-6, 6, 0)]
        if split:
            mesh = Mesh([plane[i] for i in (0, 1, 2, 0, 2, 3)], [(0, 1, 2), (3, 4, 5)])
        else:
            mesh = Mesh(plane, [range(4)])
        scene.add(mesh, color="#ffffff")
        options = dict(width=24, height=24, driver="cpu", bounces=0)
        ambient = scene.render_pc(**options)
        scene.lights.append(Light3D(position=(2, 0, 32), intensity=2048))
        lit = scene.render_pc(**options)
        self.assertGreater(min(lit[::4]), max(ambient[::4]))
        return scene, options, ambient, lit

    def _add_u(self, scene, sign, **transform):
        points = [(x, y, 0) for x, y in self.u_shape]
        scene.add(Mesh(points, [range(8)[::sign]]), position=(1, 0, 16), **transform)

    def _assert_u_shadow(self, scene, options, expected, **transform):
        for sign in (1, -1):
            with self.subTest(sign=sign):
                self._add_u(scene, sign, **transform)
                image = scene.render_pc(**options)
                scene.models.pop()
                self.assertEqual(image, bytes(expected))

    def test_concave_face_casts_u_shaped_shadow_on_cpu(self):
        scene, options, ambient, lit = self._shadow_scene()
        # Atrás da câmera, a meio caminho entre o plano e a luz, o U projeta
        # quatro pixels por unidade. As linhas RGBA começam na base da imagem.
        expected = bytearray(lit)
        for y in range(4, 20):
            for x in range(4, 20):
                if y < 8 or x < 8 or x >= 16:
                    offset = 4 * (24*y + x)
                    expected[offset:offset+4] = ambient[offset:offset+4]

        self._assert_u_shadow(scene, options, expected)

    def test_rotated_nonuniformly_scaled_concave_shadow_on_cpu(self):
        scene, options, ambient, lit = self._shadow_scene()
        expected = bytearray(lit)
        shadow = notch = 0
        for row in range(24):
            for col in range(24):
                # Da luz (2, 0, 32) ao centro do pixel (x, y, 0), o raio
                # cruza o plano inclinado X + Z = 17 na fração t.
                x, y = (col - 11.5)/2, (row - 11.5)/2
                t = 17 / (34 - x)
                # Inverta X = 1 - 0,9v/√2 e Y = 1,2u para testar o U local.
                u = t*y / 1.2
                v = (1 - (2 + t*(x - 2))) * sqrt(2) / .9
                if abs(u) > 2 or abs(v) > 2:
                    continue
                if abs(u) < 1 and v > -1:
                    notch += 1
                    continue
                shadow += 1
                offset = 4 * (24*row + col)
                expected[offset:offset+4] = ambient[offset:offset+4]

        self.assertEqual((shadow, notch), (122, 90))
        self._assert_u_shadow(scene, options, expected, **self.tilted_u)

    def _shadow_mask(self, image, ambient, lit):
        # No plano branco, separe sombra e luz pelo ponto médio entre as
        # referências da CPU, tolerando arredondamentos de cor do OpenGL.
        self.assertEqual(len(image), 24 * 24 * 4)
        threshold = (max(ambient[::4]) + min(lit[::4])) / 2
        return {divmod(i, 24) for i, red in enumerate(image[::4]) if red < threshold}

    @unittest.skipUnless(os.getenv("PYMTIGER_TEST_GL") == "1", "OpenGL 3.3")
    def test_lit_plane_has_no_gaps_on_shared_edge_opengl(self):
        for split in (False, True):
            with self.subTest(split=split):
                self._check_lit_plane(split)

    def _check_lit_plane(self, split):
        scene, options, ambient, lit = self._shadow_scene(split=split)
        options["driver"] = "opengl"
        # Sem o U, a diagonal do plano deve ficar iluminada mesmo quando
        # o shader dispensa os raios de sombra.
        for shadows in (False, True):
            with self.subTest(shadows=shadows):
                image = scene.render_pc(**options, shadows=shadows)
                self.assertEqual(self._shadow_mask(image, ambient, lit), set())

    def test_exact_duplicate_vertices_share_only_the_diagonal(self):
        scene, *_ = self._shadow_scene(split=True)
        self.assertEqual([row[15] for row in _geometry(scene)[2:]], [1, 2])

    def test_shared_edges_mark_both_triangles_only(self):
        scene = Scene3D(lights=[])
        points = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 1, 0)]
        # A aresta 1–2 é oposta ao primeiro vértice e ao último, respectivamente.
        mesh = Mesh(points, [(0, 1, 2), (2, 1, 3)])
        scene.add(mesh)
        scene.add(mesh, position=(2, 0, 0))
        self.assertEqual([row[15] for row in _geometry(scene)[2:]], [4, 2, 4, 2])

    def _assert_narrow_gap(self, driver):
        scene = Scene3D(yaw=0, pitch=0, distance=9, lights=[
            Light3D(position=(0, 0, 32), intensity=2048)])
        receiver = Mesh([(-12, -8, 0), (12, -8, 0), (0, 16, 0)], [(0, 1, 2)])
        scene.add(receiver, color="#ffffff")
        options = dict(width=9, height=9, driver=driver, bounces=0)
        lit = scene.render_pc(**options, shadows=False)

        # Em x=0, o raio fica fora de cada face por cerca de 2⁻²⁴ em
        # coordenadas baricêntricas, menos que a tolerância de 2⁻²³.
        h = 2**-21
        points = [(-h, -4, 0), (-h, 4, 0), (-8, 4, 0), (-8, -4, 0),
                  (h, -4, 0), (8, -4, 0), (8, 4, 0), (h, 4, 0)]
        panels = scene.add(Mesh(points, [range(4), range(4, 8)]), color="#000000")
        # Primeiro entre câmera e plano, depois entre câmera e luz.
        for z, shadows in ((4.5, False), (16, True)):
            with self.subTest(driver=driver, shadows=shadows):
                panels.position = (0, 0, z)
                image = scene.render_pc(**options, shadows=shadows)
                self.assertEqual(len(image), 9 * 9 * 4)
                self.assertEqual(image[4*4::9*4], lit[4*4::9*4])
                covered = [red for i, red in enumerate(image[::4]) if i % 9 != 4]
                self.assertLess(max(covered), min(lit[::4]))

    def test_narrow_gap_passes_camera_and_shadow_rays_cpu(self):
        self._assert_narrow_gap("cpu")

    @unittest.skipUnless(os.getenv("PYMTIGER_TEST_GL") == "1", "OpenGL 3.3")
    def test_narrow_gap_passes_camera_and_shadow_rays_opengl(self):
        self._assert_narrow_gap("opengl")

    @unittest.skipUnless(os.getenv("PYMTIGER_TEST_GL") == "1", "OpenGL 3.3")
    def test_rotated_nonuniformly_scaled_concave_shadow_opengl_matches_cpu(self):
        scene, options, ambient, lit = self._shadow_scene()
        for sign in (1, -1):
            with self.subTest(sign=sign):
                self._add_u(scene, sign, **self.tilted_u)
                try:
                    cpu = self._shadow_mask(scene.render_pc(**options), ambient, lit)
                    self.assertEqual(len(cpu), 122)
                    gl = scene.render_pc(**dict(options, driver="opengl"))
                    self.assertEqual(self._shadow_mask(gl, ambient, lit), cpu)
                finally:
                    scene.models.pop()

    def test_concave_face_area_and_winding_in_shared_geometry(self):
        for axis in range(3):
            u, v = (axis+1) % 3, (axis+2) % 3
            points = []
            for x, y in self.u_shape:
                point = [0, 0, 0]
                point[u], point[v] = x, y
                points.append(point)
            for sign in (1, -1):
                with self.subTest(axis=axis, sign=sign):
                    scene = Scene3D(lights=[])
                    scene.add(Mesh(points, [range(8)[::sign]]))
                    model, *triangles = _geometry(scene)
                    self.assertEqual(model[12:14], [0, 6])
                    area = 0
                    for row in triangles:
                        a, b, c = row[:3], row[4:7], row[8:11]
                        cross = (b[u]-a[u])*(c[v]-a[v]) - (b[v]-a[v])*(c[u]-a[u])
                        self.assertGreater(sign*cross, 0)
                        area += cross / 2
                    self.assertEqual(area, sign * (4*4 - 2*3))

    def test_lens(self):
        buffer = bytearray(b"".join(bytes([x, 0, 0, 255]) for x in range(21))*21)
        original = buffer[:]
        paint(buffer, (21, 21), (0, 0, 21, 21), 0, LiquidGlass(blur=0, strength=5))
        self.assertGreater(buffer[4*210], original[4*210])
        self.assertEqual(buffer[4*220], original[4*220])
        self.assertLess(buffer[4*230], original[4*230])
        svg = glass()
        ElementTree.fromstring(svg)
        self.assertIn("feDisplacementMap", svg)
        self.assertIn("pointermove", svg)

    def test_move(self):
        action = Action("Teste", lambda s, v: None, effects=PointerGloss())
        view = Window(App("Teste", Page("A", (), (action,))))

        def gloss():
            return next(c.args for c in view.frame.commands if c.operation == "effect")

        x, y, w, h = gloss()[:4]
        view.mouse_move(x+w*.25, y+h*.5)
        self.assertEqual(gloss()[-1].center, (.25, .5))
        self.assertTrue(view.mouse_move(x+w*.75, y+h*.5))
        self.assertEqual(gloss()[-1].center, (.75, .5))
        view.mouse_leave()
        self.assertEqual(gloss()[-1].center, (.5, .5))

    def test_mesh_and_lights(self):
        scene = studio()
        rows = _geometry(scene)
        self.assertTrue(all(len(row) == 16 for row in rows))
        self.assertEqual(len(rows), 4+2+24)
        self.assertEqual(rows[1][3], .77)
        self.assertEqual(rows[2][10], 1.48)
        scene.models[1].scale = (2, 1, 1)
        self.assertGreater(len(_geometry(scene)), len(rows))
        scene.title = "</script>"
        self.assertIn("&lt;/script&gt;", scene.html())

    def test_bounds(self):
        for make in (lambda: Light3D(intensity=-1), lambda: Material3D(ior=.5),
                     lambda: Material3D(roughness=1.1), lambda: LiquidGlass(strength=-1),
                     lambda: studio().html(bounces=9), lambda: PointerGloss(center=(0, 2))):
            with self.assertRaises(ValueError):
                make()
