import unittest
import sys
from unittest.mock import patch
from dataclasses import replace
from importlib.util import find_spec

from exemplo_optica import studio
from pymtiger.optics import configuration
from pymtiger.pc import Renderer


class CanvasTests(unittest.TestCase):
    def test_native_effects(self):
        from exemplo_efeitos import desenho
        from exemplo_optica import glass_drawing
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
        from exemplo_efeitos import desenho
        from exemplo_optica import glass_drawing
        from pymtiger.native_ui import CanvasWindow
        from pymtiger.win32_ui import gdi, draw_region
        dc = gdi.CreateCompatibleDC(None)
        try:
            for drawing in (glass_drawing(), desenho()):
                view = CanvasWindow(drawing, "Teste")
                draw_region(dc, view.frame, (0, 0, view.width, view.height))
        finally:
            gdi.DeleteDC(dc)


@unittest.skipUnless(find_spec("glfw") and find_spec("moderngl"), "Requer o extra pc")
class NativeWindow(unittest.TestCase):
    def test_window(self):
        import glfw
        create = glfw.create_window

        def hidden(*args):
            glfw.window_hint(glfw.VISIBLE, glfw.FALSE)
            return create(*args)

        with patch.object(glfw, "create_window", hidden), patch.object(
                glfw, "window_should_close", side_effect=[False, True]):
            studio().show_pc(width=256, height=160, animate=True)


@unittest.skipUnless(find_spec("moderngl"), "Requer o extra pc")
class NativeGPU(unittest.TestCase):
    def test_optics(self):
        import moderngl
        ctx = moderngl.create_standalone_context()
        self.addCleanup(ctx.release)
        size = (176, 110)
        target = ctx.simple_framebuffer(size)
        self.addCleanup(target.release)
        target.use()
        scene = studio()

        def pixels(shadows=True, bounces=4, phase=0):
            renderer = Renderer(ctx, configuration(scene, *size, bounces, shadows, True))
            try:
                renderer.draw(*size, phase)
                self.assertEqual(ctx.error, "GL_NO_ERROR")
                return target.read()
            finally:
                renderer.close()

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
