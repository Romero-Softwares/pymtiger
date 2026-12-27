import unittest
import sys
from unittest.mock import patch
from dataclasses import replace
import os

from exemplos.graficos.exemplo_optica import studio
from pymtiger.optics import configuration
from pymtiger.pc import show, View


class MeshGroupTests(unittest.TestCase):
    def test_shared_mesh_reuses_only_local_topology(self):
        from pymtiger import Mesh, Scene3D, optics

        mesh = Mesh.torus(segments=7, sides=5)
        scene = Scene3D()
        scene.add(mesh)
        scene.add(mesh, position=(4, 0, 0))
        with patch.object(optics, "_topology", wraps=optics._topology) as build:
            cfg = configuration(scene, 128, 80, 1, True, True)
            rows = cfg["rows"]
            start = cfg["models"] + cfg["lights"]
            second = start + rows[0][13]
            for axis in (0, 3, 12):
                self.assertAlmostEqual(rows[second][axis], rows[start][axis] + 4)
            rows[start][15] = -1
            fresh = configuration(scene, 128, 80, 1, True, True)["rows"]
            self.assertEqual(fresh[start][15], rows[second][15])
            build.assert_called_once_with(mesh)

    def test_bvh_layout_and_edges(self):
        from pymtiger import Mesh, Scene3D

        scene = Scene3D(distance=4)
        scene.add(Mesh.torus(segments=7, sides=5))
        with patch("pymtiger.optics._GROUP_SIZE", 10000):
            linear = configuration(scene, 128, 80, 1, True, True)
        offset = linear["models"] + linear["lights"]
        reference = linear["rows"][offset:]
        for stride in (2, 12, 23, 69):
            with self.subTest(stride=stride), patch("pymtiger.optics._GROUP_SIZE", stride):
                rows = configuration(scene, 128, 80, 1, True, True)["rows"][offset:]
                self.assertEqual(len(rows), len(reference))
                for row, original in zip(rows, reference):
                    self.assertEqual(row[15] & 7, original[15])
                    for k in (0, 4, 8):
                        self.assertEqual(row[k:k+3], original[k:k+3])

                def check(index, begin, count):
                    node = rows[index]
                    self.assertEqual(node[15] >> 3, count)
                    group = reference[begin:begin + stride * count]
                    for axis in range(3):
                        coords = [v for tri in group for v in tri[axis:12:4]]
                        self.assertEqual(node[4*axis+3], min(coords))
                        self.assertEqual(node[12+axis], max(coords))
                    if count > 1:
                        half = count // 2
                        check(index + 1, begin, half)
                        check(index + 2 * half, begin + half * stride, count - half)

                check(0, 0, (len(rows) + stride - 1) // stride)

    @unittest.skipUnless(os.getenv("PYMTIGER_TEST_GL") == "1", "OpenGL 3.3")
    def test_grouped_mesh_matches_linear_scan(self):
        from pymtiger import Mesh, Scene3D

        scene = Scene3D(distance=4)
        scene.add(Mesh([(-1, -1, -1), (1, -1, -1), (0, 1, -1)], [(0, 1, 2)]))
        scene.add(Mesh.torus(), rotation=(35, 10, 0))
        options = dict(width=128, height=80, driver="opengl")
        phases = (0., .45, 1.1)
        with patch("pymtiger.optics._GROUP_SIZE", 10000):
            expected = scene.render_frames_pc(phases, **options)
        # 864 triangles leave a single triangle in the last group of 863.
        for size in (12, 24, 37, 863):
            with self.subTest(size=size), patch("pymtiger.optics._GROUP_SIZE", size):
                cfg = configuration(scene, 128, 80, 1, True, True)
                self.assertEqual(cfg["rows"][1][15], size)
                self.assertEqual(scene.render_frames_pc(phases, **options), expected)


class FrameTimingTests(unittest.TestCase):
    def test_delay_includes_swap_and_compensates_for_late_wakeup(self):
        with patch("pymtiger.native_gl.monotonic", return_value=10.) as clock:
            view = View({"animate": True}, 1280, 800)
            renderer = unittest.mock.Mock()

            def swap():
                clock.return_value += .010

            view.paint(renderer, swap)
            self.assertAlmostEqual(view.frame_delay(), 1 / 60 - .010)
            clock.return_value = 10 + 1 / 60 + .002
            view.paint(renderer, swap)
            self.assertAlmostEqual(view.frame_delay(), 1 / 60 - .012)

    def test_slow_frame_and_resume(self):
        with patch("pymtiger.native_gl.monotonic", return_value=10.) as clock:
            view = View({"animate": True}, 1280, 800)
            clock.return_value += .030
            self.assertEqual(view.frame_delay(), 0.)
            clock.return_value = 20.
            view.paint(unittest.mock.Mock(), lambda: None)
            self.assertAlmostEqual(view.frame_delay(), 1 / 60)


class CanvasTests(unittest.TestCase):
    def test_native_effects(self):
        from exemplos.graficos.exemplo_efeitos import desenho
        from exemplos.graficos.exemplo_optica import glass_drawing
        from pymtiger.native_ui import CanvasWindow
        from pymtiger.effects import PointerGloss
        view = CanvasWindow(desenho(), "Teste")
        self.assertTrue(view.shimmer)
        self.assertFalse(any(cmd.operation == "group" for cmd in view.frame.commands))
        before = view.frame.commands
        view.effect_start -= .4
        self.assertTrue(view.expire())
        self.assertNotEqual(before, view.frame.commands)
        view = CanvasWindow(glass_drawing(), "Teste")
        view.mouse_move(202.5, 130)
        gloss = next(c.args[-1] for c in view.frame.commands if isinstance(c.args[-1], PointerGloss))
        self.assertEqual(gloss.center, (.25, .5))

    @unittest.skipUnless(sys.platform == "win32", "GDI")
    def test_gdi(self):
        from exemplos.graficos.exemplo_efeitos import desenho
        from exemplos.graficos.exemplo_optica import glass_drawing
        from pymtiger.native_ui import CanvasWindow
        from pymtiger.win32_ui import gdi, draw_region
        dc = gdi.CreateCompatibleDC(None)
        try:
            for drawing in (glass_drawing(), desenho()):
                view = CanvasWindow(drawing, "Teste")
                draw_region(dc, view.frame, (0, 0, view.width, view.height))
        finally:
            gdi.DeleteDC(dc)


class FrameBatchTests(unittest.TestCase):
    def check_frames(self, driver):
        scene = studio()
        phases = (0., 1.2, 0.)
        options = dict(width=48, height=30, driver=driver)
        expected = [scene.render_pc(phase=p, **options) for p in phases]
        self.assertNotEqual(expected[0], expected[1])
        with patch("pymtiger.pc.configuration", wraps=configuration) as setup:
            frames = scene.render_frames_pc(iter(phases), **options)
            setup.assert_called_once()
        self.assertEqual(frames, expected)
        received = []
        self.assertIsNone(scene.render_frames_pc(phases, on_frame=received.append, **options))
        self.assertEqual(received, expected)

    def test_stream_does_not_retry_consumer_errors(self):
        def fail(pixels):
            raise RuntimeError("consumer")

        def session(view, title, capture, phases, emit):
            emit(b"rgba")

        with patch("pymtiger.pc._opengl", session), patch("pymtiger.software.SoftwareRenderer") as cpu:
            with self.assertRaisesRegex(RuntimeError, "consumer"):
                studio().render_frames_pc([0], on_frame=fail)
            cpu.assert_not_called()

    def test_stream_empty_and_cpu_fallback(self):
        scene = studio()
        received = []
        with patch("pymtiger.pc._opengl", side_effect=RuntimeError("sem GL")) as gl:
            self.assertIsNone(scene.render_frames_pc([], on_frame=received.append))
            gl.assert_not_called()
            with self.assertWarnsRegex(RuntimeWarning, "sem GL"):
                scene.render_frames_pc([0], width=8, height=6, on_frame=received.append)
        self.assertEqual(received, [scene.render_pc(width=8, height=6, driver="cpu")])

    def test_cpu(self):
        self.check_frames("cpu")

    @unittest.skipUnless(os.getenv("PYMTIGER_TEST_GL") == "1", "OpenGL 3.3")
    def test_opengl(self):
        self.check_frames("opengl")

    def test_fallback_replays_generator(self):
        scene = studio()
        options = dict(width=32, height=20)
        phases = (0., .7)
        expected = scene.render_frames_pc(phases, driver="cpu", **options)
        with patch("pymtiger.pc._opengl", side_effect=RuntimeError("sem GL")) as gl:
            self.assertEqual(scene.render_frames_pc([], **options), [])
            gl.assert_not_called()
            with self.assertWarnsRegex(RuntimeWarning, "sem GL"):
                self.assertEqual(scene.render_frames_pc(iter(phases), **options), expected)
            gl.assert_called_once()
            with self.assertRaisesRegex(RuntimeError, "sem GL"):
                scene.render_frames_pc(phases, driver="opengl", **options)


class Controls(unittest.TestCase):
    def test_camera(self):
        cfg = configuration(studio(), 200, 120, 4, True, False)
        view = View(cfg, 200, 120)
        before = cfg["yaw"], cfg["distance"]
        view.drag = 10, 10
        view.move(30, 500)
        view.zoom(1)
        self.assertGreater(cfg["yaw"], before[0])
        self.assertLess(cfg["distance"], before[1])
        self.assertEqual(cfg["pitch"], 1.56)
        view.toggle()
        self.assertTrue(cfg["animate"])


@unittest.skipUnless(os.getenv("PYMTIGER_TEST_GL") == "1", "OpenGL 3.3")
class NativeGPU(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "win32", "WGL")
    def test_window(self):
        from pymtiger.wgl import user, gdi
        swap = gdi.SwapBuffers
        handles = []

        def present(dc):
            result = swap(dc)
            user.PostMessageW(handles[0], 0x10, 0, 0)
            return result

        with patch.object(user, "ShowWindow", side_effect=lambda hwnd, mode: handles.append(hwnd)), \
                patch.object(gdi, "SwapBuffers", side_effect=present) as frames:
            studio().show_pc(width=256, height=160, animate=True)
            frames.assert_called_once()

    @unittest.skipUnless(sys.platform == "win32", "GDI")
    def test_png_channels_and_orientation(self):
        from tools.galeria_pc import png
        from pymtiger.png import decode
        for bgr in (True, False):
            data = png(1, 2, bytes([0, 0, 255, 0, 255, 0, 0, 0]), bgr=bgr)
            self.assertEqual(decode(data), (1, 2, bytes([255, 0, 0, 0, 0, 255])))

    def test_optics(self):
        scene = studio()

        def pixels(shadows=True, bounces=4, phase=0):
            return show(scene, 176, 110, bounces, shadows, True, capture=True, phase=phase)

        base = pixels()
        self.assertGreater(len(set(base)), 100)
        self.assertNotEqual(base, pixels(False))
        self.assertNotEqual(base, pixels(bounces=0))
        self.assertNotEqual(base, pixels(phase=.9))
        glass = scene.models[2]
        glass.material = replace(glass.material, ior=1.1)
        self.assertNotEqual(base, pixels())
        scene.models.clear()
        scene.lights.clear()
        self.assertNotEqual(base, pixels())
