import importlib.util
import json
import os
from pathlib import Path
import struct
import tempfile
import unittest
from zipfile import ZipFile

from pymtiger.level import Item, export, read, route, save, preview


class SceneTests(unittest.TestCase):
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


@unittest.skipUnless(importlib.util.find_spec("gltf"), "Instale panda3d-gltf")
class RuntimeTests(unittest.TestCase):
    def test_low_passage(self):
        from types import SimpleNamespace
        from exemplo_play3d import Game3D, Physics, p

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
        from exemplo_play3d import Physics, p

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
        from exemplo_play3d import Resources, p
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
        from exemplo_play3d import Actor, Game3D, Motion, p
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
