# Bancada de turbina do PyMTiger

No [repositório da versão 3.1.1](https://github.com/Romero-Softwares/pymtiger/tree/v3.1.1/AppTestPyMtiger),
entre em `AppTestPyMtiger`, use o Python do ambiente local e execute
`python -m pip install -r requirements.txt`. A dependência aponta para a raiz
do repositório. Execute `python -m unittest -q` e escolha um cenário.

| Comando | API e alternativas | Comportamento observado no Windows |
| --- | --- | --- |
| `python app.py` | `App.run("desktop")` | Registre quatro lotes de 25 peças para completar a meta. Reduza a largura para testar a reorganização das colunas e a rolagem. |
| `python app.py --web` | `App.run("web")` | Mesma simulação no navegador. Use `--escuro` em qualquer uma das duas versões para comparar os temas. |
| `python app.py --bancada` | `Window` e `show_window` | Janela GDI, metal e faixa móvel, cache de fundo e relógio de 16 ms |
| `python app.py --bancada --web` | `Dashboard.run(backend="browser")` | HTTP 200, HTML e SVG. Atualização pelo servidor, sem cache GDI nem temporizador Win32 |

A verificação automatizada fechou as janelas após a primeira pintura e fez GET
nos servidores locais. O desempenho web e a navegação interativa não foram medidos.

## Como usar as camadas

Em `Dashboard.drawing()`, desenhe os painéis com
`d.background_layer().gradient_panel(16, 62, 456, 292, "#264561", "#0c192b")`.
O fundo vem antes dos comandos de `d`. Na janela de painel com
`layered_controls=True`, os controles ficam entre fundo e conteúdo, e
`Shimmer` vira uma faixa acima do conteúdo. Reserve espaço para os controles.
Sem essa opção os controles ficam acima do conteúdo e mantêm o efeito original.
A bancada dispensa o corte por sombra, o agrupamento manual e a troca global de superfície.

O cache Win32 guarda uma região por janela e compara comandos do fundo, região,
tamanho, DPI e fábrica. Uma nova amostra altera somente o conteúdo. Ao mudar tema
ou estado, comandos diferentes no fundo forçam nova rasterização. Para solicitar
repintura na thread da janela use `janela.invalidate((x, y, direita, base))`.
O cache completo é descartado e a pintura é solicitada para a região lógica.
Efeitos podem exigir recomposição integral. Use `invalidate()` para mudanças globais.
`client_size=True` pede área útil inicial em unidades de 96 DPI. Por padrão
as dimensões iniciais da janela Win32 incluem a moldura.

```python
from pymtiger.win32_ui import FastSurface, show

class MinhaSuperficie(FastSurface):
    def marcador(self, x, y):
        self.circle(x, y, 3, "#49efd0")

# No desenho nativo, use d.add("marcador", x, y).
def abrir_bancada(janela):
    show(janela, surface_factory=MinhaSuperficie)
```

A fábrica recebe DC, ponteiro de pixels, tamanho físico e DPI. Use uma subclasse
de `Surface` para preservar a rasterização fracionária. `FastSurface` arredonda
coordenadas para GDI, agrupa segmentos sólidos consecutivos de mesmo estilo
e mantém tracejados e polígonos com contorno diferente no caminho de referência.
Operações próprias exigem implementação em cada destino usado.

## Relógios independentes

Em [Bancada.animar](https://github.com/Romero-Softwares/pymtiger/blob/v3.1.1/AppTestPyMtiger/bancada.py), o instante é atualizado
inclusive na pausa e na retomada. O método `tick` recebe uma chamada por segundo
na janela ativa. A divisão por 120 é a escala visual desta demonstração.

```python
from time import monotonic

ultimo = monotonic()
fase = 0

def animar(rpm, pausada):
    global ultimo, fase
    agora = monotonic()
    dt, ultimo = agora - ultimo, agora
    if not pausada:
        fase = (fase + rpm * 6 * dt / 120) % 360
    return fase

# Ao retomar, chame animar(rpm, True) antes de liberar o movimento.
```

## Comparação de 60 segundos

Na raiz, execute `python AppTestPyMtiger/medir.py nova-serie` com um nome livre.
Windows, Python 3.13.15, 1920 × 1080, 120 Hz, escala 125%, carga Cruzeiro.
Dois segundos de aquecimento. A referência com adaptador usou 1242 × 580 pixels
úteis e a candidata 1240 × 578. Os intervalos são entre finais de pintura após
GdiFlush. O tempo de pintura exclui a geração dos comandos. A apresentação física
pelo compositor não foi medida.

| Série | Pinturas | Intervalo médio | P95 | P99 | Máximo | Pintura média |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [b7 com adaptador](b7.csv) | 1993 | 30,11 | 49,40 | 55,46 | 84,20 | 13,01 |
| [b8 intermediária](b8.csv) | 2322 | 25,86 | 35,45 | 40,45 | 54,67 | 15,49 |
| [b8 com verificações simultâneas](b8-final.csv) | 2266 | 26,49 | 35,54 | 41,19 | 758,57 | 14,47 |
| [b8 isolada](b8-isolado.csv) | 2341 | 25,65 | 35,95 | 41,53 | 155,95 | 11,48 |

Tempos em ms. Nas 59 mudanças de amostra, o intervalo médio passou de 33,48
para 27,27 ms na série isolada. Nos demais quadros passou de 30,01 para 25,61 ms.
A mediana do pior intervalo por segundo passou de 51,72 para 39,52 ms.
Os dois maiores picos das séries finais ocorreram fora da troca de amostra.
A causa permanece aberta. A meta proposta de P95 ≤ 20 ms e P99 ≤ 33,4 ms
não foi atingida. Foram observados 15 objetos GDI nas amostras das quatro séries.
O cache de vértices da referência teve 1.178.749 acertos e 135.816 faltas
no conjunto da bancada. O limite de 2.048 entradas foi mantido.

## Capturas do renderizador a 96 DPI

[Normal](bancada.png) · [Mesma fase no rasterizador](bancada-raster.png) ·
[Alarme em pausa](bancada-alarme.png)

Os pixels com e sem cache coincidiram para cada superfície nos testes.
As superfícies têm suavização diferente. Os testes cobrem geometria e clique
simulado em 100%, 125%, 150% e 200%, falha, refrigeração, pausa e retomada.
Ainda faltam ensaios com dois monitores físicos e duas janelas simultâneas,
além de medições prolongadas durante ciclos de alarme e testes em Linux.
