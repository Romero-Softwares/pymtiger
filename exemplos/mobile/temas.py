"""Preferências locais de uma sessão. Execute com python -m exemplos.mobile.temas web."""
from dataclasses import replace
import sys

from pymtiger import Border
from pymtiger.ui import App, Button, Column, DARK, Field, LIGHT, Page, Switch


TEMAS = {
    nome: replace(base, field_radius=12, field_elevation=2, card_elevation=4)
    for nome, base in (("Escuro", DARK), ("Claro", LIGHT))
}


def aplicar(estado, campos):
    estado.update(campos)
    return f"Preferências de {campos['nome']} aplicadas."


salvar = Button("Aplicar preferências", aplicar)


def configurar(sessao):
    def atualizar_tema(sessao, acao, mensagem):
        sessao.theme = TEMAS[sessao.state["tema"]]

    sessao.on(salvar, "submit", atualizar_tema)


app = App(
    "Meu perfil",
    Page("Preferências", layout=Column(
        Field("nome", "Nome", required=True, remember=True,
              border=Border("rounded", "#8093ae", focus=Border("rounded", "#0eae94", width=2))),
        Field("tema", "Tema", tuple(TEMAS), default="Escuro", required=True, remember=True),
        Switch("avisos", "Receber avisos", remember=True),
        salvar,
    )),
    theme=TEMAS["Escuro"],
    setup=configurar,
)


if __name__ == "__main__":
    app.run(sys.argv[1] if len(sys.argv) > 1 else "desktop")
