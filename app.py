"""Exemplo de consumo da API pública. Todos os valores são simulados."""
import math

from pymtiger import Dashboard, DARK, LIGHT, VIOLET, Gauge, Metric, Signal, Tank, Trend


class Demo:
    def __init__(self):
        self.themes = (DARK, LIGHT, VIOLET)
        self.load = 62
        self.index = self.step = 0
        self.running = self.connected = True
        self.signals = [
            Signal("Vazão", "m³/h", 0, 100, warning=80, alarm=92),
            Signal("Temperatura", "°C", 0, 120, warning=85, alarm=98),
            Signal("Pressão", "bar", 0, 10, warning=8, alarm=9),
            Signal("Motor M01", "rpm", 0, 1800, warning=1550, alarm=1700),
            Signal("Tanque T01", "%", 0, 100, warning=85, alarm=95),
        ]
        flow, temp, pressure, motor, level = self.signals
        self.board = Dashboard(
            "PyMTiger   /   Estação de bombeamento",
            Metric(flow, icon="flow"), Metric(temp, icon="heat"), Metric(pressure),
            Trend(flow, icon="trend"), Gauge(motor, icon="motor"), Tank(level, icon="level"),
        )
        self.board.button("Alternar tema", self.change_theme)
        self.board.button("Pausar / retomar", self.toggle)
        self.board.button("Perder / restaurar sinal", self.disconnect)
        self.board.button("Carga −10%", lambda: self.adjust(-10))
        self.board.button("Carga +10%", lambda: self.adjust(10))
        for _ in range(120):
            self.sample()
        self.report()

    def change_theme(self):
        self.index = (self.index + 1) % len(self.themes)
        self.board.theme = self.themes[self.index]

    def toggle(self):
        self.running = not self.running
        self.report()

    def disconnect(self):
        if self.running:
            self.connected = not self.connected
            self.tick()

    def adjust(self, delta):
        if self.running:
            self.load = min(100, max(0, self.load + delta))
            self.tick()

    def sample(self):
        self.step += 1
        x, c = self.step/6, self.load
        wave = math.sin(x) + .45*math.sin(3*x)
        values = [c*(.94+.04*wave), 22+.81*c+2*wave, c*(.093+.003*wave),
                  17.6*c, 50+22*math.sin(x/3)]
        for signal, value in zip(self.signals, values):
            signal.push(value if self.connected else None)

    def report(self):
        count = sum(s.state != "Normal" for s in self.signals)
        state = f"{count} fora do normal" if self.connected else "Sem sinal"
        if not count:
            state = "Todos os sinais normais"
        activity = "Em execução" if self.running else "Pausada"
        self.board.status = f"SIMULAÇÃO   /   {activity}   •   Carga {self.load}%   •   {state}"

    def tick(self):
        if self.running:
            self.sample()
            self.report()


if __name__ == "__main__":
    demo = Demo()
    demo.board.run(demo.tick)
