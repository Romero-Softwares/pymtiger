# Como medir uma sobrecarga de 500 ms em Python

Exemplo testado com PyMTiger 3.6.1. Nos três gráficos sincronizados, posicione o cursor A no disparo e B no alívio conhecido. A corrente já caiu para 8 A no índice 2. Contar apenas as amostras acima de 10 A daria 250 ms a 4 Hz. Os cursores medem (3 − 1) / 4 Hz = 0,5 s.

Com a PyMTiger, alinhe corrente, tensão e rotação pelo tempo. Na simulação, a borda de 10 A localiza a entrada da carga. O alívio ocorre 500 ms depois, mesmo que a corrente já tenha caído abaixo de 10 A.

[English](motor-overload.md) · [API](api.md) · [Outras tarefas](tasks.md)

## Exemplo instalável

Use Python 3.10+ e `python -m pip install pymtiger==3.6.1`. Salve como `motor.py` e execute `python motor.py` em uma pasta gravável. Esta versão curta usa quatro pontos a 4 Hz.

```python
from pathlib import Path
from pymtiger import LivePlot, ScopeTrigger, Tooltip, scope_html

amps = LivePlot("I", "A", 0, 14)
volts = LivePlot("U", "V", 0, 25)
rpm = LivePlot("Speed", "rpm", 0, 2000)
trigger = ScopeTrigger(10, before=1, after=2)
amps.extend([3, 12, 8, 3])
volts.extend([24, 21, 22, 24])
rpm.extend([1800, 1700, None, 1600])
bounds = trigger.poll(amps)
assert bounds == (0, 4) and trigger.index == 1
release = 3
print((release - trigger.index) * 1000 / 4, "ms")
page = scope_html(amps, volts, rpm, rate=4, bounds=bounds,
                  markers=[(1, "Load"), (release, "Release")],
                  tooltip=Tooltip("Motor", padding=12))
Path("motor.html").write_text(page, encoding="utf-8")
```

Saída esperada de `500.0 ms`. Copie motor.html para outro PC e abra sem internet em um navegador com JavaScript. A lacuna no índice 2 representa ausência de leitura. Zero indicaria eixo parado.

## Simulação completa do repositório

