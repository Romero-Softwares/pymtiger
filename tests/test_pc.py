import unittest
import sys
from unittest.mock import patch
from dataclasses import replace
import os

from exemplos.graficos.exemplo_optica import studio
from pymtiger.optics import configuration
from pymtiger.pc import show, View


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
