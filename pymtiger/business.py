"""Cadastros e transações SQLite compartilhados pelo desktop e pela web."""
from contextlib import closing, contextmanager
from dataclasses import replace
from pathlib import Path
import sqlite3

from .sqlite_rows import SQLiteRows
from .ui import Action, Column, DataTable, Dialog, Field, Label, Page, Row


class SQLiteStore:
    """Banco em arquivo. O esquema e as regras de negócio pertencem à aplicação."""

    def __init__(self, path):
        self.path = Path(path).resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def transaction(self):
        """Serializa a leitura e a gravação da operação em uma conexão curta."""
        try:
            with closing(sqlite3.connect(self.path)) as db, db:
                db.execute("PRAGMA foreign_keys = ON")
                db.execute("BEGIN IMMEDIATE")
                yield db
        except sqlite3.IntegrityError as exc:
            raise ValueError("Confira os dados. Registro duplicado, inválido ou em uso.") from exc
        except sqlite3.Error as exc:
            raise ValueError("Não foi possível concluir a operação no banco de dados.") from exc

    def rows(self, query, params=()):
        return SQLiteRows(self.path, query, params)

    def record_page(self, title, table, *fields, page_size=20, allow_delete=False):
        """Cadastro com id inteiro, version iniciada em 1 e campos de texto ou opções."""
        if not isinstance(table, str) or not table.isidentifier():
            raise ValueError("Nome de tabela inválido")
        if not fields or any(type(f) is not Field or f.checkbox for f in fields):
            raise TypeError("Informe campos Field de texto ou opções")
        names = [f.key for f in fields]
        if len({n.casefold() for n in [*names, "id", "version"]}) != len(names) + 2:
            raise ValueError("Coluna repetida ou reservada")

        # Os nomes vêm do esquema da aplicação. Todos os valores usam parâmetros.
        target = f'"{table}"'
        columns = [f'"{name}"' for name in names]
        projection = ", ".join(columns)
        placeholders = ", ".join("?" for _ in columns)
        assignments = ", ".join(f"{col}=?" for col in columns)
        matches = " OR ".join(f"instr(lower({col}), lower(?))" for col in columns)
        prefix = f"record_{table}_"
        editor = tuple(replace(f, key=prefix + "field_" + f.key, remember=True) for f in fields)
        search, selected, version = (prefix + key for key in ("search", "id", "version"))

        def rows(state):
            term = state.get(search, "")
            query = f"SELECT id, {projection}, version FROM {target}"
            if term:
                query += " WHERE " + matches
            return self.rows(query + " ORDER BY id DESC", (term,) * len(fields) if term else ())

        def find(state, values):
            state[search] = values[search]
            for field in editor:
                state[field.key] = values[field.key]

        def clear(state, values):
            state.pop(selected, None)
            state.pop(version, None)
            for field in editor:
                state.pop(field.key, None)

        def edit(state, values, row):
            state[selected], state[version] = row[0], row[-1]
            for field, value in zip(editor, row[1:-1]):
                state[field.key] = "" if value is None else str(value)

        def check(cursor):
            if cursor.rowcount != 1:
                raise ValueError("Outra sessão alterou ou excluiu o registro. Abra-o novamente.")

        def save(state, values):
            data = tuple(values[f.key] for f in editor)
            with self.transaction() as db:
                if selected in state:
                    number = state[selected]
                    check(db.execute(f"UPDATE {target} SET {assignments}, version=version+1 "
                                     "WHERE id=? AND version=?", (*data, number, state[version])))
                else:
                    number = db.execute(f"INSERT INTO {target} ({projection}) "
                                        f"VALUES ({placeholders})", data).lastrowid
            clear(state, values)
            return f"Registro #{number} salvo."

        def remove(state, values):
            with self.transaction() as db:
                check(db.execute(f"DELETE FROM {target} WHERE id=? AND version=?",
                                 (state[selected], state[version])))
            clear(state, values)
            return "Registro excluído."

        def ask(state, values):
            return Dialog("Excluir registro", f"Excluir o registro #{state[selected]}?",
                          on_confirm=remove)

        actions = [Action("Salvar", save), Action("Novo", clear, validate=False)]
        if allow_delete:
            actions.append(Action("Excluir", ask, validate=False, enabled=lambda s: selected in s))
        layout = Column(
            Label(lambda s: f"Editando #{s[selected]}" if selected in s else "Novo registro"),
            Row(*editor), Row(*actions),
            Row(Field(search, "Buscar nos campos", remember=True),
                Action("Pesquisar", find, validate=False)),
        )
        headers = ("ID", *(f.label for f in fields), "Versão")
        return Page(title, layout=layout, table=DataTable(
            headers, rows, page_size, row_action=Action("Editar", edit, validate=False)))
