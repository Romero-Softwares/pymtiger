"""Runtime opcional do Studio 3D."""
from concurrent.futures import ThreadPoolExecutor
from math import floor, ceil
from pathlib import Path
import random
from tempfile import TemporaryDirectory
import wave
import warnings

from panda3d import core as p, bullet as b
from direct.actor.Actor import Actor
from direct.showbase.Audio3DManager import Audio3DManager
from direct.showbase.ShowBase import ShowBase
import gltf
import simplepbr

from pymtiger.level import asset, ordered, read, route


class Resources:
    def __init__(self):
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.cache = {}
        self.temp = None

    def footstep(self):
        if self.temp is None:
            self.temp = TemporaryDirectory()
            self.step = Path(self.temp.name)/"step.wav"
            rng = random.Random(14)
            with wave.open(str(self.step), "wb") as stream:
                stream.setparams((1, 1, 11025, 0, "NONE", ""))
                stream.writeframes(bytes(128+int(rng.uniform(-60, 60)*(1-i/800)**3)
                                         for i in range(800)))
        return self.step

    def request(self, path, texture=False):
        key = path, texture
        if key not in self.cache:
            self.cache[key] = self.pool.submit(self.load, path, texture)
        return self.cache[key]

    def unload_texture(self, path):
        """Remove só a referência do cache, preservando consumidores ativos."""
        return self.cache.pop((path, True), None) is not None

    @staticmethod
    def load(path, texture):
        filename = p.Filename.from_os_specific(str(path))
        if texture:
            result = p.Texture()
            if not result.read(filename):
                raise ValueError(f"Textura inválida: {path}")
            return result
        return p.NodePath(gltf.load_model(str(path)))

    def close(self):
        self.pool.shutdown(cancel_futures=True)
        self.cache.clear()
        if self.temp:
            self.temp.cleanup()


class Physics:
    step = 1 / 120

    def __init__(self):
        self.world = b.BulletWorld()
        self.world.set_gravity((0, 0, -9.81))
        self.remainder = 0

    def body(self, obj, root):
        node = b.BulletRigidBodyNode(obj.name)
        shape = (b.BulletSphereShape(obj.size[0]/2) if obj.kind == "sphere"
                 else b.BulletBoxShape(p.Vec3(*obj.size)/2))
        node.add_shape(shape)
        node.set_mass(obj.mass)
        node.set_friction(obj.friction)
        node.set_restitution(obj.bounce)
        path = root.attach_new_node(node)
        path.set_pos(*obj.position)
        path.set_hpr(*obj.rotation)
        self.world.attach_rigid_body(node)
        return path

    def advance(self, seconds):
        self.remainder += min(.25, seconds)
        while self.remainder + 1e-10 >= self.step:
            self.world.do_physics(self.step, 0)
            self.remainder -= self.step


class Motion:
    def __init__(self, actor):
        self.actor = actor
        actor.enableBlend()
        self.current = None
        self.old = None

    def switch(self, clip):
        if clip == self.current:
            return
        if clip not in self.actor.getAnimNames():
            raise ValueError(f"Clipe ausente: {clip}")
        if self.old:
            self.actor.stop(self.old)
            self.actor.setControlEffect(self.old, 0)
        self.old, self.current = self.current, clip
        self.actor.loop(clip)
        self.factor = 0 if self.old else 1
        self.update(0)

    def update(self, dt):
        self.factor = min(1, self.factor + dt * 5)
        self.actor.setControlEffect(self.current, self.factor)
        if self.old:
            self.actor.setControlEffect(self.old, 1-self.factor)
            if self.factor == 1:
                self.actor.stop(self.old)
                self.old = None


