import os
import sys
import unittest
from math import pi
from unittest.mock import Mock

from exemplo_primeira_pessoa import Game, MAP, MATERIALS, station_faces
from pymtiger.game import FrameMonitor
from pymtiger.game_gl import mesh_session


class AuroraTests(unittest.TestCase):
    def test_monitor(self):
        monitor = FrameMonitor(2)
        frame = object()
        monitor.present(frame, 0, True)
        monitor.present(frame, .005, True)
        self.assertEqual(monitor.summary(), {})
        monitor.present(object(), .01, True)
        monitor.present(object(), 1, False)
        monitor.present(object(), 5, True)
        monitor.present(object(), 5.03, True)
        stats = monitor.summary()
        self.assertAlmostEqual(stats["fps"], 50)
        self.assertAlmostEqual(stats["p50"], 10)
        self.assertAlmostEqual(stats["p95"], 30)
        self.assertAlmostEqual(stats["p99"], 30)
        monitor.present(object(), 5.05, True)
        self.assertAlmostEqual(monitor.summary()["p50"], 20)

    @unittest.skipUnless(sys.platform == "win32", "GDI")
    def test_bgra_crop_and_scale(self):
        import ctypes as c
        from pymtiger.drawing import Command, Drawing
        from pymtiger.win32_ui import I, P, gdi, draw_region
        dc = gdi.CreateCompatibleDC(None)
        bits = P()
        header = (I * 10)(40, 4, -4, (32 << 16) | 1)
        bitmap = gdi.CreateDIBSection(dc, header, 0, c.byref(bits), None, 0)
        old = gdi.SelectObject(dc, bitmap)
        try:
            frame = Drawing(2, 2)
            pixels = bytes(range(16))
            frame.commands.append(Command("framebuffer", (2, 2, 2, 2, pixels, "BGRA")))
            draw_region(dc, frame, (1, 1, 3, 3), 192)
            gdi.GdiFlush()
            result = c.string_at(bits, 64)
            for offset, source in ((20, 8), (24, 12), (36, 0), (40, 4)):
                self.assertEqual(result[offset:offset+3], pixels[source:source+3])
        finally:
            gdi.SelectObject(dc, old)
            gdi.DeleteObject(bitmap)
            gdi.DeleteDC(dc)

    @unittest.skipUnless(os.getenv("PYMTIGER_TEST_GL") == "1", "OpenGL")
    def test_lighting(self):
        camera = Game().camera

        def compare(renderer):
            light = (1.5, 1.5, .72, 3.2)
            base = renderer.pixels(camera)
            self.assertNotEqual(base, renderer.pixels(camera, reflections=False))
            diffuse = renderer.pixels(camera, light=light)
            pbr = renderer.pixels(camera, light=light, pbr=True)
            self.assertNotEqual(base, diffuse)
            self.assertNotEqual(diffuse, pbr)
            self.assertNotEqual(pbr, renderer.pixels(camera, light=(3, 1.5, .72, 3.2), pbr=True))
            bgra = renderer.pixels(camera, bgra=True)
            self.assertEqual(base[::4], bgra[2::4])
            self.assertEqual(base[2::4], bgra[::4])
            self.assertEqual(base, renderer.pixels(camera))

        mesh_session(station_faces(camera), (320, 200), compare, materials=MATERIALS)

    def test_mesh_boundaries(self):
        cam = Game().camera
        faces = list(station_faces(cam))
        walls = {frozenset(points) for points, color in faces if color == "#101b29"}
        expected = set()
        for y, row in enumerate(MAP):
            for x, cell in enumerate(row):
                if cell != ".":
                    continue
                for dx, dy in ((1,0), (-1,0), (0,1), (0,-1)):
                    if cam.tile(x+dx, y+dy) != ".":
                        expected.add(frozenset((x+(dx>0)+abs(dy)*u, y+(dy>0)+abs(dx)*u, z)
                                               for z in (0,1) for u in (0,1)))
        self.assertEqual(walls, expected)

    def test_fallback(self):
        game = Game()
        game.renderer = Mock()
        game.renderer.pixels.side_effect = RuntimeError("driver")
        with self.assertWarns(RuntimeWarning):
            game.refresh()
        self.assertIsNone(game.renderer)
        self.assertTrue(any(c.operation == "polygon" for c in game.frame.commands))

    @unittest.skipUnless(os.getenv("PYMTIGER_TEST_GL") == "1", "OpenGL")
    def test_session(self):
        game = Game()
        w, h = 960, 600

        def check(renderer):
            game.renderer = renderer
            poses = (
                (1.5, 1.5, 0, (6, 1.33, .046), "70e0e6"),
                (3.5, 1.5, pi/2, (3.33, 4, .046), "70e0e6"),
                (11.5, 2.5, -pi/2, (11.4, 2, .53), "693823"),
            )
            for x, y, angle, marker, color in poses:
                cam = game.camera
                cam.x, cam.y, cam.angle = x, y, angle
                game.refresh()
                first, *hud = game.frame.commands
                self.assertEqual(first.operation, "framebuffer")
                self.assertTrue(any(c.operation == "text" for c in hud))
                data = first.args[-1]
                self.assertEqual(len(data), w*h*4)
                # Localiza a faixa do rodapé e o portal pela projeção vetorial.
                (u, v), = cam.projector(w,h)([marker])
                index = 4*((h-1-int(v))*w+int(u))
                self.assertEqual(data[index:index+3], bytes.fromhex(color), marker)

        mesh_session(station_faces(game.camera), (w,h), check)
