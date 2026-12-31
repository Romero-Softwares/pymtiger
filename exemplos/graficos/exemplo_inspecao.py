"""Na raiz, execute python -S -m exemplos.graficos.exemplo_inspecao."""
from math import pi, sin
from pathlib import Path

from pymtiger import LivePlot, ScopeTrigger, Tooltip, scope_html


def main():
    voltage = LivePlot("Tensão", "V", -12, 12)
    current = LivePlot("Corrente", "A", -2, 2)
    trigger = ScopeTrigger(5, before=200, after=600, hysteresis=0.25)
    rate = 10000
    for i in range(2000):
        phase = 2 * pi * 50 * i / rate
        voltage.push(10 * sin(phase))
        current.push(None if 510 <= i < 525 else 1.5 * sin(phase - 0.6))
        bounds = trigger.poll(voltage)
        if bounds is not None:
            break
    html = scope_html(voltage, current, rate=rate, bounds=bounds,
                      details={trigger.index: {"Canal": "Tensão", "Limiar (V)": 5},
                               **{i: {"Canal": "Corrente", "Qualidade": "Sem leitura",
                                      "Sensor": "I-02"} for i in range(510, 525)}},
                      markers=[(trigger.index, "Subida em 5 V"), (510, "Perda de corrente")],
                      tooltip=Tooltip("Bancada", background="#122435", border="#65ebcf"))
    path = Path("saidas/inspecao.html")
    path.parent.mkdir(exist_ok=True)
    path.write_text(html, encoding="utf-8")
    print(path)


if __name__ == "__main__":
    main()
