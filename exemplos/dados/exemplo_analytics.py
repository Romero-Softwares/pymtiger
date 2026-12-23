"""Execute com python -m exemplos.dados.exemplo_analytics ou use --svg para exportar."""
import argparse
from math import sin
from pathlib import Path

from pymtiger import (AnalyzedTelemetry, BloomFilter, Dashboard, Histogram,
                      Sample, SampleArchive, Sparkline, read_samples, write_samples)


def amostras():
    for i in range(120):
        value = 25 + 8*sin(i/9) + 3*sin(i/2)
        yield Sample(i, value, "sensor-1")


def painel(samples=None):
    now = 0
    raw = AnalyzedTelemetry("Temperatura", "°C", 10, 40, clock=lambda: now)
    keys = BloomFilter(120)
    suspects = rejected = 0
    for sample in amostras() if samples is None else samples:
        now = sample.timestamp
        suspects += not keys.add(str(float(now)))
        rejected += not raw.accept(sample)
    board = Dashboard("Estação térmica", Sparkline(raw), Sparkline(raw.smoothed), Histogram(raw))
    stats = raw.stats
    summary = (f"Média {stats.mean:.2f} °C | Desvio {stats.stddev:.2f} °C"
               if stats.count else "Sem leituras válidas")
    board.status = (f"{summary} | Anomalias {raw.outlier_count} | "
                    f"Possíveis repetições {suspects} | Rejeitadas {rejected}")
    return board


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--svg", action="store_true")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--csv", help="Reproduz um CSV de temperatura")
    group.add_argument("--export", help="Cria um CSV com dados simulados")
    group.add_argument("--demo", action="store_true", help="Insere a simulação no histórico")
    parser.add_argument("--db", type=Path, help="Arquivo SQLite do histórico")
    parser.add_argument("--source", help="Origem a reproduzir no histórico")
    parser.add_argument("--start", type=float, help="Segundo inicial incluso")
    parser.add_argument("--end", type=float, help="Segundo final exclusivo")
    args = parser.parse_args()
    if not args.db and (args.demo or any(x is not None for x in
                                         (args.source, args.start, args.end))):
        parser.error("--demo, --source, --start e --end exigem --db")
    if args.db and not (args.csv or args.demo or args.db.is_file()):
        parser.error("Histórico inexistente. Use --demo ou --csv para criá-lo.")
    if args.db:
        with SampleArchive(args.db) as archive:
            if args.csv:
                with open(args.csv, encoding="utf-8-sig", newline="") as stream:
                    print("Novas amostras:", archive.append(read_samples(stream)))
            elif args.demo:
                print("Novas amostras:", archive.append(amostras()))
            sources = archive.sources()
            source = args.source
            if source is None and len(sources) == 1:
                source = sources[0]
            if source not in sources:
                parser.error(f"Selecione --source entre as origens disponíveis: {sources}")
            def readings():
                return archive.read(source, start=args.start, end=args.end)

            if args.export:
                with open(args.export, "x", encoding="utf-8", newline="") as stream:
                    write_samples(stream, readings())
            board = painel(readings())
    elif args.export:
        with open(args.export, "x", encoding="utf-8", newline="") as stream:
            write_samples(stream, amostras())
        board = painel()
    elif args.csv:
        with open(args.csv, encoding="utf-8-sig", newline="") as stream:
            board = painel(read_samples(stream))
    else:
        board = painel()
    if args.svg:
        board.save("analytics.svg")
    else:
        board.run()