Extraia [v3.6.1](https://github.com/Romero-Softwares/pymtiger/archive/refs/tags/v3.6.1.zip). Na raiz, use `python -m exemplos.graficos.exemplo_motor --html` para gerar saidas/motor.html sem tela ou `python -m exemplos.graficos.exemplo_motor` para abrir a janela no Windows ou Linux com X11 ou XWayland. Se faltar exemplos, confira a pasta atual e o [código da versão](https://github.com/Romero-Softwares/pymtiger/blob/v3.6.1/exemplos/graficos/exemplo_motor.py).

A 1 kHz há 4.001 posições por canal de 0 a 4 s. Na amostra 1.500, confira 12 A × 21 V = 252 W. Compare 1,5 s e 2,0 s. Entre 2.700 e 2.799 inclusive, só a rotação falha. Pressione Home antes de exportar o CSV completo e confira 100 células vazias. No segundo PC, recarregue a captura antes de importar o JSON da vista.

## Aplicativo para PC

Execute `python -S -m exemplos.graficos.exemplo_motor` na raiz do projeto. O exemplo usa `DesktopScope(*canais, rate=1000).run()` em uma
janela nativa da PyMTiger com barra de título própria. A opção `--html` continua disponível para exportação.

Passe o mouse para ler os canais. Use as setas para avançar amostra por
amostra. Clique em **Carga**, pressione **A**, clique em **Alívio** e
pressione **B**. Confira Δt de 500 ms e use **Ver A–B** para ampliar o
intervalo. As linhas podem ser arrastadas. **Falha E-01** mostra a lacuna
de 100 amostras da rotação.

Arraste ou gire a roda para ampliar o tempo. Segure Alt ao arrastar para
selecionar um retângulo ou ao girar a roda para ajustar só a amplitude
do canal. Shift com arraste desloca o tempo. Home restaura os eixos.
Ctrl+Z e Ctrl+Y percorrem as vistas. Use M para anotar e CSV para exportar
o trecho visível. **Salvar vista** grava escalas, cursores, posição e notas
em JSON. **Abrir vista** exige a mesma captura carregada.

## Página HTML

Execute `python -S -m exemplos.graficos.exemplo_inspecao` na raiz e abra
`saidas/inspecao.html`. O arquivo é autônomo e inclui as amostras originais
dos dois canais. Cada painel usa a escala do respectivo LivePlot.

Passe o ponteiro para comparar canais. Clique para manter a leitura até
sair do painel e usar os botões. A e B fixam os cursores, M cria uma nota.
Arraste para ampliar ou use Shift ao arrastar para deslocar a janela.
Com Alt pressionado, arraste um retângulo em qualquer direção para ampliar
o intervalo de tempo em todos os canais e a amplitude apenas no painel ativo.
Alt + roda amplia ou reduz a escala vertical em torno do ponteiro. A roda
sozinha ajusta o tempo. Desfazer e Refazer recuperam as duas escalas.
Home restaura a vista inicial. A sessão HTML conserva a escala de cada painel.
O recorte vertical é visual. As estatísticas e o CSV incluem todas as
amostras da janela de tempo, inclusive as que saem da faixa vertical.

Arraste a linha A ou B para reposicioná-la. Solte para atualizar as medidas.
Se as linhas coincidirem, arraste pela letra A ou B no topo do painel.
O CSV cobre a janela visível. Salvar sessão HTML preserva toda a captura,
a janela atual, os cursores, o estilo da dica e as notas. O arquivo inclui
dados fora do zoom. Confira o conteúdo antes de compartilhá-lo.

## Detalhes por amostra

Use índices absolutos dentro da captura, inclusive nas lacunas.

```python
html = scope_html(tensao, corrente, bounds=(500, 700), rate=10000,
                  details={510: {"Sensor": "I-02", "Qualidade": "Sem leitura"},
                           525: {"Sensor": "I-02", "Qualidade": "Normal"}})
```

Cada campo aceita texto, número finito, booleano ou None. Para identificadores
longos ou com zeros à esquerda, use texto. Os campos aparecem na dica e
abaixo dos gráficos. O CSV reserva uma coluna por campo da captura e deixa
as células sem valor vazias. A sessão HTML preserva todos os detalhes.

Use Shift + ← ou Shift + → para avançar ou voltar uma amostra, inclusive
quando vários pontos ocupam o mesmo pixel. Ao cruzar a borda, a janela
acompanha a leitura. Pressione A ou B para fixar o ponto escolhido.

O intervalo entre cursores inclui ambas as pontas nas estatísticas.
As lacunas ficam fora da média e do RMS. A diferença é B menos A.
O inverso da duração só equivale à frequência do sinal se o intervalo
representar um período completo. O tempo é o índice absoluto dividido
pela taxa em amostras por segundo.

## Integração com aquisição

Use `ScopeTrigger(5, before=200, after=600, edge="rising", hysteresis=0.25)`.
Em subida, uma leitura de até 4,75 arma o disparo e uma leitura de pelo
menos 5 o aciona. Em descida (`falling`) o sentido se inverte. Uma lacuna
desarma a detecção. Chame `poll(canal)` após cada lote sincronizado.
O retorno é None até a captura ficar completa. Passe o par de índices
retornado a `scope_html(*canais, bounds=intervalo)`. O fim é exclusivo.
Sem bounds, a captura usa a interseção das vistas atuais.

Dimensione os buffers para o intervalo e a demora entre consultas.
Se o histórico necessário expirar, poll lança BufferError. Use
`reset(canal)` para aguardar outro evento ou `reset()` para reexaminar
o histórico retido. Sincronize a cópia com o produtor se houver gravações
concorrentes. A página é uma captura estática e pode ser inspecionada
enquanto a aquisição segue no aplicativo.

## Verificação

Execute `python -S -m unittest discover -s tests -p "test_scope*.py"`.
O teste de interação usa Node quando disponível. Para conferir a exportação,
execute `python -S -m exemplos.graficos.exemplo_motor --html` e abra
`saidas/motor.html` no navegador.
