import unittest
from unittest.mock import Mock, patch

from pymtiger.native_ui import Window
from pymtiger.accessibility import announcement
from pymtiger.atspi import attach, snapshot
from pymtiger.ui import App, Page, TreeView


class TreeViewNavigationTests(unittest.TestCase):
    def test_parent_child_navigation_preserves_nested_collapse_and_change_events(self):
        tree = TreeView("dest", "Destino", ("A/B/C", "A/B/D", "A/E", "Z"), default="A")
        view = Window(App("Teste", Page("Página", (tree,))))
        view.set_focus(("f", 0))
        changes = []
        view.session.on(tree, "change", lambda s, field, value: changes.append(value))
        for key, expected in (
            ("Right", "A/B"), ("Right", "A/B/C"), ("Down", "A/B/D"),
            ("Right", "A/B/D"), ("Left", "A/B"), ("Left", "A/B"),
            ("Left", "A"), ("Left", "A"), ("Left", "A"),
            ("Right", "A"), ("Right", "A/B"), ("Down", "A/E"),
        ):
            view.key(key)
            self.assertEqual(view.session.values["dest"], expected)
        self.assertEqual(view.collapsed[id(tree)], {"A/B"})
        self.assertEqual(changes, ["A/B", "A/B/C", "A/B/D", "A/B", "A", "A/B", "A/E"])

    def test_home_end_and_tab_reveal_selected_visible_row(self):
        paths = tuple(f"A/{i:02}" for i in range(30)) + ("Z/last",)
        tree = TreeView("dest", "Destino", paths, default="Z")
        view = Window(App("Teste", Page("Página", (tree,))))
        view.resize(360, 220)
        for key, expected in (("Tab", "Z"), ("Left", "Z"), ("Home", "A"),
                              ("End", "Z"), ("Up", "A/29"), ("Left", "A")):
            view.key(key)
            self.assertEqual(view.session.values["dest"], expected)
            nodes = tree.visible(view.collapsed.get(id(tree), ()))
            top = view.boxes["f", 0][1] + 32 * nodes.index(expected)
            self.assertGreaterEqual(top, view.header)
            self.assertLessEqual(top + 32, view.bottom)

    def test_tree_notifies_translated_name_changes_without_moving_focus(self):
        tree = TreeView("dest", "Destino", ("A/B", "C"))
        view = Window(App("Teste", Page("Página", (tree,))))
        view.set_focus(("f", 0))
        bus = Mock()
        bus.call.return_value = (("bus", "/root"),)
        bus.receive.return_value = None
        with patch.dict("os.environ", PYMTIGER_ATSPI="1"), \
                patch("pymtiger._bus.accessibility_bus", return_value=bus):
            update = attach(view, None)
        path, = snapshot(view)
        self.assertEqual(announcement(view), "Destino, sem seleção")
        view.session.set_language("en", {"Destino": "Destination", "sem seleção": "no selection",
                                         "expandido": "expanded", "recolhido": "collapsed",
                                         "A/B": "ignored"})
        for key, text in ((None, "no selection"), ("Down", "A, expanded"),
                          ("Left", "A, collapsed"), ("Right", "A, expanded"), ("Right", "A/B")):
            if key:
                view.key(key)
            expected = "Destination, " + text
            self.assertEqual(announcement(view), expected)
            self.assertEqual(snapshot(view)[path][:2], (expected, (65, "tree")))
            update()
            update()
            bus.send.assert_called_once_with(
                4, {1: ("o", path), 2: ("s", "org.a11y.atspi.Event.Object"),
                    3: ("s", "PropertyChange")}, "siiva{sv}", "accessible-name",
                0, 0, ("s", expected), [])
            bus.send.reset_mock()

    def test_left_and_right_collapse_and_expand_keyboard_tree(self):
        tree = TreeView("destination", "Destino", ("A/B", "A/C", "D"), default="A")
        view = Window(App("Teste", Page("Página", (tree,))))
        view.set_focus(("f", 0))
        self.assertEqual(announcement(view), "Destino, A, expandido")

        view.key("Left")
        collapsed = view.collapsed[id(tree)]
        self.assertEqual(tree.visible(collapsed), ("A", "D"))
        self.assertEqual(announcement(view), "Destino, A, recolhido")

        view.key("Down")
        self.assertEqual(view.session.values["destination"], "D")
        view.key("Up")
        self.assertEqual(view.session.values["destination"], "A")

        view.key("Right")
        self.assertEqual(tree.visible(collapsed), ("A", "A/B", "A/C", "D"))
        self.assertEqual(announcement(view), "Destino, A, expandido")

    def test_pointer_toggles_only_the_branch_indicator(self):
        tree = TreeView("destination", "Destino", ("A/B", "A/C", "D"), default="A")
        view = Window(App("Teste", Page("Página", (tree,))))

        for expected in (("A", "D"), ("A", "A/B", "A/C", "D")):
            left, top, _, _ = view.boxes["f", 0]
            point = left + 4, top + 4
            for down in (True, False):
                view.pointer(*point, (view.width, view.height), down)
            self.assertEqual(tree.visible(view.collapsed[id(tree)]), expected)


if __name__ == "__main__":
    unittest.main()
