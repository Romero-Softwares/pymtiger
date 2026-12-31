"""Na raiz do projeto, execute python -S -m exemplos.graficos.exemplo_motor.

O painel abre no PC. Use --html somente para exportar. A simulação não
requer hardware. As curvas ilustram a resposta de uma bancada a uma carga.
"""
from math import exp, sin, tau
from pathlib import Path

# Ao abrir o arquivo pela IDE, priorize a biblioteca deste checkout.
if __name__ == "__main__" and not __package__:
    import sys

    raiz = Path(__file__).resolve().parents[2]
    if (raiz / "pymtiger" / "__init__.py").is_file():
        sys.path.insert(0, str(raiz))

from pymtiger import DesktopScope, LivePlot, ScopeTrigger, Tooltip, scope_html


TAXA = 1000  # Uma amostra por milissegundo, em cada canal.
PARTIDA = 300
CARGA = 1500
ALIVIO = 2000
FALHA = 2700
RETORNO = 2800
PARADA = 3400
FIM = 4000


def capturar():
    corrente = LivePlot("Corrente", "A", -1, 14)
    tensao = LivePlot("Barramento CC", "V", 20, 25)
    rotacao = LivePlot("Rotação", "rpm", -100, 2000)
    canais = corrente, tensao, rotacao

    # A partida fica abaixo de 10 A. Só a entrada da carga dispara a captura.
    gatilho = ScopeTrigger(10, before=CARGA, after=FIM - CARGA, hysteresis=0.3)
    detalhes = {}
    rpm = 0.0
    for i in range(FIM + 1):
        t = i / TAXA
        ligado = PARTIDA <= i < PARADA
        carga = CARGA <= i < ALIVIO
        sem_leitura = FALHA <= i < RETORNO

        # A corrente responde de imediato. A inércia atrasa a rotação.
        if ligado:
            partida = 5.8 * exp(-(i - PARTIDA) / 95)
            extra = 5.2 + 3.6 * exp(-(i - CARGA) / 65) if carga else 0
            amperes = 3.2 + partida + extra + 0.14 * sin(tau * 35 * t)
            alvo = 1380 if carga else 1800
        else:
            amperes = alvo = 0
        rpm += (alvo - rpm) * (1 - exp(-1 / (150 if ligado else 190)))
        volts = 24 - 0.25 * amperes + 0.055 * sin(tau * 50 * t)
        corrente.push(round(amperes, 3))
        tensao.push(round(volts, 3))
        rotacao.push(None if sem_leitura else round(rpm, 1))

        fase = "Repouso"
        if i >= PARADA:
            fase = "Desaceleração"
        elif carga:
            fase = "Sobrecarga"
        elif ligado:
            fase = "Partida" if i < PARTIDA + 600 else "Regime livre"
        detalhes[i] = {
            "Fase": fase,
            "Encoder E-01": "Sem leitura" if sem_leitura else "OK",
            "Potência elétrica (W)": round(volts * amperes, 2),
            "Carga aplicada": "Sim" if carga else "Não",
        }
        limites = gatilho.poll(corrente)
        if limites is not None:
            break
    if limites != (0, FIM + 1):
        raise RuntimeError("O disparo de 10 A não ocorreu no instante esperado.")
    return canais, limites, detalhes


def painel_motor():
    canais, limites, detalhes = capturar()
    return DesktopScope(
        *canais, rate=TAXA, bounds=limites, details=detalhes,
        title='Motor CC 24 V   /   Ensaio de carga',
        markers=[(PARTIDA, 'Partida'), (CARGA, 'Carga'), (ALIVIO, 'Alívio'),
                 (FALHA, 'Falha E-01'), (RETORNO, 'Retorno'), (PARADA, 'Parada')],
        initial=CARGA,
    )


def exportar_html():
    canais, limites, detalhes = capturar()
    pagina = scope_html(
        *canais, rate=TAXA, bounds=limites, details=detalhes,
        markers=[
            (PARTIDA, "Partida"), (CARGA, "Carga"), (ALIVIO, "Alívio"),
            (FALHA, "Falha E-01"), (PARADA, "Parada"),
        ],
        tooltip=Tooltip("Motor CC", background="#102638", color="#F0FAFF",
                        border="#57E1C2", font_size=14, padding=12,
                        radius=8, max_width=360),
    )
    # O roteiro acompanha a captura offline, sem scripts adicionais.
    roteiro = """
    <aside style="border-left:3px solid #57e1c2;padding:8px 16px;background:#102638">
      <strong style="color:#75efcf">MOTOR CC · 24 V</strong>
      &nbsp; Simulação de 4 s · 1 kHz · 4.001 amostras por canal
      <details style="margin-top:6px">
        <summary style="cursor:pointer">Roteiro de inspeção e valores esperados</summary>
        <ol style="line-height:1.6">
          <li>Em 0,300 s, compare a subida da corrente com a aceleração gradual.</li>
          <li>Fixe A em 1,500 s e B em 2,000 s com as teclas A e B.
          Use Shift + ← ou → para acertar a amostra. Confira Δt de 500 ms.</li>
          <li>Com Alt, arraste um retângulo sobre o pico de 12 A.
          O tempo muda nos três canais. Só a corrente muda de escala vertical.
          No pico, confira 21 V e 252 W na dica.</li>
          <li>Experimente Alt + roda, Shift + arrastar, Desfazer e Refazer.
          Pressione Home e amplie de 2,6 a 2,9 s. Faltam 100 leituras de
          rotação, de 2,700 a 2,799 s. Os canais elétricos continuam ativos.</li>
          <li>Após 3,400 s, a corrente zera e o motor continua girando.
          Adicione uma nota com M, salve a sessão e reabra o HTML.
          Compare o trecho ampliado com o CSV exportado.</li>
        </ol>
      </details>
    </aside>"""
    pagina = pagina.replace("Inspeção de sinais", "Ensaio de motor CC")
    pagina = pagina.replace("</header>", "</header>" + roteiro, 1)
    destino = Path(__file__).resolve().parents[2] / "saidas" / "motor.html"
    destino.parent.mkdir(exist_ok=True)
    destino.write_text(pagina, encoding="utf-8")
    print("Abra saidas/motor.html no navegador.")


if __name__ == "__main__":
    from argparse import ArgumentParser

    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--html", action="store_true", help="Exportar a captura em HTML")
    if parser.parse_args().html:
        exportar_html()
    else:
        painel_motor().run()
