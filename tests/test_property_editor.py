import unittest

from pymtiger.native_ui import Window
from pymtiger.property_editor import PropertyEditor
from pymtiger.ui import Action, App, Column, DisplayText, Field, Grid, Page, Row
from pymtiger.web import render


class PropertyEditorTests(unittest.TestCase):
    def test_lists_only_opted_in_properties_and_marks_callbacks_read_only(self):
        field = Field("name", "Nome", enabled=lambda state: state.get("ready", False))
        props = {item.name: item for item in PropertyEditor(field).properties()}

        self.assertEqual(props["label"].value, "Nome")
        self.assertEqual(props["cursor"].choices, ("auto", "default", "pointer",
                                                     "text", "wait", "crosshair",
                                                     "not-allowed"))
        self.assertFalse(props["enabled"].editable)
        self.assertNotIn("key", props)

    def test_update_returns_validated_immutable_component(self):
        original = Field("name", "Nome")

        updated = PropertyEditor(original).update(label="Identificação", cursor="text")

        self.assertEqual(original.label, "Nome")
        self.assertEqual(updated.label, "Identificação")
        self.assertEqual(updated.cursor, "text")
        self.assertIsNot(original, updated)

    def test_bad_type_choice_and_unexposed_property_are_rejected(self):
        editor = PropertyEditor(Field("name", "Nome"))

        with self.assertRaises(TypeError):
            editor.update(required=1)
        with self.assertRaises(ValueError):
            editor.update(cursor="diagonal")
        with self.assertRaises(ValueError):
            editor.update(key="other")

    def test_component_validation_runs_after_editor_type_validation(self):
        title = DisplayText("Título")

        with self.assertRaises(ValueError):
            PropertyEditor(title).update(size=9)
        self.assertEqual(title.size, 42)

    def test_custom_row_and_column_constructors_remain_editable(self):
        first, second = Field("a", "A"), Field("b", "B")
        row = Row(first, second, gap=8, weights=(1, 2))
        column = Column(first, second, gap=8)

        updated_row = PropertyEditor(row).update(gap=20, min_width=180)
        updated_column = PropertyEditor(column).update(gap=20)

        self.assertEqual((row.gap, row.min_width), (8, 160))
        self.assertEqual((updated_row.gap, updated_row.min_width), (20, 180))
        self.assertEqual(updated_row.weights, (1, 2))
        self.assertEqual((column.gap, updated_column.gap), (8, 20))

    def test_updates_are_validated_as_one_replacement(self):
        action = Action("Salvar", lambda *_: None)

        with self.assertRaises(ValueError):
            PropertyEditor(action).update(label="Gravar", cursor="diagonal")
        self.assertEqual(action.label, "Salvar")

    def test_layout_constraints_are_reused(self):
        layout = Grid((Field("name", "Nome"),), columns=1)

        with self.assertRaises(ValueError):
            PropertyEditor(layout).update(columns=0)

    def test_form_fields_reuse_native_and_web_component_types(self):
        editor = PropertyEditor(DisplayText("Título", size=32, align="left"))

        fields = editor.form_fields("inspector")
        by_key = {item.key: item for item in fields}

        self.assertEqual(by_key["inspector_size"].default, "32")
        self.assertEqual(by_key["inspector_align"].options, ("left", "center", "right"))
        self.assertTrue(by_key["inspector_enabled"].checkbox)

    def test_form_submission_updates_only_supplied_properties(self):
        original = DisplayText("Título", size=32, align="left")
        editor = PropertyEditor(original)

        updated = editor.update_from({"inspector_size": "48", "inspector_align": "right"},
                                     prefix="inspector")

        self.assertEqual((updated.size, updated.align), (48, "right"))
        self.assertEqual((original.size, original.align), (32, "left"))

    def test_form_submission_rejects_invalid_integer_and_prefix(self):
        editor = PropertyEditor(DisplayText("Título"))

        with self.assertRaises(ValueError):
            editor.update_from({"property_size": "large"})
        with self.assertRaises(ValueError):
            editor.form_fields("invalid-prefix")

    def test_form_renders_on_native_and_web_and_applies_session_values(self):
        original = DisplayText("Título", size=32, align="left")
        editor = PropertyEditor(original)
        app = App("Editor", Page("Propriedades", fields=editor.form_fields("inspector")))
        session = app.session()
        session.values["inspector_size"] = "48"
        html = render(session, "properties")
        native = Window(app)

        self.assertIn("Tamanho", html)
        self.assertIn(b"Tamanho", native.svg)
        updated = editor.update_from(session.values, prefix="inspector")
        self.assertEqual(updated.size, 48)
        self.assertEqual(original.size, 32)

    def test_replaced_component_redraws_with_edited_label_on_both_surfaces(self):
        original = Field("temperature", "Antes")
        edited = PropertyEditor(original).update(label="Depois")
        app = App("Editor", Page("Painel", fields=(edited,)))
        native = Window(app)
        html = render(app.session(), "properties")

        self.assertIn(b"Depois", native.svg)
        self.assertNotIn(b"Antes", native.svg)
        self.assertIn("Depois", html)
        self.assertNotIn("Antes", html)

    def test_class_is_not_a_component_instance(self):
        with self.assertRaises(TypeError):
            PropertyEditor(Field)


if __name__ == "__main__":
    unittest.main()
