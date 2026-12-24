# Desenho, ícones e efeitos

[Todos os guias](index.md) · Execute os exemplos na raiz do repositório.

## Exemplos de uso

Os scripts citados a seguir estão no [repositório de exemplos](https://github.com/Romero-Softwares/pymtiger/tree/v3.1.1/exemplos). Execute os comandos na raiz do projeto.

Os exemplos da branch principal rodam diretamente na raiz do projeto com Python,
sem instalar pacotes adicionais. O estúdio 3D tenta usar OpenGL 3.3 via
`ctypes` no Windows (WGL) e no Linux (GLX com X11 ou XWayland).
Se o OpenGL estiver indisponível, o modo padrão `driver="auto"` emite um
aviso e usa o driver por software da PyMTiger. Use `driver="opengl"` para
exigir aceleração via OpenGL ou `python -m exemplos.graficos.exemplo_optica --cpu` para testar
diretamente o traçador de raios em Python.

~~~python
from exemplos.graficos.exemplo_optica import studio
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

As janelas e os recursos de acessibilidade da PyMTiger usam APIs do sistema operacional.

### Materiais e luz

Para recriar a coluna esquerda da imagem de materiais abaixo, desenhe os círculos antes de aplicar o vidro.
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

Execute `python -m exemplos.graficos.exemplo_efeitos` para incluir o anel 3D e seu reflexo.
Veja o [código do painel completo](https://github.com/Romero-Softwares/pymtiger/blob/v3.1.1/exemplos/graficos/exemplo_efeitos.py).

![Vidro fosco, prata, luz vermelha e um anel 3D em laranja metálico](https://raw.githubusercontent.com/Romero-Softwares/pymtiger/v3.1.1/docs/pc/materiais.png)

Execute `python -m exemplos.graficos.exemplo_efeitos` para ver os efeitos em movimento.

Continue com [vidro líquido](#vidro-líquido-e-brilho-interativo) e
[iluminação 3D](#cena-3d-interativa-no-pc-e-na-web).

## Bordas personalizadas

Execute `python -m exemplos.graficos.exemplo_bordas` para gerar a galeria `docs/galeria/bordas.svg`.
Veja os [135 ícones com os 15 estilos de borda](https://raw.githubusercontent.com/Romero-Softwares/pymtiger/v3.1.1/docs/icones-bordas.png).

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

Execute `python -m exemplos.interface.exemplo_universal` no desktop ou acrescente `--web`.

Use `App("Agenda", Page("Fila", icon="list"), Page("Feitas", icon="check"), sidebar=True)`
para ativar o cabeçalho interno e a navegação lateral. Abaixo de 720 px, o botão de menu abre a lista de páginas
(na web, em navegadores com suporte a popover). No desktop, o menu também aparece
quando as páginas não cabem na altura disponível. Use Tab e Enter para abrir,
setas para navegar e Esc para fechar. Sem `sidebar=True`, o layout anterior é mantido.

Nas listas de opções de `Field` no desktop, digite o início do nome para
selecionar uma opção. Após 0,8 s de pausa começa outra busca. Repita a
inicial para percorrer as correspondências. Home e End selecionam a primeira
e a última opção. Use ↑ na primeira para limpar. A seleção muda imediatamente,
inclusive com a lista aberta. Em `Slider`, Home e End levam ao mínimo e ao máximo.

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
Veja a [galeria 3D](https://raw.githubusercontent.com/Romero-Softwares/pymtiger/v3.1.1/docs/icones-3d.png) ou gere o SVG com
`python -m exemplos.graficos.exemplo_icones_3d`.

### Catálogo e imagens locais

Consulte a [galeria de ícones](https://github.com/Romero-Softwares/pymtiger/blob/v3.1.1/docs/icones.svg) ou use `ICON_GROUPS["business"]`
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

## Vidro, iluminação e materiais 3D

Execute `python -m exemplos.graficos.exemplo_efeitos` para abrir a janela local com os materiais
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

![Linhas diagonais refratadas nas bordas de um painel translúcido sobre degradê do amarelo ao vermelho](https://raw.githubusercontent.com/Romero-Softwares/pymtiger/v3.1.1/docs/pc/vidro.png)

Mova o ponteiro sobre o painel para deslocar o brilho. Troque `strength=28`
por `strength=8` para comparar a curvatura das linhas nas bordas.

```python
from pathlib import Path
from pymtiger import Drawing, Gradient, LiquidGlass, PointerGloss
from pymtiger.svg import render

d = Drawing(640, 260)
d.effect(0, 0, 640, 260, Gradient(("#fff39d", "#ff792e", "#cc1125"), 22))
for x in range(0, 640, 25):
    d.segment(x, 0, x + 95, 260, "#ffe8af", 3)
d.effect(85, 45, 470, 170, (LiquidGlass(color="#fff7dc", opacity=.55, strength=28), PointerGloss()), 36)
d.text(320, 141, "Liquid Glass", "#5c160d", 32, "middle")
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
python -m exemplos.graficos.exemplo_optica
python -m exemplos.graficos.exemplo_optica --vidro
python -m exemplos.graficos.exemplo_efeitos
```

No Windows, o desenho 2D
usa GDI. O brilho acompanha o mouse e
`Shimmer(period=2)` faz um ciclo a cada dois segundos quando as
animações do sistema estão habilitadas.

### Cena 3D interativa no PC e na web

![Duas luzes iluminam uma esfera metálica e outra de vidro que refrata um bloco vermelho sobre piso refletivo](https://raw.githubusercontent.com/Romero-Softwares/pymtiger/v3.1.1/docs/pc/estudio.png)

Observe o reflexo da esfera de vidro no metal à esquerda. À direita, o
bloco vermelho aparece ampliado pelo vidro. Para comparar a cena com a
captura, comece com a luz parada e pressione espaço para animá-la.

```python
from pymtiger import Light3D, Material3D, Mesh, Scene3D

cena = Scene3D("Estúdio de materiais", yaw=-8, pitch=14, distance=6, lights=[
    Light3D((-3, 4, 3), "#fff3dc", 95),
    Light3D((3, 2, -2), "#9affcd", 60),
])
cena.add(Mesh.box(7, .15, 5), position=(0, -.85, 0), color="#93928b",
         material=Material3D(roughness=.28, reflectivity=.32))
cena.add(Mesh.sphere(.77), position=(-.92, 0, 0), color="#fff5e8",
         material=Material3D(metallic=1, roughness=.14))
cena.add(Mesh.sphere(.77), position=(.85, 0, .18), color="#ebffff",
         material=Material3D(transmission=.98, ior=1.48, roughness=.1))
cena.add(Mesh.box(.75, 1.55, .7), position=(.58, 0, -1.35),
         rotation=(0, 23, 0), color="#f52416", material=Material3D(reflectivity=.02))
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
- Execute `python -m exemplos.graficos.exemplo_optica --web` para gerar `estudio.html` e `vidro.svg`.
- Consulte o [código do vidro e do estúdio](https://github.com/Romero-Softwares/pymtiger/blob/v3.1.1/exemplos/graficos/exemplo_optica.py).
- Para recriar as três capturas em `docs/pc` no Windows, execute `python -S -m tools.galeria_pc`.
