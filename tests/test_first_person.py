import unittest
from unittest.mock import patch

from exemplo_primeira_pessoa import Game, MAP
from pymtiger.first_person import Camera


class FirstPersonTests(unittest.TestCase):
    def test_clear_corridor_and_reflected_lights(self):
        game = Game()
        scene = game.svg.lower()
        self.assertNotIn(b"#6895ad", scene)
        self.assertNotIn(b"#192c47", scene)
        self.assertIn(b"#7895a8", scene)
        for y in (1.24, 1.5, 1.76):
            self.assertTrue(game.camera.free(3.35, y))

    def test_relative_mouse_and_escape(self):
        game = Game()
        self.assertTrue(game.capture_mouse)
        self.assertTrue(game.on_relative_move(80, -40))
        self.assertGreater(game.camera.angle, 0)
        self.assertGreater(game.camera.pitch, 0)
        self.assertFalse(game.on_relative_move(0, 0))
        game.set_control("w", True)
        game.key("Escape")
        self.assertEqual(game.window_command, "close")
        self.assertFalse(game.held)
        self.assertFalse(game.playing)

    @patch("pymtiger.game.monotonic", return_value=0.0)
    def test_continuous_controls(self, clock):
        for fps in (30, 60, 120):
            game = Game()
            game.set_control("w", True)
            game.set_control("w", True)
            for _ in range(fps):
                game.update(1 / fps)
            self.assertAlmostEqual(game.camera.x, 3.513, places=4)
            game.set_control("w", False)
            self.assertTrue(game.playing)
            for _ in range(fps // 2):
                game.update(1 / fps)
            self.assertTrue(3.62 < game.camera.x < 3.69)
            self.assertFalse(game.playing)
            game.set_control("right", True)
            game.update(.02)
            self.assertAlmostEqual(game.camera.angle, .048)
            game.release_controls()
            self.assertFalse(game.held)
            self.assertFalse(game.shimmer)

    def test_look_and_walk(self):
        game = Game()
        game.pointer(200, 200, None, True)
        game.mouse_move(240, 100)
        cam = game.camera
        self.assertGreater(cam.angle, 0)
        self.assertGreater(cam.pitch, 0)
        game.set_control("down", True)
        for _ in range(20):
            game.update(.05)
        self.assertLess(cam.pitch, 0)
        self.assertEqual((cam.x, cam.y), (1.5, 1.5))
        cam.angle = 0
        points = cam.projector(960, 600)([(2, 1, 0), (2, 2, 0), (2, 2, .1)])
        self.assertLess(points[0][1], 300)
        game.release_controls()
        game.set_control("w", True)
        game.update(.05)
        first = cam.x - 1.5
        game.update(.05)
        self.assertGreater(cam.x - 1.5, 2 * first)
        game.release_controls()
        self.assertEqual(game.velocity, (0, 0))

    def test_projection_clips_behind_camera(self):
        project = Camera(MAP, 1.5, 1.5).projector(960, 600)
        self.assertFalse(project([(1, 1, 0), (1, 2, 0), (1, 2, 1)]))
        points = project([(1, 1, 0), (3, 1, 0), (3, 2, 0), (1, 2, 0)])
        self.assertEqual(len(points), 4)
        self.assertTrue(all(y > 300 for x, y in points))

    def test_window_sunlight_and_reflection(self):
        scene = Game().svg.lower()
        for color in (b"#ffcc83", b"#bd9169", b"#916f61"):
            self.assertIn(color, scene)

    def test_depth_and_collision(self):
        camera = Camera(MAP, 1.5, 1.5)
        self.assertEqual(camera.ray(0), (4.5, (6, 1, True)))
        camera.move(10)
        self.assertTrue(5.6 < camera.x < 6)

    def test_drag_and_resize(self):
        game = Game()
        game.resize(480, 300)
        game.pointer(100, 100, None, True)
        self.assertTrue(game.mouse_move(340, 100))
        game.pointer(340, 100, None, False)
        self.assertFalse(game.mouse_move(400, 100))
        game.key("w")
        self.assertAlmostEqual(game.camera.y, 1.7)

    def test_reach_portal_and_reset(self):
        game = Game()
        for key in "w"*20 + "d"*10 + "w"*10 + "a"*10 + "w"*20:
            game.key(key)
        self.assertTrue(game.won)
        self.assertIn("Portal alcançado", game.svg.decode())
        game.key("r")
        self.assertFalse(game.won)
        self.assertEqual(game.camera.x, 1.5)
