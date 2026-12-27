import re
import unittest
from base64 import b64encode
from hashlib import sha256
from unittest.mock import Mock, call

from exemplos.mobile.galeria import app
from pymtiger import Mesh, Scene3D, Slides
from pymtiger.mobile.android_ui import capture, render, submit
from pymtiger.native_ui import Window
from pymtiger.ui import (App, Button, Column, DataTable, Field, Page, SceneView, SlidesView,
                         Tabs)
from pymtiger.web import render as html, script_policy


class GalleryTests(unittest.TestCase):
    def setUp(self):
        self.session = app.session()
        self.view = Mock()
        self.view.contentWidth.return_value = 320

    def test_tabs_keep_drafts_and_menu_submits_hidden_values(self):
        s, v = self.session, self.view
        render(s, v)
        v.beginNavigation.assert_called_once_with(False, "Páginas")
        v.beginMenu.assert_called_once_with("Arquivo")
        v.tab.assert_any_call("Ficha", "tab1_0", True, True)
        v.value.return_value = "Outro estudo"
        submit(s, v, "tab1_1")
        render(s, v)
        v.picture.assert_called_once()
        self.assertEqual(v.picture.call_args.args[1:3], (3, 2))
        self.assertEqual(len(v.picture.call_args.args[3]), 24)
        capture(s, v)
        submit(s, v, "m0_0")
        self.assertEqual(v.value.call_args_list, [call("nome")])
        self.assertEqual(s.state["nome"], "Outro estudo")
        self.assertEqual(s.state["painel"], "Paleta")
        self.assertEqual(app.session().values["painel"], "Ficha")

    def test_android_style_and_vectors(self):
        s, v = self.session, self.view
        render(s, v)
        control = v.button.return_value
        self.assertTrue(control.style.called)
        self.assertTrue(control.icon.called)
        control.depth.assert_called_once_with(5)
        self.assertEqual(control.gradient.call_count, 2)
        self.assertIn("data-deck=", v.vector.call_args.args[3])
        self.assertTrue(v.vector.call_args.args[4])
        submit(s, v, "p1")
        render(s, v)
        self.assertIn("<polygon", v.vector.call_args.args[3])
        self.assertEqual(v.vector.call_args.args[4:], (True, True))
        v.pageTransition.assert_called_with(1, app.page_ms)
        document = v.vector.call_args.args[3]
        self.assertIn("<canvas data-scene=", document)
        script = re.search(r"<script>(.*?)</script>", document, re.S)[1]
        digest = b64encode(sha256(script.encode()).digest()).decode()
        self.assertIn(f"script-src 'sha256-{digest}'", document)
        self.assertIn(f"'sha256-{digest}'", script_policy())
        self.assertTrue(control.glass.called)
        submit(s, v, "c0")
        self.assertIn("segmentos", s.message)

    def test_static_scene_needs_no_script(self):
        scene = app.pages[1].fields[0].scene
        field = SceneView("still", "Imagem", scene)
        s = App("Teste", Page("Exemplo", (field,))).session()
        render(s, self.view)
        args = self.view.vector.call_args.args
        self.assertEqual(args[4:], (False, False))
        self.assertIn("script-src 'none'", args[3])
        self.assertNotIn("<canvas", html(s, "token"))

    def test_rotation_keeps_long_models_in_front_of_perspective_camera(self):
        scene = Scene3D(yaw=0, pitch=0, distance=2)
        scene.add(Mesh.box(6, 1, 1))
        field = SceneView("box", "Caixa", scene, interactive=True)
        window = Window(App("Teste", Page("Cena", (field,))))
        window.rotate_scene(field, 90, 0)
        window.refresh()
        self.assertIn(b"polygon", window.svg)
        self.assertEqual((scene.yaw, scene.distance), (0, 2))

    def test_scene_drag_keyboard_reset_and_isolation(self):
        field = app.pages[1].fields[0]
        camera = field.scene.yaw, field.scene.pitch
        window = Window(app)
        window.session.submit("p1", {})
        window.refresh()
        x, y, w, h = window.boxes["f", 0]
        x, y = x+w//2, y+h//2
        window.pointer(x, y, None, True)
        initial = window.svg
        window.mouse_move(x+40, y+20)
        self.assertNotEqual(initial, window.svg)
        window.pointer(x+40, y+20, None, False)
        self.assertEqual(window.scene_angles[id(field)], ((camera[0]+20) % 360, camera[1]+10))
        window.key("Left")
        self.assertEqual(window.scene_angles[id(field)][0], (camera[0]+10) % 360)
        self.assertEqual(camera, (field.scene.yaw, field.scene.pitch))
        self.assertFalse(Window(app).scene_angles)
        window.key("Home")
        self.assertFalse(window.scene_angles)

    def test_sidebar_disabled_tabs_and_inactive_required_field(self):
        tabs = Tabs("tab", "Painel", ("A", "B"), content={
            "A": Field("a", "A", required=True), "B": "Resumo"})
        s = App("Teste", Page("Um", (tabs,), (Button("OK"),)),
                Page("Dois", enabled=False), sidebar=True).session()
        self.view.value.return_value = ""
        submit(s, self.view, "tab0_1")
        render(s, self.view)
        self.view.beginNavigation.assert_called_once_with(True, "Páginas")
        self.view.button.assert_any_call("Dois", "p1", False)
        self.view.text.assert_any_call("Resumo")
        submit(s, self.view, "a0")
        self.assertFalse(s.error)
        s.set_enabled(tabs, False)
        with self.assertRaises(ValueError):
            submit(s, self.view, "tab0_1")
        with self.assertRaises(ValueError):
            submit(s, self.view, "p1")

    def test_web_effects_and_navigation(self):
        page = html(self.session, "token")
        button = re.search(r'<button [^>]*value="a0"[^>]*>', page)[0]
        self.assertEqual(button.count('style="'), 1)
        self.assertIn("background-image:linear-gradient", button)
        self.assertIn("transform:translateY(5px)", page)
        self.assertNotIn("function mountScene", page)
        self.assertIn('class="bottom-nav"', page)
        self.assertIn('value="p0" aria-current="page"', page)
        self.assertEqual(page.count("<g data-slide="), 3)
        self.assertIn("data-depth=", page)
        self.session.submit("p1", {})
        scene = html(self.session, "token")
        self.assertIn("<polygon", scene)
        self.assertIn("<canvas data-scene=", scene)
        self.assertEqual(scene.count("function mountScene"), 1)

    def test_desktop_slide_moves_through_viewport(self):
        for vertical in (False, True):
            with self.subTest(vertical=vertical):
                window = Window(app)
                window.resize(840, 660)
                slides = app.pages[0].fields[0].slides
                deck = window.decks[id(app.pages[0].fields[0])]
                start = now = deck.clock()
                deck.clock = lambda: now
                deck.vertical = vertical
                self.assertEqual(deck.duration, slides.duration)
                deck.step()
                now = start + slides.duration / 2
                window.refresh(reuse=True)
                self.assertTrue(window.shimmer)
                self.assertEqual(window.slide_wait, 0)
                self.assertIn(b"clipPath", window.svg)
                self.assertIn(b"Aurora", window.svg)
                pages = [c.args for c in window.frame.commands
                         if c.operation == "smooth_gradient" and c.args[4] == "#0a142d"]
                self.assertEqual(len(pages), 2)
                axis = int(vertical)
                self.assertAlmostEqual(pages[1][axis] - pages[0][axis],
                                       pages[0][axis+2], delta=1)
                self.assertEqual(pages[1][1-axis], pages[0][1-axis])
                now = start + slides.duration + .001
                window.refresh(reuse=True)
                self.assertFalse(window.shimmer)
                self.assertNotIn(b"ESTUDO  01", window.svg)
                self.assertIn(b"Aurora", window.svg)

    def test_slide_focus_preserves_background_and_reduced_motion(self):
        window = Window(app)
        window.resize(840, 660)
        before = window.frame
        x, y, w, h = window.boxes["f", 0]
        window.reduce_motion = True
        for down in (True, False):
            window.pointer(x+w-20, y+h//2, None, down)
        after = window.frame
        self.assertEqual(before.commands[:before.dynamic_start],
                         after.commands[:after.dynamic_start])
        self.assertFalse(window.shimmer)
        self.assertNotIn(b"ESTUDO  01", window.svg)
        self.assertIn(b"Aurora", window.svg)
        self.assertEqual(list(after.flattened())[-1], after.commands[-1])

    def test_desktop_slide_swipe_takes_priority_over_click_side(self):
        window = Window(app)
        window.resize(840, 660)
        x, y, w, h = window.boxes["f", 0]
        cx, cy = x + w//2, y + h//2
        deck = window.decks[id(app.pages[0].fields[0])]

        def swipe(dx, dy):
            window.pointer(cx, cy, None, True)
            window.mouse_move(cx + dx, cy + dy)
            window.pointer(cx + dx, cy + dy, None, False)
            return deck.index

        self.assertEqual(swipe(-60, 0), 1)
        self.assertIn(b"Aurora", window.svg)
        self.assertEqual(swipe(60, 0), 0)
        self.assertEqual(swipe(-24, 0), 2)
        self.assertEqual(swipe(-w, 0), 0)
        deck.vertical = True
        self.assertEqual(swipe(5, 40), 2)
        self.assertEqual(swipe(-5, -40), 0)

    def test_desktop_decks_are_isolated_and_bottom_bar_stays_fixed(self):
        window = Window(app)
        window.resize(380, 530)
        x, y, w, h = window.boxes["f", 0]
        for down in (True, False):
            window.pointer(x+w-20, y+h//2, None, down)
        self.assertIn(b"Aurora", window.svg)
        self.assertEqual(app.pages[0].fields[0].slides.index, 0)
        window.key("Right")
        self.assertIn(b"Eclipse", window.svg)
        before = window.boxes["p", 1]
        window.wheel(window.limit)
        self.assertEqual(window.boxes["p", 1], before)
        for down in (True, False):
            window.pointer(before[0]+10, before[1]+10, None, down)
        self.assertEqual(window.session.index, 1)
        self.assertIn(b"polygon", window.svg)

    def test_desktop_paging_preserves_absolute_row_commands(self):
        table = DataTable(("ID",), lambda _: [(1,), (2,), (3,)], page_size=2,
                          paginate_desktop=True,
                          row_action=Button("Ler", lambda s, v, row: s.update(id=row[0])))
        window = Window(App("Lista", Page("Itens", table=table)))
        window.activate("pager", 1)
        window.refresh()
        self.assertIn(("pager", 0), window.boxes)
        self.assertEqual(set(window.row_commands), {2})
        window.activate("r", 2)
        self.assertEqual(window.session.state["id"], 3)

    def test_invalid_configuration(self):
        for depth in (-1, True, 9, 1.5):
            with self.assertRaises(ValueError):
                Button("Ação", depth=depth)
        with self.assertRaises(ValueError):
            App("Teste", Page("Um"), sidebar=True, bottom_nav=True)
        with self.assertRaises(ValueError):
            SlidesView("v", "Tela", Slides(200, 100))
