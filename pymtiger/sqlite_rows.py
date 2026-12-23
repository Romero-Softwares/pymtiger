"""Consulta SQLite por intervalos para DataTable."""
from contextlib import closing
from pathlib import Path
import sqlite3


class SQLiteRows:
    """Crie uma instância por chamada de DataTable.rows.

    Use um SELECT da aplicação com ORDER BY determinístico e parâmetros
    posicionais (?). A contagem fica em cache só nesta instância.
    """

    def __init__(self, path, query: str, params=()):
        self._uri = Path(path).resolve().as_uri() + "?mode=ro"
        self._query = query.strip().removesuffix(";")
        self._params = tuple(params)
        self._count = None

    def __len__(self):
        if self._count is None:
            sql = f"SELECT count(*) FROM (\n{self._query}\n)"
            with closing(sqlite3.connect(self._uri, uri=True)) as db:
                self._count = db.execute(sql, self._params).fetchone()[0]
        return self._count

    def rows_in_range(self, start: int, stop: int):
        """Retorna no máximo stop - start registros, sem reter o cursor."""
        if type(start) is not int or type(stop) is not int or start < 0 or stop < start:
            raise ValueError("Intervalo de linhas inválido")
        if start == stop:
            return []
        sql = f"SELECT * FROM (\n{self._query}\n) LIMIT ? OFFSET ?"
        with closing(sqlite3.connect(self._uri, uri=True)) as db:
            return db.execute(sql, (*self._params, stop - start, start)).fetchall()
