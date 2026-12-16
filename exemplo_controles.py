"""Simulação térmica com pausa e retomada."""
from argparse import ArgumentParser
from itertools import cycle

from pymtiger import Dashboard, Gauge, Signal, Trend


def criar_painel():
    sensor = Signal("Temperatura", "°C", 0, 120, warning=85, alarm=100)
    painel = Dashboard("Câmara térmica", Gauge(sensor), Trend(sensor))
    valores = cycle((45, 56, 68, 80, 92, 105, 96, 84, 65, 54))

    def mostrar_estado(ativo):
        painel.status = "Simulação em andamento" if ativo else "Pausa • última amostra"

    controle = painel.toggle("Simulador", mostrar_estado, checked=True)
    mostrar_estado(controle.checked)

    def atualizar():
        if controle.checked:
            sensor.push(next(valores))

    atualizar()
    return painel, atualizar


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("--backend", choices=("browser", "x11"), default="browser")
    painel, atualizar = criar_painel()
    painel.run(atualizar, backend=parser.parse_args().backend)
