import os
import sys
import unittest
from math import pi
from unittest.mock import Mock, patch

from exemplos.cenas.exemplo_primeira_pessoa import Game, MAP, MATERIALS, SILLS, WINDOW_MASKS, station_faces
from pymtiger.game import FrameMonitor
from pymtiger.game_gl import mesh_session
from pymtiger.native_gl import Renderer


PORTAL_ROUTE = (("w", 56), ("d", 28), ("w", 28), ("a", 28), ("w", 56))


class AuroraTests(unittest.TestCase):
    @unittest.skipUnless(os.getenv("PYMTIGER_TEST_GL") == "1", "OpenGL")
    def test_depth_prepass_preserves_aurora(self):
        camera = Game().camera

        def compare(renderer):
            for angle in (0, -pi / 2, -pi):
                camera.angle = angle
                options = dict(light=(camera.x, camera.y, .72, 3.2), pbr=True,
                               wall_grid=MAP, window_masks=WINDOW_MASKS, shadow_boxes=SILLS)
                expected = renderer.pixels(camera, **options)
                self.assertEqual(expected, renderer.pixels(camera, depth_prepass=True, **options))
                self.assertEqual(renderer.submitted, 2 * renderer.count)
                self.assertEqual(expected, renderer.pixels(camera, **options))

        mesh_session(station_faces(camera), (320, 200), compare, materials=MATERIALS)

    @unittest.skipUnless(os.getenv("PYMTIGER_TEST_GL") == "1", "OpenGL")
    def test_gpu_timer_on_live_scene(self):
        from tools.benchmark_aurora import Measurement, measure_renderer
        game = Game(pbr=True, render_scale=75)
        monitor = Measurement()

        def draw():
            with measure_renderer(game.renderer, monitor, gpu_time=True):
                for phase in (.2, .4):
                    monitor.gpu_ms = None
                    game.sun_phase = phase
                    game.refresh()
                    self.assertGreater(monitor.gpu_ms, 0)
            self.assertEqual(game.renderer.error(), 0)

        with patch.object(game, "run", draw):
            game.run_gl()

    def test_readback_reuses_storage_and_preserves_frames(self):
        renderer = Renderer.__new__(Renderer)
        renderer.error = Mock(return_value=0)
        def fill(x, y, width, height, fmt, kind, buf):
            buf.raw = (b"B" if fmt == 0x80E1 else b"R") * (width * height * 4)

        renderer.bind = Mock(return_value=fill)
        first = renderer.read(2, 1)
        storage = renderer._read_buffer
        self.assertEqual(renderer.read(2, 1, bgra=True), b"B" * 8)
        self.assertIs(renderer._read_buffer, storage)
        self.assertEqual(first, b"R" * 8)
        self.assertEqual(renderer.read(1, 1), b"R" * 4)
        renderer.bind.assert_called_once()

    def test_scene_cache(self):
        game = Game(pbr=True)
        renderer = Mock(size=(960, 600))
        renderer.pixels.return_value = b"pixels"
        game.renderer = renderer
        game.refresh()
        game.resize(720, 480)
        self.assertEqual(game.frame.commands[0].args[:4], (720, 480, 960, 600))
        renderer.pixels.assert_called_once()
        for count, (target, field, value) in enumerate((
                (game, "sun_phase", .4), (game.camera, "pitch", .1),
                (game, "bgra", True), (game, "reflections", False),
                (game, "pbr", False), (game, "lighting", False)), 2):
            setattr(target, field, value)
            game.refresh()
            self.assertEqual(renderer.pixels.call_count, count)

    @unittest.skipUnless(os.getenv("PYMTIGER_TEST_GL") == "1", "OpenGL")
    def test_scaled_session(self):
        game = Game(pbr=True, render_scale=75)
        with patch.object(game, "run"):
            game.run_gl()
        args = game.frame.commands[0].args
        self.assertEqual(args[:4], (960, 600, 720, 450))
        self.assertEqual(len(args[4]), 720 * 450 * 4)
        self.assertIsNone(game._scene_cache)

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
            frame.presentation_bitmap = {}
            pixels = bytes(range(16))
            frame.commands.append(Command("framebuffer", (2, 2, 2, 2, pixels, "BGRA")))
            # Exercita a fonte do HUD fora do recorte usado para conferir as cores.
            frame.text(50, 1, "HUD", "#ffffff", 12, "middle")
            timings = Mock()
            draw_region(dc, frame, (1, 1, 3, 3), 192, timings=timings)
            timings.assert_called_once()
            measured, scale, hud, copy = timings.call_args.args
            self.assertIs(measured, frame)
            self.assertGreaterEqual(min(scale, hud, copy), 0)
            gdi.GdiFlush()
            result = c.string_at(bits, 64)
            for offset, source in ((20, 8), (24, 12), (36, 0), (40, 4)):
                self.assertEqual(result[offset:offset+3], pixels[source:source+3])
            saved = frame.presentation_bitmap["bitmap"]
            fonts = saved.fonts.copy()
            self.assertEqual(len(fonts), 1)
            frame.commands[0] = Command("framebuffer", (2, 2, 2, 2, bytes(16), "BGRA"))
            draw_region(dc, frame, (1, 1, 3, 3), 192)
            self.assertIs(saved, frame.presentation_bitmap["bitmap"])
            self.assertEqual(saved.fonts, fonts)
            gdi.GdiFlush()
            self.assertEqual(c.string_at(bits, 64)[20:23], bytes(3))
            draw_region(dc, frame, (0, 0, 4, 4), 192)
            self.assertIsNot(saved, frame.presentation_bitmap["bitmap"])
        finally:
            gdi.SelectObject(dc, old)
            gdi.DeleteObject(bitmap)
            gdi.DeleteDC(dc)

    @unittest.skipUnless(os.getenv("PYMTIGER_TEST_GL") == "1", "OpenGL")
    def test_wall_occlusion(self):
        camera = Game().camera
        floor = [([(1, 1, 0), (2.9, 1, 0), (2.9, 2, 0), (1, 2, 0)], "#485b74")]
        clear = ("......",) * 3
        barrier = ("...#..",) * 3

        def compare(renderer):
            def render(grid, **options):
                return renderer.pixels(camera, wall_grid=grid, **options)

            plain = render(None, reflections=False)
            self.assertNotEqual(plain, render(clear))
            self.assertEqual(plain, render(barrier))
            for pbr in (False, True):
                options = dict(light=(4.5, 1.5, .72, 8), pbr=pbr, reflections=False)
                lit = render(clear, **options)
                shaded = render(barrier, **options)
                self.assertGreater(sum(lit), sum(shaded))
                self.assertEqual(lit, render(None, **options))
                options["light"] = (1.5, 1.5, .72, 8)
                self.assertEqual(render(clear, **options), render(barrier, **options))

        mesh_session(floor, (160, 100), compare, materials=MATERIALS)

    @unittest.skipUnless(os.getenv("PYMTIGER_TEST_GL") == "1", "OpenGL")
    def test_window_light(self):
        camera = Game().camera
        floor = [([(1, 1, 0), (5, 1, 0), (5, 2, 0), (1, 2, 0)], "#485b74")]

        def compare(renderer):
            for pbr in (False, True):
                options = dict(light=(1.5, 1.5, .72, 3.2), pbr=pbr,
                               wall_grid=MAP, reflections=False)
                base = renderer.pixels(camera, **options)
                sunny = renderer.pixels(camera, window_masks=WINDOW_MASKS, **options)
                self.assertGreater(sum(sunny), sum(base))
                self.assertEqual(base, renderer.pixels(camera, window_masks=(0, 31), **options))
                self.assertEqual(base, renderer.pixels(camera, **options))

        mesh_session(floor, (320, 200), compare, materials=MATERIALS)

    @unittest.skipUnless(os.getenv("PYMTIGER_TEST_GL") == "1", "OpenGL")
    def test_dynamic_window_wall(self):
        camera = Game().camera
        wall = [([(3, 1, 0), (3, 1, 1), (3, 2, 1), (3, 2, 0)], "#485b74")]

        def compare(renderer):
            for pbr in (False, True):
                def render(slope, masks=WINDOW_MASKS):
                    return renderer.pixels(camera, light=(3.5, 1.5, .72, 3.2),
                                           pbr=pbr, reflections=False, wall_grid=MAP,
                                           window_masks=masks, window_slope=slope)

                dark = render((.6, .6), (0, 0))
                sunny = render((.6, .6))
                self.assertGreater(sum(sunny), sum(dark))
                self.assertNotEqual(sunny, render((.6, 1.)))
                self.assertEqual(dark, render((-.6, .6)))
                self.assertEqual(sunny, render((.6, .6)))

        mesh_session(wall, (320, 200), compare, materials=MATERIALS)

    @unittest.skipUnless(os.getenv("PYMTIGER_TEST_GL") == "1", "OpenGL")
    def test_object_shadows(self):
        camera = Game().camera
        floor = [([(3, 1, 0), (4, 1, 0), (4, 2, 0), (3, 2, 0)], "#485b74")]

        def compare(renderer):
            for pbr in (False, True):
                def render(boxes=(), masks=(0, 0)):
                    # Fonte abaixo do piso para isolar a luz da janela.
                    height = -.72 if masks == WINDOW_MASKS else .72
                    return renderer.pixels(camera, light=(3.5, 1.05, height, 3.2),
                                           pbr=pbr, reflections=False, wall_grid=MAP,
                                           window_masks=masks, shadow_boxes=boxes)

                clear = render()
                self.assertGreater(sum(clear), sum(render(SILLS)))
                self.assertEqual(clear, render(SILLS[1:]))
                self.assertGreater(sum(render((), WINDOW_MASKS)), sum(render(SILLS, WINDOW_MASKS)))
                self.assertEqual(clear, render())
                with self.assertRaises(ValueError):
                    render(SILLS * 5)

        mesh_session(floor, (320, 200), compare, materials=MATERIALS)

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
            self.assertEqual(base[1::4], bgra[1::4])
            self.assertEqual(base[2::4], bgra[::4])
            self.assertEqual(base[3::4], bgra[3::4])
            self.assertEqual(base, renderer.pixels(camera))

        mesh_session(station_faces(camera), (320, 200), compare, materials=MATERIALS)

    @unittest.skipUnless(os.getenv("PYMTIGER_TEST_GL") == "1", "OpenGL")
    def test_resize_and_controls_in_one_session(self):
        game = Game(pbr=True)

        def check(renderer):
            game.renderer = renderer
            game.bgra = sys.platform == "win32"

            def pixels(width, height):
                self.assertIs(game.renderer, renderer)
                command = game.frame.commands[0]
                self.assertEqual(command.operation, "framebuffer")
                self.assertEqual(command.args[:4], (width, height, 960, 600))
                self.assertEqual(len(command.args[4]), 960 * 600 * 4)
                return command.args[4]

            game.refresh()
            initial = pixels(960, 600)
            game.resize(720, 480)
            self.assertEqual(initial, pixels(720, 480))
            self.assertTrue(game.on_relative_move(90, -12))
            game.set_control("w", True)
            self.assertNotEqual(initial, pixels(720, 480))
            game.release_controls()
            self.assertFalse(game.held)
            self.assertFalse(game.playing)
            game.resize(960, 600)
            game.key("r")
            self.assertEqual(initial, pixels(960, 600))
            game.key("Escape")
            self.assertEqual(game.window_command, "close")

        mesh_session(station_faces(game.camera), (960, 600), check, materials=MATERIALS)

    @unittest.skipUnless(os.getenv("PYMTIGER_TEST_GL") == "1", "OpenGL")
    @patch("pymtiger.game.monotonic", return_value=0.0)
    def test_portal_and_restart_in_one_session(self, clock):
        game = Game(pbr=True)

        def check(renderer):
            game.renderer = renderer
            game.bgra = sys.platform == "win32"

            def scene():
                first, *hud = game.frame.commands
                self.assertIs(game.renderer, renderer)
                self.assertEqual(first.operation, "framebuffer")
                labels = [c.args[2] for c in hud if c.operation == "text"]
                return first.args[4], labels

            game.refresh()
            initial = scene()
            self.assertIn("Encontre o portal dourado", initial[1])
            for key, ticks in PORTAL_ROUTE:
                game.set_control(key, True)
                for tick in range(ticks + 15):
                    if tick == ticks:
                        game.set_control(key, False)
                    if not game.playing:
                        break
                    clock.return_value += 1 / 30
                    game.refresh(reuse=True)
                    self.assertTrue(game.camera.free(game.camera.x, game.camera.y))
                self.assertFalse(game.playing)

            pixels, labels = scene()
            self.assertTrue(game.won)
            self.assertFalse(game.held)
            self.assertNotEqual(initial[0], pixels)
            self.assertTrue(any(label.startswith("Portal alcançado!") for label in labels))
            game.key("r")
            self.assertFalse(game.won)
            self.assertEqual(scene(), initial)

        mesh_session(station_faces(game.camera), (160, 100), check, materials=MATERIALS)

    @unittest.skipUnless(sys.platform == "win32" and os.getenv("PYMTIGER_TEST_GL") == "1", "WGL")
    @patch("pymtiger.game.monotonic", return_value=0.0)
    def test_win32_keyboard_and_focus(self, clock):
        import ctypes as c
        from ctypes import wintypes as w
        from pymtiger import win32_ui

        game = Game(pbr=True)
        send = c.WinDLL("user32").SendMessageW
        send.argtypes = (w.HWND, w.UINT, w.WPARAM, w.LPARAM)
        send.restype = c.c_ssize_t

        def exercise(hwnd, mode):
            def tick():
                clock.return_value += 1 / 30
                send(hwnd, 0x113, 4, 0)  # WM_TIMER

            start = game.camera.x, game.camera.y
            send(hwnd, 0x100, ord("W"), 1)
            tick()
            self.assertGreater(game.camera.x, start[0])
            send(hwnd, 8, 0, 0)  # WM_KILLFOCUS
            stopped = game.camera.x
            send(hwnd, 0x100, ord("W"), (1 << 30) | 1)
            send(hwnd, 0x102, ord("w"), 1)
            tick()
            self.assertEqual(game.camera.x, stopped)
            self.assertFalse(game.held)
            self.assertFalse(game.playing)
            self.assertEqual(game.velocity, (0, 0))
            send(hwnd, 0x102, ord("r"), 1)
            self.assertEqual((game.camera.x, game.camera.y), start)
            send(hwnd, 0x100, 0x27, 1)  # VK_RIGHT
            tick()
            self.assertGreater(game.camera.angle, 0)
            send(hwnd, 0x101, 0x27, 0xC0000001)
            self.assertFalse(game.held)
            send(hwnd, 0x102, ord("r"), 1)
            for key, ticks in PORTAL_ROUTE:
                vk = ord(key.upper())
                send(hwnd, 0x100, vk, 1)
                send(hwnd, 0x102, ord(key), 1)
                for _ in range(ticks):
                    tick()
                send(hwnd, 0x101, vk, 0xC0000001)
                for _ in range(15):
                    if not game.playing:
                        break
                    tick()
                self.assertFalse(game.playing)
            self.assertTrue(game.won)
            send(hwnd, 0x102, ord("r"), 1)
            self.assertFalse(game.won)
            self.assertEqual((game.camera.x, game.camera.y), start)
            with patch.object(win32_ui.user, "PostMessageW", wraps=win32_ui.user.PostMessageW) as post:
                send(hwnd, 0x100, 0x1B, 1)
                post.assert_any_call(hwnd, 0x112, win32_ui.SYSTEM_COMMANDS["close"], 0)

        def check(renderer):
            game.renderer = renderer
            game.bgra = True
            game.refresh()
            # A janela recebe mensagens reais sem tomar o foco do usuário.
            with patch.object(win32_ui.user, "ShowWindow", side_effect=exercise) as show, \
                    patch.object(win32_ui.user, "IsWindowVisible", return_value=True):
                win32_ui.show(game)
                show.assert_called_once()
            self.assertIs(game.renderer, renderer)

        mesh_session(station_faces(game.camera), (160, 100), check, materials=MATERIALS)

    @unittest.skipUnless(sys.platform == "win32" and os.getenv("PYMTIGER_TEST_GL") == "1", "WGL")
    def test_win32_mouse_capture_recovery(self):
        import ctypes as c
        from ctypes import wintypes as w
        from pymtiger import win32_ui

        game = Game(pbr=True)
        send = c.WinDLL("user32").SendMessageW
        send.argtypes = (w.HWND, w.UINT, w.WPARAM, w.LPARAM)
        send.restype = c.c_ssize_t
        position = Mock(return_value=True)
        clip = Mock(return_value=True)
        cursor = Mock()

        def read_pointer(ptr):
            x, y = position.call_args.args
            point = c.cast(ptr, c.POINTER(w.POINT)).contents
            point.x, point.y = x + 20, y
            return True

        def exercise(hwnd, mode):
            send(hwnd, 7, 0, 0)  # WM_SETFOCUS
            cursor.assert_called_with(None)
            initial = game.frame.commands[0].args[4]
            send(hwnd, 512, 0, 0)  # WM_MOUSEMOVE
            self.assertGreater(game.camera.angle, 0)
            self.assertNotEqual(initial, game.frame.commands[0].args[4])
            angle = game.camera.angle
            position.return_value = False
            send(hwnd, 0x113, 5, 0)
            clip.assert_called_with(None)
            self.assertIsNotNone(cursor.call_args.args[0])
            position.return_value = True
            send(hwnd, 0x113, 5, 0)
            self.assertEqual(game.camera.angle, angle)
            send(hwnd, 8, 0, 0)
            send(hwnd, 7, 0, 0)
            send(hwnd, 0x113, 5, 0)
            self.assertGreater(game.camera.angle, angle)
            with patch.object(win32_ui.user, "GetCursorPos", return_value=False):
                send(hwnd, 512, 0, 0)
            clip.assert_called_with(None)
            self.assertIsNotNone(cursor.call_args.args[0])
            send(hwnd, 8, 0, 0)
            send(hwnd, 7, 0, 0)
            cursor.assert_called_with(None)
            send(hwnd, 8, 0, 0)  # WM_KILLFOCUS
            clip.assert_called_with(None)
            send(hwnd, 0x100, 0x1B, 1)

        def check(renderer):
            game.renderer = renderer
            game.bgra = True
            game.refresh()
            with patch.multiple(win32_ui.user, ClipCursor=clip, SetCursor=cursor,
                                SetCursorPos=position, GetCursorPos=read_pointer,
                                ShowWindow=exercise, IsWindowVisible=lambda hwnd: True):
                win32_ui.show(game)

        mesh_session(station_faces(game.camera), (160, 100), check, materials=MATERIALS)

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
