import unittest
from unittest.mock import patch

from exemplos.cenas.exemplo_sinuca import Game


class GameWindowTests(unittest.TestCase):
    @patch("pymtiger.game.monotonic")
    def test_shot_pause_resume_reset(self, clock):
        clock.return_value = 0
        game = Game()
        cue = game.table.balls[0]
        start = cue.x
        game.pointer(300, 330, None, True)
        self.assertTrue(game.mouse_move(220, 330))
        self.assertIn("Força 40%", game.svg.decode())
        game.pointer(220, 330, None, False)
        self.assertEqual(game.table.shots, 1)
        clock.return_value = .05
        self.assertTrue(game.expire())
        self.assertGreater(cue.x, start)
        game.key("P")
        paused = cue.x
        clock.return_value = 10
        self.assertFalse(game.expire())
        game.key("p")
        clock.return_value = 10.02
        game.expire()
        self.assertTrue(paused < cue.x < paused + .05)
        game.key("r")
        self.assertEqual(game.table.shots, 0)
        self.assertFalse(game.playing)

    def test_resize_and_cancel(self):
        game = Game()
        game.pointer(300, 300, None, True)
        game.resize(500, 315)
        game.pointer(200, 300, None, False)
        self.assertEqual(game.table.shots, 0)
        game.pointer(150, 150, None, True)
        game.pointer(110, 150, None, False)
        self.assertEqual(game.table.balls[0].vx, 2)
