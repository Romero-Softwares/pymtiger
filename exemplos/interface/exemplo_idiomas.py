"""Alterne entre português e inglês com Ctrl+J, no desktop ou com --web."""
import sys

from pymtiger.ui import Action, App, DataTable, Dialog, Field, Page


ENGLISH = {
    "Estações": "Stations", "Estação": "Station", "Leitura": "Reading",
    "Nome da estação": "Station name", "English": "Português",
    "Comandos e avisos": "Commands and alerts", "Comandos": "Commands",
    "Buscar comando": "Find command", "Avisos": "Alerts", "Nenhum resultado": "No results",
    "Botão": "Button", "campo de texto": "text field",
    "Aplicar": "Apply", "Usar esta estação?": "Use this station?",
    "Cancelar": "Cancel", "Confirmar": "Confirm",
    "Preencha {label}.": "{label} is required.",
}


def alternar(state, values):
    state["estacao"] = values["estacao"]
    state["idioma"] = "en" if state["idioma"] == "pt-BR" else "pt-BR"


def revisar(state, values):
    state["estacao"] = values["estacao"]
    state["confirmada"] = values["estacao"]
    return Dialog("Usar esta estação?", values["estacao"])


idioma = Action("English", alternar, shortcut="Ctrl+j", validate=False)


def aplicar(session, *_):
    language = session.state["idioma"]
    session.set_language(language, ENGLISH if language == "en" else None)


def configurar(session):
    # Sessões anteriores à confirmação guardavam só o nome da estação.
    session.state.setdefault("confirmada", session.state["estacao"])
    aplicar(session)
    session.on(idioma, "submit", aplicar)


app = App("PyMTiger", Page(
    "Estações",
    fields=(Field("estacao", "Estação", tooltip="Nome da estação", remember=True, required=True),),
    actions=(idioma, Action("Aplicar", revisar)),
    table=DataTable(("Estação", "Leitura"), lambda state: [(state["confirmada"], "4 V")]),
), initial={"estacao": "A-12", "confirmada": "A-12", "idioma": "pt-BR"}, setup=configurar)


if __name__ == "__main__":
    app.run("web" if "--web" in sys.argv else "desktop")