class Game3D(ShowBase):
    def __init__(self, items, root, silent=False, offscreen=False):
        if silent:
            p.load_prc_file_data("", "audio-library-name null")
        super().__init__(windowType="offscreen" if offscreen else "onscreen")
        self.disableMouse()
        self.camera.set_pos(0, -15, 12)
        self.camera.look_at(0, 0, 0)
        self.camLens.set_near(.04)
        self.camLens.set_fov(78)
        items = list(ordered(items))
        self.pipeline = simplepbr.init(use_normal_maps=any(item.model for item in items))
        self.physics = Physics()
        self.resources = Resources()
        self.root = Path(root)
        self.pending = []
        self.motions = {}
        self.nodes = {}
        self.particles = []
        self.npcs = []
        self.blocked = set()
        self.player = None
        self.third = False
        self.audio3d = Audio3DManager(self.sfxManagerList[0], self.camera)
        self.setBackgroundColor(.035, .06, .11)
        for light, strength in ((p.AmbientLight("sky"), .18), (p.DirectionalLight("sun"), 1.3)):
            light.set_color((strength, strength, strength, 1))
            node = self.render.attach_new_node(light)
            node.set_hpr(30, -55, 0)
            self.render.set_light(node)
        for obj in items:
            self.add_item(obj)
        self.accept("escape", self.userExit)
        self.accept("c", self.toggle_camera)
        self.accept("f3", self.debug)
        self.taskMgr.add(self.tick, "studio-step")

    def debug(self):
        if not hasattr(self, "wire"):
            self.wire = self.render.attach_new_node(b.BulletDebugNode("collision"))
            self.physics.world.set_debug_node(self.wire.node())
            self.wire.show()
        elif self.wire.is_hidden():
            self.wire.show()
        else:
            self.wire.hide()

    def toggle_camera(self):
        self.third = not self.third

    @staticmethod
    def character(name, crouched):
        shape = b.BulletCapsuleShape(.21, .4 if crouched else .9)
        controller = b.BulletCharacterControllerNode(shape, .3, name)
        controller.set_jump_speed(5)
        controller.set_gravity(9.81)
        return controller

    def set_crouched(self, crouched):
        if crouched == self.crouched or not self.controller.is_on_ground():
            return
        world = self.physics.world
        old = self.player
        pos = old.get_pos()
        world.remove_character(self.controller)
        if not crouched:
            # Varre a trajetória da extremidade superior sem atingir a própria cápsula.
            hit = world.sweep_test_closest(
                b.BulletSphereShape(.21),
                p.TransformState.make_pos(pos + p.Vec3(0, 0, .2)),
                p.TransformState.make_pos(pos + p.Vec3(0, 0, .7)),
                p.BitMask32.all_on(), 0)
            if hit.has_hit():
                world.attach_character(self.controller)
                return
        self.controller = self.character(old.get_name(), crouched)
        self.player = old.get_parent().attach_new_node(self.controller)
        self.player.set_pos(pos + p.Vec3(0, 0, -.25 if crouched else .25))
        self.player.set_hpr(old.get_hpr())
        for child in list(old.get_children()):
            child.reparent_to(self.player)
        self.nodes[old.get_name()] = self.player
        old.remove_node()
        world.attach_character(self.controller)
        self.crouched = crouched

    def add_item(self, obj):
        parent = self.nodes.get(obj.parent, self.render)
        if obj.kind in ("box", "sphere"):
            node = self.physics.body(obj, parent)
            if not obj.mass and obj.position[2] + obj.size[2]/2 > .1:
                x, y, _ = obj.position
                for i in range(floor(x-obj.size[0]/2), ceil(x+obj.size[0]/2)+1):
                    for j in range(floor(y-obj.size[1]/2), ceil(y+obj.size[1]/2)+1):
                        local = node.get_relative_point(self.render, p.Point3(i, j, obj.position[2]))
                        if abs(local.x) < obj.size[0]/2+.2 and abs(local.y) < obj.size[1]/2+.2:
                            self.blocked.add((i, j))
        elif obj.kind == "player":
            self.crouched = False
            self.controller = self.character(obj.name, False)
            self.player = node = parent.attach_new_node(self.controller)
            self.physics.world.attach_character(self.controller)
        elif obj.kind == "light":
            light = p.PointLight(obj.name)
            light.set_attenuation((1, .1, .6))
            light.set_color(tuple(v/40 for v in bytes.fromhex(obj.color[1:])) + (1,))
            node = parent.attach_new_node(light)
            self.render.set_light(node)
        else:
            node = parent.attach_new_node(obj.name)
        self.nodes[obj.name] = node
        node.set_pos(*obj.position)
        node.set_hpr(*obj.rotation)
        if obj.kind == "group":
            node.set_scale(*obj.size)
        if obj.kind == "music" and obj.sound:
            music = self.loader.loadMusic(p.Filename.from_os_specific(str(asset(self.root, obj.sound))))
            self.musicManager.set_volume(.4)
            self.playMusic(music, looping=True)
        if obj.kind == "npc":
            path = asset(self.root, obj.sound) if obj.sound else self.resources.footstep()
            sound = self.audio3d.loadSfx(p.Filename.from_os_specific(str(path)))
            if sound:
                self.audio3d.attachSoundToObject(sound, node)
            self.npcs.append(dict(node=node, sound=sound, state="idle", timer=0, path=[],
                                  clips=obj.clip.split("|")))
        if obj.kind not in ("npc", "box", "sphere"):
            return
        model = self.resources.request((self.root/obj.model).resolve()) if obj.model else None
        texture = self.resources.request((self.root/obj.texture).resolve(), True) if obj.texture else None
        self.pending.append((obj, node, model, texture))

    def finish_assets(self):
        for record in self.pending.copy():
            obj, node, model, texture = record
            if any(f and not f.done() for f in (model, texture)):
                continue
            self.pending.remove(record)
            try:
                if model and obj.clip:
                    mesh = Actor(model.result())
                    mesh.reparentTo(node)
                    motion = Motion(mesh)
                    motion.switch(obj.clip.split("|")[0])
                    self.motions[obj.name] = motion
                elif model:
                    mesh = model.result().copy_to(node)
                else:
                    sphere = obj.kind != "box"
                    mesh = self.loader.loadModel("models/misc/sphere" if sphere else "models/box")
                    mesh.reparent_to(node)
                    mesh.set_texture_off(1)
                    material = p.Material()
                    material.set_base_color((1, 1, 1, 1))
                    material.set_roughness(.65)
                    material.set_metallic(.05)
                    mesh.set_material(material, 1)
                    if not sphere:
                        mesh.set_pos(*(-s/2 for s in obj.size))
                mesh.set_scale(*(s/(2 if not model and obj.kind != "box" else 1) for s in obj.size))
                mesh.set_color_scale(*(v/255 for v in bytes.fromhex(obj.color[1:])), 1)
                if texture:
                    stage = p.TextureStage("base")
                    if model:
                        stage.set_texcoord_name(p.InternalName.get_texcoord_name("0"))
                    mesh.set_texture(stage, texture.result(), 2)
            except Exception as error:
                warnings.warn(f"{obj.name}: {error}")

    def effects(self, dt):
        for npc in self.npcs:
            if self.player is None:
                break
            node = npc["node"]
            pos = node.get_pos(self.render)
            target = self.player.get_pos()
            npc["timer"] -= dt
            if npc["timer"] <= 0:
                npc["timer"] = .5
                start = npc["path"][0] if npc["path"] else (round(pos.x), round(pos.y))
                goal = round(target.x), round(target.y)
                npc["path"] = npc["path"][:1] + route(start, goal, self.blocked)
                npc["state"] = "chase" if npc["path"] else "idle"
                motion = self.motions.get(node.get_name())
                if motion and len(npc["clips"]) == 2:
                    motion.switch(npc["clips"][int(bool(npc["path"]))])
                if npc["path"]:
                    if npc["sound"]:
                        npc["sound"].play()
                    for _ in range(min(6, 128-len(self.particles))):
                        spark = self.loader.loadModel("models/misc/sphere")
                        spark.reparent_to(self.render)
                        spark.set_pos(pos)
                        spark.set_scale(.035)
                        spark.set_color(1, .45, .08)
                        self.particles.append((spark, p.Vec3(random.uniform(-1, 1),
                                                              random.uniform(-1, 1), 1), .45))
            if npc["path"]:
                delta = p.Point3(*npc["path"][0], pos.z) - pos
                if delta.length() <= dt:
                    node.set_pos(self.render, pos+delta)
                    npc["path"].pop(0)
                else:
                    node.set_pos(self.render, pos+delta.normalized()*dt)
        alive = []
        for spark, velocity, ttl in self.particles:
            if ttl <= dt:
                spark.remove_node()
            else:
                spark.set_pos(spark.get_pos()+velocity*dt)
                alive.append((spark, velocity, ttl-dt))
        self.particles = alive

    def tick(self, task):
        dt = min(.1, p.ClockObject.get_global_clock().get_dt())
        self.finish_assets()
        for motion in self.motions.values():
            motion.update(dt)
        if self.player and self.mouseWatcherNode:
            down = self.mouseWatcherNode.is_button_down
            keys = p.KeyboardButton
            self.set_crouched(down(keys.control()))
            crouch = self.crouched
            speed = 1 if crouch else 6 if down(keys.shift()) else 3
            self.player.set_h(self.player.get_h()+110*dt*(down(keys.left())-down(keys.right())))
            self.controller.set_linear_movement(p.Vec3(down("d")-down("a"), down("w")-down("s"), 0)*speed, True)
            if down(keys.space()) and self.controller.can_jump():
                self.controller.do_jump()
            self.camera.set_pos(self.player, 0, -3 if self.third else 0,
                                1.6 if self.third else .35 if crouch else .52)
            self.camera.set_hpr(self.player.get_h(), -20 if self.third else 0, 0)
        self.physics.advance(dt)
        self.effects(dt)
        return task.cont

    def destroy(self):
        if hasattr(self, "resources"):
            self.resources.close()
            for motion in self.motions.values():
                motion.actor.cleanup()
        super().destroy()


def play(path, silent=False):
    game = Game3D(read(path), Path(path).parent, silent)
    game.run()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("scene")
    parser.add_argument("--silent", action="store_true")
    args = parser.parse_args()
    play(args.scene, args.silent)
