"""Dois sensores simulados com coleta independente do navegador."""
from math import sin
from pathlib import Path
from threading import Event, Thread
from time import time

from pymtiger import AnalyzedTelemetry, Dashboard, Inbox, Sample, SampleArchive, Sparkline


def produzir(stop, filas):
    folder = Path("dados")
    folder.mkdir(exist_ok=True)
    with SampleArchive(str(folder / "coleta.sqlite3")) as db:
        while not stop.is_set():
            now = time()
            db.collect([Sample(now, 25 + 8 * sin(now / 9), "temperatura"),
                        Sample(now, 55 + 15 * sin(now / 6), "umidade")], filas)
            stop.wait(1)


def main():
    filas = {
        "temperatura": Inbox(AnalyzedTelemetry("Temperatura", "°C", 10, 40)),
        "umidade": Inbox(AnalyzedTelemetry("Umidade", "%", 0, 100)),
    }
    board = Dashboard("Coleta local", *(Sparkline(q.signal) for q in filas.values()), columns=2)
    stop = Event()
    worker = Thread(target=produzir, args=(stop, filas))

    def atualizar():
        for fila in filas.values():
            fila.drain()
        board.status = "Coletando" if worker.is_alive() else "Coleta interrompida. Consulte o terminal."

    worker.start()
    try:
        board.run(atualizar)
    finally:
        stop.set()
        worker.join()


if __name__ == "__main__":
    main()
