"""Páginas compostas para a API compartilhada."""
from ..ui import Button, DataTable, Field, Page


def search_page(title, columns, rows, *, key="query", page_size=20, row_action=None):
    """Tabela paginada. A fonte recebe (estado, consulta) e pode filtrar no banco."""
    def search(state, values):
        state[key] = values[key].strip()

    def clear(state, values):
        state[key] = ""

    return Page(title, fields=(Field(key, "Pesquisar", remember=True),),
                actions=(Button("Buscar", search), Button("Limpar", clear)),
                table=DataTable(tuple(columns), lambda state: rows(state, state.get(key, "")),
                                page_size=page_size, row_action=row_action, paginate_desktop=True))
