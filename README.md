# PyMTiger

Crie interfaces para Windows, Linux e navegador local com controles desenhados
pela PyMTiger. A biblioteca também inclui gráficos vetoriais, cenas 3D e painéis
de telemetria. Use Python 3.10 ou superior.

## Instalação e primeiro aplicativo

```console
python -m pip install pymtiger==0.5.0b2
```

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

## Exemplos de uso

Os scripts citados a seguir estão no [repositório de exemplos](https://github.com/Romero-Softwares/pymtiger/tree/v0.5.0b2). Baixe o projeto e execute os comandos na pasta que contém os arquivos `exemplo_*.py`.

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

O servidor local usa formulários HTML e cookies, sem JavaScript.
`app.wsgi()` cria o aplicativo WSGI. As sessões em memória expiram após
uma hora de inatividade, com limite de 256 por processo. Reiniciar perde os
dados. Abas do mesmo navegador compartilham a sessão. Esta prévia é para
uso local, sem autenticação ou armazenamento permanente.

## Telas e modelos 3D

### Controlador MIDI

![Controlador MIDI Pulse 16 modelado em 3D na PyMTiger](https://raw.githubusercontent.com/Romero-Softwares/pymtiger/main/docs/3d/studio.png)

Execute `python exemplo_studio.py` para girar o controlador, separar as peças e trocar a paleta.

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

## Painéis e telemetria

![Amostra do painel](https://raw.githubusercontent.com/Romero-Softwares/pymtiger/main/preview.png)

Execute `python exemplo_motor.py` e selecione **Alarme** ou **Perder sinal** para observar as mudanças no medidor e no gráfico.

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

- Cada grupo começa em nova linha. Use `pump`, `valve`, `motor` ou `pipe`. O seletor percorre opções no navegador e X11. No Qt usa lista suspensa. Registre as ações antes de abrir a janela. Em aplicações Qt existentes, incorpore `pymtiger.qt.Window(board, tick)`.
- Use uma fila por sinal. Produtores chamam `put`. A interface chama `drain` periodicamente mesmo sem dados. A fila descarta a chegada mais antiga quando cheia e contabiliza em `dropped`. Sem fila, chame `expire()` em cada ciclo. O navegador só executa o ciclo durante consultas.

### Exportar um painel em SVG

Salve o código em `motor.py` e execute `python motor.py` para gerar `motor.svg` na pasta atual.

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
