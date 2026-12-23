"""Janela com progresso simulado por etapas. Use o argumento web para o navegador."""
import sys

from pymtiger.ui import App, Bar, Button, ButtonStyle, Column, Label, LIGHT, Page, ProgressBar, Row


def advance(state, values):
    state["carga"] = min(100, state["carga"] + 20)


def reset(state, values):
    state["carga"] = 0


def status(state):
    return {0: "Pronto", 100: "Concluído"}.get(state["carga"], "Carregando")


app = App(
    "Oficina",
    Page("Importação de dados", layout=Row(
        Column(Label("Avance uma etapa por vez."),
               ProgressBar("carga", "Carregamento", remember=True)),
        Column(Button("Avançar", advance, enabled=lambda s: s["carga"] < 100,
                      style=ButtonStyle("#086453", "#075648", "#053e34")),
               Button("Reiniciar", reset)),
        weights=(2, 1), min_width=220, gap=24,
    )),
    initial={"carga": 0}, theme=LIGHT,
    titlebar=Bar("Importador", "Local"),
    statusbar=Bar(status, lambda s: f'{s["carga"] // 20} de 5 etapas', "PyMTiger"),
)


if __name__ == "__main__":
    app.run(sys.argv[1] if len(sys.argv) > 1 else "desktop")
