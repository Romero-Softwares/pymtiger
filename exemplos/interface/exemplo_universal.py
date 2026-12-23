"""Agenda de trabalho em memória para PC e navegador."""
import argparse

from pymtiger.ui import Action, App, DataTable, Dialog, Field, MessageBox, Page


def add(state, values):
    if any(t["nome"].casefold() == values["nome"].casefold() for t in state["tarefas"]):
        raise ValueError("Já existe uma tarefa com esse nome.")
    state["tarefas"].append(values)
    return MessageBox("Agenda", "Tarefa adicionada.", "success")


def finish(state, values):
    if not state["tarefas"]:
        raise ValueError("A fila está vazia.")
    return Dialog("Concluir tarefa?", state["tarefas"][0]["nome"],
                  ("Cancelar", "Concluir"), complete)


def complete(state, values):
    state["historico"].append(state["tarefas"].pop(0))
    return "Primeira tarefa concluída."


def summary(state):
    total = len(state["historico"])
    label = "concluída" if total == 1 else "concluídas"
    return f'{len(state["tarefas"])} na fila · {total} {label}'


def table(key):
    return DataTable(("Tarefa", "Área", "Prioridade"),
                     lambda s: [(t["nome"], t["area"], "Alta" if t["alta"] else "Normal")
                                for t in s[key]])


app = App(
    "Minha agenda",
    Page("Pendentes", icon="list",
         fields=(Field("nome", "Tarefa", required=True),
                 Field("area", "Área", ("Trabalho", "Pessoal"), default="Trabalho"),
                 Field("alta", "Alta prioridade", checkbox=True)),
         actions=(Action("Adicionar", add, icon="add"),
                  Action("Concluir primeira", finish, validate=False, icon="check",
                         enabled=lambda state: bool(state["tarefas"]))),
         table=table("tarefas"),
         summary=summary),
    Page("Concluídas", table=table("historico"), icon="check"),
    sidebar=True, icon="list",
    initial={"tarefas": [{"nome": "Revisar proposta", "area": "Trabalho", "alta": True},
                         {"nome": "Organizar agenda", "area": "Pessoal", "alta": False}],
             "historico": []},
)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--web", action="store_true")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    app.run("web" if args.web else "desktop", port=args.port)
