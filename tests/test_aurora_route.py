import json
import unittest
from unittest.mock import patch

from exemplos.cenas.exemplo_primeira_pessoa import Game, MAP, _minimap_background
from pymtiger.drawing import Drawing
from tools.benchmark_aurora import Measurement, Run, measure_renderer, route


class AuroraRouteTests(unittest.TestCase):
    def test_cpu_time_excludes_warmup_and_resets_each_run(self):
        monitor = Measurement()
        with patch("tools.benchmark_aurora.process_time", side_effect=[5, 6, 8]):
            for now in (0, 10, 40, 70, 130):
                monitor.present(object(), now, True)
        self.assertEqual([run["cpu_ms_per_frame"] for run in monitor.results],
                         [500, 2000])

    def test_default_and_optional_frame_rate(self):
        from argparse import ArgumentParser
        from exemplos.cenas.exemplo_primeira_pessoa import add_render_lead_argument

        parser = ArgumentParser()
        add_render_lead_argument(parser)
        self.assertEqual(parser.parse_args([]).target_fps, 60)
        self.assertEqual(parser.parse_args(["--target-fps", "66"]).target_fps, 66)

    def test_readback_is_not_counted_twice_in_refresh(self):
        class Renderer:
            def pixels(self):
                return self.read(2, bgra=True)

            def read(self, width, *, bgra):
                return width, bgra

        renderer = Renderer()
        monitor = Measurement()
        monitor.gpu_ms = 9.25
        monitor.present(object(), 0, True)
        monitor.present(object(), 10, True)
        frame = object()
        with patch("tools.benchmark_aurora.perf_counter", side_effect=[11, 12, 15, 16]):
            with measure_renderer(renderer, monitor):
                self.assertEqual(renderer.pixels(), (2, True))
            self.assertEqual(renderer.pixels(), (2, True))
        monitor.timer_refresh(frame, 11, 18)
        monitor.gpu_ms = None
        monitor.pixels_time = monitor.read_time = 0
        monitor.before_paint(19)
        monitor.paint_stages(frame, .003, .002, .001)
        monitor.present(frame, 70, True)
        stats = monitor.results[0]
        self.assertEqual(stats["gdi_samples"], 1)
        self.assertEqual(stats["gdi_scale_ms"], 3)
        self.assertEqual(stats["hud_p95_ms"], 2)
        self.assertEqual(stats["bitblt_slow_ms"], 1)
        self.assertEqual(stats["update_to_present_slow_ms"], 59000)
        self.assertEqual(stats["gpu_samples"], 1)
        self.assertEqual(stats["gpu_render_p95_ms"], 9.25)
        self.assertEqual(stats["gpu_render_slow_ms"], 9.25)
        self.assertEqual(stats["render_submit_ms"], 2000)
        self.assertEqual(stats["readback_p95_ms"], 3000)
        self.assertEqual(stats["other_refresh_slow_ms"], 2000)

    def test_minimap_preserves_cells_and_moves_player(self):
        game = Game()
        for scale in (1, 1.2, .75):
            u = 11 * scale
            layer = _minimap_background(u)
            self.assertIs(layer, _minimap_background(u))
            cells = {}
            for cmd in layer[1:]:
                x, y, width, height, color = cmd.args[:5]
                self.assertEqual(height, u)
                for i in range(round(width / u)):
                    cells[round(x / u)-2+i, round(y / u)-2] = color
            expected = {(x, y): "#ffcf62" if tile == "G" else "#476079"
                        for y, row in enumerate(MAP) for x, tile in enumerate(row)
                        if tile != "."}
            self.assertEqual(cells, expected)
            self.assertLess(len(layer)-1, len(expected))
            first, second = Drawing(960, 600), Drawing(960, 600)
            game.minimap(first, scale)
            game.camera.x += .1
            game.minimap(second, scale)
            self.assertEqual(first.commands[:-2], second.commands[:-2])
            self.assertNotEqual(first.commands[-2:], second.commands[-2:])

    def test_route_tracks_solar_cycle(self):
        from math import pi
        game = Run(render_scale=75)
        game.renderer = object()
        game.frame_monitor.origin = 100
        for elapsed, phase in ((15, pi / 2), (45, 3 * pi / 2), (60, 0)):
            game.last_tick = 100 + elapsed - .25
            game.update(.25)
            self.assertAlmostEqual(game.sun_phase, phase)

    def test_progress_keeps_completed_run_before_next_run(self):
        messages = []
        monitor = Measurement(messages.append)
        for now in (0, 10, 25, 70):
            monitor.present(object(), now, True)
        self.assertIn("~180s restantes", messages[0])
        self.assertIn("~165s restantes", messages[1])
        self.assertEqual(json.loads(messages[-1].split(" | ")[1]), monitor.results[0])
        monitor.present(object(), 85, True)
        self.assertIn("Percurso 2/3", messages[-1])
        self.assertIn("~105s restantes", messages[-1])

    def test_timer_only_matches_presented_frame_within_interval(self):
        monitor = Measurement()
        monitor.present(object(), 0, True)
        monitor.present(object(), 10, True)
        monitor.timer_refresh(object(), 11, 12)
        monitor.before_paint(13)
        monitor.present(object(), 14, True)
        frame = object()
        monitor.timer_refresh(frame, 14.003, 14.012)
        monitor.before_paint(14.014)
        monitor.paint_stages(object(), .001, .001, .001)
        monitor.present(frame, 14.018, True)
        monitor.before_paint(15)
        monitor.present(frame, 16, True)
        monitor.present(object(), 70, True)
        result = monitor.results[0]
        self.assertNotIn("gdi_samples", result)
        self.assertEqual(result["timer_samples"], 1)
        self.assertAlmostEqual(result["timer_wait_ms"], 3)
        self.assertAlmostEqual(result["update_to_present_ms"], 15)
        self.assertAlmostEqual(result["update_to_present_p95_ms"], 15)
        self.assertAlmostEqual(result["paint_queue_ms"], 2)
        self.assertAlmostEqual(result["timer_refresh_p95_ms"], 9)
        self.assertEqual(result["slow_samples"], 0)
        self.assertNotIn("timer_refresh_slow_ms", result)
        monitor.present(object(), 130, True)
        self.assertEqual(monitor.results[1]["timer_samples"], 0)
        self.assertNotIn("paint_queue_ms", monitor.results[1])
        self.assertNotIn("matched_paint_p95_ms", monitor.results[1])
        self.assertNotIn("update_to_present_ms", monitor.results[1])

    def test_slow_stages_use_total_interval_and_include_p95_ties(self):
        monitor = Measurement()
        monitor.present(object(), 0, True)
        monitor.present(object(), 10, True)
        now = 10
        for duration in [2] * 27 + [3, 3]:
            frame = object()
            monitor.timer_refresh(frame, now + .25, now + duration - .5)
            monitor.before_paint(now + duration - .25)
            now += duration
            monitor.present(frame, now, True)
        result = monitor.results[0]
        self.assertEqual(result["timer_samples"], 29)
        self.assertEqual(result["slow_samples"], 2)
        self.assertEqual(result["p95"], 3000)
        self.assertEqual(result["timer_refresh_slow_ms"], 2250)
        self.assertEqual(result["timer_refresh_p95_ms"], 2250)
        self.assertLess(result["timer_refresh_ms"], 2250)
        self.assertEqual(result["matched_paint_slow_ms"], 250)

    def test_paint_timing_excludes_duplicates_and_resets_per_run(self):
        monitor = Measurement()
        frame = object()
        monitor.present(object(), 0, True)
        monitor.present(frame, 10, True)
        monitor.before_paint(11)
        monitor.present(frame, 12, True)
        for now, duration in ((70, .004), (130, .008)):
            monitor.before_paint(now - duration)
            monitor.present(object(), now, True)
            result = monitor.results[-1]
            self.assertEqual(result["paint_samples"], 1)
            self.assertAlmostEqual(result["paint_ms"], duration * 1000)
            self.assertAlmostEqual(result["between_paints_ms"], (60 - duration) * 1000)

    def test_reset_during_motion_and_escape(self):
        game = Game(pbr=True, stats=True)
        game.set_control("w", True)
        game.update(.05)
        self.assertGreater(game.camera.x, 1.5)
        game.on_pointer(30, 30, True)
        self.assertTrue(game.on_move(90, 50))
        game.on_key("R", False)
        self.assertEqual((game.camera.x, game.camera.y), (1.5, 1.5))
        self.assertFalse(game.on_move(130, 70))
        self.assertFalse(game.held)
        self.assertEqual(game.velocity, (0, 0))
        game.set_control("d", True)
        game.on_key("Escape", False)
        self.assertEqual(game.window_command, "close")
        self.assertFalse(game.playing)
        self.assertFalse(game.held)

    def test_measurement_excludes_warmup_and_duplicate_frames(self):
        monitor = Measurement()
        monitor.present(object(), 0, True)
        for i in range(18001):
            frame = object()
            now = 10 + i / 100
            monitor.present(frame, now, True)
            monitor.present(frame, now + .005, True)
        self.assertEqual(len(monitor.results), 3)
        for result in monitor.results:
            self.assertEqual(result["intervals"], 6000)
            self.assertAlmostEqual(result["fps"], 100)
            self.assertTrue(result["target_60"])

    def test_benchmark_stays_inside_corridor(self):
        game = Run()
        self.assertEqual((game.width, game.height), (1280, 720))
        for i in range(1201):
            route(game.camera, i / 120)
            self.assertTrue(game.camera.free(game.camera.x, game.camera.y))
        self.assertAlmostEqual(game.camera.x, 1.5)
        game.release_controls()
        self.assertEqual(game.focus_losses, 1)
        self.assertTrue(game.playing)

    @patch("pymtiger.game.monotonic", return_value=0.0)
    def test_portal_at_30_and_120_fps(self, clock):
        routes = []
        for fps in (30, 120):
            game = Game()
            cam = game.camera
            route = []
            for key, ticks, x, y in (
                ("w", 56, 5.5, 1.5), ("d", 28, 5.5, 3.5),
                ("w", 28, 7.5, 3.5), ("a", 28, 7.5, 1.5),
                ("w", 56, 10.6, 1.5),
            ):
                game.set_control(key, True)
                for frame in range(ticks * (fps // 30) + fps // 2):
                    if frame == ticks * (fps // 30):
                        game.set_control(key, False)
                    game.update(1 / fps)
                    self.assertTrue(cam.free(cam.x, cam.y))
                self.assertAlmostEqual(cam.x, x, delta=.13)
                self.assertAlmostEqual(cam.y, y, delta=.13)
                route.extend((cam.x, cam.y))
            self.assertTrue(game.won)
            self.assertFalse(game.playing)
            self.assertFalse(game.held)
            routes.append(route)
        for slow, fast in zip(*routes):
            self.assertAlmostEqual(slow, fast, delta=.075)

    @patch("pymtiger.game.monotonic", return_value=0.0)
    def test_wall_and_focus_loss_during_drag(self, clock):
        game = Game()
        game.set_control("w", True)
        for _ in range(90):
            game.update(1 / 30)
        self.assertTrue(5.7 < game.camera.x < 5.82)
        before = vars(game.camera).copy()
        game.on_pointer(30, 30, True)
        game.release_controls()
        game.update(.05)
        self.assertFalse(game.on_move(90, 90))
        self.assertEqual(before, vars(game.camera))
        self.assertIsNone(game.last_tick)
        self.assertFalse(game.playing)
