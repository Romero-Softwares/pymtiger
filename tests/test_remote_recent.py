from pathlib import Path
import unittest
from unittest.mock import Mock

from exemplos.remote.rede import Seletor
from pymtiger.remote.recent import RecentDevices


class RecentTests(unittest.TestCase):
    def test_order_and_duplicate_offers(self):
        recent = RecentDevices()
        for name in "ABCDB":
            recent.remember(name)
        self.assertEqual(recent.names, ["B", "D", "C"])
        self.assertIn("Sem confirmação", recent.line(0))
        offers = {"1": "A", "2": "B", "3": "B"}
        self.assertEqual(recent.update(offers), [("2", "B"), ("3", "B"), ("1", "A")])
        self.assertIn("2 PCs", recent.line(0))
        self.assertIn("Offline", recent.line(1))
        self.assertEqual(recent.update(offers, ("3", "B"))[0], ("3", "B"))

    def test_reoffer_and_history(self):
        panel = Seletor(Path("."), account_first=True)
        panel.account = Mock()
        panel.account.devices.side_effect = [{"old": "PC"}, {}, {"new": "PC"}, OSError()]
        panel.update_list()
        panel.join({}, {})
        panel.task.join(3)
        self.assertFalse(panel.recent.names)
        panel.view.on_connected()
        panel.view = None
        panel.refresh()
        for expected in ("Offline", "Online", "Sem confirmação"):
            panel.list_devices({}, {})
            panel.task.join(3)
            panel.refresh()
            self.assertIn(expected, panel.recent.line(0))
            self.assertEqual(panel.codes, [("new", "PC")] if expected == "Online" else [])
        panel.logout({}, {})
        self.assertFalse(panel.recent.names)

    def test_idle_list_stays_still_after_recovery(self):
        panel = Seletor(Path("."), account_first=True)
        panel.account = Mock()
        panel.account.devices.return_value = {"1": "PC"}
        panel.next_check = 0
        panel.refresh()
        panel.task.join(3)
        panel.refresh()
        self.assertIsNone(panel.next_check)
        self.assertFalse(panel.shimmer)
        self.assertIsNone(panel.task)
        panel.account.devices.assert_called_once_with()
