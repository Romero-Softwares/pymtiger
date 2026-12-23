import sys
import unittest
from unittest.mock import patch

from exemplos.dados.exemplo_sinais import demo
from pymtiger.qt import Window
from pymtiger.accessibility import announcement


class PanelAccessibility(unittest.TestCase):
    def test_keyboard_and_toggle(self):
        view = Window(demo())
        view.key("Tab")
        self.assertEqual(announcement(view), "Ampliar")
        view.height = 100
        view.focus_item("Ajuste vertical")
        before = announcement(view)
        view.key("Return")
        self.assertNotEqual(before, announcement(view))
        focused = [item for item in view.accessible_items() if item[3] & 4096]
        self.assertEqual(len(focused), 1)
        self.assertEqual(focused[0][2], "check box")
        self.assertTrue(focused[0][3] & (1 << 25))

    @unittest.skipUnless(sys.platform == "win32", "Windows UI Automation")
    def test_focus_event(self):
        from pymtiger import uia
        view = Window(demo())
        tree = uia.Tree(123)
        with patch.object(uia.user, "ClientToScreen"), patch.object(
                uia.user, "GetFocus", return_value=123) as active, patch.object(
                uia.uia, "UiaClientsAreListening", return_value=True), patch.object(
                uia.uia, "UiaRaiseAutomationEvent") as event:
            tree.update(view, 120, announce=False)
            button = tree.providers["panel/Ampliar"]
            tree.focus(view, button.number)
            tree.update(view, 120)
            tree.update(view, 120)
            event.assert_called_once_with(button.interfaces[uia.SIMPLE], 20005)
            active.return_value = None
            tree.update(view, 120)
            self.assertFalse(tree.nodes["panel/Ampliar"][2] & 4096)
            active.return_value = 123
            tree.update(view, 120)
            self.assertEqual(event.call_count, 2)
