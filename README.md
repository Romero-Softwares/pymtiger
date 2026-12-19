# PyMTiger

<img src="https://raw.githubusercontent.com/Romero-Softwares/pymtiger/v1.3.0/pymtiger/assets/pymtiger.png" width="96" alt="Tigre da PyMTiger">

Crie interfaces para Windows, Linux e navegador local com controles desenhados
pela PyMTiger. A biblioteca também inclui gráficos vetoriais, cenas 3D e painéis
de telemetria. Use Python 3.10 ou superior.

### Primeira pessoa — Estação Aurora

Execute `python exemplo_primeira_pessoa.py` na raiz do projeto. Use WASD para
andar com aceleração e frenagem suaves. No Windows, a janela captura o mouse
ao receber foco e o libera ao perder foco. Mova o mouse sem clicar ou use as
setas para olhar ao redor. R reinicia a partida e Esc fecha o jogo.
Siga o minimapa até o portal dourado. O exemplo usa `GameWindow` e a câmera
de `pymtiger.first_person` para projetar um mapa 2D em perspectiva. As janelas
projetam faixas de sol e sombras no piso. Os reflexos são simulados com base
na profundidade das paredes visíveis. A iluminação é estática. Use `python exemplo_primeira_pessoa.py --gl` para experimentar o cenário 3D em OpenGL.

### Sinuca experimental

Na raiz do repositório, execute `python exemplo_sinuca.py` no Windows ou Linux.
O exemplo usa `pymtiger.game.GameWindow` para janela, eventos e atualização
da física, e `pymtiger.drawing.Drawing` para desenhar cada quadro.
Encaçape as seis bolas coloridas com o menor número de tacadas. Arraste em
qualquer lugar da mesa no sentido oposto ao lançamento e solte. A distância
controla a força. A branca volta à mesa após uma falta. Use P para pausar e
R para reiniciar. Em `pymtiger.billiards`, use `Table.shoot(vx, vy)` em m/s
e `Table.advance(segundos)` a cada quadro. O modelo plano aproxima o atrito
e a perda de energia nas colisões, sem rotação ou efeito lateral.

