"""Painel independente, atualizado apenas pelas ações do usuário."""
from pymtiger import DARK, Dashboard, Gauge, Signal, Trend


def criar_painel():
    rpm = Signal("Motor M01", "rpm", 0, 3000, warning=2400, alarm=2800)
    painel = Dashboard(
        "Linha 01 • Motor M01",
        Gauge(rpm, icon="motor"),
        Trend(rpm, icon="trend"),
        theme=DARK.customize(accent="#00E5FF"),
    )

    def registrar(valor):
        rpm.push(valor)
        painel.status = f"Simulação por etapas • {rpm.state}"

    for valor in (1100, 1300, 1250, 1800, 1650, 1900):
        registrar(valor)
    painel.button("Carga normal", lambda: registrar(1800))
    painel.button("Atenção", lambda: registrar(2500))
    painel.button("Alarme", lambda: registrar(2900))
    painel.button("Perder sinal", lambda: registrar(None))
    return painel


if __name__ == "__main__":
    criar_painel().run()
