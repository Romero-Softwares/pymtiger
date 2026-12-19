import os
import unittest
from math import pi
from unittest.mock import Mock

from exemplo_primeira_pessoa import Game, MAP, station_faces
from pymtiger.game_gl import mesh_session


class AuroraTests(unittest.TestCase):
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
