"""Exemplo de instrumento personalizado com dados simulados."""
from pymtiger import Dashboard, Gauge, Instrument, LIGHT, Signal, Trend


class Bateria(Instrument):
    def draw(self, parts, theme, color, reading, key):
        parts.rect(40, 76, 268, 84, None, 10, theme.muted, 3)
        parts.rect(308, 100, 12, 36, theme.muted, 4)
        value = self.signal.value
        if value is not None:
            parts.rect(48, 84, 252 * self.signal.ratio(value), 68, color, 5)
        parts.text(180, 210, f"{reading} %", theme.text, 26, "middle")


def criar_painel():
    carga = Signal("Bateria", "%", 0, 100)
    potencia = Signal("Geração", "kW", 0, 5)
    painel = Dashboard("Energia solar", Gauge(potencia), Bateria(carga),
                       Trend(potencia, icon="trend"), theme=LIGHT)

    def atualizar(kw, percentual):
        potencia.push(kw)
        carga.push(percentual)
        painel.status = "Simulação • " + potencia.state

    for kw, percentual in ((1, 40), (2, 45), (3, 52), (4, 60)):
        atualizar(kw, percentual)
    painel.button("Sol", lambda: atualizar(4.5, 85))
    painel.button("Nublado", lambda: atualizar(1.2, 55))
    painel.button("Noite", lambda: atualizar(0, 30))
    painel.button("Sem sinal", lambda: atualizar(None, None))
    return painel


if __name__ == "__main__":
    from argparse import ArgumentParser

    parser = ArgumentParser()
    parser.add_argument("--backend", choices=("browser", "x11"), default="browser")
    criar_painel().run(backend=parser.parse_args().backend)
