"""Lista pessoal de leitura. A mesma aplicação nos três destinos."""
import sys

from pymtiger.ui import App, Button, Column, Field, Label, LIGHT, Page, Switch


def adicionar(state, values):
    titulo = values["titulo"]
    if titulo in state["livros"]:
        raise ValueError("Este livro já está na lista.")
    state["livros"][titulo] = values["lido"]
    return "Livro adicionado."


def lista(state):
    return "\n".join(
        f"{'Lido' if lido else 'Para ler'} · {nome}"
        for nome, lido in state["livros"].items()
    ) or "Sua lista está vazia."


app = App(
    "Minha biblioteca",
    Page("Adicionar", layout=Column(
        Field("titulo", "Título do livro", required=True),
        Switch("lido", "Já terminei de ler"),
        Button("Salvar livro", adicionar),
    )),
    Page("Estante", layout=Column(Label(lista))),
    initial={"livros": {}}, theme=LIGHT,
)


if __name__ == "__main__":
    app.run(sys.argv[1] if len(sys.argv) > 1 else "desktop")
