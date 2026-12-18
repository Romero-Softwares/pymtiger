import sys

from pymtiger.ui import Action, App, Field, Page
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
    return f"Total do turno: {estado['total']} peças."


app = App("Merotec", Page(
    "Produção do turno",
    fields=(Field("quantidade", "Peças no lote", required=True),),
    actions=(Action("Registrar lote", registrar),),
))

if __name__ == "__main__":
    if "--lotes" in sys.argv:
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
