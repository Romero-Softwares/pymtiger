"""Ensaio local de aquisição e consumo com geração opcional de SVG."""
import argparse
import json
import os
import platform
import tracemalloc
from time import perf_counter, sleep, time

from pymtiger import Dashboard, Inbox, Metric, Sample, Telemetry


def medir(segundos, instrumentos=0):
    if segundos <= 0:
        raise ValueError("A duração deve ser positiva")
    filas = [Inbox(Telemetry(str(i), "%", 0, 100, warning=75, alarm=90))
             for i in range(100)]
    if not 0 <= instrumentos <= len(filas):
        raise ValueError("Use de 0 a 100 instrumentos")
    painel = Dashboard("Carga", *(Metric(f.signal) for f in filas[:instrumentos]), columns=4)
    aceitas = atrasos = quadros = 0
    total_svg = pico_svg = 0.0
    total_ms = pico_ms = 0.0
    tracing = tracemalloc.is_tracing()
    if not tracing:
        tracemalloc.start()
    try:
        inicio = perf_counter()
        for ciclo in range(segundos * 10):
            previsto = inicio + ciclo / 10
            sleep(max(0, previsto - perf_counter()))
            antes = perf_counter()
            instante = time()
            for i, fila in enumerate(filas):
                fila.put(Sample(instante, (ciclo + i) % 101, "simulador"))
            aceitas += sum(fila.drain() for fila in filas)
            if instrumentos:
                inicio_svg = perf_counter()
                painel.svg()
                custo_svg = (perf_counter() - inicio_svg) * 1000
                pico_svg = max(pico_svg, custo_svg)
                total_svg += custo_svg
                quadros += 1
            fim = perf_counter()
            custo = (fim - antes) * 1000
            total_ms += custo
            pico_ms = max(pico_ms, custo)
            atrasos += fim > previsto + 0.1
        sleep(max(0, inicio + segundos - perf_counter()))
        duracao = perf_counter() - inicio
        atual, pico = tracemalloc.get_traced_memory()
    finally:
        if not tracing:
            tracemalloc.stop()
    return {
        "sistema": platform.platform(), "python": platform.python_version(),
        "cpu": platform.processor(), "cpus_logicas": os.cpu_count(),
        "segundos": round(duracao, 3), "enviadas": segundos * 1000,
        "aceitas": aceitas, "descartadas": sum(f.dropped for f in filas),
        "rejeitadas": sum(f.stats().rejected for f in filas),
        "instrumentos": instrumentos, "quadros_svg": quadros,
        "media_svg_ms": round(total_svg / quadros, 3) if quadros else None,
        "pico_svg_ms": round(pico_svg, 3) if quadros else None,
        "lotes_fora_do_prazo": atrasos,
        "media_lote_ms": round(total_ms / (segundos * 10), 3),
        "pico_lote_ms": round(pico_ms, 3),
        "python_final_bytes": atual, "python_pico_bytes": pico,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--segundos", type=int, default=10)
    parser.add_argument("--instrumentos", type=int, default=0, help="Métricas por quadro SVG (0 a 100)")
    args = parser.parse_args()
    if not 0 <= args.instrumentos <= 100 or args.segundos <= 0:
        parser.error("Informe duração positiva e de 0 a 100 instrumentos")
    resultado = medir(args.segundos, args.instrumentos)
    print(json.dumps(resultado, indent=2))
    if resultado["aceitas"] != resultado["enviadas"] or resultado["lotes_fora_do_prazo"]:
        raise SystemExit(1)
