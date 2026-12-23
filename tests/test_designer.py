import sys
import unittest

from pymtiger.designer import LayoutDesigner, LayoutGeometry
from pymtiger.ui import DARK, Column, Field, Grid, Label, Row, Tabs, Theme


class DesignerWindowTests(unittest.TestCase):
    def test_native_events_preview_move_and_commit_once_at_release_position(self):
        import struct
        from pymtiger.wayland import dispatch

        a, b, c = Label("A"), Label("B"), Label("C")
        original = LayoutDesigner(Column(a, b, c))
        current = original.move(0, 1).undo()
        view = current.editor(300, theme=DARK)

        def event(kind, y):
            data = struct.pack("=I12xB3xii", kind, 1, 5, y)
            dispatch(view, data, None)

        self.assertFalse(view.mouse_move(5, 5))
        event(0x401, 5)  # SDL_MOUSEBUTTONDOWN
        self.assertIn(DARK.accent.encode(), view.svg)
        self.assertNotIn(DARK.success.encode(), view.svg)
        event(0x400, 55)  # SDL_MOUSEMOTION
        self.assertIn(DARK.success.encode(), view.svg)
        self.assertIs(view.designer, current)
        self.assertTrue(view.designer.can_redo)
        event(0x402, 105)  # SDL_MOUSEBUTTONUP sem outro movimento
        changed = view.designer
        self.assertEqual(changed.layout.children, (b, c, a))
        self.assertFalse(changed.can_redo)
        self.assertIs(changed.undo().layout, original.layout)
        self.assertFalse(changed.undo().can_undo)
        self.assertNotIn(DARK.accent.encode(), view.svg)
        self.assertNotIn(DARK.success.encode(), view.svg)
        event(0x402, 55)
        self.assertIs(view.designer, changed)

    def test_docking_edge_matches_drop_across_grids(self):
        a, b, c = Label("A"), Label("B"), Label("C")
        original = LayoutDesigner(Column(Row(a, b), c))
        view = original.editor(500, side="left")
        view.pointer(270, 5, None, True)
        self.assertTrue(view.mouse_move(10, 55))
        markers = [cmd.args[:4] for cmd in view.frame.commands
                   if cmd.operation == "rect" and cmd.args[4] == Theme().success]
        self.assertEqual(markers, [(0, 50, 500, 38), (0, 50, 5, 38)])
        view.pointer(10, 55, None, False)
        self.assertEqual(view.designer.layout, original.dock((0, 1), (1,), side="left").layout)
        self.assertIs(view.designer.undo().layout, original.layout)
        with self.assertRaises(ValueError):
            original.editor(500, side="middle")

    def test_sdl_arrows_change_edge_without_moving_or_editing_until_drop(self):
        import struct
        from pymtiger.wayland import dispatch

        original = LayoutDesigner(Column(Row(Label("A"), Label("B")), Label("C")))
        current = original.move(0, 1).undo()
        view = current.editor(500, theme=DARK)
        view.pointer(270, 5, None, True)
        view.mouse_move(10, 55)
        self.assertNotIn(DARK.success.encode(), view.svg)
        for code, side, marker in ((80, "left", (0, 50, 5, 38)),
                                   (79, "right", (495, 50, 5, 38)),
                                   (82, "top", (0, 50, 500, 5)),
                                   (81, "bottom", (0, 83, 500, 5))):
            with self.subTest(side=side):
                dispatch(view, struct.pack("=I16xiH", 0x300, (1 << 30) | code, 0), None)
                marks = [cmd.args[:4] for cmd in view.frame.commands
                         if cmd.operation == "rect" and cmd.args[4] == DARK.success]
                self.assertEqual(marks, [(0, 50, 500, 38), marker])
                self.assertIs(view.designer, current)
                self.assertTrue(current.can_redo)
        view.pointer(10, 55, None, False)
        self.assertEqual(view.designer.layout, current.dock((0, 1), (1,), side="bottom").layout)
        self.assertFalse(view.designer.can_redo)
        self.assertIs(view.designer.undo().layout, original.layout)
        self.assertFalse(view.designer.undo().can_undo)

    def test_backspace_returns_to_sibling_reordering_during_drag(self):
        a, b, c = Label("A"), Label("B"), Label("C")
        current = LayoutDesigner(Column(Row(a, b), c)).move(0, 1).undo()
        view = current.editor(500, side="right")
        view.pointer(5, 5, None, True)
        view.mouse_move(5, 55)
        self.assertIn(Theme().success.encode(), view.svg)
        view.key("BackSpace")
        self.assertNotIn(Theme().success.encode(), view.svg)
        view.pointer(5, 55, None, False)
        self.assertIs(view.designer, current)
        self.assertTrue(current.can_redo)
        view.pointer(5, 5, None, True)
        view.mouse_move(5, 55)
        self.assertIn(Theme().success.encode(), view.svg)
        view.mouse_move(270, 5)
        view.key("BackSpace")
        view.pointer(270, 5, None, False)
        self.assertEqual(view.designer.layout, Column(Row(b, a), c))

    def test_edge_override_ends_at_cancel_and_idle_keys_do_not_change_default(self):
        current = LayoutDesigner(Column(Label("A"), Label("B"))).move(0, 1).undo()
        view = current.editor(500, side="left")
        view.pointer(5, 5, None, True)
        view.key("Down")
        view.mouse_move(5, 55)
        view.key("Escape")
        view.pointer(5, 55, None, False)
        self.assertIs(view.designer, current)
        self.assertTrue(current.can_redo)
        view.key("Up")
        view.pointer(5, 5, None, True)
        view.pointer(5, 55, None, False)
        self.assertEqual(view.designer.layout, current.dock((0,), (1,), side="left").layout)

    @unittest.skipUnless(sys.platform == "win32", "Win32")
    def test_win32_arrow_changes_docking_in_hidden_editor_window(self):
        from unittest.mock import patch
        from pymtiger import win32_ui

        current = LayoutDesigner(Column(Label("A"), Label("B")))
        view = current.editor(500, side="top")
        user = win32_ui.user

        def drag(hwnd, mode):
            dpi = win32_ui.window_dpi(hwnd) if win32_ui.window_dpi else 96
            start = (10 << 16) | 10
            end = ((60 * dpi // 96) << 16) | 10
            for message, key, point in ((0x201, 1, start), (0x200, 1, end),
                                        (0x100, 0x27, 1),  # WM_KEYDOWN, VK_RIGHT
                                        (0x202, 0, end), (0x10, 0, 0)):
                self.assertTrue(user.PostMessageW(hwnd, message, key, point))

        # A fila e a janela são reais, sem exibir a vista nem tomar o foco.
        with patch.object(user, "ShowWindow", side_effect=drag), \
                patch.object(user, "IsWindowVisible", return_value=True):
            result = view.run()
        self.assertEqual(result.layout, current.dock((0,), (1,), side="right").layout)
        self.assertIs(result.undo().layout, current.layout)

    def test_cancellation_clears_preview_and_ignores_late_release(self):
        branch = LayoutDesigner(Row(Label("A"), Label("B"))).move(0, 1)
        current = branch.undo()
        for reason in ("Escape", "leave", "focus", "resize"):
            with self.subTest(reason=reason):
                view = current.editor(500)
                view.pointer(5, 5, None, True)
                view.mouse_move(270, 5)
                self.assertIn(Theme().success.encode(), view.svg)
                if reason == "Escape":
                    view.key("Escape")
                elif reason == "leave":
                    view.mouse_leave()
                elif reason == "focus":
                    view.release_controls()
                else:
                    view.resize(300, 100)
                self.assertNotIn(Theme().accent.encode(), view.svg)
                self.assertNotIn(Theme().success.encode(), view.svg)
                self.assertFalse(view.mouse_move(5, 5))
                end = (5, 55) if reason == "resize" else (270, 5)
                view.pointer(*end, None, False)
                self.assertIs(view.designer, current)
                self.assertIs(view.designer.redo().layout, branch.layout)

    def test_invalid_origins_and_drops_preserve_history(self):
        tabs = Tabs("tab", "Abas", ("A", "B"), content={"A": Field("child", "Filho")})
        current = LayoutDesigner(Column(Label("A"), tabs)).move(0, 1).undo()
        view = current.editor(300, {"tab": "A"}, side="bottom")
        idle = view.svg
        for y in (42, 50 + tabs.height + 12):
            with self.subTest(y=y):
                view.pointer(5, y, None, True)
                self.assertFalse(view.mouse_move(5, 5))
                view.pointer(5, 5, None, False)
                self.assertIs(view.designer, current)
                view.pointer(5, 5, None, True)
                view.mouse_move(5, 55)
                self.assertIn(Theme().success.encode(), view.svg)
                view.mouse_move(5, y)
                self.assertNotIn(Theme().success.encode(), view.svg)
                view.pointer(5, y, None, False)
                self.assertEqual(view.svg, idle)
                self.assertIs(view.designer, current)
                self.assertTrue(view.designer.can_redo)

    def test_scroll_keeps_origin_and_rejects_release_outside_viewport(self):
        a, b = Label("A"), Label("B")
        original = LayoutDesigner(Column(a, b))
        view = original.editor(300)
        view.resize(300, 38)
        view.pointer(5, 5, None, True)
        view.pointer(5, 55, None, False)
        self.assertIs(view.designer, original)
        view.pointer(5, 5, None, True)
        view.wheel(50)
        self.assertIn(Theme().success.encode(), view.svg)
        view.pointer(5, 5, None, False)
        self.assertEqual(view.designer.layout.children, (b, a))


class LayoutDesignerTests(unittest.TestCase):
    def test_drag_preview_distinguishes_equal_labels_and_keeps_redo_until_drop(self):
        from pymtiger.svg import render

        first, second = Label("A & B"), Label("A & B")
        original = LayoutDesigner(Row(first, second, weights=(2, 3)))
        previous = original.move(0, 1)
        current = previous.undo()
        frame = current.drag_preview(300, (5, 5), (5, 55), theme=DARK)
        self.assertEqual((frame.width, frame.height), (300, 88))
        boxes = [cmd.args[:5] for cmd in frame.commands if cmd.operation == "rect"]
        self.assertIn((0, 0, 300, 38, DARK.accent), boxes)
        self.assertIn((0, 50, 300, 38, DARK.success), boxes)
        self.assertEqual(render(frame, "sans-serif").count("A &amp; B"), 2)
        self.assertIs(current.redo().layout, previous.layout)
        self.assertFalse(current.can_undo)
        dropped = current.drag(300, (5, 5), (5, 55))
        self.assertIs(dropped.layout.children[0], second)
        self.assertFalse(dropped.can_redo)
        self.assertIs(dropped.undo().layout, original.layout)

    def test_drag_preview_marks_only_the_requested_docking_edge(self):
        a, b, c = Label("A"), Label("B"), Label("C")
        designer = LayoutDesigner(Column(Row(a, b), c))
        for side, marker in (("left", (0, 50, 5, 38)), ("right", (495, 50, 5, 38)),
                             ("top", (0, 50, 500, 5)), ("bottom", (0, 83, 500, 5))):
            with self.subTest(side=side):
                frame = designer.drag_preview(500, (270, 5), (10, 55), side=side)
                marks = [cmd.args[:4] for cmd in frame.flattened()
                         if cmd.operation == "rect" and cmd.args[4] == Theme().success]
                self.assertEqual(marks, [(0, 50, 500, 38), marker])
                dropped = designer.drag(500, (270, 5), (10, 55), side=side)
                self.assertEqual(dropped.layout, designer.dock((0, 1), (1,), side=side).layout)
        with self.assertRaises(ValueError):
            designer.drag_preview(500, (270, 5), (10, 55), side="middle")

    def test_drag_preview_omits_unavailable_targets_and_does_not_call_labels(self):
        from pymtiger.svg import render

        tabs = Tabs("tab", "Abas", ("A", "B"), content={"A": Field("child", "Filho")})
        designer = LayoutDesigner(Column(Row(Label(lambda state: self.fail()), Label("B")), tabs))
        values = {"tab": "A"}
        child = (5, 50 + tabs.height + 12)
        for end, side in [((5, 5), None), ((5, 42), None), ((5, 55), None), (child, "top")]:
            with self.subTest(end=end, side=side):
                frame = designer.drag_preview(500, (5, 5), end, values, side=side)
                svg = render(frame)
                self.assertIn("Filho", svg)
                self.assertIn(Theme().accent, svg)
                self.assertNotIn(Theme().success, svg)
                self.assertIs(designer.drag(500, (5, 5), end, values, side=side), designer)
        frame = designer.drag_preview(500, child, (5, 5), values, side="left")
        self.assertNotIn(Theme().accent, render(frame))
        self.assertNotIn(Theme().success, render(frame))

    def test_dock_panel_across_branches_is_one_reversible_edit(self):
        panel = Column(Field("a", "A"), Field("b", "B"), gap=7)
        anchor, other = Label("Centro"), Label("Fora")
        right = Row(anchor, other, weights=(3, 2), gap=9, min_width=120)
        original = LayoutDesigner(Row(Column(panel), right, weights=(1, 4)))
        docked = original.dock((0, 0), (1, 0), side="bottom")
        self.assertEqual(docked.layout.weights, (4,))
        branch, = docked.layout.children
        self.assertIsInstance(branch, Row)
        self.assertEqual((branch.weights, branch.gap, branch.min_width), ((3, 2), 9, 120))
        pair, preserved = branch.children
        self.assertIs(preserved, other)
        self.assertIsInstance(pair, Column)
        self.assertEqual(pair.children, (anchor, panel))
        self.assertIs(pair.children[1], panel)
        self.assertIs(docked.undo().layout, original.layout)
        self.assertIs(docked.undo().redo().layout, docked.layout)
        self.assertFalse(docked.undo().can_undo)

    def test_dock_all_four_sides_and_wrap_for_narrow_preview(self):
        panel, anchor = Label("Painel"), Label("Centro")
        original = LayoutDesigner(Column(anchor, panel))
        for side in ("left", "right", "top", "bottom"):
            with self.subTest(side=side):
                docked = original.dock((1,), (0,), side=side)
                pair, = docked.layout.children
                horizontal = side in ("left", "right")
                self.assertIsInstance(pair, Row if horizontal else Column)
                first, second = docked.geometry(500).boxes
                self.assertIs(first[0], panel if side in ("left", "top") else anchor)
                self.assertEqual(first[2] == second[2], horizontal)
                self.assertEqual(first[1] == second[1], not horizontal)
                self.assertEqual([b[2] for b in docked.geometry(300).boxes], [0, 50])

    def test_dock_preserves_other_weights_and_distinguishes_equal_labels(self):
        a, b, c = Label("Igual"), Label("Igual"), Label("Fim")
        original = LayoutDesigner(Column(Row(a, b, c, weights=(2, 5, 1)), Label("Alvo")))
        docked = original.dock((0, 1), (1,))
        branch, pair = docked.layout.children
        self.assertIs(branch.children[0], a)
        self.assertEqual(branch.weights, (2, 1))
        self.assertIs(pair.children[1], b)
        self.assertEqual(len(tuple(docked.layout.leaves())), 4)

    def test_dock_rejects_cycles_and_invalid_paths_without_losing_redo(self):
        original = LayoutDesigner(Row(Column(Label("A")), Label("B")))
        current = original.dock((0,), (1,)).undo()
        for source, target in [((0,), (0, 0)), ((0, 0), (0,)), ((), (1,)),
                               ((0,), (1, 0)), ((2,), (1,)), ((True,), (0,))]:
            with self.subTest(source=source, target=target), self.assertRaises(ValueError):
                current.dock(source, target)
        with self.assertRaises(TypeError):
            current.dock([0], (1,))
        with self.assertRaises(ValueError):
            current.dock((0,), (1,), side="middle")
        self.assertIs(current.dock((0,), (0,)), current)
        self.assertTrue(current.can_redo)
        self.assertFalse(current.dock((1,), (0,)).can_redo)

    def test_geometry_hit_test_matches_half_open_boxes_and_shorter_controls(self):
        label, field = Label("Nome"), Field("name", "Nome")
        measured = LayoutDesigner(Row(label, field, gap=10)).geometry(410)
        self.assertIs(measured.hit_test(0, 0), label)
        self.assertIs(measured.hit_test(199.5, 37.5), label)
        self.assertIs(measured.hit_test(210, 0), field)
        self.assertIs(measured.hit_test(409, 57), field)
        for point in ((-1, 0), (0, -1), (0, 38), (200, 10), (210, 58), (410, 10)):
            self.assertIsNone(measured.hit_test(*point))
        for bad in (True, "1", float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                measured.hit_test(bad, 1)

    def test_drag_reorders_weighted_siblings_after_responsive_wrap(self):
        a, b, c = Field("a", "A"), Field("b", "B"), Field("c", "C")
        row = Row(a, b, c, weights=(2, 4, 6))
        sibling = Label("Fora")
        designer = LayoutDesigner(Column(row, sibling))
        for width, end in ((700, (600, 12)), (400, (10, 72))):
            with self.subTest(width=width):
                moved = designer.drag(width, (10, 10), end)
                updated, other = moved.layout.children
                self.assertEqual(updated.children, (b, c, a))
                self.assertEqual(updated.weights, (4, 6, 2))
                self.assertIs(other, sibling)
                self.assertIs(moved.undo().layout, designer.layout)
                self.assertIs(moved.undo().redo().layout, moved.layout)
                self.assertIs(moved.geometry(width).hit_test(*end), a)

    def test_drag_ignores_empty_and_unrelated_targets_without_losing_redo(self):
        row = Row(Field("a", "A"), Field("b", "B"))
        original = LayoutDesigner(Column(row, Label("Fora")))
        designer = original.move(0, 1, path=(0,)).undo()
        for start, end in (((0, 1), (0, 71)), ((0, 1), (199, 1)),
                           ((0, 1), (100, 3)), ((1, -1), (1, 0))):
            self.assertIs(designer.drag(400, start, end), designer)
        self.assertTrue(designer.can_redo)

    def test_drag_distinguishes_equal_labels_and_ignores_tab_contents(self):
        a, b = Label("Mesmo"), Label("Mesmo")
        moved = LayoutDesigner(Row(a, b)).drag(400, (0, 1), (399, 1))
        self.assertIs(moved.layout.children[0], b)
        self.assertIs(moved.layout.children[1], a)
        child = Field("child", "Filho")
        tabs = Tabs("tab", "Abas", ("A", "B"), content={"A": child})
        designer = LayoutDesigner(Row(tabs, a))
        values = {"tab": "A"}
        point = (4, tabs.height + 12)
        self.assertIs(designer.geometry(400, values).hit_test(*point), child)
        self.assertIsNone(designer.geometry(400, {"tab": "B"}).hit_test(*point))
        self.assertIs(designer.drag(400, point, (300, 5), values), designer)
        self.assertIs(designer.drag(400, point, (300, 5), values, side="left"), designer)

    def test_drag_across_grids_requires_explicit_side(self):
        a, b, c = Label("A"), Label("B"), Label("C")
        original = LayoutDesigner(Column(Row(a, b), c))
        for width, start, end in ((500, (270, 5), (10, 55)), (300, (10, 55), (10, 105))):
            with self.subTest(width=width):
                self.assertIs(original.drag(width, start, end), original)
                moved = original.drag(width, start, end, side="right")
                self.assertEqual(tuple(moved.layout.leaves()), (a, c, b))
                self.assertEqual(moved.layout, original.dock((0, 1), (1,)).layout)
                self.assertIs(moved.undo().layout, original.layout)
                self.assertIs(moved.drag(width, (1, 1), (1, 40), side="left"), moved)

    def test_nested_row_and_column_keep_property_constraints_after_edits(self):
        from pymtiger.property_editor import PropertyEditor

        row = Row(Field("a", "A"), Field("b", "B"), gap=5,
                  min_width=95, weights=(2, 7))
        sibling = Field("outside", "Fora")
        original = LayoutDesigner(Column(sibling, row, gap=18))
        moved = original.move(0, 1, path=(1,))
        edited = moved.replace(0, Field("b", "Beta"), path=(1,))

        for state in (moved, edited, edited.undo(), edited.undo().redo()):
            outer = state.layout
            inner = outer.children[1]
            self.assertIsInstance(outer, Column)
            self.assertIsInstance(inner, Row)
            self.assertIs(outer.children[0], sibling)
            self.assertEqual((outer.gap, inner.gap, inner.min_width), (18, 5, 95))
            self.assertEqual(inner.weights, (7, 2))
            for grid, editable in ((outer, {"gap"}), (inner, {"gap", "min_width"})):
                specs = PropertyEditor(grid).properties()
                self.assertEqual({s.name for s in specs if s.editable}, editable)
        self.assertIs(edited.undo().undo().layout, original.layout)

    def test_move_preserves_weights_and_does_not_mutate_original(self):
        first, second, third = (Field("first", "Primeiro"),
                                Field("second", "Segundo"),
                                Field("third", "Terceiro"))
        designer = LayoutDesigner(Grid((first, second, third), columns=3,
                                        weights=(1, 2, 3)))

        moved = designer.move(0, 2)

        self.assertEqual(designer.layout.children, (first, second, third))
        self.assertEqual(moved.layout.children, (second, third, first))
        self.assertEqual(moved.layout.weights, (2, 3, 1))

    def test_replace_and_preview_share_native_and_web_layout(self):
        before = Field("name", "Antes")
        designer = LayoutDesigner(Grid((before,), columns=1))
        replaced = designer.replace(0, Field("name", "Depois"))

        native = replaced.preview("Editor")
        html = replaced.html("Editor")

        self.assertNotIn(b"Antes", native.svg)
        self.assertIn(b"Depois", native.svg)
        self.assertNotIn("Antes", html)
        self.assertIn("Depois", html)

    def test_nested_layouts_are_previewed(self):
        nested = Grid((Field("a", "A"), Field("b", "B")), columns=2)
        designer = LayoutDesigner(Grid((nested,), columns=1))

        self.assertIn(b"A", designer.preview().svg)
        self.assertIn("B", designer.html())

    def test_nested_grid_move_and_replace_preserve_other_branches(self):
        first, second = Field("a", "A"), Field("b", "B")
        inner = Grid((first, second), columns=2, weights=(1, 3))
        sibling = Field("outside", "Fora")
        designer = LayoutDesigner(Grid((inner, sibling), columns=2))

        moved = designer.move(0, 1, path=(0,))
        edited = moved.replace(0, Field("b", "B editado"), path=(0,))

        self.assertEqual(designer.layout.children[0].children, (first, second))
        self.assertEqual(moved.layout.children[0].children, (second, first))
        self.assertEqual(moved.layout.children[0].weights, (3, 1))
        self.assertEqual(edited.layout.children[1], sibling)
        self.assertEqual(edited.layout.children[0].children[0].label, "B editado")

    def test_nested_edits_undo_and_redo_restore_snapshots_and_weights(self):
        first, second = Field("a", "A"), Field("b", "B")
        inner = Grid((first, second), columns=2, weights=(1, 3))
        original = LayoutDesigner(Grid((inner, Field("outside", "Fora")), columns=2))

        moved = original.move(0, 1, path=(0,))
        replaced = moved.replace(1, Field("b", "B editado"), path=(0,))
        undo_replace = replaced.undo()
        undo_move = undo_replace.undo()
        redo_move = undo_move.redo()
        redo_replace = redo_move.redo()

        self.assertTrue(replaced.can_undo)
        self.assertFalse(replaced.can_redo)
        self.assertEqual(undo_replace.layout, moved.layout)
        self.assertEqual(undo_move.layout, original.layout)
        self.assertEqual(undo_move.layout.children[0].weights, (1, 3))
        self.assertTrue(undo_move.can_redo)
        self.assertFalse(undo_move.can_undo)
        self.assertEqual(redo_move.layout, moved.layout)
        self.assertEqual(redo_move.layout.children[0].weights, (3, 1))
        self.assertEqual(redo_replace.layout, replaced.layout)
        self.assertFalse(redo_replace.can_redo)
        self.assertTrue(redo_replace.can_undo)
        self.assertIs(undo_move.undo(), undo_move)
        self.assertIs(redo_replace.redo(), redo_replace)

    def test_edit_after_undo_discards_the_old_redo_branch(self):
        first, second, third = (Field("a", "A"), Field("b", "B"),
                                Field("c", "C"))
        original = LayoutDesigner(Grid((first, second, third), columns=3,
                                        weights=(1, 2, 3)))

        moved = original.move(0, 2)
        branched = moved.undo().replace(1, Field("b", "B novo"))
        restored = branched.undo()
        reapplied = restored.redo()

        self.assertFalse(branched.can_redo)
        self.assertTrue(branched.can_undo)
        self.assertEqual(branched.layout.children,
                         (first, Field("b", "B novo"), third))
        self.assertEqual(branched.layout.weights, (1, 2, 3))
        self.assertEqual(restored.layout, original.layout)
        self.assertTrue(restored.can_redo)
        self.assertEqual(reapplied.layout, branched.layout)
        self.assertFalse(reapplied.can_redo)
        self.assertNotEqual(reapplied.layout, moved.layout)

    def test_preview_renders_the_reapplied_branch_on_both_surfaces(self):
        original = LayoutDesigner(Grid((Field("name", "Antes"),), columns=1))
        branch = original.replace(0, Field("name", "Depois"))
        current = branch.undo().redo()

        native = current.preview("Prévia refeita")
        web = current.html("Prévia refeita")

        self.assertIn(b"Depois", native.svg)
        self.assertNotIn(b"Antes", native.svg)
        self.assertIn("Depois", web)
        self.assertNotIn("Antes", web)

    def test_nested_branch_keeps_weights_and_sibling_layout(self):
        first, second, third = (Field("a", "A"), Field("b", "B"),
                                Field("c", "C"))
        inner = Grid((first, second, third), columns=3, weights=(2, 4, 6))
        sibling = Field("outside", "Fora")
        original = LayoutDesigner(Grid((inner, sibling), columns=2))

        moved = original.move(0, 2, path=(0,))
        branched = moved.undo().move(2, 1, path=(0,))
        restored = branched.undo()
        reapplied = restored.redo()

        self.assertFalse(branched.can_redo)
        self.assertEqual(branched.layout.children[1], sibling)
        self.assertEqual(branched.layout.children[0].children,
                         (first, third, second))
        self.assertEqual(branched.layout.children[0].weights, (2, 6, 4))
        self.assertEqual(restored.layout, original.layout)
        self.assertEqual(reapplied.layout, branched.layout)
        self.assertEqual(reapplied.layout.children[0].weights, (2, 6, 4))

    def test_equal_replacement_preserves_redo_history(self):
        first, second = Field("a", "A"), Field("b", "B")
        original = LayoutDesigner(Grid((first, second), columns=2))
        moved = original.move(0, 1)
        restored = moved.undo()

        unchanged = restored.replace(0, Field("a", "A"))

        self.assertIs(unchanged, restored)
        self.assertTrue(unchanged.can_redo)
        self.assertEqual(unchanged.redo().layout, moved.layout)

    def test_equal_nested_replacement_preserves_redo_and_sibling(self):
        first, second = Field("a", "A"), Field("b", "B")
        inner = Grid((first, second), columns=2, weights=(3, 5))
        sibling = Field("outside", "Fora")
        original = LayoutDesigner(Grid((inner, sibling), columns=2))
        moved = original.move(0, 1, path=(0,))
        restored = moved.undo()

        unchanged = restored.replace(0, Field("a", "A"), path=(0,))
        reapplied = unchanged.redo()

        self.assertIs(unchanged, restored)
        self.assertTrue(unchanged.can_redo)
        self.assertEqual(reapplied.layout, moved.layout)
        self.assertEqual(reapplied.layout.children[0].weights, (5, 3))
        self.assertEqual(reapplied.layout.children[1], sibling)

    def test_nested_path_must_point_to_a_grid(self):
        designer = LayoutDesigner(Grid((Field("a", "A"),), columns=1))

        with self.assertRaises(ValueError):
            designer.move(0, 0, path=(0,))
        with self.assertRaises(TypeError):
            designer.move(0, 0, path=[0])

    def test_geometry_reports_responsive_wrap_at_preview_widths(self):
        designer = LayoutDesigner(Grid(
            (Field("a", "A"), Field("b", "B"), Field("c", "C")),
            columns=3, gap=12, min_width=160,
        ))

        wide = designer.geometry(700)
        narrow = designer.geometry(400)

        self.assertIsInstance(wide, LayoutGeometry)
        self.assertEqual([box[2] for box in wide.boxes], [0, 0, 0])
        self.assertEqual([box[2] for box in narrow.boxes], [0, 0, 70])
        self.assertGreater(narrow.height, wide.height)

    def test_geometry_rejects_invalid_width(self):
        designer = LayoutDesigner(Grid((Field("a", "A"),), columns=1))
        for width in (0, -1, True, 1.5):
            with self.subTest(width=width):
                with self.assertRaises(ValueError):
                    designer.geometry(width)

    def test_invalid_grid_indices_and_root_type_are_rejected(self):
        designer = LayoutDesigner(Grid((Field("a", "A"),), columns=1))
        for source, destination in ((-1, 0), (0, 1), (True, 0), (0, 0.5)):
            with self.subTest(source=source, destination=destination):
                with self.assertRaises(ValueError):
                    designer.move(source, destination)
        with self.assertRaises(TypeError):
            LayoutDesigner(Field("a", "A"))

    def test_duplicate_or_non_component_replacements_are_rejected(self):
        field = Field("a", "A")
        designer = LayoutDesigner(Grid((field, Field("b", "B")), columns=2))
        with self.assertRaises(ValueError):
            designer.replace(1, field)
        with self.assertRaises(TypeError):
            designer.replace(1, object())


if __name__ == "__main__":
    unittest.main()
