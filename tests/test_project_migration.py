import json
import tempfile
import unittest
from pathlib import Path

from pymtiger.level import Item, SceneDocument, read, save
from pymtiger.migration import (dumps_project, export_scene, import_scene, loads_project,
                                migrate_scene, restore_scene)
from pymtiger.project_data import ProjectDocument


class ProjectMigrationTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name) / "jogo"
        self.root.mkdir()
        self.source = self.root / "cena.json"
        self.target = self.root / "projeto.v2.json"
        self.restored = self.root / "restaurada.json"

    def test_studio_round_trip_preserves_hierarchy_physics_and_shared_resources(self):
        (self.root / "modelos").mkdir()
        model = {"buffers": [{"uri": "malha%201.bin"}, {"uri": "data:binary;base64,YQ=="}],
                 "images": [{"uri": "../pele.png"}, {"bufferView": 0}]}
        files = {"modelos/guia.gltf": json.dumps(model).encode(),
                 "modelos/malha 1.bin": b"abc", "pele.png": b"png", "passo.wav": b"wav"}
        for name, content in files.items():
            (self.root / name).write_bytes(content)
        items = [Item("Salão", "group", position=(2, -3, 1)),
                 Item("Guia", "npc", "Salão", rotation=(5, 0, 90), size=(1, 2, 3),
                      model="modelos/guia.gltf", clip="Parado|Andar", texture="pele.png",
                      sound="passo.wav"),
                 Item("Farol", "light", "Guia", color="#abcdef"),
                 Item("Bola", "sphere", mass=4, friction=.4, bounce=.8, texture="pele.png")]
        save(self.source, items)
        original = self.source.read_bytes()
        doc = migrate_scene(self.source, self.target)
        payload = self.target.read_text(encoding="utf-8")
        self.assertEqual(json.loads(payload), {"schema": "pymtiger.project", "version": 2,
                                               "scene": json.loads(original)})
        self.assertEqual(doc.resources, ("modelos/guia.gltf", "passo.wav", "pele.png"))
        self.assertEqual(loads_project(payload), doc)
        self.assertEqual(restore_scene(self.target, self.restored), doc)
        self.assertEqual(SceneDocument(read(self.restored)).items, items)
        self.assertEqual(self.source.read_bytes(), original)
        for name, content in files.items():
            self.assertEqual((self.root / name).read_bytes(), content)

    def test_legacy_defaults_and_child_before_parent(self):
        doc = import_scene('[{"name":"Luz","kind":"light","parent":"Base"},{"name":"Base"}]')
        self.assertEqual(doc.items, (Item("Base"), Item("Luz", "light", "Base")))
        self.assertEqual(import_scene(export_scene(loads_project(dumps_project(doc)))), doc)
        self.assertEqual(loads_project('{"schema":"pymtiger.project","version":2,"scene":[]}'),
                         import_scene("[]"))

    def test_editor_changes_do_not_mutate_the_project(self):
        item = Item("Base", position=[1, 2, 3])
        doc = ProjectDocument([item])
        item.position[0] = 99
        editor = SceneDocument(doc.items)
        editor.items[0].name = "Outra"
        self.assertEqual(doc.items, (Item("Base", position=(1, 2, 3)),))

    def test_rejects_invalid_legacy_items_before_creating_destination(self):
        invalid = [
            '[{"name":"a","name":"b"}]', '[{"name":"x"', '{}', '[null]', '[{}]',
            '[{"name":"x"},{"name":"x"}]',
            '[{"name":"a","kind":"light","parent":"b"}]',
            '[{"name":"a","kind":"group","parent":"b"},{"name":"b","kind":"group","parent":"a"}]',
            '[{"name":"a"},{"name":"b","parent":"a"}]',
        ]
        for change in (dict(name=[]), dict(kind="other"), dict(parent=1), dict(clip=False),
                       dict(position=[0, 1]), dict(rotation=[0, True, 1]), dict(mass=-1),
                       dict(size=[1, 0, 1]), dict(friction=float("inf")), dict(sound=None),
                       dict(color="#ff  ff"), dict(extra=1), dict(bounce=10**400)):
            invalid.append(json.dumps([{"name": "x"} | change]))
        for text in invalid:
            with self.subTest(text=text):
                self.source.write_bytes(text.encode())
                with self.assertRaises(ValueError):
                    migrate_scene(self.source, self.target)
                self.assertEqual(self.source.read_bytes(), text.encode())
                self.assertFalse(self.target.exists())

    def test_rejects_wrong_version_incomplete_or_ambiguous_project(self):
        text = dumps_project(import_scene('[{"name":"a"}]'))
        base = json.loads(text)
        changes = [dict(schema="pymtiger.table"), dict(version=1), dict(version=3),
                   dict(version=2.0), dict(scene={}), dict(scene=[{"name": "a"}]), dict(extra=1)]
        invalid = [text[:-1], '{"version":2,' + text[1:], export_scene(import_scene("[]"))]
        invalid.extend(json.dumps(base | change) for change in changes)
        for bad in invalid:
            with self.subTest(bad=bad):
                self.target.write_bytes(bad.encode())
                with self.assertRaises(ValueError):
                    restore_scene(self.target, self.restored)
                self.assertFalse(self.restored.exists())

    def test_resources_stay_local_and_are_checked_in_both_directions(self):
        outside = self.root.parent / "fora.png"
        outside.write_bytes(b"png")
        for name in ("ausente.png", "../fora.png", str(outside), "/fora.png",
                     "C:fora.png", r"..\fora.png", "https://example.org/a"):
            with self.subTest(name=name):
                save(self.source, [Item("a", texture=name)])
                with self.assertRaises(ValueError):
                    migrate_scene(self.source, self.target)
                self.assertFalse(self.target.exists())
        save(self.source, [Item("a", texture="pele.png")])
        (self.root / "pele.png").write_bytes(b"png")
        with self.assertRaises(ValueError):
            migrate_scene(self.source, self.root.parent / self.target.name)
        migrate_scene(self.source, self.target)
        (self.root / "pele.png").unlink()
        with self.assertRaises(ValueError):
            restore_scene(self.target, self.restored)
        self.assertFalse(self.restored.exists())

    def test_rejects_missing_or_escaping_gltf_dependencies(self):
        save(self.source, [Item("a", model="a.gltf")])
        (self.root.parent / "fora.png").write_bytes(b"png")
        for data in ({"buffers": [{"uri": "ausente.bin"}]},
                     {"images": [{"uri": "%2e%2e/fora.png"}]},
                     {"images": [{"uri": "https://example.org/image.png"}]},
                     {"images": [{"uri": None}]}, {"buffers": {}}):
            with self.subTest(data=data):
                (self.root / "a.gltf").write_text(json.dumps(data), encoding="utf-8")
                with self.assertRaises(ValueError):
                    migrate_scene(self.source, self.target)
                self.assertFalse(self.target.exists())

    def test_never_overwrites_source_or_destination(self):
        save(self.source, [Item("x")])
        migrate_scene(self.source, self.target)
        before = self.source.read_bytes(), self.target.read_bytes()
        for existing in (self.source, self.target):
            with self.assertRaises(FileExistsError):
                migrate_scene(self.source, existing)
            with self.assertRaises(FileExistsError):
                restore_scene(self.target, existing)
        self.assertEqual((self.source.read_bytes(), self.target.read_bytes()), before)
