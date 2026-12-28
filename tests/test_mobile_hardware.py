import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from pymtiger.mobile.hardware import (
    android_features, android_last_gps, android_paired_devices, android_sensor, android_usb_devices,
)


class HardwareTest(unittest.TestCase):
    def test_bridge_can_be_initialized_after_import(self):
        from pymtiger.mobile import hardware
        bridge = SimpleNamespace(android_features=None)
        with patch.dict(sys.modules, tiger_bridge=bridge):
            self.assertIsNone(hardware.android_features())
            bridge.android_features = '{"gps":true}'
            self.assertEqual(hardware.android_features(), {"gps": True})

    def test_public_api(self):
        from pymtiger.mobile import hardware
        self.assertEqual(set(hardware.__all__), {
            name for name in vars(hardware) if name.startswith("android_")
        })

    def test_without_android_or_with_older_bridge(self):
        for bridge in (None, SimpleNamespace()):
            with patch.dict(sys.modules, tiger_bridge=bridge):
                self.assertIsNone(android_features())
                self.assertIsNone(android_sensor("light"))
                self.assertIsNone(android_last_gps())
                self.assertIsNone(android_paired_devices())
                self.assertIsNone(android_usb_devices())

    def test_sensor_rejects_other_operations(self):
        for name in ("gps", "usb", "paired", "unknown"):
            with self.assertRaises(ValueError):
                android_sensor(name)

    def test_sensor_pending_then_sample(self):
        sample = {"status": "ok", "values": [42.0], "unit": "lx"}
        replies = iter([{"status": "pending"}, sample])
        bridge = SimpleNamespace(android_query=lambda name: next(replies))
        with patch.dict(sys.modules, tiger_bridge=bridge):
            self.assertEqual(android_sensor("light")["status"], "pending")
            self.assertEqual(android_sensor("light"), sample)

    def test_device_queries(self):
        responses = {"usb": {"status": "ok", "devices": []},
                     "gps": {"status": "no_fix"}, "paired": {"status": "permission_denied"}}
        with patch.dict(sys.modules, tiger_bridge=SimpleNamespace(android_query=responses.__getitem__)):
            self.assertEqual(android_usb_devices(), responses["usb"])
            self.assertEqual(android_last_gps(), responses["gps"])
            self.assertEqual(android_paired_devices(), responses["paired"])

    def test_independent_snapshots(self):
        bridge = SimpleNamespace(android_features='{"ble":false,"gps":true}')
        with patch.dict(sys.modules, tiger_bridge=bridge):
            first = android_features()
            self.assertIs(first["ble"], False)
            first.clear()
            self.assertEqual(android_features(), {"ble": False, "gps": True})

    def test_io_packets(self):
        from pymtiger.mobile import hardware as hw
        address = "aa:bb:cc:dd:ee:ff"
        uuid = "0000180f-0000-1000-8000-00805f9b34fb"
        bridge = SimpleNamespace(android_transfer=lambda op, args: (op, args[0]))
        with patch.dict(sys.modules, tiger_bridge=bridge):
            self.assertEqual(hw.android_gps_fix(500), ("start", {"kind": "gps", "timeout": 500}))
            self.assertEqual(hw.android_result(uuid), ("poll", uuid))
            packet = hw.android_bluetooth(address, read=8, data=b"\x00\xff")[1]
            self.assertEqual(packet["data"], "00ff")
            self.assertEqual(packet["address"], address.upper())
            self.assertEqual(hw.android_ble(address, uuid, uuid)[1]["data"], "")
            self.assertEqual(hw.android_ble(address, uuid, uuid, b"x")[1]["data"], "78")
            self.assertEqual(hw.android_usb_bulk(1, 0, 129, read=64)[1]["read"], 64)
            self.assertEqual(hw.android_usb_bulk(1, 0, 2, data=b"\x01")[1]["data"], "01")

    def test_invalid_io(self):
        from pymtiger.mobile import hardware as hw
        address = "aa:bb:cc:dd:ee:ff"
        uuid = "0000180f-0000-1000-8000-00805f9b34fb"
        for call in (lambda: hw.android_gps_fix(0), lambda: hw.android_gps_fix(60001),
                     lambda: hw.android_result("invalid"), lambda: hw.android_bluetooth(address),
                     lambda: hw.android_bluetooth("bad", read=1),
                     lambda: hw.android_ble(address, uuid, uuid, bytes(21)),
                     lambda: hw.android_usb_bulk(0, 0, 129, data=b"x"),
                     lambda: hw.android_usb_bulk(0, 0, 2, read=10),
                     lambda: hw.android_usb_bulk(0, 0, 129, read=16385)):
            with self.assertRaises(ValueError):
                call()

    def test_old_bridge_does_not_start_io(self):
        from pymtiger.mobile.hardware import android_gps_fix
        with patch.dict(sys.modules, tiger_bridge=SimpleNamespace(android_query=self.fail)):
            self.assertIsNone(android_gps_fix())
