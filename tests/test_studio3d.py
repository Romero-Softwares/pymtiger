import importlib.util
import json
import os
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from pymtiger.level import (Item, SceneDocument, drag_position, export, read,
                            replace_item, route, save, preview)


class SceneTests(unittest.TestCase):
    def test_drag_position_maps_plan_pixels_to_world_and_preserves_height(self):
        position = drag_position((1, 2, 3), (10, 20), (36, 7))

        self.assertEqual(position, (2, 2.5, 3))

    def test_drag_commit_can_be_undone_without_a_window(self):
        original = Item("box")
        document = SceneDocument([original])
        moved = Item("box", position=drag_position(original.position, (0, 0), (26, 13)))

        document.commit([moved])

        self.assertEqual(document.items, [Item("box", position=(1, -.5, .5))])
        self.assertTrue(document.undo())
        self.assertEqual(document.items, [original])

    def test_scene_document_edit_save_reload_preserves_hierarchy(self):
        document = SceneDocument([Item("root", "group"),
                                  Item("lamp", "light", "root")])
        edited = [Item("renamed", "group", position=(1, 2, 3)),
                  Item("lamp", "light", "renamed", color="#abcdef")]
        document.commit(edited)

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"scene.json"
            save(path, document.items)
            reopened = SceneDocument(read(path))
            package = Path(tmp)/"scene.zip"
            export(path, package)
            with ZipFile(package) as archive:
                packaged = json.loads(archive.read("game/scene.json"))

        self.assertEqual(reopened.items, edited)
        self.assertEqual(reopened.items[1].parent, "renamed")
        self.assertFalse(reopened.undo())
        self.assertEqual(packaged[0]["name"], "renamed")
        self.assertEqual(packaged[1]["parent"], "renamed")

    def test_scene_document_commit_and_undo_restore_hierarchy(self):
        original = [Item("root", "group"), Item("lamp", "light", "root")]
        document = SceneDocument(original)

        document.commit([Item("new-root", "group"),
                         Item("lamp", "light", "new-root")])

        self.assertEqual(document.items[1].parent, "new-root")
        self.assertTrue(document.undo())
        self.assertEqual(document.items, original)
        self.assertFalse(document.undo())

    def test_replace_item_renames_parent_and_references_without_a_window(self):
        current = Item("root", "group")
        items = [current, Item("lamp", "light", "root"), Item("spare")]

        updated = replace_item(items, current, Item("renamed", "group"))

        self.assertEqual(updated, [Item("renamed", "group"),
                                   Item("lamp", "light", "renamed"),
                                   Item("spare")])
        self.assertEqual(items[0].name, "root")

    def test_replace_item_rejects_stale_selection(self):
        with self.assertRaises(ValueError):
            replace_item([Item("root")], Item("missing"), Item("new"))

    def test_scene_document_rejects_invalid_commit_without_losing_undo(self):
        original = [Item("root", "group"), Item("lamp", "light", "root")]
        document = SceneDocument(original)
        document.commit([*original, Item("new", "box")])
        committed = document.items.copy()

        with self.assertRaises(ValueError):
            document.commit([Item("loop", "group", "loop")])

        self.assertEqual(document.items, committed)
        self.assertTrue(document.undo())
        self.assertEqual(document.items, original)

    def test_scene_document_load_clears_undo_history(self):
        document = SceneDocument([Item("before")])
        document.commit([Item("committed")])
        document.load([Item("loaded")])

        self.assertEqual(document.items, [Item("loaded")])
        self.assertFalse(document.undo())

    def test_preview(self):
        scene = preview([Item("cube", position=(1, 2, 3)), Item("lamp", "light")])
        self.assertEqual(scene.models[0].position, (1, 3, -2))
        self.assertIn("canvas", scene.html())

    def test_scene(self):
        with tempfile.TemporaryDirectory() as tmp:
            scene = Path(tmp)/"test.json"
            items = [Item("bot", "npc", model="bot.gltf"), Item("lamp", "light", "bot")]
            save(scene, items)
            self.assertEqual(read(scene), items)
            with self.assertRaises(ValueError):
                save(scene, [Item("loop", "group", "loop")])
            self.assertEqual(read(scene), items)
            with self.assertRaises(ValueError):
                export(scene, scene.with_suffix(".zip"))
            (scene.parent/"bot.gltf").write_text('{"buffers":[{"uri":"bot.bin"}]}')
            (scene.parent/"bot.bin").write_bytes(b"abc")
            export(scene, scene.with_suffix(".zip"))
            with ZipFile(scene.with_suffix(".zip")) as package:
                self.assertEqual(package.read("game/bot.bin"), b"abc")
                self.assertIn("play.py", package.namelist())

    def test_route(self):
        path = route((0, 0), (2, 0), {(1, 0)})
        self.assertEqual(len(path), 4)
        self.assertNotIn((1, 0), path)
        self.assertEqual(route((0, 0), (2, 0), {(2, 0)}, 100), [])

    def test_route_detours_a_barrier_and_honors_search_limit(self):
        blocked = {(1, 0), (1, 1), (1, 2)}

        path = route((0, 1), (2, 1), blocked)

        self.assertEqual(path, route((0, 1), (2, 1), blocked))
        self.assertEqual(len(path), 6)
        self.assertEqual(path[-1], (2, 1))
        self.assertFalse(set(path) & blocked)
        self.assertEqual(route((0, 1), (2, 1), blocked, limit=2), [])
        for limit in (0, -1, True, 1.5, "10"):
            with self.subTest(limit=limit):
                with self.assertRaises(ValueError):
                    route((0, 1), (2, 1), blocked, limit=limit)


