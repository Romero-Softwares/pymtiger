import unittest

from pymtiger.mobile.camera import camera_action


class CameraTest(unittest.TestCase):
    def test_without_hardware(self):
        for granted in (True, False):
            self.assertEqual(camera_action(False, granted), "unavailable")

    def test_denied_and_blocked(self):
        self.assertEqual(camera_action(True, False), "request")
        self.assertEqual(camera_action(True, False, blocked=True), "settings")

    def test_grant_then_revoke(self):
        self.assertEqual(camera_action(True, True, blocked=True), "preview")
        self.assertEqual(camera_action(True, False), "request")
