import os
import unittest
from math import pi, sqrt
from unittest.mock import patch

from pymtiger.first_person import Camera
from pymtiger.scene import Mesh, Scene3D


class CameraRenderTests(unittest.TestCase):
    def setUp(self):
        self.camera = Camera(["...."] * 4, 1.5, 1.5)
        self.scene = Scene3D()
        self.scene.add(Mesh.box(), position=(3, .5, 1.5))

    def test_rays(self):
        self.camera.move(.25)
        self.camera.look(pi / 2, pi / 6)
        with patch("pymtiger.software.SoftwareRenderer.trace", return_value=(0, 0, 0)) as trace:
            self.scene.render_pc(width=3, height=1, camera=self.camera, driver="cpu")
        origin, direction = trace.call_args_list[1].args[:2]
        self.assertEqual(origin, (1.75, .5, 1.5))
        for value, expected in zip(direction, (0, .5, sqrt(3) / 2)):
            self.assertAlmostEqual(value, expected)
        right = trace.call_args_list[2].args[1]
        self.assertAlmostEqual(right[0], -2 / sqrt(4 + 3.9**2))

    def test_turn_and_orbit(self):
        render = lambda **kw: self.scene.render_pc(width=24, height=16, driver="cpu", **kw)
        orbit = render()
        front = render(camera=self.camera)
        self.camera.look(pi, 0)
        self.assertNotEqual(front, render(camera=self.camera))
        self.assertEqual(orbit, render())

    @unittest.skipUnless(os.getenv("PYMTIGER_TEST_GL") == "1", "OpenGL 3.3")
    def test_native_parity(self):
        self.camera.look(.13, .08)
        options = dict(width=32, height=20, camera=self.camera, bounces=1)
        cpu = self.scene.render_pc(driver="cpu", **options)
        gpu = self.scene.render_pc(driver="opengl", **options)
        self.assertEqual(len(cpu), len(gpu))
        self.assertLess(sum(abs(a-b) for a, b in zip(cpu, gpu)) / len(cpu), 2)
