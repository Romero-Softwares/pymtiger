# PyMTiger 0.5.0.dev1

Biblioteca gráfica para aplicações, cenas 3D e supervisão industrial em Python 3.10+, sem dependências obrigatórias. Os componentes registram operações de desenho em Python. O renderizador padrão gera SVG. A visualização interativa usa o navegador local, sem JavaScript. [Roteiro de desenvolvimento](ROTEIRO.md).

## Telas e modelos 3D

Execute `python exemplo_orbita.py` para comparar dois períodos simulados.
Alterne **Período** para atualizar anéis, barras e saldo. Em **Página**,
abra **Arcos** para comparar os percentuais do anel externo ao interno
(Projetos, Mídia e Backups) ou **Volumes** para consultar os valores em GB.
Em **Torres**, a altura dos prismas representa o uso de cada volume.
As placas superiores marcam 100 GB. O espaço até a placa indica a capacidade livre.
**Perspectiva**, **Malha** e **Girar 30°** afetam as três vistas 3D.

Use `scene.add(Mesh.box(), color="#75baff", wire_color="#75baff")` para manter a cor da legenda no modo Malha. Sem `wire_color`, as arestas usam a cor de destaque do tema.
**Retrato** alterna a tela lógica entre 1000 × 560 e 480 × 920.

Uma única malha pode servir a vários modelos com dimensões independentes.
Use três fatores positivos e finitos em X, Y e Z. A escala local é aplicada
antes da rotação e da translação, sem modificar os vértices originais.

```python
from pymtiger import Mesh, Scene3D

cena = Scene3D("Comparação")
bloco = Mesh.box()
cena.add(bloco, position=(-1, .5, 0))
barra = cena.add(bloco, position=(1, 1, 0), scale=(1, 2, 1))
barra.scale = (1, 3, 1)
barra.position = (1, 1.5, 0)  # mantém a base em Y = 0
```

- `AdaptiveRow(cena, resumo, breakpoint=640, weights=(3, 2))` empilha os
  componentes abaixo de 640 unidades de largura disponível. Use
  `stacked_weights` para definir as proporções verticais. A decisão usa
  a largura do componente no desenho, independente do zoom do navegador.
- `Mesh.extrude([(0, 0), (2, 0), (1, 1)], depth=2)` cria um prisma
  triangular fechado de Z = −1 a +1. Forneça os pontos do contorno em XY
  em qualquer sentido, sem repetir o primeiro. O polígono deve ser
  estritamente convexo e a profundidade positiva.

- `Progress("Envio", lambda: enviados / total)` aceita uma fração entre 0 e 1
  ou uma função sem argumentos, avaliada a cada desenho. Reserve 140 × 64 ou mais.
- `Mesh.sector(inner=.55, outer=1, height=.25, start=0, sweep=90, segments=36)`
  cria uma fatia de anel sólida em XZ. Os ângulos em graus avançam de +X para +Z.
  Use `0 < inner < outer`, altura positiva, abertura até 360° e ao menos três segmentos.
  Para desenhar um quarto de anel, use `cena.add(Mesh.sector(sweep=90), color="#61eddb")`.
  Em `python exemplo_orbita.py`, avance até **Distribuição** e alterne o período.
  Cada fatia representa a participação no total usado. Três espaços de 3° separam as fatias.
- `Mesh.torus(radius=1, tube=.2, segments=36, sides=12)` cria um anel em XZ.
  O raio do tubo deve ser positivo e menor que o raio central.
  Use `Mesh.torus(1, .12, sweep=270)` para um indicador de 75% com pontas
  fechadas. A abertura em graus vai de +X para +Z e aceita 0 < sweep ≤ 360.
  Para representar 0%, omita o arco.
- `Scene3D(distance=6)` posiciona a câmera em Z positivo após a rotação da cena.
  Todos os vértices devem ficar à frente da câmera. Aumente a distância se
  necessário. Use `scene.distance = None` para voltar à projeção ortográfica.
  As duas projeções ajustam a escala ao painel.

Execute `python exemplo_xadrez.py` para alternar entre três vistas do peão, da torre e da dama. O botão **Malha** exibe as arestas. O exemplo usa `Grid(*componentes, columns=3, gap=16)` para distribuir colunas de igual largura, mantendo vazias as células restantes na última linha.