![Vidro fosco, metal, neon e um anel 3D com reflexo](https://raw.githubusercontent.com/Romero-Softwares/pymtiger/main/docs/pc/materiais.png)

Execute `python exemplo_efeitos.py` para ver os efeitos em movimento.

## Versão 1.3.0

Instale com `python -m pip install pymtiger==1.3.0`. Crie um painel com
`python -m pymtiger new oficina`. Entre na pasta e execute `python app.py`.
Abra `editor.html` para compor o painel, salve `painel.json` ao lado do app e reinicie.
O segundo modelo está em `python -m pymtiger new cena --template 3d`.

Consulte o [guia de migração e integrações](https://github.com/Romero-Softwares/pymtiger/blob/v1.3.0/docs/v1.md)
e a [referência de API](https://github.com/Romero-Softwares/pymtiger/blob/v1.3.0/docs/api.md)
para coleta, alertas, relatórios, análise, extensões e renderização física opcional.

## Coleta e visualização

Execute `python exemplo_coleta.py` para acompanhar temperatura e umidade simuladas.
O processo grava em `coleta.sqlite3` a cada segundo, mesmo sem navegador aberto.
Encerre com Ctrl+C. Para rever o histórico, use
`python exemplo_analytics.py --db coleta.sqlite3 --source temperatura`.

Use `archive.collect(lote, filas)` na thread que abriu o `SampleArchive`.
Passe um lote finito em ordem de tempo e um dicionário de origem para `Inbox`.
Uma origem desconhecida gera `KeyError` e cancela o lote. O método retorna
o número de novas combinações de origem e horário e só enfileira essas leituras
após a gravação. Execute `drain()` em cada fila no ciclo do painel.
Se a fila lotar, o histórico conserva as leituras descartadas da prévia.

Explore as cenas com `python exemplo_sala.py` e `python exemplo_joia.py`.
A prévia adaptativa mantém sombras e o primeiro reflexo durante a interação.

Execute `python exemplo_fontes.py` para explorar títulos com profundidade e
`python exemplo_janela.py` para experimentar barras personalizadas e indicadores de progresso.

Veja [medições e capturas](docs/bancada.md) e o [exemplo completo](AppTestPyMtiger/bancada.py).
Para instalar a cópia deste repositório, execute o comando abaixo na raiz.

## Instalação e primeiro aplicativo

```console
python -m pip install .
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

## Janela básica no desktop

Salve como `janela.py` e execute `python janela.py` após a instalação local.

```python
from pymtiger.ui import App, LIGHT, Page

if __name__ == "__main__":
    App("Minha janela", Page("Início"), theme=LIGHT).run("desktop")
```

Para experimentar uma janela completa, execute `python exemplo_janela.py`
ou `python exemplo_janela.py web`. Clique em **Avançar** até completar as
cinco etapas e em **Reiniciar** para voltar a zero. Reduza a largura para
empilhar as colunas e a altura para testar a rolagem.

![Janela da Oficina com 60% da carga simulada](docs/janela.png)

O [exemplo completo](exemplo_janela.py) usa os componentes de `pymtiger.ui`.

- `titlebar=Bar("Importador", "Local")` acrescenta duas seções ao título.
  No Windows, substitui a barra do sistema mesmo sem menu lateral.
  Use `custom_titlebar=False` para manter a moldura do sistema.
  No Linux e na web as seções ficam no cabeçalho interno.
- `statusbar=Bar("Local", lambda s: s["fase"])` fixa o rodapé. Inicialize
  `fase` em `initial`. No desktop as últimas seções ficam ocultas se faltar espaço.
- As duas barras têm relevo por padrão no desktop e na web. Personalize
  fundo, texto e divisórias de forma independente, por exemplo,
  `titlebar=Bar("Local", fill="#183354", ink="#ffffff", line="#7797bc")`.
  O relevo acompanha a cor escolhida. Use `depth=False` apenas na barra
  que quiser deixar plana.
- `ButtonStyle("#086453", "#075648", "#053e34", ink="#ffffff")` define
  fundo normal, sob o ponteiro, pressionado e cor do texto. Passe em `Button(style=...)`.
- `ProgressBar("carga", "Carregamento", remember=True)` lê o valor de
  `state["carga"]` após cada ação. O intervalo padrão vai de 0 a 100.
  O exemplo simula etapas. Uma ação bloqueante só atualiza a tela ao retornar.
- `ProgressRing("carga", "Carregamento", remember=True, size=112, thickness=10,
  gradient=("#087FC1", "#00B48A"))` mostra a porcentagem no centro. Importe
  de `pymtiger.ui` e use no lugar de `ProgressBar` em `exemplo_janela.py`.
  Aceita `minimum`, `maximum` e `step`. Sem gradiente, usa a cor de destaque
  do tema. Use `show_percent=False` para ocultar o texto.
  Para uma espera sem total conhecido, use
  `ProgressRing("espera", "Conectando", indeterminate=True)`. O arco gira
  enquanto a interface estiver livre e fica estático com movimento reduzido.
- `Row(a, b, weights=(2, 1), min_width=220)` distribui o espaço extra na
  proporção 2 para 1 após reservar a largura mínima. Na raiz da página,
  a linha ponderada aproveita a largura disponível. No desktop, arraste
  a barra vertical, clique na trilha ou use Page Up e Page Down.
- `pymtiger.ui.LIGHT` é a paleta clara para formulários.
  `pymtiger.LIGHT` continua disponível para gráficos e painéis.

## Fontes para títulos e slogans

`DisplayText` aceita texto fixo ou uma função do estado dentro de `Column`, `Row` ou `Grid`.

```python
from pymtiger.ui import Column, DisplayText, Page

pagina = Page("Início", layout=Column(
    DisplayText("Aurora", size=56, depth=5, color="#27bdec", side="#175392"),
    DisplayText("Ideias em movimento", style="script", size=28),
))
```

Os estilos `poster`, `classic`, `tech` e `script` usam Arial Black, Georgia,
Consolas e Segoe Script. Use `family="Verdana"` para escolher outra fonte
instalada. A substituição de fontes ausentes depende do sistema ou navegador.
O efeito 3D usa camadas deslocadas. Ajuste `depth` de 0 (plano) a 24 pixels,
`size` de 10 a 240 e `align` para `left`, `center` (padrão) ou `right`.
O desktop abrevia textos longos em uma linha e a web permite quebra de linha.

Execute `python exemplo_fontes.py` no desktop ou `python exemplo_fontes.py web` na web.

## Slides, paralaxe e conteúdo dinâmico

No código-fonte local, execute `python exemplo_slides.py` para abrir a apresentação
no PC. Use `--web` para gerar `slides.html` e `slides.svg`.
As setas e os cliques nas metades da tela mudam de slide. Espaço pausa ou
retoma o avanço automático. Na web, clique na apresentação para dar foco
ao teclado ou arraste para navegar.

```python
from pymtiger import Drawing, Slides

fundo = Drawing(800, 400)
fundo.rect(0, 0, 800, 400, "#142340")
titulo = Drawing(800, 400)
titulo.text(80, 190, "Produção", "#ffffff", 36)
resumo = Drawing(800, 400)
resumo.text(80, 190, "Turno A", "#68efd2", 36)
slides = Slides(800, 400, duration=0.6, interval=5)
slides.add(fundo, (titulo, 18)).add(resumo)
slides.show_pc()
```

Cada par adicional contém o desenho e o deslocamento máximo por eixo em pixels.
Valores negativos invertem a paralaxe. Os tempos são em segundos. Use
`vertical=True` para movimento vertical, `interval=0` para navegação manual
ou `reduced_motion=True` para desativar movimento e avanço automático.

Use `slides.go(1)`, `slides.step(-1)` e `slides.replace(0, novo)` para controlar
a apresentação em Python. As fontes podem ser desenhos, objetos com
`drawing()` como Screen, Dashboard e Scene3D, ou funções sem argumentos
que retornem uma dessas fontes. As janelas nativas consultam as fontes visíveis a cada
quadro. Mantenha essas funções rápidas. Os slides centralizam o conteúdo em
tamanho lógico original e usam a projeção vetorial das cenas 3D. Os controles
dos painéis e o renderizador 3D OpenGL/WebGL ficam fora da apresentação.

As exportações capturam os dados Python no momento da geração. Na página HTML,
`document.querySelector("svg").slides` oferece `next()`, `previous()`, `pause()`,
`pause(false)` e `replace(indice, elementoSVG)` para inserir um SVG confiável
em execução. Abra o SVG diretamente em um navegador com scripts habilitados.
Em visualizadores sem scripts, apenas o slide selecionado aparece.

## Exemplos de uso

Os scripts citados a seguir estão no [repositório de exemplos](https://github.com/Romero-Softwares/pymtiger/tree/main). Baixe o projeto e execute os comandos na pasta que contém os arquivos `exemplo_*.py`.

Os exemplos da branch principal rodam diretamente na raiz do projeto com Python,
sem instalar pacotes adicionais. O estúdio 3D tenta usar OpenGL 3.3 via
`ctypes` no Windows (WGL) e no Linux (GLX com X11 ou XWayland).
Se o OpenGL estiver indisponível, o modo padrão `driver="auto"` emite um
aviso e usa o driver por software da PyMTiger. Use `driver="opengl"` para
exigir aceleração via OpenGL ou `python exemplo_optica.py --cpu` para testar
diretamente o traçador de raios em Python.

~~~python
from exemplo_optica import studio
from pymtiger.png import png
from pathlib import Path

cena = studio()
rgba = cena.render_pc(width=320, height=200, driver="cpu")
Path("estudio-cpu.png").write_bytes(png(320, 200, rgba))
cena.show_pc(driver="cpu", animate=True)
~~~

Arraste para girar, use a roda para aproximar e pressione espaço para
pausar ou retomar a luz. Na CPU, a prévia usa até 72 pixels no lado maior
durante o movimento e 180 em repouso. A captura por CPU dispensa janela e
OpenGL, usa a resolução solicitada e retorna RGBA de baixo para cima.
Resoluções altas e malhas complexas podem demorar.

A b5 usa apenas a biblioteca padrão do Python para instalar, construir e executar o pacote. As janelas e a acessibilidade usam recursos do sistema operacional. Os atalhos `show_qt()` e `backend="qt"` agora abrem janelas próprias, sem incorporação em aplicativos externos.

### Materiais e luz

Para recriar a coluna esquerda da imagem de abertura, desenhe os círculos antes de aplicar o vidro.
Assim, o desfoque afeta o fundo e o texto continua nítido. O último efeito
move uma faixa de luz pelo botão a cada 2,4 segundos.

```python
from pymtiger import Drawing, Glass, Gloss, Glow, Gradient, InnerShadow, Metal, Shimmer

d = Drawing(500, 544)
d.effect(0, 0, 500, 544, Gradient(("#101a34", "#0a1122", "#151937"), 35))
d.text(44, 54, "Materiais e luz", "#f8fbff", 30)
d.circle(116, 147, 65, "#145bf3")
d.circle(274, 194, 82, "#923dec")
d.circle(381, 140, 43, "#15bbce")
d.effect(44, 109, 412, 134, (Glass(blur=10), Gloss(opacity=.21)), 22)
d.text(70, 164, "Vidro fosco", "#ffffff", 26)
d.text(70, 200, "Desfoque e translucidez", "#ffffff", 16)
d.effect(44, 314, 412, 71, (Metal(), InnerShadow()), 16)
d.text(250, 357, "Metal", "#0a1930", 21, "middle")
luz = (Glow(), Gradient(("#00617b", "#074054"), 0), Shimmer(period=2.4))
d.effect(44, 419, 412, 64, luz, 16)
d.text(250, 458, "Luz em movimento", "#ffffff", 19, "middle")
d.show_pc("Materiais e luz")
```

Execute `python exemplo_efeitos.py` para incluir o anel 3D e seu reflexo.
Veja o [código do painel completo](https://github.com/Romero-Softwares/pymtiger/blob/main/exemplo_efeitos.py).
Continue com [vidro líquido](#vidro-líquido-e-brilho-interativo) e
[iluminação 3D](#cena-3d-interativa-no-pc-e-na-web).

## Bordas personalizadas

Execute `python exemplo_bordas.py` para gerar a galeria `bordas.svg`.
Veja os [135 ícones com os 15 estilos de borda](https://raw.githubusercontent.com/Romero-Softwares/pymtiger/main/docs/icones-bordas.png).

```python
from pymtiger import Border, Button, Card, Panel, Screen
from pymtiger.ui import App, Field, Page

borda = Border("neon", color="#00ffff", width=3, radius=16, glow=8,
               focus=Border("double", "#fbbf24", width=6, radius=16),
               pressed=Border("inset", "#38bdf8", width=3))
produto = Card("Produto", "R$ 150", border=borda)
Screen("Loja", Panel(produto, padding=20, border=Border("dashed"))).save("loja.svg")

nome = Field("nome", "Nome", border=borda)
salvar = Button("Salvar", lambda estado, dados: estado.update(dados), border=borda)
app = App("Cadastro", Page("Cliente", fields=(nome,), actions=(salvar,)))
```

O parâmetro `border` também funciona em `Picture`, `Icon`, `Drawing.icon`,
`Progress`, `Table`, `Dashboard`, `Dashboard.button`, `Action`, `Dialog` e
`MessageBox`. Omitir o parâmetro mantém o padrão do componente.
`Border("none")` remove o contorno. `Button` é uma especialização de `Action`
com callback opcional. Sem callback, a ação não altera os dados.

Use `solid`, `dashed`, `dotted`, `double`, `rounded`, `gradient`, `neon`,
`glass`, `metallic`, `inset`, `outset`, `groove`, `ridge`, `animated` ou `none`.

- `width=(2, 0, 4, 1)` define topo, direita, base e esquerda.
  `radius=(16, 4, 16, 4)` começa no canto superior esquerdo e segue no sentido horário.
  Um número aplica a mesma medida a todos os lados ou cantos.
- `colors=("#22d3ee", "#a78bfa", "#fb7185")` define o degradê.
  Use cores `#RRGGBB`, `opacity` entre 0 e 1 e `glow` de 0 a 128.
- Os controles aceitam outras bordas em `disabled`, `pressed`, `focus` e
  `hover`, nessa ordem de prioridade. Cada variante substitui toda a borda.
- `animated` pulsa entre a primeira e a última cor, com `speed` em ciclos por
  segundo. Formulários nativos e HTML atualizam a animação automaticamente.
  Desenhos estáticos e exportações SVG registram uma fase. Use
  `desenho.border(x, y, largura, altura, borda, phase=0.5)` para fixá-la.

A moldura não recorta a imagem. Os raios individuais afetam o contorno,
enquanto o preenchimento nativo usa o menor raio. Nos controles HTML,
gradientes usam `border-image` e podem aparecer com cantos retos.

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

### Ícones preenchidos em 3D

Use `Icon3D` com qualquer nome de `ICON_NAMES` em desenhos, ações, páginas,
janelas e instrumentos. A string simples mantém o estilo padrão.

```python
from pymtiger import Drawing, Icon3D

painel = Drawing(128, 64)
painel.icon(8, 8, "home", "#3584e4", 48)
painel.icon(72, 8, Icon3D("home"), "#3584e4", 48)
```

O relevo é vetorial, com luz e sombra simuladas. Use cores `#RRGGBB`.
Na web, os tons derivados da cor do texto usam CSS `color-mix()`.
Veja a [galeria 3D](https://raw.githubusercontent.com/Romero-Softwares/pymtiger/main/docs/icones-3d.png) ou gere o SVG com
`python exemplo_icones_3d.py`.

### Catálogo e imagens locais

Consulte a [galeria de ícones](docs/icones.svg) ou use `ICON_GROUPS["business"]`
para listar os nomes por categoria. Use os mesmos nomes em instrumentos,
ações, páginas e janelas. Para um símbolo específico do seu programa,
passe a `icon=` um `Icon` com uma ou mais polilinhas na grade de 0 a 24.

```python
from pymtiger import Card, Dashboard, Drawing, Icon, Picture, Row, Screen
from pymtiger.ui import ImageView

marca = Icon([(3, 19), (12, 4), (21, 19)], [(8, 14), (16, 14)])
foto = Picture("produto.png", fit="cover")
tela = Screen("Estoque", Row(foto, Card("Produto", "A12", image=foto)))
tela.save("estoque.svg")
painel = Dashboard("Catálogo", foto)
campo = ImageView("produto", "Foto do produto", foto)
bloco = Drawing(240, 160)
bloco.image(0, 0, 240, 160, foto)
bloco.icon(8, 8, marca, "#ffffff", 32)
```

`Picture` lê arquivo ou bytes uma vez. Aceita PNG RGB/RGBA de 8 bits sem
entrelaçamento e PPM P3 até 4 milhões de pixels e 32 MiB. Preserva o alfa
do PNG. O encaixe padrão `contain` mostra tudo, `cover` recorta o centro
para preencher a área e `stretch` ajusta cada eixo separadamente.
A amostragem por vizinho mais próximo usa até 192 pontos no maior eixo
por padrão. Ajuste `resolution` de 1 a 1024. Valores altos em fotografias
podem gerar muitos comandos de desenho e arquivos SVG grandes.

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

Execute `python exemplo_studio.py` para configurar um controlador MIDI virtual, separar as peças e consultar a composição. Use `--backend pc` para a janela nativa ou `--backend x11` no Linux com X11.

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

![Estação de bombeamento com instrumentos sobre painéis em gradiente](https://raw.githubusercontent.com/Romero-Softwares/pymtiger/main/preview.png)

No Windows, execute `python -c "from tools.galeria_pc import exemplos; exemplos()"`
na raiz do repositório para recriar o painel em PNG e SVG e as três imagens 3D.
O gerador usa os dados simulados de `app.py` e os acabamentos de `exemplo_acabamento.py`.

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

- Cada grupo começa em nova linha. Use `pump`, `valve`, `motor` ou `pipe`. O seletor percorre opções no navegador e nas janelas nativas. Registre as ações antes de abrir a janela.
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

## Filtro de Bloom para análise de dados

Use `BloomFilter` para identificar possíveis repetições em fluxos de telemetria
sem guardar todos os identificadores. O efeito gráfico continua disponível como `Bloom`.

```python
from pymtiger import BloomFilter

vistos = BloomFilter(capacity=100_000, false_positive_rate=0.01)
vistos.update(["sensor-7:101", "sensor-7:102"])
for evento in ["sensor-7:103", "sensor-7:101"]:
    if vistos.add(evento):
        print(evento, "novo")
    else:
        print(evento, "possível repetição")

print("sensor-7:102" in vistos)  # consulta sem inserir
print(f"Risco estimado de falso positivo {vistos.estimated_false_positive_rate:.2%}")
```

Use uma chave por evento. Os tipos `str`, `bytes` e `int` são distintos.
Uma consulta negativa garante ausência no filtro. Confirme resultados positivos
na fonte original antes de descartar registros. A meta de 1% vale para a
capacidade planejada de chaves distintas. Acima dela, o risco aumenta.
O filtro fica em memória e aceita geradores em `update`.

## Ações em Python

Continue o exemplo para simular uma mudança de velocidade.

```python
painel.button("Simular alarme", lambda: rpm.push(2900))
painel.button("Restaurar", lambda: rpm.push(1500))
painel.run()
```

## Vidro, iluminação e materiais 3D

Execute `python exemplo_efeitos.py` para abrir a janela local com os materiais
e a faixa de luz animada. A opção `--svg` exporta `efeitos.svg`.

```python
from pymtiger import Card, Glass, Gloss, Glow, Gradient, Screen

cartao = Card("Produção", "84%", "Turno da manhã",
              effects=(Glass("#163354", opacity=.45, blur=8), Gloss(opacity=.18)))
tela = Screen("Linha 1", cartao, width=540, height=300,
              effects=Gradient(("#11213c", "#14627d", "#342562"), angle=25))
tela.button("Atualizar", lambda: setattr(tela, "status", "Atualizado"),
            effects=(Glow(blur=5), Gloss()))
tela.run()
```

O parâmetro `effects` aceita um efeito ou uma sequência em `Card`, `Progress`,
`Metric`, `Trend`, `Gauge`, `Tank`, `Dashboard`, `Screen`, `Dashboard.button`,
`ui.App` e `ui.Action`. O brilho externo fica atrás da superfície. O vidro
substitui o preenchimento opaco e desfoca apenas o conteúdo já desenhado.
Em gradientes lineares, 0° aponta para a direita e 90° para baixo.

```python
from pymtiger import Drawing, Gradient, InnerShadow, Metal, Reflection, Shimmer
from pymtiger.svg import render
from pathlib import Path

d = Drawing(400, 240)
d.effect(0, 0, 400, 240, Gradient(("#193d69", "#101827"), radial=True))
d.effect(40, 30, 320, 90, (Metal(), InnerShadow(), Shimmer(period=2)), radius=16)
d.text(200, 84, "Aço", "#101827", 22, "middle")
d.effect(40, 30, 320, 90, Reflection(opacity=.4))
Path("metal.svg").write_text(render(d, "Arial"), encoding="utf-8")
```

`Reflection` espelha a região indicada logo abaixo dela. Reserve espaço para
o reflexo e aplique-o após o texto para incluir a legenda. Em SVG animado,
`period` indica segundos por ciclo. Para controlar o movimento quadro a quadro,
use `Shimmer(phase=fracao)` com valores entre 0 e 1 e redesenhe a superfície.
Os controles HTML usam CSS e o suporte ao reflexo depende do navegador.

```python
from pymtiger import Material3D, Mesh, Scene3D, Screen

cena = Scene3D("Acabamento", transparent=True)
cena.add(Mesh.sphere(), color="#26bed6",
         material=Material3D(gloss=.9, reflectivity=.4, shininess=48))
Screen("Amostra", cena).save("esfera.svg")
```

`gloss` controla a intensidade do brilho e `shininess` concentra a luz
em uma área menor à medida que aumenta. A reflexão usa as cores de céu
e chão (`sky` e `ground`) e a orientação de cada face.

### Vidro líquido e brilho interativo

![Linhas diagonais refratadas nas bordas de um painel translúcido sobre gradiente azul e violeta](https://raw.githubusercontent.com/Romero-Softwares/pymtiger/main/docs/pc/vidro.png)

Mova o ponteiro sobre o painel para deslocar o brilho. Troque `strength=28`
por `strength=8` para comparar a curvatura das linhas nas bordas.

```python
from pathlib import Path
from pymtiger import Drawing, Gradient, LiquidGlass, PointerGloss
from pymtiger.svg import render

d = Drawing(640, 260)
d.effect(0, 0, 640, 260, Gradient(("#161849", "#6644ed", "#08cdb8"), 22))
for x in range(0, 640, 25):
    d.segment(x, 0, x + 95, 260, "#8bdfff", 3)
d.effect(85, 45, 470, 170, (LiquidGlass(strength=28), PointerGloss()), 36)
d.text(320, 141, "Liquid Glass", "#ffffff", 32, "middle")
Path("vidro.svg").write_text(render(d, "Arial"), encoding="utf8")
d.show_pc("Liquid Glass")
```

Abra o SVG diretamente no navegador para acompanhar o ponteiro. Em uma
tag `img`, o brilho fica na posição inicial. Use `center=(.3, .4)` para
escolher essa posição em frações da largura e altura. No Windows, aplique
os dois efeitos em `Action(..., effects=(LiquidGlass(), PointerGloss()))`.
O parâmetro `strength` controla o deslocamento do fundo em pixels lógicos.
Nos botões HTML com CSS o vidro usa desfoque e o brilho permanece estático.

### Modo PC sem navegador

Na pasta do projeto, abra os exemplos.

```powershell
python exemplo_optica.py
python exemplo_optica.py --vidro
python exemplo_efeitos.py
```

No Windows, o desenho 2D
usa GDI. O brilho acompanha o mouse e
`Shimmer(period=2)` faz um ciclo a cada dois segundos quando as
animações do sistema estão habilitadas.

### Cena 3D interativa no PC e na web

![Duas luzes iluminam uma esfera metálica e outra de vidro que refrata um bloco vermelho sobre piso refletivo](https://raw.githubusercontent.com/Romero-Softwares/pymtiger/main/docs/pc/estudio.png)

Observe o reflexo da esfera de vidro no metal à esquerda. À direita, o
bloco vermelho aparece ampliado pelo vidro. Para comparar a cena com a
captura, comece com a luz parada e pressione espaço para animá-la.

```python
from pymtiger import Light3D, Material3D, Mesh, Scene3D

cena = Scene3D("Estúdio de materiais", yaw=-8, pitch=14, distance=6, lights=[
    Light3D((-3, 4, 3), "#fff3dc", 95),
    Light3D((3, 2, -2), "#68cfff", 60),
])
cena.add(Mesh.box(7, .15, 5), position=(0, -.85, 0), color="#475877",
         material=Material3D(roughness=.28, reflectivity=.32))
cena.add(Mesh.sphere(.77), position=(-.92, 0, 0), color="#d4e4ff",
         material=Material3D(metallic=1, roughness=.14))
cena.add(Mesh.sphere(.77), position=(.85, 0, .18), color="#ebffff",
         material=Material3D(transmission=.98, ior=1.48, roughness=.1))
cena.add(Mesh.box(.75, 1.55, .7), position=(.58, 0, -1.35),
         rotation=(0, 23, 0), color="#ff502d", material=Material3D(reflectivity=.02))
cena.show_pc(width=960, height=600, bounces=4, shadows=True, animate=False)
```

Arraste para girar a câmera,
use a roda para zoom e pressione espaço para alternar a órbita da primeira
luz. A câmera aponta para a origem. O modo PC usa OpenGL ou CPU e o HTML usa WebGL 2. Ambos calculam
luzes pontuais, sombras duras e materiais Cook–Torrance por pixel.
`drawing()` e `Screen.save()` mantêm o modo vetorial por face.

- `metallic`, `roughness`, `reflectivity` e `transmission` variam de 0 a 1.
  Use `metallic=1, roughness=.12` para metal polido. A rugosidade altera
  o brilho direto e atenua o reflexo espelhado.
- Para vidro, use malhas fechadas com faces orientadas para fora.
  `ior` é o índice de refração entre 1 e 4. O vidro usa o ambiente para
  a parcela refletida e traça a transmissão entre o ar e o material.
- `html(width=480, height=300, bounces=2, shadows=True)` reduz o custo
  por quadro. Cada entrada e saída do vidro consome uma etapa do caminho.
  Prefira cenas pequenas e faces convexas. Esferas com escala uniforme
  usam interseção analítica. Outras malhas são trianguladas.
- Execute `python exemplo_optica.py --web` para gerar `estudio.html` e `vidro.svg`.
- Consulte o [código do vidro e do estúdio](https://github.com/Romero-Softwares/pymtiger/blob/main/exemplo_optica.py).
- Para recriar as três capturas em `docs/pc` no Windows, execute `python -S -m tools.galeria_pc`.

## Análise incremental e gráficos

Execute `python exemplo_analytics.py` para abrir o painel ou
`python exemplo_analytics.py --svg` para salvar `analytics.svg`.

### Telemetria com análise e CSV

```python
from time import time
from pymtiger import AnalyzedTelemetry, Inbox, Sample, Sparkline

sensor = AnalyzedTelemetry("Temperatura", "°C", 10, 40, window=8, sigma=3)
fila = Inbox(sensor)
fila.put(Sample(time(), 24.5, "sensor-1"))
fila.drain()  # repetir no ciclo do painel, inclusive quando a fila estiver vazia
grafico = Sparkline(sensor.smoothed)
print(sensor.stats.mean, sensor.outlier_count)
```

Cada fluxo representa um sinal. A média móvel reinicia após perda, expiração
ou qualidade diferente de `good`. As estatísticas acumulam as leituras válidas,
inclusive anomalias. Após duas leituras, `sensor.is_outlier` compara a próxima
com a média e o desvio anteriores. Os alarmes continuam independentes.

```sh
python exemplo_analytics.py --export temperatura.csv --svg
python exemplo_analytics.py --csv temperatura.csv --svg
```

`write_samples(arquivo, amostras)` e `read_samples(arquivo)` processam CSV
linha a linha com cabeçalho `timestamp,value,source,quality`. Abra em modo
texto com UTF-8 e `newline=""`. Use segundos Unix, valor vazio para perda e
qualidade `good`, `uncertain` ou `bad`. O exemplo usa o horário de cada registro
como relógio e espera uma série em ordem crescente. O filtro de Bloom sinaliza
possíveis repetições de horário e foi dimensionado para 120 registros.
A telemetria rejeita horários repetidos ou anteriores ao último aceito.

### Histórico SQLite

Use `SampleArchive` com o módulo `sqlite3` da biblioteca padrão. Cada lote
é gravado em uma transação. Se a leitura do CSV falhar, o lote inteiro é
desfeito. Para uma mesma origem e horário, a primeira leitura é preservada,
mesmo quando a próxima contém outro valor ou qualidade. O filtro de Bloom
do painel não interfere na gravação.

```python
from pymtiger import SampleArchive, read_samples

with SampleArchive("estacao.db") as db:
    with open("temperatura.csv", encoding="utf-8-sig", newline="") as arquivo:
        print(db.append(read_samples(arquivo)), "novas amostras")
    for origem in db.sources():
        for amostra in db.read(origem, start=10, end=30):
            print(amostra)
```

A consulta retorna um iterador em ordem cronológica. Consuma-o dentro do
bloco `with`. Os limites opcionais usam segundos Unix e incluem o início,
excluindo o fim. Use uma conexão por thread.

```bash
python exemplo_analytics.py --db demo.db --demo --svg
python exemplo_analytics.py --db demo.db --source sensor-1 --start 10 --end 30 --export trecho.csv --svg
python exemplo_analytics.py --db copia.db --csv trecho.csv
```

Com `--db`, a importação grava todas as origens antes da seleção do painel.
Se houver várias, indique `--source`. Os filtros afetam o painel e a exportação.
O CSV de saída deve ser um arquivo novo. Cada execução com `--svg` grava
`analytics.svg` no diretório atual.

| API de pymtiger | Uso |
| --- | --- |
| `RunningStats()` | `add(x)` e `update(iterável)` acumulam count, minimum, maximum, mean, variance e stddev em memória constante. A variância é populacional. Antes da primeira leitura, count vale zero e as demais medidas valem None. |
| `stats.is_outlier(x, sigma=3)` | Compara a distância da média com sigma desvios sem inserir x. Retorna False com menos de duas amostras. Se o desvio é zero, qualquer valor diferente é sinalizado. |
| `MovingAverage(window)` | `add(x)` retorna a média das últimas window leituras. Usa as disponíveis durante o aquecimento. A janela deve ser um inteiro positivo. |
| `BloomFilter.size_bytes` e `clear()` | Tamanho do vetor de bits e reinicialização do filtro. Após limpar, as chaves anteriores são esquecidas. |
| `Histogram(signal, bins=10)` | De 1 a 80 classes, com limite superior incluído na última. Ignora lacunas e leituras fora da escala. A maior barra corresponde à classe mais frequente. |
| `Sparkline(signal)` | Exibe a última leitura e a curva com lacunas no histórico. Aceita icon e effects, assim como Histogram. |

Para as estatísticas, filtre None antes de adicionar. NaN e infinitos geram ValueError.

```python
from pymtiger import RunningStats, MovingAverage

stats = RunningStats()
media = MovingAverage(3)
for x in (20, 21, 19, 20, 35):
    alerta = stats.is_outlier(x)
    stats.add(x)
    print(x, media.add(x), alerta)
```

## Qualidade e compatibilidade

- A matriz de CI cobre Windows e Linux com Python 3.10 e 3.13. Wayland direto é experimental. A matriz não garante compatibilidade com todos os drivers, monitores ou leitores de tela. macOS não faz parte da matriz.
- O teste de cobertura usa coverage apenas em desenvolvimento. O limite de 85% vale para core, drawing, analytics, dashboard, widgets, telemetry, repaint e svg em conjunto. O relatório geral inclui também os demais módulos.
- Use `python -m tools.carga_telemetria --segundos 3600 --instrumentos 12 --json carga.json`. Compare p95 e p99 de lotes, custo médio de SVG e crescimento em bytes com a mesma máquina e configuração. O crescimento mede alocações Python entre o fim do aquecimento (até 60 segundos) e o fim da carga. Não mede a memória total do processo. Os limites opcionais são `--max-p95` em ms e `--max-crescimento` em bytes. A execução manual na CI usa 8 MiB como limite inicial de crescimento e guarda o JSON.
- Para consultar assinaturas e documentação local, execute `python -m pydoc pymtiger.analytics`, `python -m pydoc pymtiger.widgets` ou `python -m pydoc pymtiger`.
- Política de descontinuação para APIs públicas a partir deste ciclo beta: documentar a alternativa e emitir DeprecationWarning por pelo menos uma versão intermediária antes de remover uma API. Correções urgentes de segurança podem antecipar mudanças, com justificativa nas notas de versão.
