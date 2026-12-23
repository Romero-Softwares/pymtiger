"""Execute com python -m tools.carga_async para medir 1.000 amostras/s."""
import argparse
import asyncio
import json
from dataclasses import asdict
from math import ceil
from pathlib import Path
from time import perf_counter

from pymtiger import DataStream


async def medir(segundos=1000):
    if type(segundos) is not int or segundos <= 0:
        raise ValueError("Duração inteira positiva obrigatória")
    fila = DataStream(capacity=4096, max_per_frame=256).start()
    atrasos = []
    latencias = []
    inicio = perf_counter()

    async def fonte():
        for i in range(segundos * 10):
            alvo = inicio + (i + 1) / 10
            await asyncio.sleep(max(0, alvo - perf_counter()))
            atrasos.append(max(0, perf_counter() - alvo) * 1000)
            yield range(i * 100, i * 100 + 100)

    tarefa = asyncio.create_task(fila.acquire(fonte))
    total = erros = 0
    try:
        while not tarefa.done() or fila.stats().pending:
            lote = fila.drain()
            if lote:
                latencias.append(fila.stats().last_latency_ms)
                erros += sum(valor != total + i for i, valor in enumerate(lote))
                total += len(lote)
            if not tarefa.done():
                await asyncio.sleep(1 / 60)
        await tarefa
    finally:
        tarefa.cancel()
        await asyncio.gather(tarefa, return_exceptions=True)
        fila.stop()
    stats = fila.stats()
    resultado = dict(asdict(stats), segundos=perf_counter() - inicio,
                     erros_fifo=erros, esperado=segundos * 1000,
                     aprovado=total == stats.delivered == stats.received == segundos * 1000
                     and not (erros or stats.pending or stats.dropped))
    for nome, valores in (("atraso_fonte", atrasos), ("latencia_fila", latencias)):
        valores.sort()
        resultado[nome + "_p95_ms"] = valores[ceil(len(valores) * .95) - 1] if valores else None
        resultado[nome + "_max_ms"] = valores[-1] if valores else None
    return resultado


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--segundos", type=int, default=1000)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    relatorio = asyncio.run(medir(args.segundos))
    texto = json.dumps(relatorio, indent=2)
    print(texto)
    if args.json:
        args.json.write_text(texto, encoding="utf-8")
    raise SystemExit(0 if relatorio["aprovado"] else 1)
