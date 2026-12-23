"""Execute com python -m exemplos.interface.exemplo_layout ou python -m exemplos.interface.exemplo_layout web."""
import sys

from pymtiger.ui import Action, App, Column, DARK, DataTable, Field, Label, Page, Row


def save(state, values):
    state["name"] = values["nome"]
    return "Perfil atualizado."


class Records:
    def __len__(self):
        return 100_000

    def __getitem__(self, index):
        if not 0 <= index < len(self):
            raise IndexError(index)
        return index + 1, f"Estação {index + 1}", "Online" if index % 5 else "Pausada"


app = App("PyMTiger", Page(
    "Monitor de estações",
    layout=Column(
        Label(lambda state: "Operador · " + state.get("name", "Visitante")),
        Row(Field("nome", "Nome", required=True),
            Field("turno", "Turno", options=("Dia", "Noite"))),
        Action("Salvar perfil", save),
    ),
    table=DataTable(("ID", "Estação", "Status"), lambda state: Records()),
), theme=DARK)


if __name__ == "__main__":
    app.run(sys.argv[1] if len(sys.argv) > 1 else "desktop")