```python
from pymtiger import Grid, Mesh, Scene3D, Screen

vaso = Scene3D("Vaso")
vaso.add(Mesh.lathe([(.45, 0), (.7, .6), (.25, 1.4), (.35, 1.6)], segments=32))
bola = Scene3D("Esfera")
bola.add(Mesh.sphere(radius=1, segments=24, rings=12), color="#75baff")
Screen("Catálogo", Grid(vaso, bola)).run()
```

`Mesh.lathe` gira o perfil ao redor de Y e fecha as bases. Informe pares (raio, altura) com alturas estritamente crescentes. O raio pode ser zero nas pontas, com ao menos um raio positivo no perfil. Use no mínimo três segmentos por volta e, na esfera, duas faixas entre os polos.

Execute `python exemplo_studio.py` para configurar um controlador MIDI virtual, separar as peças e consultar a composição. Use `--backend qt` com o extra Qt instalado ou `--backend x11` no Linux com X11.

```python
from pymtiger import Card, Mesh, Row, Scene3D, Screen, Table

scene = Scene3D("Prévia")
item = scene.add(Mesh.box(2, 1, 1), color="#60bcff")
app = Screen("Catálogo", {
    "Produto": Row(scene, Card("Série", "Atlas", "Em estoque"), weights=(2, 1)),
    "Estoque": Table(("Produto", "Saldo"), [("Atlas", 12)]),
})

def girar():
    scene.yaw = (scene.yaw + 30) % 360

app.button("Girar", girar)
app.run()
```

`Row` e `Column` dividem o espaço por pesos e aceitam `gap`. As dimensões lógicas de `Screen` são fixas e a tela escala em conjunto. Reserve 360 × 250 por instrumento legado. Cartões aceitam funções sem argumentos em cada campo e tabelas aceitam uma função para obter as linhas a cada desenho. A tabela deve caber inteira. As ações são compartilhadas entre páginas.

`Scene3D` também cabe em um `Dashboard`. Use `Mesh.cylinder(radius, height, segments)` ou `Mesh(vertices, faces)` com índices a partir de zero e faces planas em sentido anti-horário vistas de fora. O eixo Y aponta para cima. Altere `item.position`, `item.color` ou `item.rotation` (x, y, z em graus, aplicados em Y, X e Z). A projeção ortográfica ajusta o enquadramento automaticamente. O modo `wireframe` mostra as arestas das faces voltadas à câmera.

O cálculo em Python usa iluminação por face e ordenação pela profundidade média. Malhas que se cruzam ou faces extensas podem aparecer na ordem errada. Prefira modelos pequenos. Superfícies personalizadas de `Drawing.replay` precisam implementar `polygon(points, fill, stroke)` para cenas 3D.

![Amostra vetorial do painel](preview.svg)

## Instalação e uso

Execute `python exemplo_processos.py` para simular abastecimento e transporte. No Windows, instale `python -m pip install ".[qt]"` e execute `python exemplo_processos.py --backend qt`. No Linux com X11, use `python3 exemplo_processos.py --backend x11`. A API da versão 0.2 continua disponível. O módulo opcional `pymtiger.qt` requer PySide6.

### Componentes e telemetria

```python
from time import time
from pymtiger import Dashboard, Equipment, Inbox, Sample, Telemetry, Tank, Trend

level = Telemetry("Reservatório", "%", 0, 100, warning=75, alarm=90, ttl=5, hysteresis=3)
queue = Inbox(level, capacity=128)
board = Dashboard("Água")
pump = Equipment("B01", "pump")
board.group("Entrada", pump, Tank(level), Trend(level))
board.selector("Bomba", pump.modes, lambda mode: setattr(pump, "mode", mode))
board.button("Reconhecer", level.acknowledge)
queue.put(Sample(time(), 92, "simulador"))
queue.drain()
board.run(queue.drain)
```

