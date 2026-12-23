import unittest

from pymtiger.accessibility import announcement
from pymtiger.atspi import snapshot
from pymtiger.native_ui import Window
from pymtiger.ui import Action, App, DataTable, DatePicker, Dialog, Field, Label, Page, Row, Slider
from pymtiger.web import render


class SessionLanguageTests(unittest.TestCase):
    def test_titlebar_translation_tracks_maximize_and_restore(self):
        window = Window(App("Teste", Page("A"), sidebar=True))
        window.titlebar = True
        window.session.set_language("en", {**self.catalog, "Minimizar": "Minimize",
                                           "Maximizar": "Maximize", "Restaurar": "Restore"})
        for maximized, middle in ((False, "Maximize"), (True, "Restore")):
            window.maximized = maximized
            window.refresh()
            for i, text in enumerate(("Minimize", middle, "Close")):
                window.set_focus(("window", i))
                self.assertEqual(announcement(window), text)
                nodes = snapshot(window)
                self.assertEqual([n[0] for path, n in nodes.items()
                                  if path.endswith(f"_window_{i}")], [text])
            window.activate("window", 1)
            self.assertEqual(window.window_command, middle.lower())

    def test_calendar_initials_and_focus_follow_language_but_not_iso_value(self):
        from xml.etree import ElementTree

        field = DatePicker("dia", "Data", default="2024-02-28")
        window = Window(App("Teste", Page("A", (field,))))
        window.set_focus(("f", 0))
        s = window.session
        days = ("Segunda-feira", "Terça-feira", "Quarta-feira", "Quinta-feira",
                "Sexta-feira", "Sábado", "Domingo")
        english = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
        catalog = dict(zip(days, english))
        catalog.update({"Data": "Date", "calendário": "calendar", "2024-02-29": "Leap"})
        s.set_language("en", catalog)
        window.key("Right")
        self.assertEqual(s.values["dia"], "2024-02-29")
        self.assertIn('value="2024-02-29"', render(s, "token"))
        for language, names, initials, expected in (
            ("en", catalog, "MTWTFSS", "Date, calendar, 2024-02-29"),
            ("pt-BR", {}, "STQQSSD", "Data, calendário, 2024-02-29"),
        ):
            s.set_language(language, names)
            window.refresh(reuse=True)
            labels = [n.text for n in ElementTree.fromstring(window.svg).iter()
                      if n.tag.endswith("}text")]
            start = labels.index("2024-02") + 1
            self.assertEqual(labels[start:start+7], list(initials))
            self.assertEqual(announcement(window), expected)
            self.assertIn((expected, (5, "calendar")), [n[:2] for n in snapshot(window).values()])

    def test_previous_example_session_starts_with_its_saved_station(self):
        from exemplos.interface.exemplo_idiomas import app
        from pymtiger.web_sessions import decode, encode

        session = app.session()
        session.state = {"estacao": "Estação", "idioma": "en"}
        session.reset()
        restored = decode(app.wsgi(), None, encode(session))
        self.assertIn("<td>Estação</td>", render(restored, "token"))
        restored.submit("a0", {"estacao": ""})
        self.assertEqual(restored.values["estacao"], "")
        self.assertEqual(restored.state["confirmada"], "Estação")

    def setUp(self):
        self.calls = []
        self.save = Action("Salvar", lambda s, v: self.calls.append("save"),
                           shortcut="Ctrl+j", tooltip="Gravar")
        self.close = Action("Fechar", lambda s, v: self.calls.append("close"))
        self.app = App("Teste", Page("A", actions=(self.save, self.close)))
        self.catalog = {"Salvar": "Save", "Fechar": "Close", "Botão": "Button",
                        "Comandos": "Commands", "Buscar comando": "Find command",
                        "Comandos e avisos": "Commands and alerts", "Avisos": "Alerts",
                        "Nenhum resultado": "No matches", "Gravar": "Write to disk"}

    def test_palette_search_shortcut_and_accessibility_share_the_caption(self):
        window = Window(self.app)
        s = window.session
        s.reorder(1, 0)
        s.set_language("en-US", self.catalog)
        window.set_focus(("a", 0))
        window.refresh()
        self.assertEqual(announcement(window), "Button Save")
        self.assertIn("Write to disk", window.svg.decode())
        self.assertEqual([node[0] for node in snapshot(window).values()], ["Close", "Save"])
        self.assertEqual(s.commands("AV"), [("a0", self.save)])
        self.assertIs(s.commands("AV")[0][1], self.save)
        window.key("Ctrl+k")
        self.assertIn("Commands", window.svg.decode())
        window.key("z")
        self.assertIn("No matches", window.svg.decode())
        window.key("BackSpace")
        window.key("s")
        window.key("a")
        self.assertEqual(window.palette_rows(), [("a0", "Save   Ctrl+j")])
        window.key("Return")
        window.key("Ctrl+j")
        self.assertEqual(self.calls, ["save", "save"])
        s.set_enabled(self.save, False)
        self.assertFalse(s.commands("save"))
        html = render(s, "token")
        for text in ('lang="en-US"', 'aria-label="Commands"', 'placeholder="Find command"',
                     "Commands and alerts · Ctrl+K", ">Alerts<", 'title="Write to disk"'):
            self.assertIn(text, html)
        self.assertLess(html.index(">Close</button>"), html.index(">Save</button>"))
        self.assertRegex(html, r'value="a0" disabled[^>]*data-key="Ctrl\+j"')

    def test_change_is_local_and_invalid_catalog_does_not_replace_previous(self):
        one, two = self.app.session(), self.app.session()
        one.set_language("en", self.catalog)
        self.catalog.clear()
        for language, catalog in (("", {}), ('en" bad', {}), ("en_US", {}),
                                  ("pt", {"A": ""}), ("pt", {"A": 3}), ("pt", {1: "A"})):
            with self.assertRaises(ValueError):
                one.set_language(language, catalog)
        with self.assertRaises(TypeError):
            one.set_language("en", ["Save"])
        self.assertEqual((one.language, one.translate("Salvar")), ("en", "Save"))
        self.assertEqual((two.language, two.translate("Salvar")), ("pt-BR", "Salvar"))
        self.assertIn('lang="pt-BR"', render(two, "token"))
        one.set_language("pt-BR")
        self.assertEqual(render(one, "token"), render(two, "token"))

    def test_setup_translates_grid_and_escapes_text_once(self):
        def setup(s):
            s.set_language("es", {"Salvar": "Guardar <A> & B", "Gravar": 'Guardar "A"'})

        window = Window(App("Grupo", Page("B", layout=Row(self.save, self.close)), setup=setup))
        for output in (window.svg.decode(), render(window.session, "token")):
            self.assertIn("Guardar &lt;A&gt; &amp; B", output)
            self.assertNotIn("Guardar <A>", output)
            self.assertIn("Fechar", output)
        self.assertIn('title="Guardar &quot;A&quot;"', render(window.session, "token"))

    def test_refresh_updates_cached_heading_and_never_translates_values(self):
        calls = []
        table = DataTable(("Nome", "Status"), lambda _: [("Salvar", "OK"), ("A", "OK")], 1)
        field = Field("nome", "Nome", default="Salvar")
        action = Action("Salvar", lambda state, values: calls.append(values))
        app = App("Teste", Page("Início", (field,), (action,), table), Page("Fim"), sidebar=True)
        window = Window(app)
        window.resize(900, 600)
        s = window.session
        s.set_language("en", {**self.catalog, "Nome": "Name", "Início": "Home",
                              "Status": "State", "Fim": "End", "Página": "Page",
                              "campo de texto": "text field", "Próxima": "Next",
                              "Anterior": "Previous", "OK": "Fine"})
        window.refresh(reuse=True)
        self.assertIn(">Home<", window.svg.decode())
        self.assertIn(">End<", window.svg.decode())
        self.assertIn(">State<", window.svg.decode())
        self.assertNotIn(">Fine<", window.svg.decode())
        window.set_focus(("f", 0))
        self.assertEqual(announcement(window), "Name, text field")
        self.assertIn("Name", [n[0] for n in snapshot(window).values()])
        window.set_focus(("p", 1))
        self.assertEqual(announcement(window), "Page End")
        html = render(s, "token")
        for text in ("<h2>Home</h2>", "<th>Name</th><th>State</th>", "<td>Salvar</td><td>OK</td>",
                     'value="next">Next</button>', 'name="nome"', 'value="Salvar"'):
            self.assertIn(text, html)
        s.submit("next", s.values)
        self.assertIn('value="prev">Previous</button>', render(s, "token"))
        s.submit("a0", s.values)
        self.assertEqual(calls, [{"nome": "Salvar"}])
        s.set_language("en", {"Status": "Condition"})
        window.refresh(reuse=True)
        self.assertIn(">Condition<", window.svg.decode())
        s.submit("p1", {})
        self.assertEqual(s.translate("Status"), "Condition")

    def test_validation_templates_translate_only_the_label_and_escape_once(self):
        catalog = {"Nome": "Name & ID", "Preencha {label}.": "{label} is required.",
                   "Opção inválida em {label}.": "Choose a valid {label}.",
                   "Valor inválido em {label}.": "Invalid {label}.",
                   "Data inválida": "Invalid date.", "Salvar": "Save"}
        for field, value, expected in (
            (Field("x", "Nome", required=True), " ", "Name & ID is required."),
            (Field("x", "Nome", options=("A",)), "Salvar", "Choose a valid Name & ID."),
            (Slider("x", "Nome", step=2), "3", "Invalid Name & ID."),
            (DatePicker("x", "Nome"), "Salvar", "Invalid date."),
            (DatePicker("x", "Nome"), "2026-02-30", "Invalid date."),
            (DatePicker("x", "Nome"), "20261222", "Invalid date."),
        ):
            with self.subTest(field=field, value=value):
                window = Window(App("Teste", Page("A", (field,), (self.save,))))
                s = window.session
                s.set_language("en", catalog)
                before = s.values.copy()
                s.submit("a0", {"x": value})
                window.refresh()
                self.assertTrue(s.error)
                self.assertEqual(s.message, expected)
                self.assertEqual(s.values, before)
                for output in (window.svg.decode(), render(s, "token")):
                    self.assertIn(expected.replace("&", "&amp;"), output)
        self.assertEqual(self.calls, [])

    def test_validation_fallback_and_literal_custom_errors(self):
        class Custom(Field):
            def validate(self, value):
                if value == "x":
                    raise ValueError("Salvar")

        def reject(state, values):
            raise ValueError(values["x"])

        s = App("Teste", Page("A", (Custom("x", "Nome", required=True),),
                              (Action("OK", reject),))).session()
        s.submit("a0", {})
        self.assertEqual(s.message, "Preencha Nome.")
        s.set_language("en", {"Nome": "Name", "Salvar": "Save",
                              "Preencha {label}.": "Enter {label} {unknown}."})
        s.submit("a0", {})
        self.assertEqual(s.message, "Enter Name {unknown}.")
        for value in ("x", "Salvar"):
            s.submit("a0", {"x": value})
            self.assertEqual(s.message, "Salvar")
        with self.assertRaisesRegex(ValueError, "Opção inválida em Nome"):
            Field("x", "Nome", options=("A",)).validate("B")

    def test_open_dialog_translates_titles_and_preserves_input_and_commands(self):
        def ask(state, values):
            state.update(values)
            return Dialog("Revisar", values["nome"])

        window = Window(App("Teste", Page("A", (Field("nome", "Nome"),), (Action("OK", ask),))))
        s = window.session
        s.submit("a0", {"nome": "Salvar"})
        window.refresh()
        original = s.dialog
        s.set_language("en", {**self.catalog, "Revisar": "Review & verify",
                              "Cancelar": "Cancel", "Confirmar": "Accept <A>"})
        window.refresh(reuse=True)
        for output in (window.svg.decode(), render(s, "token")):
            for text in ("Review &amp; verify", "Cancel", "Accept &lt;A&gt;", ">Salvar<"):
                self.assertIn(text, output)
        self.assertEqual(announcement(window), "Review & verify Salvar Cancel")
        self.assertEqual([n[0] for n in snapshot(window).values()], ["Cancel", "Accept <A>"])
        window.key("Tab")
        self.assertEqual(announcement(window), "Review & verify Salvar Accept <A>")
        self.assertIs(s.dialog, original)
        s.set_language("pt-BR")
        window.refresh()
        self.assertEqual(announcement(window), "Revisar Salvar Confirmar")
        window.key("Return")
        self.assertEqual(s.state["nome"], "Salvar")

    def test_confirmation_error_is_never_looked_up_as_a_label(self):
        def reject(state, values):
            raise ValueError("Salvar")

        s = self.app.session()
        s.set_language("en", {**self.catalog, "Erro": "Error", "OK": "Dismiss"})
        s.dialog = Dialog("Confirma", "Salvar", on_confirm=reject)
        s.submit("d1", {})
        html = render(s, "token")
        self.assertIn("Error</h2>", html)
        self.assertIn(">Salvar</div>", html)
        self.assertIn(">Dismiss</button>", html)
        s.submit("d0", {})
        self.assertIsNone(s.dialog)

    def test_static_labels_and_prompt_leave_dynamic_data_and_choices_alone(self):
        page = Page("Teste", layout=Row(Label("Salvar"), Label(lambda _: "Salvar"),
                                       Field("op", "Escolha", options=("Salvar", "Fechar"))))
        window = Window(App("Teste", page))
        s = window.session
        s.set_language("en", {**self.catalog, "Selecione": "Select", "Escolha": "Option"})
        window.refresh()
        for output in (render(s, "token"), window.svg.decode()):
            for text in ("Save", "Salvar", "Select", "Option"):
                self.assertIn(text, output)
        self.assertIn("<option>Salvar</option>", render(s, "token"))