@unittest.skipUnless(importlib.util.find_spec("tkinter"), "Tk opcional")
class EditorTests(unittest.TestCase):
    def setUp(self):
        import tkinter as tk
        from pymtiger.studio3d import Editor

        try:
            self.window = tk.Tk()
        except tk.TclError as error:
            self.skipTest(f"Tk indisponível: {error}")
        self.addCleanup(self.window.destroy)
        self.window.withdraw()
        self.editor = Editor(self.window)
        self.window.update()

    @unittest.skipUnless(os.getenv("PYMTIGER_TEST_GL") and importlib.util.find_spec("gltf"),
                         "Prévia opcional com Panda3D e OpenGL")
    def test_reopened_preview_renders_saved_box_in_opengl(self):
        from exemplos.cenas import exemplo_play3d as player

        editor = self.editor
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name)/"studio.json"
        editor.path = path
        editor.commit([Item("Alvo", position=(0, 0, 0), size=(4, 4, 4), color="#ff0000"),
                       Item("Suporte", "group", position=(0, -4, 0)),
                       Item("Luz", "light", "Suporte", (0, 0, 5), color="#ffffff")])
        self.assertTrue(editor.save())
        editor.commit([])
        with patch("pymtiger.studio3d.filedialog.askopenfilename", return_value=str(path)):
            editor.open()

        # Use o arquivo enviado ao jogador, sem abrir uma janela interativa.
        with patch("pymtiger.studio3d.subprocess.Popen") as launch:
            editor.play()
        launch.assert_called_once()
        _, script, scene = launch.call_args.args[0]
        self.assertEqual(Path(script), Path(player.__file__))
        self.assertEqual(Path(scene), path)
        player.p.load_prc_file_data("", "model-cache-dir")
        game = player.Game3D(read(scene), path.parent, silent=True, offscreen=True)
        self.addCleanup(game.destroy)
        # O gerenciador de tarefas é compartilhado com outras instâncias de ShowBase.
        self.addCleanup(game.audio3d.disable)
        self.addCleanup(game.taskMgr.remove, "studio-step")
        self.addCleanup(game.taskMgr.remove, "simplepbr update")
        self.assertIn("glgraphicsstateguardian", game.win.get_gsg().get_type().get_name().lower())

        def center_pixel():
            game.taskMgr.step()
            game.taskMgr.step()
            image = player.p.PNMImage()
            self.assertTrue(game.win.get_screenshot(image))
            return image.get_xel(image.get_x_size() // 2, image.get_y_size() // 2)

        red, green, blue = center_pixel()
        self.assertGreater(red, max(green, blue) + .15)
        game.nodes["Alvo"].hide()
        background = center_pixel()
        self.assertGreater(red, background[0] + .15)

    def test_drag_does_not_move_another_selection(self):
        from types import SimpleNamespace

        editor = self.editor
        original = editor.items.copy()
        with patch.object(editor.canvas, "gettags", return_value=("Caixa", "current")):
            editor.pick(SimpleNamespace(x=0, y=0))
        editor.tree.selection_set("Bola")
        editor.drop(SimpleNamespace(x=26, y=0))
        self.assertEqual(editor.items, original)
        self.assertFalse(editor.document.undo())

    def test_selection_and_inspector_follow_edits_and_reopening(self):
        editor, window = self.editor, self.window
        editor.tree.selection_set("Guia")
        window.update()
        self.assertEqual(editor.canvas.itemcget(editor.shapes["Guia"], "outline"), "white")
        self.assertNotEqual(editor.canvas.itemcget(editor.shapes["Jogador"], "outline"), "white")
        name = editor.entries["name"]
        self.assertEqual(name.get(), "Guia")
        name.delete(0, "end")
        name.insert(0, "Novo guia")
        editor.apply()
        window.update()
        self.assertEqual(editor.tree.parent("Farol"), "Novo guia")

        with tempfile.TemporaryDirectory() as tmp:
            editor.path = Path(tmp)/"studio.json"
            self.assertTrue(editor.save())
            editor.tree.selection_set("Farol")
            window.update()
            editor.delete()
            window.update()
            self.assertEqual(name.get(), "Novo guia")
            self.assertFalse(editor.tree.exists("Farol"))
            editor.undo()
            window.update()
            self.assertEqual(editor.tree.parent("Farol"), "Novo guia")
            self.assertEqual(editor.current().name, "Novo guia")
            editor.undo()
            window.update()
            self.assertEqual(editor.tree.parent("Farol"), "Guia")
            with patch("pymtiger.studio3d.filedialog.askopenfilename", return_value=str(editor.path)):
                editor.open()
                window.update()
                self.assertEqual(editor.tree.parent("Farol"), "Novo guia")
                self.assertEqual(name.get(), editor.items[0].name)
                save(editor.path, [])
                editor.open()
                window.update()
                self.assertFalse(editor.tree.selection())
                self.assertTrue(all(not entry.get() for entry in editor.entries.values()))
                editor.apply()
                editor.delete()
                self.assertFalse(editor.document.undo())


@unittest.skipUnless(importlib.util.find_spec("gltf"), "Instale panda3d-gltf")
class RuntimeTests(unittest.TestCase):
    def test_reopened_scene_runs_with_edited_parent_and_physics(self):
        from types import SimpleNamespace
        from exemplos.cenas.exemplo_play3d import Game3D, Physics, p

        group = Item("group", "group")
        lamp = Item("lamp", "light", "group", (1, 0, 2), color="#285078")
        ball = Item("ball", "sphere", position=(0, 0, 5), mass=2)
        document = SceneDocument([group, lamp, ball])
        edited = Item("rig", "group", position=(3, 4, 1), size=(2, 2, 3))
        document.commit(replace_item(document.items, group, edited))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"studio.json"
            save(path, document.items)
            reopened = read(path)

        game = SimpleNamespace(render=p.NodePath("root"), nodes={}, physics=Physics(), pending=[])
        for item in reopened:
            Game3D.add_item(game, item)
        light = game.nodes["lamp"]
        self.assertEqual(light.get_parent(), game.nodes["rig"])
        self.assertEqual(tuple(light.get_pos(game.render)), (5, 4, 7))
        self.assertEqual(tuple(light.node().get_color()), (1, 2, 3, 1))
        self.assertEqual(game.nodes["ball"].node().get_mass(), 2)
        game.physics.advance(.1)
        self.assertLess(game.nodes["ball"].get_z(), 5)

    def test_low_passage(self):
        from types import SimpleNamespace
        from exemplos.cenas.exemplo_play3d import Game3D, Physics, p

        def cross(fps, duck):
            root = p.NodePath("root")
            physics = Physics()
            physics.body(Item("floor", size=(6, 12, 1), position=(0, 0, -.5)), root)
            physics.body(Item("roof", size=(6, 1, 1), position=(0, 1.5, 1.5)), root)
            game = SimpleNamespace(render=root, physics=physics, nodes={}, character=Game3D.character)
            Game3D.add_item(game, Item("p", "player", position=(0, 0, 1)))
            for _ in range(fps):
                physics.advance(1/fps)
            Game3D.set_crouched(game, duck)
            self.assertEqual(game.crouched, duck)
            for frame in range(3*fps):
                if frame >= fps*1.5:
                    Game3D.set_crouched(game, False)
                if frame == fps*1.5:
                    self.assertEqual(game.crouched, duck)
                game.controller.set_linear_movement(p.Vec3(0, 1, 0), True)
                physics.advance(1/fps)
            self.assertFalse(game.crouched)
            self.assertIs(game.nodes["p"], game.player)
            self.assertEqual(physics.world.get_num_characters(), 1)
            return game.player.get_y()

        self.assertLess(cross(30, False), 1)
        distance = cross(30, True)
        self.assertGreater(distance, 2.8)
        self.assertAlmostEqual(distance, cross(120, True), delta=.04)

    def test_fixed(self):
        from exemplos.cenas.exemplo_play3d import Physics, p

        def fall(fps):
            physics = Physics()
            root = p.NodePath("root")
            physics.body(Item("base", size=(10, 10, 1), position=(0, 0, -.5)), root)
            ball = physics.body(Item("ball", "sphere", position=(0, 0, 3), mass=1), root)
            for _ in range(fps*2):
                physics.advance(1/fps)
            return ball.get_z()

        self.assertAlmostEqual(fall(30), .5, places=3)
        self.assertAlmostEqual(fall(30), fall(120), places=5)

    def test_model(self):
        from exemplos.cenas.exemplo_play3d import Resources, p
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            data = dict(asset={"version": "2.0"}, scene=0, scenes=[dict(nodes=[0])],
                        nodes=[dict(mesh=0)], meshes=[dict(primitives=[dict(
                            attributes={"POSITION": 0, "TEXCOORD_0": 1})])],
                        buffers=[dict(byteLength=60, uri="mesh.bin")],
                        bufferViews=[dict(buffer=0, byteLength=36),
                                     dict(buffer=0, byteOffset=36, byteLength=24)],
                        accessors=[dict(bufferView=i, componentType=5126, count=3, type=t)
                                   for i, t in enumerate(("VEC3", "VEC2"))])
            path = folder/"mesh.gltf"
            normal = p.PNMImage(2, 2)
            normal.fill(.5, .5, 1)
            normal.write(p.Filename.from_os_specific(str(folder/"normal.png")))
            data.update(images=[{"uri": "normal.png"}], textures=[{"source": 0}],
                        materials=[{"normalTexture": {"index": 0}}])
            data["meshes"][0]["primitives"][0]["material"] = 0
            path.write_text(json.dumps(data))
            (folder/"mesh.bin").write_bytes(struct.pack("<15f", 0,0,0, 1,0,0, 0,1,0, 0,0, 1,0, 0,1))
            cache = Resources()
            try:
                model = cache.request(path)
                self.assertIs(model, cache.request(path))
                geom = model.result(10).find("**/+GeomNode").node().get_geom(0)
                self.assertTrue(geom.get_vertex_data().has_column(p.InternalName.get_texcoord_name("0")))
                stages = model.result().find_all_texture_stages()
                stage = next(s for s in stages if s.get_mode() == p.TextureStage.M_normal)
                self.assertEqual(model.result().find_texture(stage).get_x_size(), 2)
                image = p.PNMImage(2, 2)
                image.write(p.Filename.from_os_specific(str(folder/"t.png")))
                path_tex = folder/"t.png"
                first = cache.request(path_tex, True)
                self.assertIs(first, cache.request(path_tex, True))
                self.assertEqual(first.result(10).get_x_size(), 2)
                self.assertTrue(cache.unload_texture(path_tex))
                self.assertFalse(cache.unload_texture(path_tex))
                self.assertIs(model, cache.request(path))
                p.PNMImage(4, 4).write(p.Filename.from_os_specific(str(path_tex)))
                self.assertEqual(cache.request(path_tex, True).result(10).get_x_size(), 4)
                self.assertEqual(first.result().get_x_size(), 2)
                with self.assertRaises(ValueError):
                    cache.request(folder/"missing.png", True).result(10)
            finally:
                cache.close()
            self.assertFalse(cache.cache)

    @unittest.skipUnless(os.getenv("PYMTIGER_TEST_GL"), "OpenGL opcional")
    def test_frame(self):
        from exemplos.cenas.exemplo_play3d import Actor, Game3D, Motion, p
        p.load_prc_file_data("", "model-cache-dir")
        game = Game3D([Item("bot", "npc"), Item("p", "player", position=(3, 0, 1))],
                      ".", True, True)
        try:
            game.taskMgr.step()
            self.assertTrue(game.particles)
            self.assertEqual(game.npcs[0]["state"], "chase")
            image = p.PNMImage()
            self.assertTrue(game.win.get_screenshot(image))
            self.assertGreater(image.get_x_size(), 0)
            actor = Actor("models/panda-model", {"a": "models/panda-walk4",
                                                  "b": "models/panda-walk"})
            motion = Motion(actor)
            motion.switch("a")
            motion.switch("b")
            motion.update(.1)
            self.assertAlmostEqual(motion.factor, .5)
            motion.update(.1)
            self.assertIsNone(motion.old)
            actor.cleanup()
        finally:
            game.destroy()
