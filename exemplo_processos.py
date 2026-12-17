"""Simulação local de duas linhas independentes."""
from argparse import ArgumentParser
from itertools import cycle

from pymtiger import (Dashboard, DARK, LIGHT, VIOLET, Equipment, Gauge, Inbox,
                      Sample, Tank, Telemetry, Trend)


def criar_painel():
    board = Dashboard("Central de processos")
    level = Telemetry("Reservatório", "%", 0, 100, warning=75, alarm=90, hysteresis=3, ttl=3)
    speed = Telemetry("Rotação", "rpm", 0, 3000, ttl=3)
    pump = Equipment("B01", "pump", "Automático")
    motor = Equipment("M01", "motor", "Manual")
    board.group("Abastecimento", pump, Equipment("V01", "valve", "Automático"), Tank(level))
    board.group("Transporte", motor, Equipment("Retorno", "pipe"), Gauge(speed))
    board.group("Histórico", Trend(level), Trend(speed))
    board.selector("Bomba", pump.modes, lambda mode: setattr(pump, "mode", mode), initial=pump.mode)
    board.selector("Motor", motor.modes, lambda mode: setattr(motor, "mode", mode), initial=motor.mode)
    themes = {"Escuro": DARK, "Claro": LIGHT, "Violeta": VIOLET}
    board.selector("Tema", themes, lambda name: setattr(board, "theme", themes[name]))
    feed = board.toggle("Receber dados", checked=True)
    queue = Inbox(level)
    values = cycle((55, 68, 80, 93, 91, 89, 78, 62))

    def status():
        ack = " · Reconhecido" if level.acknowledged else ""
        board.status = f"Reservatório · {level.state}{ack}    |    Rotação · {speed.state}"

    def acknowledge():
        level.acknowledge()
        status()

    def tick():
        if feed.checked:
            value = next(values)
            queue.put(Sample(level.clock(), value, "simulador"))
            speed.push(30 * value)
        queue.drain()
        speed.expire()
        status()

    board.button("Reconhecer alarme", acknowledge)
    tick()
    return board, tick


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("--backend", choices=("browser", "pc", "qt", "x11"), default="browser")
    backend = parser.parse_args().backend
    board, tick = criar_painel()
    if backend in ("pc", "qt"):
        from pymtiger.qt import edit_color
        board.button("Cor de destaque", lambda: edit_color(board))
    board.run(tick, backend=backend)
