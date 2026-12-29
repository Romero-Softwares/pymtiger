"""Demonstra atualização local sem precisar de rede."""
from time import sleep, strftime

from pymtiger.ui import App, Column, Label, Page, LIGHT


def carregar():
    sleep(0.8)
    return {"hora": strftime("%H:%M:%S")}


tela = Page("Painel", layout=Column(
    Label("Puxe para baixo e solte para atualizar."),
    Label(lambda state: "Última leitura · " + state["hora"]),
    *(Label(f"Sensor {n:02d}  ·  Online") for n in range(1, 41)),
)).pull_to_refresh(on_refresh=carregar, color="#008565")

app = App("Tiger Atualização", tela, initial={"hora": "Aguardando gesto"}, theme=LIGHT)
