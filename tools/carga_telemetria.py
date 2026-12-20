"""Ensaio local de aquisição e consumo com geração opcional de SVG."""
import argparse
from array import array
from math import ceil
from pathlib import Path
import json
import os
import platform
import sys
import tracemalloc
from time import perf_counter, sleep, time

from pymtiger import Dashboard, Inbox, Metric, Sample, Telemetry


def medir(segundos, instrumentos=0, *, progresso=0):
    if segundos <= 0:
        raise ValueError("A duração deve ser positiva")
    filas = [Inbox(Telemetry(str(i), "%", 0, 100, warning=75, alarm=90))
             for i in range(100)]
    if not 0 <= instrumentos <= len(filas):
        raise ValueError("Use de 0 a 100 instrumentos")
    painel = Dashboard("Carga", *(Metric(f.signal) for f in filas[:instrumentos]), columns=4)
    aceitas = atrasos = quadros = 0
    vencidos_inicio = vencidos_aquisicao = vencidos_svg = 0
    maior_excesso = 0.0
    pior_atraso = None
    total_svg = pico_svg = 0.0
    total_ms = pico_ms = 0.0
    tracing = tracemalloc.is_tracing()
    custos = array("d", [0]) * (segundos * 10)
    aquecimento = min(600, len(custos) // 2)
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
            custos[ciclo] = custo
            if ciclo + 1 == aquecimento:
                base = tracemalloc.get_traced_memory()[0]
            total_ms += custo
            pico_ms = max(pico_ms, custo)
            prazo = previsto + 0.1
            if fim > prazo:
                atrasos += 1
                if fim - prazo > maior_excesso:
                    maior_excesso = fim - prazo
                    fim_aquisicao = inicio_svg if instrumentos else fim
                    pior_atraso = {
                        "lote": ciclo + 1,
                        "excesso_ms": round(maior_excesso * 1000, 3),
                        "inicio_apos_previsto_ms": round((antes - previsto) * 1000, 3),
                        "aquisicao_ms": round((fim_aquisicao - antes) * 1000, 3),
                        "svg_ms": round(custo_svg, 3) if instrumentos else None,
                    }
                if antes > prazo:
                    vencidos_inicio += 1
                elif instrumentos and inicio_svg <= prazo:
                    vencidos_svg += 1
                else:
                    vencidos_aquisicao += 1
            if progresso and ((ciclo + 1) % (10 * progresso) == 0 or ciclo + 1 == len(custos)):
                restantes = (len(custos) - ciclo - 1) / 10
                print(f"{fim - inicio:.1f}s | lotes={ciclo + 1}/{len(custos)} "
                      f"aceitas={aceitas} atrasos={atrasos} "
                      f"inicio={vencidos_inicio} aquisicao={vencidos_aquisicao} svg={vencidos_svg} "
                      f"python_bytes={tracemalloc.get_traced_memory()[0]} "
                      f"progresso={(ciclo + 1) / len(custos):.1%} restantes={restantes:.0f}s",
                      file=sys.stderr, flush=True)
        sleep(max(0, inicio + segundos - perf_counter()))
        duracao = perf_counter() - inicio
        atual, pico = tracemalloc.get_traced_memory()
    finally:
        if not tracing:
            tracemalloc.stop()
    ordenados = sorted(custos)
    return {
        "aquecimento_lotes": aquecimento,
        "crescimento_python_bytes": atual - base,
        "p95_lote_ms": round(ordenados[ceil(.95 * len(custos))-1], 3),
        "p99_lote_ms": round(ordenados[ceil(.99 * len(custos))-1], 3),
        "sistema": platform.platform(), "python": platform.python_version(),
        "cpu": platform.processor(), "cpus_logicas": os.cpu_count(),
        "segundos": round(duracao, 3), "enviadas": segundos * 1000,
        "aceitas": aceitas, "descartadas": sum(f.dropped for f in filas),
        "rejeitadas": sum(f.stats().rejected for f in filas),
        "instrumentos": instrumentos, "quadros_svg": quadros,
        "media_svg_ms": round(total_svg / quadros, 3) if quadros else None,
        "pico_svg_ms": round(pico_svg, 3) if quadros else None,
        "lotes_fora_do_prazo": atrasos,
        "pior_atraso": pior_atraso,
        "prazo_vencido_antes_do_inicio": vencidos_inicio,
        "prazo_vencido_na_aquisicao": vencidos_aquisicao,
        "prazo_vencido_na_etapa_svg": vencidos_svg,
        "media_lote_ms": round(total_ms / (segundos * 10), 3),
        "pico_lote_ms": round(pico_ms, 3),
        "python_final_bytes": atual, "python_pico_bytes": pico,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--segundos", type=int, default=10)
    parser.add_argument("--progresso", type=int, default=0,
                        help="Intervalo em segundos entre registros no stderr (0 desativa)")
    parser.add_argument("--json", type=Path, help="Salvar relatório para comparação")
    parser.add_argument("--max-crescimento", type=int, help="Limite em bytes após aquecimento")
    parser.add_argument("--max-p95", type=float, help="Limite do p95 em ms")
    parser.add_argument("--instrumentos", type=int, default=0, help="Métricas por quadro SVG (0 a 100)")
    args = parser.parse_args()
    if not 0 <= args.instrumentos <= 100 or args.segundos <= 0:
        parser.error("Informe duração positiva e de 0 a 100 instrumentos")
    if args.progresso < 0:
        parser.error("O intervalo de progresso deve ser zero ou positivo")
    resultado = medir(args.segundos, args.instrumentos, progresso=args.progresso)
    print(json.dumps(resultado, indent=2))
    if args.json:
        args.json.write_text(json.dumps(resultado, indent=2), encoding="utf-8")
    if (resultado["aceitas"] != resultado["enviadas"] or resultado["lotes_fora_do_prazo"]
            or resultado["descartadas"] or resultado["rejeitadas"]
            or (args.max_crescimento is not None and resultado["crescimento_python_bytes"] > args.max_crescimento)
            or (args.max_p95 is not None and resultado["p95_lote_ms"] > args.max_p95)):
        raise SystemExit(1)
