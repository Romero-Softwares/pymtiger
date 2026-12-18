"""Histórico local de telemetria por origem e horário."""
from contextlib import closing
from math import isfinite

from .telemetry import Inbox, Sample


class SampleArchive:
    """Arquivo SQLite. Use uma instância por thread e feche com with."""

    def __init__(self, path):
        import sqlite3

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
        with closing(self._db.execute(sql + " ORDER BY timestamp", params)) as cursor:
            for row in cursor:
                yield Sample(*row)
