import unittest

from pymtiger.billiards import Ball, Table, WIDTH, HEIGHT, RADIUS, collide


class BilliardsTests(unittest.TestCase):
    def test_impact(self):
        a, b = Ball(0, 1, .5, 2, .3), Ball(1, 1.05, .5)
        collide(a, b)
        self.assertAlmostEqual(a.vx + b.vx, 2)
        self.assertAlmostEqual(b.vx, 1.96)
        self.assertEqual(a.vy, .3)
        self.assertAlmostEqual(b.x - a.x, 2 * RADIUS)

    def test_break(self):
        t = Table()
        self.assertTrue(t.shoot(4, 0))
        self.assertFalse(t.shoot(1, 0))
        for _ in range(60):
            t.advance(.25)
        self.assertFalse(t.moving)
        self.assertEqual(t.shots, 1)
        self.assertTrue(len(t.balls) < 7 or any(b.x > 2 for b in t.balls))

    def test_scratch(self):
        t = Table()
        t.balls = [Ball(0, .04, .04), Ball(1, WIDTH / 4, HEIGHT / 2)]
        t.shoot(-1, -1)
        t.advance(.1)
        self.assertEqual(t.fouls, 1)
        self.assertEqual(t.balls[0].number, 0)
        self.assertGreater(t.balls[0].x - t.balls[1].x, 2 * RADIUS)

    def test_win(self):
        t = Table()
        t.balls = [t.balls[0], Ball(1, WIDTH / 2, .08, 0, -1)]
        t.advance(.1)
        self.assertTrue(t.won)
        self.assertFalse(t.shoot(1, 0))

    def test_frame_rate(self):
        a, b = Table(), Table()
        for t, fps in [(a, 30), (b, 60)]:
            t.shoot(3, .1)
            for _ in range(fps):
                t.advance(1 / fps)
        self.assertEqual(a.balls, b.balls)

    def test_window(self):
        from exemplo_sinuca import Game
        game = Game()
        game.pointer(300, 300, None, True)
        game.pointer(150, 300, None, False)
        self.assertTrue(game.table.moving)
        game.key("p")
        self.assertTrue(game.paused)
        game.key("r")
        self.assertEqual(game.table.shots, 0)
