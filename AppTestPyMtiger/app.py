import sys

from pathlib import Path

# A demonstração acompanha o código em desenvolvimento, inclusive antes da publicação.
raiz = Path(__file__).resolve().parents[1]
if (raiz / "pymtiger" / "ui.py").is_file():
    sys.path.insert(0, str(raiz))

from pymtiger.ui import (App, Bar, Button, ButtonStyle, Column, DARK, Field,
                         Label, LIGHT, Page, ProgressBar, ProgressRing, Row)
from pymtiger.qt import Window


class JanelaBancada(Window):
    def __init__(self, board, tick):
        factory = None
        if sys.platform == "win32":
            from pymtiger.win32_ui import FastSurface
            factory = FastSurface
        super().__init__(board, tick, frame_ms=16, client_size=True,
                         layered_controls=True, surface_factory=factory)

    @property
    def background(self):
        return self.panel.board.theme.background


def registrar(estado, campos):
    valor = campos["quantidade"]
    if not valor.isdecimal() or len(valor) > 6 or int(valor) == 0:
        raise ValueError("Informe um inteiro de 1 a 999999.")
    estado["total"] = estado.get("total", 0) + int(valor)
    estado["meta"] = estado["anel"] = min(100, estado["total"])


def reiniciar(estado, campos):
    estado.update(total=0, meta=0, anel=0)


def situacao(estado):
    if estado["total"] >= 100:
        return "Meta atingida"
    return "Em produção" if estado["total"] else "Pronto"


def criar_app(tema=LIGHT):
    return App(
        "Merotec",
        Page("Produção do turno", layout=Row(
            Column(
                Label("Simulação • Meta de 100 peças"),
                Field("quantidade", "Peças no lote", default="25"),
                Button("Registrar lote", registrar,
                       style=ButtonStyle("#006956", "#00806a", "#00483c")),
                Button("Reiniciar simulação", reiniciar,
                       style=ButtonStyle("#385479", "#466992", "#253c59")),
                ProgressBar("meta", "Produção acumulada", remember=True),
            ),
            Column(ProgressRing("anel", "Meta do turno", remember=True,
                                size=132, thickness=13, gradient=("#2463cd", "#009d81"))),
            Column(ProgressRing("sensor", "Sensor em espera", indeterminate=True,
                                size=96, thickness=9)),
            weights=(2, 1, 1), min_width=180, gap=20,
        )),
        initial={"total": 0, "meta": 0, "anel": 0}, theme=tema,
        titlebar=Bar("Linha 01", "Simulação", fill="#183354",
                     ink="#ffffff", line="#7195bb"),
        statusbar=Bar(situacao, lambda s: f'{s["total"]} peças',
                      lambda s: f'{s["meta"]}% da meta',
                      fill="#104c49", ink="#ffffff", line="#65a8a2"),
    )


app = criar_app(DARK if "--escuro" in sys.argv else LIGHT)

if __name__ == "__main__":
    if "--bancada" not in sys.argv:
        app.run("web" if "--web" in sys.argv else "desktop")
    else:
        from bancada import Bancada

        painel = Bancada()
        if "--web" in sys.argv:
            painel.run(painel.tick, backend="browser")
        else:
            from pymtiger.native_ui import show_window

            janela = JanelaBancada(painel, painel.tick)
            show_window(janela)
