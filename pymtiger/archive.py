"""Histórico local de telemetria por origem e horário."""
from contextlib import ExitStack, closing
from heapq import merge
from itertools import groupby
from math import isfinite
from operator import attrgetter

from .telemetry import Inbox, Sample


class SampleArchive:
    """Arquivo SQLite. Use uma instância por thread e feche com with."""

    def __init__(self, path, *, read_only=False):
        import sqlite3
        from pathlib import Path

        self._readers = set()
        if read_only:
            self._db = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)
            return
        self._db = sqlite3.connect(path)
        try:
            self._db.execute("""
                CREATE TABLE IF NOT EXISTS pymtiger_samples (
                    source TEXT NOT NULL,
                    timestamp REAL NOT NULL,
                    value REAL,
                    quality TEXT NOT NULL,
                    PRIMARY KEY (source, timestamp)
                ) WITHOUT ROWID
            """)
        except Exception:
            self.close()
            raise

    def close(self):
        # Um gerador suspenso pode sobreviver ao bloco with do arquivo.
        # Libere as consultas antes de fechar a conexão SQLite.
        for cursor in self._readers:
            cursor.close()
        self._readers.clear()
        self._db.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def append(self, samples):
        """Grava um lote atômico e retorna quantas chaves novas foram inseridas."""
        rows = ((s.source, s.timestamp, s.value, s.quality) for s in samples)
        with self._db:
            result = self._db.executemany("""
                INSERT INTO pymtiger_samples (source, timestamp, value, quality)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(source, timestamp) DO NOTHING
            """, rows)
            return result.rowcount

    def collect(self, samples, inboxes):
        """Grava um lote finito e envia apenas leituras novas às filas por origem."""
        pending = []
        with self._db:
            for sample in samples:
                if not isinstance(sample, Sample):
                    raise TypeError("Esperado Sample")
                inbox = inboxes[sample.source]
                if not isinstance(inbox, Inbox):
                    raise TypeError("Esperado Inbox por origem")
                cursor = self._db.execute("""
                    INSERT INTO pymtiger_samples (source, timestamp, value, quality)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(source, timestamp) DO NOTHING
                """, (sample.source, sample.timestamp, sample.value, sample.quality))
                if cursor.rowcount:
                    pending.append((inbox, sample))
        for inbox, sample in pending:
            inbox.put(sample)
        return len(pending)

    def sources(self):
        """Lista as origens em ordem alfabética."""
        return [row[0] for row in self._db.execute(
            "SELECT DISTINCT source FROM pymtiger_samples ORDER BY source")]

    def read(self, source, *, start=None, end=None):
        """Produz amostras em ordem crescente no intervalo [start, end)."""
        if any(t is not None and not isfinite(t) for t in (start, end)):
            raise ValueError("Limites devem ser finitos")
        if start is not None and end is not None and end < start:
            raise ValueError("Fim anterior ao início")
        sql = "SELECT timestamp, value, source, quality FROM pymtiger_samples WHERE source = ?"
        params = [source]
        if start is not None:
            sql += " AND timestamp >= ?"
            params.append(start)
        if end is not None:
            sql += " AND timestamp < ?"
            params.append(end)
        cursor = self._db.execute(sql + " ORDER BY timestamp", params)
        self._readers.add(cursor)
        try:
            for row in cursor:
                yield Sample(*row)
        finally:
            if cursor in self._readers:
                self._readers.remove(cursor)
                cursor.close()

    def read_aligned(self, sources, *, start=None, end=None):
        """Agrupa por horário exato em [start, end), com None nas origens ausentes.

        Cada par (horário, amostras) contém um dicionário na ordem solicitada.
        Preserva a qualidade e o valor original de cada Sample presente.
        """
        names = (sources,) if isinstance(sources, str) else tuple(sources)
        if (not names or any(not isinstance(name, str) for name in names)
                or len(set(names)) != len(names)):
            raise ValueError("Informe origens de texto distintas")
        # A chave primária já ordena cada origem. Mantenha somente uma
        # linha adiantada por consulta, inclusive em históricos extensos.
        timestamp = attrgetter("timestamp")
        with ExitStack() as stack:
            streams = [stack.enter_context(closing(self.read(name, start=start, end=end)))
                       for name in names]
            for stamp, group in groupby(merge(*streams, key=timestamp), timestamp):
                row = dict.fromkeys(names)
                for sample in group:
                    row[sample.source] = sample
                yield stamp, row