- Cada grupo começa em nova linha. Use `pump`, `valve`, `motor` ou `pipe`. O seletor percorre opções no navegador e X11. No Qt usa lista suspensa. Registre as ações antes de abrir a janela. Em aplicações Qt existentes, incorpore `pymtiger.qt.Window(board, tick)`. O exemplo permite editar a cor de destaque em memória.
- Use uma fila por sinal. Produtores chamam `put`. A interface chama `drain` periodicamente mesmo sem dados. A fila descarta a chegada mais antiga quando cheia e contabiliza em `dropped`. Sem fila, chame `expire()` em cada ciclo. O navegador só executa o ciclo durante consultas.
- Horários Unix em segundos devem crescer por sinal. Amostras futuras, duplicadas ou anteriores são recusadas. Qualidade `bad`, `uncertain`, valor ausente ou idade maior ou igual a `ttl` geram lacuna. A qualidade padrão é `good`. Consulte `latest` para metadados e `value` para a leitura válida. O gráfico espaça pontos por amostra.
- O alarme de 90 com histerese 3 permanece até cair abaixo de 87 dentro da escala. Reconhecer mantém o alarme ativo. A mudança de estado limpa o reconhecimento. O registro `events` é limitado por `capacity` e fica em memória. O exemplo simula dados e modos de forma independente.

Na raiz, execute `python -m pip install .`. O pacote funciona sem o arquivo app.py.

```python
from pymtiger import DARK, Dashboard, Gauge, Signal, Trend

rpm = Signal("Motor M01", "rpm", 0, 3000, warning=2400, alarm=2800)
for valor in (1200, 1500, 1800, None, 2200, 2650):
    rpm.push(valor)

painel = Dashboard("Linha 01", Gauge(rpm, icon="motor"), Trend(rpm),
                   theme=DARK.customize(accent="#00E5FF"))
painel.save("motor.svg")
```

Cada chamada a `painel.svg()` lê o estado atual. Use `None` para abrir uma lacuna no histórico. Os limites superiores incluem o valor indicado. A escala visual é limitada, mas a leitura fora da escala continua identificada.

## Ações em Python

Continue o exemplo para simular uma mudança de velocidade.

```python
painel.button("Simular alarme", lambda: rpm.push(2900))
painel.button("Restaurar", lambda: rpm.push(1500))
painel.run()
```

Execute `python app.py` para seis instrumentos com carga ajustável. Pare com Ctrl+C. A página solicita atualização a cada segundo e `run(tick)` chama a função durante as consultas. Sem página aberta não há aquisição contínua. O servidor escuta apenas em loopback. Use somente com dados simulados e callbacks confiáveis.

## Controle liga/desliga (0.3 em desenvolvimento)

Execute `python exemplo_controles.py` ou, no Linux, `python3 exemplo_controles.py --backend x11`. Desligar o simulador congela o histórico e mantém a última leitura visível. Ao religar, a sequência continua da próxima amostra.

```python
from pymtiger import Dashboard

painel = Dashboard("Controles")
controle = painel.toggle("Simulador", print, checked=True)
controle.set_checked(False)  # imprime False
painel.run()
```

`painel.toggle` retorna um `Toggle`. Consulte `controle.checked` para ler o estado. O callback opcional recebe um booleano apenas quando o estado muda, inclusive por `set_checked`. A criação não dispara o callback. Use nomes únicos para ações no mesmo painel. A exportação SVG inclui apenas os instrumentos e o cabeçalho.

## Janela Linux experimental (0.3 em desenvolvimento)

Execute `python3 exemplo_solar.py --backend x11` em uma sessão Linux com X11 ou XWayland e DISPLAY configurado. No código, use `painel.run(backend="x11")` ou `painel.run(atualizar, backend="x11")`. O padrão continua sendo o navegador.

A janela usa libX11, Cairo com suporte Xlib, GObject e librsvg 2.46+ pelo ctypes. No Ubuntu, os pacotes são `libx11-6 libcairo2 librsvg2-2` (GObject faz parte de GLib). Não usa servidor HTTP. O painel é dimensionado proporcionalmente e centralizado. As ações aparecem abaixo dos instrumentos.

- Tab e Shift+Tab percorrem os botões. Enter e Espaço ativam o foco.
- Pressione e solte o botão esquerdo sobre a mesma ação para ativá-la. Esc fecha a janela.
- O callback periódico roda a cada segundo na thread da janela. Mantenha as operações curtas.
- Ainda não há integração com leitores de tela ou suporte direto ao protocolo Wayland.

## Extensões e migração

