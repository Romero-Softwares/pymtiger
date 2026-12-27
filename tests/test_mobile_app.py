import unittest
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from exemplos.interface import exemplo_chamados
from exemplos.mobile import leitura
from exemplos.mobile.leitura import app
from pymtiger.mobile.android_ui import capture, render, start, submit
from pymtiger.native_ui import Window
from pymtiger.ui import Action, App, Button, Column, DataTable, Field, Page, RadioButton, Row
from pymtiger.web import render as html


class CommonAppTests(unittest.TestCase):
    def test_android(self):
        view = Mock()
        view.contentWidth.return_value = 328
        session = app.session()
        render(session, view)
        view.button.assert_any_call("Salvar livro", "a0", True)
        view.value.return_value = " "
        view.checked.return_value = True
        submit(session, view, "a0")
        self.assertTrue(session.error)
        view.value.return_value = "Duna"
        submit(session, view, "a0")
        self.assertFalse(session.error)
        submit(session, view, "a0")
        self.assertTrue(session.error)
        submit(session, view, "p1")
        render(session, view)
        view.text.assert_any_call("Lido · Duna")
        self.assertEqual(app.session().state["livros"], {})

    def test_desktop_and_web(self):
        window = Window(app)
        for session in (window.session, app.session()):
            session.submit("a0", {"titulo": "Duna", "lido": False})
            session.submit("p1", {})
            if session is window.session:
                window.refresh()
                self.assertIn(b"Duna", window.svg)
            else:
                self.assertIn("Duna", html(session, "token"))

    def test_chamados_persistence_and_edit(self):
        module = exemplo_chamados
        with TemporaryDirectory() as root:
            self.assertIs(start(leitura, root).app, app)
            session = start(module, root)
            view = Mock()
            view.contentWidth.return_value = 328
            render(session, view)
            view.beginRow.assert_not_called()
            view.choice.assert_any_call("status", "Status", ["Aberto", "Em andamento", "Resolvido"],
                                        "Aberto", True, False, "Selecione")
            data = dict(assunto="Impressora", equipe="Suporte", status="Aberto",
                        busca="", ordem="Recentes")
            view.value.side_effect = data.__getitem__
            submit(session, view, "a0")
            self.assertFalse(session.error)
            session = start(module, root)
            view.reset_mock()
            view.contentWidth.return_value = 520
            render(session, view)
            self.assertEqual(view.beginRow.call_count, 3)
            self.assertEqual(view.beginCell.call_count, 9)
            self.assertIn("Assunto: Impressora", view.record.call_args_list[0].args[0])
            command = next(c.args[1] for c in view.button.call_args_list if c.args[1].startswith("row0-"))
            submit(session, view, command)
            self.assertEqual(session.values["assunto"], "Impressora")
            data["status"] = "Resolvido"
            capture(session, view)
            self.assertEqual(session.values["status"], "Resolvido")
            self.assertEqual(session.state["status"], "Aberto")
            submit(session, view, "a0")
            rows, _, _, _ = start(module, root).table_page()
            row = rows[0]
            self.assertEqual(tuple(row)[1:4], ("Impressora", "Suporte", "Resolvido"))

    def test_chamados_on_desktop_and_web(self):
        with TemporaryDirectory() as root:
            tickets = exemplo_chamados.create_app(root)
            window = Window(tickets)
            window.session.submit("a0", dict(assunto="Impressora", equipe="Suporte",
                                             status="Aberto", ordem="Recentes"))
            window.refresh()
            self.assertIn(b"Impressora", window.svg)
            self.assertIn("Impressora", html(tickets.session(), "token"))

    def test_choices_draft_and_disabled_controls(self):
        form = App("Teste", Page("Cadastro", layout=Column(
            Row(Field("nome", "Nome", required=True),
                RadioButton("cor", "Cor", ("Azul", "Verde")), weights=(1, 2)),
            Field("fixo", "Fixo", ("A", "B"), default="B", enabled=False),
            Button("OK", lambda state, values: state.update(values)),
        )))
        session = form.session()
        view = Mock()
        view.contentWidth.return_value = 422
        data = {"nome": "", "cor": "Verde"}
        view.value.side_effect = data.__getitem__
        submit(session, view, "a0")
        self.assertTrue(session.error)
        render(session, view)
        self.assertEqual([c.args for c in view.beginCell.call_args_list], [(190, 0), (220, 12)])
        view.choice.assert_any_call("cor", "Cor", ["Azul", "Verde"], "Verde", True, True, "Selecione")
        view.choice.assert_any_call("fixo", "Fixo", ["A", "B"], "B", False, False, "Selecione")
        data["nome"] = "Ana"
        submit(session, view, "a0")
        self.assertEqual(session.state, dict(nome="Ana", cor="Verde", fixo="B"))

    def test_table_pagination_and_stale_row(self):
        source = [("Um",), ("Dois",), ("Três",)]
        table = DataTable(("Nome",), lambda state: iter(source), page_size=2,
                          row_action=Action("Abrir", lambda s, v, row: s.update(nome=row[0])))
        session = App("Teste", Page("Lista", fields=(Field("busca", "Busca"),), table=table)).session()
        view = Mock()
        view.value.return_value = "rascunho"
        render(session, view)
        view.text.assert_called_with("Linhas 1 a 2")
        self.assertEqual(view.record.call_count, 2)
        view.button.assert_any_call("Próxima", "next", True)
        submit(session, view, "next")
        view.reset_mock()
        render(session, view)
        view.input.assert_called_once_with("busca", "Busca", "rascunho", True, False)
        view.button.assert_any_call("Anterior", "prev", True)
        command = table.row_command(2, source[2])
        view.button.assert_any_call("Abrir · Linha 3", command, True)
        source[2] = ("Outro",)
        submit(session, view, command)
        self.assertTrue(session.error)
        self.assertNotIn("nome", session.state)
        submit(session, view, "prev")
        self.assertEqual(session.offset, 0)
