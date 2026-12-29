"""python -m exemplos.interface.exemplo_personalizacao [web]"""
import sys

from pymtiger.ui import Appearance, App, Button, Column, Field, Label, Link, Page, Row, TextArea


def save(state, values):
    state.update(values)
    state["saved"] = values["price"]
    return "Preço registrado nesta sessão."


def help_price(state, values):
    state.update(values)
    return "Digite apenas o preço por quilo, por exemplo 12,50."


accent = "#115E59"
price = Field("price", "Preço por quilo", required=True, remember=True, prefix="R$", suffix="/ kg",
              placeholder="0,00", appearance=Appearance(
                  height=54, width=380, x=8, y=4, padding=16, radius=14,
                  color="#123A38", hint_color="#456562", background="#F0FDFA",
                  font_size=20, selection=accent, selection_text="#FFFFFF"))
app = App("Catálogo", Page("Produto", layout=Column(
    Label(lambda state: "Último preço • R$ " + state["saved"] if state.get("saved") else "Novo preço",
          appearance=Appearance(font_size=22, color=accent)),
    price,
    TextArea("notes", "Observações", remember=True, placeholder="Condições de venda",
             appearance=Appearance(height=100, font_size=16, padding=14)),
    Row(Button("Salvar", save, appearance=Appearance(
            width=180, height=46, radius=12, background=accent, color="#FFFFFF")),
        Link("Como preencher?", help_price, appearance=Appearance(
            height=46, color=accent, align="left"))),
)), initial={})


if __name__ == "__main__":
    app.run("web" if "web" in sys.argv[1:] else "desktop")