Em 0.2, substitua o argumento de janela e o posicionamento manual por `Dashboard("Processo", Gauge(sinal), Tank(nivel), columns=2)`. O tema pertence ao painel. Use DARK, LIGHT ou VIOLET. Para novos ícones, registre uma lista de linhas com pares x,y em uma grade de 20 unidades, por exemplo `ICONS["cruz"] = [(2,10,18,10), (10,2,10,18)]`.

### Lista de desenho em desenvolvimento para 0.3

Execute `python exemplo_solar.py` para explorar o instrumento Bateria e simular sol, nuvens, noite e perda de sinal. O exemplo usa a API abaixo.

```python
from pymtiger import Instrument

class Indicador(Instrument):
    def draw(self, parts, theme, color, reading, key):
        parts.rect(20, 70, 320, 100, theme.background, 8)
        parts.text(180, 130, reading, color, 32, "middle")
```

Cada instrumento ocupa 360 × 250 unidades. Reserve a região de x=16 a 344 e y=48 a 234 para o conteúdo. Use `parts.segment(x1, y1, x2, y2, cor)` para uma reta e `parts.line([(x1, y1), (x2, y2)], cor)` para uma sequência de pontos.

`painel.drawing()` captura o quadro atual com largura, altura e comandos. Para implementar outra saída, use `quadro.replay(destino)`. O destino recebe chamadas de desenho na ordem de composição. Os métodos `push(x, y)` e `pop()` deslocam e restauram a origem. Consulte as assinaturas em [svg.py](pymtiger/svg.py). Extensões antigas que usam `parts.append(svg)` ou `parts.extend(fragmentos)` exigem suporte a `raw_svg`. Use somente fragmentos confiáveis.

## Expiração e carga de telemetria

Chame `Inbox.drain()` a cada atualização, mesmo com a fila vazia. Se usar
`Telemetry` diretamente, chame `expire()` no ciclo do painel. Ao atingir o
prazo `ttl`, `acknowledge()` também expira a leitura, registra uma única
transição para **Sem dados** e retorna `False`. Um novo alarme após a
reconexão exige novo reconhecimento.

Use `fila.stats()` para obter um `InboxStats` imutável. Os campos
`pending` e `in_flight` contam itens aguardando e itens do lote em curso.
`peak_pending` registra a ocupação máxima. Os totais acumulados distinguem
`accepted` (inclui leituras registradas como sem dados), `rejected` (horário
futuro, repetido ou fora de ordem) e `dropped` (fila cheia ou parte não
processada de um lote interrompido por exceção). A exceção é propagada.
Use um único consumidor por sinal.

Na raiz do projeto, execute `python -m tools.carga_telemetria --segundos 30`
para uma verificação curta ou use `--segundos 3600` para uma hora.
O ensaio simula 100 sinais a 10 Hz na mesma thread. O JSON informa o tempo
de criação, enfileiramento e consumo de cada lote em média e no pico.
O processo retorna código 1 se faltar uma amostra ou se algum lote terminar
depois do prazo de 100 ms em relação ao cronograma. Os bytes medidos por
`tracemalloc` cobrem alocações Python após criar as filas em execução isolada.
Acrescente `--instrumentos 12` para gerar um SVG com 12 componentes
`Metric` por lote. A média e o pico do SVG são detalhados separadamente
e estão incluídos no tempo do lote. Aceita de 0 (padrão) a 100 instrumentos.
O ensaio exclui pintura em tela, rede e aquisição concorrente.

O fluxo `Testes PyMTiger` em GitHub Actions prevê Python 3.10 e 3.13,
com X11 via Xvfb no Linux e Qt fora da tela no Windows. O acionamento
manual também executa uma hora de carga com 12 instrumentos no Windows.

## Validação

Execute `python exemplo_motor.py` para testar a biblioteca isoladamente, sem recarga automática. Selecione **Atenção**, **Alarme**, **Perder sinal** e **Carga normal**. Confira o estado no cabeçalho e no medidor. A perda de sinal abre uma lacuna na curva. Encerre com Ctrl+C.

`python -m unittest discover -s tests -v` funciona sem monitor. Para incluir a janela real no Linux, use `PYMTIGER_TEST_X11=1 python3 -m unittest discover -s tests -v`. O teste envia eventos apenas à janela criada pelo exemplo e fecha com Esc. Os exemplos usam dados simulados.
