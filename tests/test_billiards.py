import unittest
from math import cos, hypot, sin

from pymtiger.billiards import Ball, Table, WIDTH, HEIGHT, RADIUS, STEP, collide


class BilliardsTests(unittest.TestCase):
    def test_impact(self):
        a, b = Ball(0, 1, .5, 2, .3), Ball(1, 1.05, .5)
        collide(a, b)
        self.assertAlmostEqual(a.vx + b.vx, 2)
        self.assertAlmostEqual(b.vx, 1.96)
        self.assertEqual(a.vy, .3)
        self.assertAlmostEqual(b.x - a.x, 2 * RADIUS)

    def test_diagonal_impact_preserves_tangent_and_restitution(self):
        angle = .6
        nx, ny = cos(angle), sin(angle)
        tx, ty = -ny, nx
        a = Ball(0, 1, .5, 2*nx + 3*tx, 2*ny + 3*ty)
        b = Ball(1, 1 + 1.5*RADIUS*nx, .5 + 1.5*RADIUS*ny)

        collide(a, b)

        tangent_a = a.vx*tx + a.vy*ty
        tangent_b = b.vx*tx + b.vy*ty
        relative_normal = (b.vx-a.vx)*nx + (b.vy-a.vy)*ny
        self.assertAlmostEqual(tangent_a, 3)
        self.assertAlmostEqual(tangent_b, 0)
        self.assertAlmostEqual(relative_normal, 1.92)
        self.assertAlmostEqual(hypot(b.x-a.x, b.y-a.y), 2*RADIUS)

    def test_break(self):
        t = Table()
        self.assertTrue(t.shoot(4, 0))
        self.assertFalse(t.shoot(1, 0))
        for _ in range(60):
            t.advance(.25)
        self.assertFalse(t.moving)
        self.assertEqual(t.shots, 1)
        self.assertTrue(len(t.balls) < 7 or any(b.x > 2 for b in t.balls))

    def test_shoot_rejects_invalid_input_without_mutating_the_game(self):
        table = Table()
        before = (
            tuple((ball.number, ball.x, ball.y, ball.vx, ball.vy)
                  for ball in table.balls),
            table.shots,
            table.fouls,
            table._remaining,
        )

        for vx, vy in ((True, 1), (1, False), ("fast", 0), (0, "fast"),
                       (float("nan"), 0), (0, float("inf")), (0, 0)):
            with self.subTest(vx=vx, vy=vy):
                self.assertFalse(table.shoot(vx, vy))
                after = (
                    tuple((ball.number, ball.x, ball.y, ball.vx, ball.vy)
                          for ball in table.balls),
                    table.shots,
                    table.fouls,
                    table._remaining,
                )
                self.assertEqual(after, before)

    def test_shot_speed_cap_preserves_direction(self):
        exact = Table()
        capped = Table()

        self.assertTrue(exact.shoot(3, 4))
        self.assertTrue(capped.shoot(6, 8))

        exact_speed = hypot(exact.balls[0].vx, exact.balls[0].vy)
        capped_speed = hypot(capped.balls[0].vx, capped.balls[0].vy)
        self.assertAlmostEqual(exact_speed, 5)
        self.assertAlmostEqual(capped_speed, 5)
        self.assertAlmostEqual(capped.balls[0].vx / capped.balls[0].vy, 6 / 8)

    def test_scratch(self):
        t = Table()
        t.balls = [Ball(0, .04, .04), Ball(1, WIDTH / 4, HEIGHT / 2)]
        t.shoot(-1, -1)
        t.advance(.1)
        self.assertEqual(t.fouls, 1)
        self.assertEqual(t.balls[0].number, 0)
        self.assertGreater(t.balls[0].x - t.balls[1].x, 2 * RADIUS)

    def test_cushion_rebound_keeps_ball_inside_table(self):
        cases = (
            (WIDTH - RADIUS - .001, HEIGHT/2, 2, 0, "x", -1),
            (RADIUS + .001, HEIGHT/2, -2, 0, "x", 1),
            (WIDTH/4, HEIGHT - RADIUS - .001, 0, 2, "y", -1),
            (WIDTH/4, RADIUS + .001, 0, -2, "y", 1),
        )
        for x, y, vx, vy, axis, direction in cases:
            with self.subTest(x=x, y=y, vx=vx, vy=vy):
                table = Table()
                ball = Ball(0, x, y, vx, vy)
                table.balls = [ball]
                table.advance(.02)

                position = ball.x if axis == "x" else ball.y
                velocity = ball.vx if axis == "x" else ball.vy
                limit = WIDTH if axis == "x" else HEIGHT
                self.assertGreaterEqual(position, RADIUS)
                self.assertLessEqual(position, limit - RADIUS)
                self.assertEqual(1 if velocity > 0 else -1, direction)

    def test_fast_head_on_collision_does_not_tunnel_between_steps(self):
        table = Table()
        first = Ball(0, WIDTH/3, HEIGHT/2, 5, 0)
        second = Ball(1, WIDTH/3 + 2*RADIUS + .004, HEIGHT/2, -5, 0)
        table.balls = [first, second]

        table.advance(.02)

        self.assertGreaterEqual(second.x-first.x, 2*RADIUS)
        self.assertLess(first.vx, 0)
        self.assertGreater(second.vx, 0)

    def test_multiball_run_is_repeatable_across_render_rates(self):
        states = []
        for fps in (30, 60, 120):
            table = Table()
            table.shoot(4.8, .3)
            for _ in range(2*fps):
                table.advance(1/fps)
            states.append((table.balls, table.shots, table.fouls, table.moving))

        self.assertEqual(states[0], states[1])
        self.assertEqual(states[1], states[2])

    def test_long_pause_catchup_is_capped_at_250ms(self):
        paused, capped = Table(), Table()
        for table in (paused, capped):
            table.shoot(4, .2)

        paused.advance(2.0)
        capped.advance(.25)

        self.assertEqual(paused.balls, capped.balls)
        self.assertEqual(paused._remaining, capped._remaining)

    def test_invalid_elapsed_time_does_not_advance_state(self):
        table = Table()
        table.shoot(3, .2)
        table.advance(.007)
        before = (
            tuple((ball.number, ball.x, ball.y, ball.vx, ball.vy)
                  for ball in table.balls),
            table.shots,
            table.fouls,
            table._remaining,
        )

        for seconds in (float("nan"), float("inf"), -0.01, True, "1"):
            with self.subTest(seconds=seconds):
                with self.assertRaises(ValueError):
                    table.advance(seconds)
                after = (
                    tuple((ball.number, ball.x, ball.y, ball.vx, ball.vy)
                          for ball in table.balls),
                    table.shots,
                    table.fouls,
                    table._remaining,
                )
                self.assertEqual(after, before)

    def test_win(self):
        t = Table()
        t.balls = [t.balls[0], Ball(1, WIDTH / 2, .08, 0, -1)]
        t.advance(.1)
        self.assertTrue(t.won)
        self.assertFalse(t.shoot(1, 0))

    def test_frame_rate(self):
        tables = [Table() for _ in (30, 60, 120)]
        for t, fps in zip(tables, (30, 60, 120)):
            t.shoot(3, .1)
            for _ in range(fps):
                t.advance(1 / fps)
        self.assertEqual(tables[0].balls, tables[1].balls)
        self.assertEqual(tables[1].balls, tables[2].balls)

    def test_fixed_step_is_independent_of_time_fragmentation(self):
        whole, fragmented = Table(), Table()
        for table in (whole, fragmented):
            table.shoot(2, .3)

        whole.advance(.1)
        for _ in range(100):
            fragmented.advance(.001)

        self.assertEqual(whole.balls, fragmented.balls)
        self.assertAlmostEqual(whole._remaining, fragmented._remaining)

    def test_idle_time_does_not_advance_after_a_new_shot(self):
        table = Table()
        initial_x = table.balls[0].x

        table.advance(STEP/2)
        self.assertEqual(table._remaining, 0)
        self.assertTrue(table.shoot(3, 0))
        table.advance(STEP/2)
        self.assertEqual(table.balls[0].x, initial_x)
        table.advance(STEP/2)
        self.assertGreater(table.balls[0].x, initial_x)

    def test_ball_rejects_invalid_identity_and_non_finite_state(self):
        for number in (-1, True, 1.5):
            with self.subTest(number=number):
                with self.assertRaises(ValueError):
                    Ball(number, 0, 0)
        for value in (float("nan"), float("inf"), "1", True):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    Ball(0, value, 0)

    def test_window(self):
        from exemplos.cenas.exemplo_sinuca import Game
        game = Game()
        game.pointer(300, 300, None, True)
        game.pointer(150, 300, None, False)
        self.assertTrue(game.table.moving)
        game.key("p")
        self.assertTrue(game.paused)
        game.key("r")
        self.assertEqual(game.table.shots, 0)
