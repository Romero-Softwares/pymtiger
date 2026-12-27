import os
import sys
import unittest
from unittest.mock import patch

from exemplos.graficos.exemplo_optica import studio
from pymtiger.software_window import region


class SoftwareTests(unittest.TestCase):
    def setUp(self):
        self.scene = studio()

    def render(self, driver="cpu", **options):
        return self.scene.render_pc(width=48, height=30, driver=driver, **options)

    def test_selection(self):
        with patch("pymtiger.pc._opengl", side_effect=RuntimeError("sem GL")) as gl:
            cpu = self.render()
            gl.assert_not_called()
            with self.assertWarnsRegex(RuntimeWarning, "sem GL"):
                self.assertEqual(cpu, self.render("auto"))
            with self.assertRaisesRegex(RuntimeError, "sem GL"):
                self.render("opengl")
            with self.assertRaises(ValueError):
                self.render("desconhecido")
            with self.assertRaises(ValueError):
                self.render("auto", bounces=9)
            self.assertEqual(gl.call_count, 2)

    def test_optics(self):
        from dataclasses import replace
        data = self.render()
        self.assertEqual(len(data), 48*30*4)
        self.assertEqual(set(data[3::4]), {255})
        self.assertNotEqual(data, self.render(shadows=False))
        self.assertNotEqual(data, self.render(bounces=0))
        self.assertNotEqual(data, self.render(phase=1))
        glass = self.scene.models[2]
        glass.material = replace(glass.material, ior=1.1)
        self.assertNotEqual(data, self.render())

    def test_partition_preserves_pixels_against_exhaustive_search(self):
        from pymtiger.optics import configuration
        from pymtiger.software import SoftwareRenderer

        # Dimensões ímpares incluem o raio central com a câmera alinhada.
        self.scene.yaw = self.scene.pitch = 0
        renderer = SoftwareRenderer(configuration(self.scene, 33, 21, 2, True, False))
        actual = renderer.render(33, 21)
        bounds = [(-1e15, 1e15)] * 3
        renderer.nodes = [(bounds, i+1, mat, triangles)
                          for i, (mat, _, triangles) in enumerate(renderer.meshes)]
        self.assertEqual(actual, renderer.render(33, 21))

    def test_shadow_uses_nearest_transmission_and_respects_light_distance(self):
        from pymtiger import Material3D, Mesh, Scene3D
        from pymtiger.optics import configuration
        from pymtiger.software import SoftwareRenderer

        scene = Scene3D()
        scene.add(Mesh.sphere(1), position=(0, 0, 6))
        scene.add(Mesh.sphere(1), position=(0, 0, 3),
                  material=Material3D(transmission=.75))
        origin, direction = (0, 0, 0), (0, 0, 1)
        for transmission in (.75, 0):
            scene.models[1].material = Material3D(transmission=transmission)
            renderer = SoftwareRenderer(configuration(scene, 1, 1, 1, True, False))
            self.assertIsNone(renderer.hit(origin, direction, 2, shadow=True))
            blocker = renderer.hit(origin, direction, 10, shadow=True)
            self.assertEqual(blocker[0][9], transmission)
            self.assertEqual(renderer.hit(origin, direction)[1:], (2, (0, 0, -1)))

    def test_preview_keeps_shadows_and_first_bounce(self):
        from pymtiger.optics import configuration
        from pymtiger.software import SoftwareRenderer

        def preview(bounces, shadows):
            cfg = configuration(self.scene, 48, 30, bounces, shadows, False)
            return b"".join(SoftwareRenderer(cfg).scanlines(48, 30, preview=True))

        frame = preview(3, True)
        self.assertEqual(frame, self.render(bounces=1, shadows=True))
        self.assertNotEqual(frame, preview(3, False))
        self.assertNotEqual(frame, preview(0, True))
        self.assertEqual(preview(0, False), self.render(bounces=0, shadows=False))

    def test_progressive_camera(self):
        with patch("pymtiger.native_ui.show_window") as show:
            self.scene.show_pc(width=96, height=60, driver="cpu")
        window = show.call_args.args[0]
        window.pointer(0, 0, None, True)
        window.mouse_move(12, 4)
        window.pointer(12, 4, None, False)
        self.assertTrue(window.refining)
        window._refine(0)
        self.assertTrue(window.pixels)
        window.wheel(-60)
        self.assertIsNone(window.lines)
        window.resume_at = 0
        with patch("pymtiger.software_window.monotonic", return_value=1):
            self.assertTrue(window.expire())
            self.assertEqual(window.frame.commands[0].args[2], 72)
            self.assertTrue(window.expire())
            self.assertFalse(window.expire())
        self.assertEqual(window.frame.commands[0].args[-1], window.renderer.render(96, 60))

    def test_native_preview_settles(self):
        from unittest.mock import Mock
        from pymtiger.native_gl import View
        from pymtiger.optics import configuration
        view = View(configuration(self.scene, 96, 60, 3, True, False), 96, 60)
        renderer = Mock()
        with patch("pymtiger.native_gl.monotonic", return_value=1):
            view.zoom(1)
            self.assertTrue(view.paint(renderer, Mock()))
            renderer.draw.assert_called_with(96, 60, 0., preview=True)
        with patch("pymtiger.native_gl.monotonic", return_value=2):
            self.assertFalse(view.paint(renderer, Mock()))
            renderer.draw.assert_called_with(96, 60, 0., preview=False)

    def test_window(self):
        with patch("pymtiger.native_ui.show_window") as show:
            self.scene.show_pc(width=48, height=30, driver="cpu")
        window = show.call_args.args[0]
        self.assertIn(b"data:image/png;base64,", window.svg)
        data = self.render()
        top_left = data[-48*4:][:4]
        self.assertEqual(region(window.frame, (0, 0, 1, 1), 1),
                         top_left[:3][::-1]+b"\xff")
        before = window.frame.commands
        window.pointer(0, 0, None, True)
        self.assertTrue(window.mouse_move(15, 5))
        window.pointer(15, 5, None, False)
        self.assertNotEqual(before, window.frame.commands)
        window.wheel(-60)
        self.assertLess(window.view.cfg["distance"], 6)
        window.key(" ")
        self.assertTrue(window.expire())
        window.key(" ")
        self.assertFalse(window.expire())

    @unittest.skipUnless(sys.platform == "win32", "GDI")
    def test_gdi_frame(self):
        from pymtiger.win32_ui import gdi, draw_region
        with patch("pymtiger.native_ui.show_window") as show:
            self.scene.show_pc(width=48, height=30, driver="cpu")
        dc = gdi.CreateCompatibleDC(None)
        try:
            draw_region(dc, show.call_args.args[0].frame, (0, 0, 48, 30))
        finally:
            gdi.DeleteDC(dc)

    @unittest.skipUnless(os.getenv("PYMTIGER_TEST_GL") == "1", "OpenGL 3.3")
    def test_opengl_parity(self):
        from functools import partialmethod
        from pymtiger.native_gl import Renderer

        cpu, gpu = self.render(), self.render("opengl")
        self.assertEqual(len(cpu), len(gpu))
        self.assertLess(sum(abs(a-b) for a, b in zip(cpu, gpu))/len(cpu), 2)
        with patch.object(Renderer, "draw", partialmethod(Renderer.draw, preview=True)):
            preview = self.render("opengl", bounces=3, shadows=True)
        self.assertEqual(preview, self.render("opengl", bounces=1, shadows=True))

