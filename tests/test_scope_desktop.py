import csv
import tempfile
import unittest
from pathlib import Path

from exemplos.graficos.exemplo_motor import painel_motor


class DesktopTests(unittest.TestCase):
    def setUp(self):
        self.scope = painel_motor()

    def test_measure_and_move(self):
        s = self.scope
        s.action("A")
        s.jump(2000)
        s.action("B")
        s.action("fit")
        self.assertEqual(s.view[:2], (1500, 2000))
        s.step(1)
        self.assertEqual(s.view[:2], (1501, 2001))
        s.action("Home")
        self.assertEqual(s.view, s.full)

    def test_session_and_csv(self):
        s = self.scope
        s.select(2699, 2800)
        s.action("A")
        s.zoom(.5, 1)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "view.json"
            s.session(path)
            restored = painel_motor()
            restored.session(path, True)
            self.assertEqual(restored.view, s.view)
            self.assertEqual(restored.pins, s.pins)
            path = Path(folder) / "export.csv"
            restored.export(path)
            with path.open(encoding="utf-8-sig", newline="") as stream:
                rows = list(csv.reader(stream))
            self.assertEqual(len(rows), 103)
            self.assertEqual(sum(row[4] == "" for row in rows), 100)
            self.assertIn("Sem leitura", rows[2])

    def test_native_titlebar(self):
        window = self.scope.build()
        app = window.session.app
        self.assertTrue(app.custom_titlebar)
        self.assertIsNotNone(app.titlebar)
        window.titlebar = True
        window.resize(1040, 670)
        self.assertGreater(window.header, 0)
        self.assertTrue(all(y >= window.header for _, y, _, _ in window.buttons))
        for i, command in ((0, "minimize"), (1, "maximize"), (1, "restore"), (2, "close")):
            window.maximized = command == "restore"
            window.refresh()
            x, y, w, h = window.boxes["window", i]
            point = x + w//2, y + h//2
            window.mouse_move(*point)
            self.assertEqual(window.hover, ("window", i))
            window.pointer(*point, None, True)
            window.pointer(*point, None, False)
            self.assertEqual(window.window_command, command)

    def test_window_interactions(self):
        from pymtiger.native_ui import Window
        s = self.scope
        window = s.build()
        self.assertIsInstance(window, Window)
        window.resize(1040, 670)

        def move(index, y=40):
            window.mouse_move(round(s.x(index))+12, window.origin+y)

        def click(index, down, y=40):
            window.pointer(round(s.x(index))+12, window.origin+y, None, down)

        move(1500)
        self.assertLessEqual(abs(s.pos-1500), 3)
        before = s.pos
        window.key("Right", True)
        self.assertEqual(s.pos, before + 1)
        window.modifiers = lambda: (True, False)
        window.wheel(-60)
        self.assertNotEqual(s.view[2][0], s.full[2][0])
        self.assertEqual(s.view[:2], s.full[:2])
        window.key("Home")
        self.assertEqual(s.view, s.full)
        click(1200, True)
        move(1800, int(s.height-20))
        click(1800, False, int(s.height-20))
        self.assertNotEqual(s.view[2][0], s.full[2][0])
        self.assertEqual(s.view[2][1:], s.full[2][1:])
        self.assertAlmostEqual(s.view[1]-s.view[0], 600, delta=6)
        window.key("Ctrl+z")
        self.assertEqual(s.view, s.full)
        window.key("Ctrl+y")
        window.modifiers = lambda: (False, False)
        move(1500)
        window.wheel(-60)
        self.assertLess(s.view[1]-s.view[0], 500)
        window.modifiers = lambda: (False, True)
        click(1500, True)
        click(1400, False)
        window.modifiers = lambda: (False, False)
        self.assertGreater(s.view[0], 1350)
        s.action("Home")
        s.jump(1500)
        s.action("A")
        click(1500, True)
        click(1600, False)
        self.assertAlmostEqual(s.pins["A"], 1600, delta=1)
        s.jump(1500)
        s.action("A")
        s.action(2000)
        s.action("B")
        self.assertIn("500 ms", " ".join(s.info))
        s.action(2700)
        self.assertIn("Sem leitura", " ".join(s.info))
        window.key("m")
        window.key("X")
        window.key("Return")
        self.assertIn([2700, "X"], s.notes)
