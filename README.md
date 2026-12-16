# PyMTiger 0.5.0b1

PyMTiger é uma biblioteca livre da **MTD Softwares**, distribuída sob a [licença MIT](LICENSE).

Crie interfaces para Windows, Linux e navegador local com controles desenhados
pela PyMTiger. A biblioteca também inclui gráficos vetoriais, cenas 3D e painéis
de telemetria. Requer Python 3.10 ou superior. A API ainda pode mudar durante o beta.

![Controlador MIDI Pulse 16 modelado em 3D na PyMTiger](https://raw.githubusercontent.com/Romero-Softwares/pymtiger/main/docs/3d/studio.png)

Execute `python exemplo_studio.py` para girar o controlador, separar as peças e trocar a paleta. Veja também os [exemplos de xadrez e armazenamento](#telas-e-modelos-3d).

## Instalação e primeiro aplicativo

Após a publicação no PyPI, instale esta versão com

```console
python -m pip install pymtiger==0.5.0b1
```

Para testar antes da publicação, use `python -m pip install .` na raiz do
[repositório](https://github.com/Romero-Softwares/pymtiger), onde ficam os exemplos.
Salve o código abaixo em `ola.py` e execute `python ola.py`.

```python
from pymtiger.ui import Action, App, Field, Page

def saudar(estado, campos):
    return f"Olá, {campos['nome']}!"

app = App("Boas-vindas", Page("Início",
    fields=(Field("nome", "Nome", required=True),),
    actions=(Action("Saudar", saudar),),
))

if __name__ == "__main__":
    app.run("web")
```

Abra http://127.0.0.1:8000/, digite seu nome e clique em **Saudar**.
Encerre com Ctrl+C. Use `app.run("desktop")` para abrir uma janela local.
No Linux com X11, instale as bibliotecas do sistema X11, Cairo e librsvg.
Wayland direto e acessibilidade ainda são experimentais.

## Ícones vetoriais próprios

Execute `python exemplo_universal.py` no desktop ou acrescente `--web`.

Use `App("Agenda", Page("Fila", icon="list"), Page("Feitas", icon="check"), sidebar=True)`
para ativar o cabeçalho interno e a navegação lateral. Abaixo de 720 px, o botão de menu abre a lista de páginas
(na web, em navegadores com suporte a popover). No desktop, o menu também aparece
quando as páginas não cabem na altura disponível. Use Tab e Enter para abrir,
setas para navegar e Esc para fechar. Sem `sidebar=True`, o layout anterior é mantido.

No Windows, `sidebar=True` integra os botões de minimizar, maximizar ou restaurar
e fechar ao cabeçalho desenhado pela PyMTiger. Arraste o título para mover a
janela ou dê um clique duplo para maximizar ou restaurar. As bordas permitem
redimensionar. Use `custom_titlebar=False` para manter a moldura do sistema.
No X11 e na web, os controles externos continuam a cargo do ambiente.
Use `Action("Salvar", salvar, icon="save")` em botões e
`Page("Início", icon="home")` na navegação entre páginas.
Os símbolos acompanham a cor do texto. No desktop, botões com menos de
72 unidades de largura exibem apenas o rótulo.

Em um `Drawing`, use `painel.icon(12, 8, "search", "#3584e4", size=24)`.
As coordenadas indicam o canto superior esquerdo e o tamanho padrão é 20.
Consulte `pymtiger.icons.ICON_NAMES` para listar os símbolos disponíveis.

## Ícone da janela e diálogos

Use `App("Agenda", Page("Fila"), icon="list")` para escolher o símbolo da janela
no Windows e no X11, do cabeçalho e do favicon na web. O padrão é `"app"`.

Retorne um diálogo na função de uma ação. Exemplo de confirmação em duas etapas

```python
from pymtiger.ui import Action, App, Dialog, MessageBox, Page

def limpar(estado, valores):
    estado["fila"].clear()
    return MessageBox("Fila", "Todos os itens foram removidos.", "success")

def perguntar(estado, valores):
    return Dialog("Limpar fila?", "Remover todos os itens?",
                  ("Cancelar", "Limpar"), on_confirm=limpar)

app = App("Agenda", Page("Fila", actions=(Action("Limpar", perguntar),)),
          initial={"fila": ["Reunião"]}, sidebar=True, icon="list")
```

O primeiro botão cancela e preserva o formulário. O segundo confirma as mudanças
pendentes no estado. Faça operações externas apenas em `on_confirm`.
No desktop, use Tab ou setas laterais para selecionar, Enter para acionar
e Esc para cancelar. Role mensagens longas com a roda ou as setas verticais.
`MessageBox` exibe OK após a ação e aceita `info`, `warning`, `error` e `success`.

## Escala de tela no Windows

O backend Win32 de `pymtiger.ui` ajusta automaticamente o desenho e o mouse
à escala do monitor quando o Windows oferece DPI por monitor. Os layouts
continuam em unidades de 96 DPI. Por exemplo, um botão com largura 100 ocupa
150 pixels a 150%. Não multiplique as medidas do layout pela escala.
Em sistemas sem essas APIs, a escala fica a cargo do Windows.

## Layouts, temas e eventos

Execute `python exemplo_layout.py` para abrir o monitor de 100 mil estações
ou `python exemplo_layout.py web` para servir em http://127.0.0.1:8000/.

```python
from pymtiger.ui import Action, App, Column, DARK, Field, Label, Page, Row

nome = Field("nome", "Nome", required=True)

def salvar(estado, dados):
    estado.update(dados)
    return "Salvo"

pagina = Page("Cadastro", layout=Column(
    Label(lambda estado: estado.get("nome", "Novo cadastro")),
    Row(nome, Field("cidade", "Cidade"), min_width=180),
    Action("Salvar", salvar),
))
app = App("Contatos", pagina, theme=DARK)
```

Use `app.run()` ou `app.run("web")`. Combine `Row`, `Column` e
`Grid((a, b, c), columns=2, gap=12, min_width=160)`. A largura disponível
determina a quebra das linhas. Declare os campos e ações dentro de
`layout` ou mantenha os argumentos tradicionais da página. Use
`Theme(accent="#245ca8")` para personalizar a paleta clara.

O argumento `setup` de App recebe cada sessão recém-criada.
`sessao.on(widget, evento, callback)` devolve uma função para cancelar a inscrição.
O callback recebe sessão, componente e valor. Nos dois destinos, ações emitem
`submit` após sucesso e páginas emitem `select`. No desktop também há
`enter`, `leave`, `press`, `release`, `focus`, `blur` e `change`.

Para tabelas grandes, retorne uma sequência com acesso por índice e tamanho
em tempo constante. O desktop consulta apenas as linhas visíveis e reutiliza
seu desenho durante interações. Iteradores simples são materializados no desktop.
Na web, `DataTable(..., page_size=100)` define o tamanho da página. Mantenha
grandes bases fora do estado da sessão, que é copiado a cada ação para permitir
desfazer alterações em caso de erro de validação.

## Aplicações para PC e web local

Com Python 3.10 ou superior, execute na raiz do repositório

```sh
python -m pip install .
python exemplo_universal.py
python exemplo_universal.py --web --port 8000
```

O primeiro modo usa controles desenhados pela PyMTiger com `Drawing`.
No Windows a janela usa Win32 e GDI. No Linux requer X11, Cairo e librsvg
2.46 ou superior. Use Tab e Shift+Tab para navegar, setas para escolher
opções e Page Up ou Page Down para rolar. A edição de texto é básica,
sem seleção ou área de transferência. No X11 a entrada usa Latin-1.
Em outros sistemas use a versão web. Feche a janela
antes de executar o segundo comando de demonstração no mesmo terminal.

### Mouse e estados dos controles

`Field`, `Action` e `Page` (aba) aceitam `cursor` e `enabled`.
Na agenda, o botão volta a ficar disponível quando há tarefas na fila.

```python
from exemplo_universal import app

sessao = app.session()
botao = sessao.page.actions[1]
sessao.set_cursor(botao, "wait")
sessao.set_enabled(botao, False)
assert not sessao.is_enabled(botao)
assert sessao.cursor_for(botao) == "not-allowed"
sessao.set_enabled(botao, None)
sessao.set_cursor(botao, None)
```

Os métodos afetam apenas essa sessão. `None` restaura a configuração original.
Como `app.run()` cria sua própria sessão, use uma regra como
`enabled=lambda estado: bool(estado["tarefas"])` na declaração do botão
para acompanhar mudanças de estado. Campos desabilitados mantêm o valor anterior.

Os cursores são `auto`, `default`, `pointer`, `text`, `wait`, `crosshair` e
`not-allowed`. O modo automático usa texto nos campos de edição e mão nos
demais controles. No desktop, `Window` expõe `mouse_position`, `mouse_cursor`,
`hover`, `pressed` e `focus`. Soltar fora do botão cancela o clique.
No modo web, abra http://127.0.0.1:8000/ e encerre o servidor com Ctrl+C.
Na agenda, cadastre uma tarefa, conclua a primeira da fila e consulte o histórico.

Exemplo mínimo para um arquivo Python instalado com a biblioteca

```python
from pymtiger.ui import App, Page, Field, Action, DataTable

def cadastrar(estado, campos):
    estado["clientes"].append((campos["nome"], campos["cidade"]))
    return "Cadastro salvo na sessão."

app = App("Contatos", Page("Clientes",
    fields=(Field("nome", "Nome", required=True), Field("cidade", "Cidade")),
    actions=(Action("Cadastrar", cadastrar),),
    table=DataTable(("Nome", "Cidade"), lambda estado: estado["clientes"]),
), initial={"clientes": []})

if __name__ == "__main__":
    app.run("desktop")  # ou app.run("web")
```

Cada janela ou sessão do navegador recebe uma cópia independente de `initial`.
Use dados que aceitem `deepcopy`. As páginas compartilham esse estado.
Use `options=("A", "B")` para listas e `checkbox=True` para booleanos.
Uma ação recebe o estado e os campos da página. Se lançar `ValueError`,
a interface exibe a mensagem, preserva os campos e descarta as mudanças
no estado. Efeitos externos da função não são revertidos. Uma ação bem-sucedida
ou a troca de página restaura os valores iniciais dos campos.

O servidor de desenvolvimento usa formulários HTML e cookies, sem JavaScript.
`app.wsgi()` cria o aplicativo WSGI. As sessões em memória expiram após
uma hora de inatividade, com limite de 256 por processo. Reiniciar perde os
dados. Abas do mesmo navegador compartilham a sessão. Esta prévia é para
uso local, sem autenticação ou armazenamento permanente.

## Motor vetorial

Biblioteca gráfica para aplicações, cenas 3D e supervisão industrial em Python 3.10+, sem dependências obrigatórias. Os componentes registram operações de desenho em Python. O renderizador padrão gera SVG. A visualização interativa usa o navegador local, sem JavaScript. [Roteiro de desenvolvimento](ROTEIRO.md).

## Telas e modelos 3D

### Coleção de xadrez

![Peão, torre e dama em 3D na vista de perfil](https://raw.githubusercontent.com/Romero-Softwares/pymtiger/main/docs/3d/xadrez.png)

Execute `python exemplo_xadrez.py` para comparar as peças de perfil, de cima ou em vista elevada. Ative **Malha** para ver as arestas de cada modelo.

### Órbita

![Três anéis em 3D mostram a ocupação dos volumes Projetos, Mídia e Backups](https://raw.githubusercontent.com/Romero-Softwares/pymtiger/main/docs/3d/orbita.png)

Execute `python exemplo_orbita.py` para comparar dois períodos simulados.
Alterne **Período** para atualizar anéis, barras e saldo. Em **Página**,
abra **Arcos** para comparar os percentuais do anel externo ao interno
(Projetos, Mídia e Backups) ou **Volumes** para consultar os valores em GB.
Em **Torres**, a altura dos prismas representa o uso de cada volume.
As placas superiores marcam 100 GB. O espaço até a placa indica a capacidade livre.
**Perspectiva**, **Malha** e **Girar 30°** afetam as três vistas 3D.

Use `scene.add(Mesh.box(), color="#75baff", wire_color="#75baff")` para manter a cor da legenda no modo Malha. Sem `wire_color`, as arestas usam a cor de destaque do tema.
**Retrato** alterna a tela lógica entre 1000 × 560 e 480 × 920.

### Escala e projeção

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

![Amostra do painel](https://raw.githubusercontent.com/Romero-Softwares/pymtiger/main/preview.png)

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
- O painel solar usa X11. Para aplicações de formulário com `App`, consulte a opção Wayland abaixo.

### Galeria no desktop

Use `python exemplo_galeria.py` ou acrescente `--pixel` para experimentar a fonte própria. Com
`App(..., pixel_font=True)` ou `Drawing(320, 200, pixel_font=True)`, a PyMTiger mede e desenha
glifos proporcionais em matriz base 5×7 como retângulos. A fonte usa maiúsculas, minúsculas,
normalização Unicode NFC, números, acentos do português, setas horizontais, símbolos monetários e
pontuação básica. Caracteres ausentes aparecem como interrogação. O padrão usa fontes do sistema.

No Linux, `python3 exemplo_galeria.py --wayland` ou `app.run("wayland")` solicita Wayland via SDL2.
Em Ubuntu use os pacotes `libsdl2-2.0-0`, `libcairo2`, `librsvg2-2` e um plugin de decoração libdecor
quando o compositor não fornecer bordas. Sem decoração, use Alt+F4 para fechar. O modo desktop
seleciona Wayland automaticamente apenas com WAYLAND_DISPLAY definido e DISPLAY ausente.
O desenho usa Cairo/librsvg e a apresentação da textura tenta aceleração com fallback por software.
Para testar em sessão gráfica use `PYMTIGER_TEST_WAYLAND=1 python3 -m unittest discover -s tests -p test_wayland.py -v`.

### Opções experimentais do desktop

- `python3 exemplo_galeria.py --wayland-direct --pixel` abre a galeria via socket Wayland, xdg-shell e wl_shm. Também disponível em `app.run("wayland-direct")`. Requer Linux, libxkbcommon, Cairo e librsvg. Dispensa SDL2. A área de transferência é interna, sem IME, repetição de teclas ou negociação de escala fracionária. Use `sidebar=True` para exibir os botões de janela.
- `PYMTIGER_GPU_FRAME=1` ativa OpenCL com `pixel_font=True` em Win32 e nos dois caminhos Wayland. A GPU recebe retângulos, glifos, elipses, polígonos, traços, curvas subdivididas, transparências, sombras e degradês. As sombras usam aproximação por distância. Quadros com SVG bruto ou fonte do sistema seguem o renderizador padrão. X11 mantém Cairo. Se o driver falhar, o desenho continua em CPU.
- `PYMTIGER_UIA=1` expõe a árvore experimental do Windows com nome, função, limites e foco. Os anúncios de foco independem dessa opção. `PYMTIGER_ATSPI=1` registra a árvore Linux via D-Bus e emite eventos de foco e marcação. Requer sessão AT-SPI ativa, python3-dbus e python3-gi. As árvores omitem o conteúdo dos campos de texto e ainda não implementam todos os padrões de ação e edição dos leitores de tela.
- `page_ms=160` em `App` define a duração da entrada da página em milissegundos. Use zero para desativar. No Windows a preferência do sistema por menos movimento também é respeitada.
- A fonte inclui formas gregas, cirílicas e símbolos matemáticos. O editor agrupa acentos, bandeiras, modificadores de pele e sequências emoji com ZWJ. Um grupo editável pode não ter glifo próprio. O indicador ‹ marca o início oculto da linha.
- `Tabs("tema", "Tema", ("Dia", "Noite"), content={"Dia": Field("nome", "Nome"), "Noite": "Fundo escuro"})` aceita texto, campo ou sequência de campos por aba. Use chaves únicas na página. Os valores permanecem ao alternar. O envio inclui todas as abas e exige preenchimento somente na ativa. Abas aninhadas não são aceitas.
- No desktop, use + e − na árvore ou setas esquerda e direita para recolher e expandir ramos.
- `FilePicker("doc", "Documento", "dados", recursive=True)` cria um catálogo inicial. No desktop abra o seletor, use as setas e Enter ou clique em uma pasta. Escolha `../` para voltar. Na web os caminhos continuam em lista plana.
- `ImageView` lê PPM P3 e PNG RGB/RGBA de 8 bits sem entrelaçamento, até 4 milhões de pixels e 32 MiB. A transparência é composta sobre branco.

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

## Transições e repintura

Use `App("Painel", Page("Início"), hover_ms=160)` para ajustar a duração
da transição ao passar o ponteiro. O padrão é 120 ms e zero desativa
a animação. A opção `hover_curve` aceita `linear`, `ease-in`, `ease-out`
(padrão) e `ease-in-out`. Windows e Linux X11 interpolam as cores dos
controles e a posição, largura e opacidade da sombra dos botões de ação.
A web usa a curva CSS correspondente na sombra e no contorno. Windows e
web respeitam a preferência por movimento reduzido. No X11, use
`hover_ms=0` para desativar as transições.

Para desenhar um gradiente linear no motor próprio, use

```python
from pymtiger.drawing import Drawing

painel = Drawing(320, 80)
painel.gradient(0, 0, 320, 80, "#1c71d8", "#26a269", horizontal=True)
painel.overlay(12, 12, 296, 56, "#000000", opacity=0.25, radius=10)
```

Em SVG, X11 e nos formulários Windows, `overlay` aplica uma cor sobre
o conteúdo já desenhado. A opacidade varia de 0 (invisível) a 1 (opaco).
O exemplo escurece o gradiente dentro de um retângulo arredondado.

Para projetar uma sombra, desenhe-a antes do painel, com o deslocamento desejado.

```python
painel.shadow(12, 16, 296, 56, opacity=0.18, radius=10, blur=2)
painel.rect(12, 12, 296, 56, "#ffffff", radius=10)
```

Use coordenadas e dimensões inteiras. O parâmetro `blur` é o desvio padrão
gaussiano em pixels lógicos, de 0 a 32. Zero mantém a borda nítida.
Reserve uma margem de três vezes o valor de `blur` em cada lado.
No Windows, o motor calcula e reutiliza a máscara de transparência.
Em SVG e X11, o desenho usa o filtro `feGaussianBlur`.

### Gradientes com transparência

O sentido padrão é de cima para baixo. O desenho usa até 64 faixas opacas
por padrão. Ajuste `steps` de 1 a 256 para controlar a quantidade de
retângulos. Se houver apenas uma faixa, ela recebe a cor inicial.

Use `steps=None` para um gradiente contínuo em SVG e X11 ou uma amostra
por pixel lógico do eixo no Windows. A opacidade varia de 0 a 1.
Se omitir `end_opacity`, toda a área usa `opacity`.

```python
painel.gradient(0, 0, 320, 80, "#1c71d8", "#26a269",
                horizontal=True, steps=None, opacity=1, end_opacity=0)
```

### Efeitos em GPU no Windows (experimental)

Para ativar o cálculo OpenCL das máscaras com `blur >= 8` e dos gradientes
com `steps=None` e eixo de 512 a 8 milhões de pixels lógicos, defina
`$env:PYMTIGER_GPU = "1"` no PowerShell antes de iniciar o aplicativo.
O driver precisa oferecer uma GPU OpenCL. O primeiro efeito elegível pode
demorar enquanto o driver compila o código. Se a inicialização ou o cálculo
falhar, a biblioteca registra um aviso e usa a CPU pelo restante do processo.
O padrão é CPU. Desfoques menores continuam na CPU pelo custo da transferência.
O motor guarda em cache as máscaras e as faixas BGRA pré-multiplicadas.
No Windows, o compositor da PyMTiger mistura sobreposições, sombras e
gradientes suaves diretamente em uma superfície BGRA de 32 bits. Com
`PYMTIGER_GPU=1`, regiões visíveis de pelo menos 4096 pixels físicos usam
OpenCL quando disponível. O recorte mantém a posição original da camada.
No Windows, o rasterizador próprio em CPU desenha retângulos opacos com
bordas internas, cantos suavizados, linhas, polilinhas e segmentos diretamente
em BGRA. O tracejado alterna 5 unidades lógicas de traço e 5 de espaço.
O GDI ainda cuida do texto, da transformação de coordenadas e da cópia
para a janela. O Linux continua usando o caminho SVG/X11.
Para exigir uma GPU real nos testes, defina `$env:PYMTIGER_TEST_GPU = "1"`.

### Formas vetoriais em Drawing

```python
from pymtiger.drawing import Drawing

painel = Drawing(180, 60)
painel.circle(20, 30, 12, "#1c71d8")
painel.ellipse(60, 30, 18, 10, "#26a269")
painel.polygon([(88, 42), (102, 16), (116, 42)], "#f5c211", "#a76c00", 2)
painel.bezier([(128, 38), (140, 4), (156, 56), (172, 22)], "#613583", 2)
```

O círculo e a elipse recebem o centro e os raios em unidades lógicas.
O polígono fecha automaticamente e usa a regra par-ímpar. Use `fill=None`
com `stroke` para desenhar apenas o contorno. A curva recebe três pontos
para Bézier quadrática ou quatro para cúbica, incluindo início e fim.
O Windows rasteriza essas formas em CPU. A saída SVG preserva os vetores.


No Windows, mudanças locais de retângulos, como o destaque de um campo,
usam um bitmap temporário limitado à área invalidada. Alterações de texto,
mudanças na quantidade de comandos e redimensionamentos usam pintura
completa. A lista de desenho ainda é gerada para cada mudança de estado.
Nos formulários X11, o Cairo limita a pintura à região alterada. Antes de
gerar o SVG, o motor descarta retângulos, faixas de gradiente, sobreposições
e sombras fora dessa região, considerando bordas e desfoque. Textos são
preservados. Grupos e fragmentos SVG personalizados mantêm o documento
completo para preservar referências entre elementos. Ao reexibir ou redimensionar
a janela, a pintura é completa. Os painéis da API anterior mantêm o
desenho integral.

## Galeria de controles

Execute `python exemplo_galeria.py` no desktop ou `python exemplo_galeria.py --web`
para usar o navegador local. Em Aparência, escolha o tema e a cor e pressione
Aplicar. O menu Arquivo oferece a mesma ação. Clique com o botão direito para
abrir o menu de contexto. Na web, use Mais opções.

Os controles ficam em `pymtiger.ui` e aceitam `tooltip="Texto de ajuda"`.
Declare os campos em `Page(fields=...)` ou dentro de `Grid`.

| Componente | Comportamento |
| --- | --- |
| Switch | Valor booleano |
| RadioButton, Tabs | Seleção única. Tabs é um seletor segmentado. Use Page para alternar conteúdo |
| TreeView | Caminhos separados por /, com níveis sempre expandidos |
| Slider, ProgressBar | Inteiros com minimum, maximum e step. O formulário entrega strings. ProgressBar é somente leitura |
| DatePicker, Calendar | Data ISO, setas por dia ou semana e botões de mês |
| TextArea | Enter insere linha. A janela exibe até cinco linhas por vez |
| ColorPicker | Paleta configurável com cores hexadecimais |
| FilePicker | Lista os nomes dos arquivos regulares da pasta fornecida na criação. Sem subpastas ou upload. Na web esses nomes ficam visíveis aos clientes |
| ImageView | Miniaturas PPM P3 com até 96 pixels no maior eixo antes da ampliação |
| VectorView | Recebe uma função de desenho com argumentos drawing, x, y, largura e altura |

Use `menus=MenuBar(Arquivo=(salvar,))` e `context=ContextMenu(salvar)` com
objetos Action. A ação pode retornar `Toast("Salvo")` para exibir um aviso
durante três segundos. Esc fecha o menu. As setas percorrem as opções.

No desktop, Shift com setas seleciona texto. Ctrl+A/C/X/V/Z/Y seleciona tudo,
copia, recorta, cola, desfaz e refaz. O Windows integra a área de transferência
do sistema. No X11, a cópia é interna ao processo e a entrada UTF-8 depende do
método de entrada XIM. Arrastar de um campo para outro copia o valor textual
inteiro para o destino editável e permite desfazer.

### Estado e janelas

```python
from pymtiger.ui import Action, App, Page, TextArea, Toast

def salvar(estado, valores):
    estado.update(valores)
    return Toast("Salvo")

pagina = Page("Notas", fields=(TextArea("texto", "Texto", remember=True),),
              actions=(Action("Salvar", salvar),))
app = App("Caderno", pagina, storage="notas.json")
if __name__ == "__main__":
    app.run()
```

O arquivo JSON é opcional. A substituição ocorre após a confirmação da ação.
Com remember=True o campo recupera o valor da chave correspondente no estado.
Use um arquivo por sessão independente. Escritas concorrentes no mesmo arquivo
não são combinadas. Para abrir outra janela, use `outra_app.open_window()`
dentro da proteção de entrada do exemplo. No Windows a janela usa outra thread.
No Linux usa um processo spawn e requer funções e objetos serializáveis.

## Validação

Execute `python exemplo_motor.py` para testar a biblioteca isoladamente, sem recarga automática. Selecione **Atenção**, **Alarme**, **Perder sinal** e **Carga normal**. Confira o estado no cabeçalho e no medidor. A perda de sinal abre uma lacuna na curva. Encerre com Ctrl+C.

`python -m unittest discover -s tests -v` funciona sem monitor. Para incluir a janela real no Linux, use `PYMTIGER_TEST_X11=1 python3 -m unittest discover -s tests -v`. O teste envia eventos apenas à janela criada pelo exemplo e fecha com Esc. Os exemplos usam dados simulados.
