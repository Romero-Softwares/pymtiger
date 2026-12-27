"""Execute com python -m exemplos.interface.exemplo_chamados [--web]."""
from contextlib import closing, contextmanager
from pathlib import Path
import sqlite3
import sys

from pymtiger.sqlite_rows import SQLiteRows
from pymtiger.ui import Action, App, Column, DataTable, Dialog, Field, Label, Page, Row


STATUS = ("Aberto", "Em andamento", "Resolvido")
ORDEM = {"Recentes": "id DESC", "Assunto": "assunto COLLATE NOCASE, id", "Status": "status, id"}


def criar_app(arquivo):
    arquivo = Path(arquivo).resolve()
    arquivo.parent.mkdir(parents=True, exist_ok=True)

    @contextmanager
    def transacao():
        try:
            with closing(sqlite3.connect(arquivo)) as db, db:
                yield db
        except sqlite3.Error as exc:
            raise ValueError("Não foi possível gravar os chamados. Tente novamente.") from exc

    with transacao() as db:
        db.execute("BEGIN IMMEDIATE")
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='chamados'").fetchone():
            db.execute("""CREATE TABLE chamados (
                id INTEGER PRIMARY KEY AUTOINCREMENT, assunto TEXT NOT NULL,
                equipe TEXT NOT NULL, status TEXT NOT NULL, versao INTEGER NOT NULL DEFAULT 1)""")
            db.executemany("INSERT INTO chamados(assunto, equipe, status) VALUES (?, ?, ?)", [
                ("Revisar estoque", "Logística", "Aberto"),
                ("Atualizar catálogo", "Comercial", "Em andamento"),
                ("Conferir notas", "Financeiro", "Resolvido"),
            ])

    def linhas(estado):
        sql = "SELECT id, assunto, equipe, status, versao FROM chamados"
        busca = estado.get("busca", "")
        params = ()
        if busca:
            sql += " WHERE instr(lower(assunto), lower(?)) OR instr(lower(equipe), lower(?))"
            params = (busca, busca)
        return SQLiteRows(arquivo, sql + " ORDER BY " + ORDEM[estado["ordem"]], params)

    def pesquisar(estado, campos):
        estado.update(campos)
        estado["ordem"] = campos["ordem"] or "Recentes"

    def novo(estado, campos):
        for chave in ("id", "versao", "assunto", "equipe", "status"):
            estado.pop(chave, None)

    def abrir(estado, campos, linha):
        estado.update(zip(("id", "assunto", "equipe", "status", "versao"), linha))

    def verificar(cursor):
        if cursor.rowcount != 1:
            raise ValueError("Outra sessão alterou ou excluiu o chamado. Abra o registro novamente.")

    def salvar(estado, campos):
        dados = campos["assunto"], campos["equipe"], campos["status"]
        with transacao() as db:
            if "id" in estado:
                verificar(db.execute("""UPDATE chamados SET assunto=?, equipe=?, status=?,
                    versao=versao+1 WHERE id=? AND versao=?""", (*dados, estado["id"], estado["versao"])))
                numero = estado["id"]
            else:
                numero = db.execute("INSERT INTO chamados(assunto, equipe, status) VALUES (?, ?, ?)",
                                    dados).lastrowid
        novo(estado, campos)
        return f"Chamado #{numero} salvo."

    def excluir(estado, campos):
        def confirmar(estado, campos):
            with transacao() as db:
                verificar(db.execute("DELETE FROM chamados WHERE id=? AND versao=?",
                                     (estado["id"], estado["versao"])))
            novo(estado, campos)
            return "Chamado excluído."

        return Dialog("Excluir chamado", f"Excluir o chamado #{estado['id']}?", on_confirm=confirmar)

    pagina = Page("Central de chamados", layout=Column(
        Label(lambda e: f"Editando #{e['id']}" if "id" in e else "Novo chamado"),
        Row(Field("assunto", "Assunto", required=True, remember=True),
            Field("equipe", "Equipe", required=True, remember=True),
            Field("status", "Status", STATUS, required=True, default="Aberto", remember=True)),
        Row(Action("Salvar", salvar), Action("Novo", novo, validate=False),
            Action("Excluir", excluir, validate=False, enabled=lambda e: "id" in e)),
        Row(Field("busca", "Buscar por assunto ou equipe", remember=True),
            Field("ordem", "Ordenar por", tuple(ORDEM), default="Recentes", remember=True),
            Action("Pesquisar", pesquisar, validate=False)),
    ), table=DataTable(("ID", "Assunto", "Equipe", "Status", "Versão"), linhas, page_size=20,
                       row_action=Action("Editar", abrir, validate=False)))
    return App("Atendimento", pagina, initial={"ordem": "Recentes"})


def create_app(data_dir):
    return criar_app(Path(data_dir) / "chamados.sqlite3")


if __name__ == "__main__":
    app = create_app("saidas")
    app.run("web" if "--web" in sys.argv else "desktop")
