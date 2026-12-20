"""Ctrl+K abre a paleta. Tab alterna para os avisos no desktop."""
import sys
from pymtiger.ui import App, Action, Bar, Field, Page, Toast


def atualizar(state, values):
    state["nome"] = values["nome"]
    state["ativo"] = not state["ativo"]
    return Toast("Simulação atualizada", seconds=5)


def configurar(session):
    session.reorder(1, 0)


app = App("Monitor local", Page("Conexão simulada",
          fields=(Field("nome", "Estação", remember=True, tooltip="Nome da estação"),),
          actions=(Action("Ajuda", lambda s, v: Toast("Ctrl+K abre os comandos")),
                   Action("Alternar conexão", atualizar, shortcut="Ctrl+j", reversible=True))),
          initial={"ativo": False}, setup=configurar,
          statusbar=Bar(lambda s: "Conectado" if s["ativo"] else "Desconectado"))


if __name__ == "__main__":
    app.run("web" if "--web" in sys.argv else "desktop")
