# Motor 3D e cenas interativas

[Todos os guias](index.md) · Execute os exemplos na raiz do repositório.

## Estúdio de materiais

![Esferas de metal e vidro sobre um piso refletivo](pc/estudio.png)

Execute `python -m exemplos.graficos.exemplo_optica`. Arraste para girar a cena, use a roda do mouse para aproximar e pressione espaço para pausar a luz.

| Materiais e luz | Vidro líquido |
| --- | --- |
| ![Vidro fosco, prata e anel metálico](pc/materiais.png) | ![Refração nas bordas de um painel de vidro](pc/vidro.png) |
| `python -m exemplos.graficos.exemplo_efeitos` | `python -m exemplos.graficos.exemplo_optica --vidro` |

Veja como configurar [materiais, iluminação e reflexos](graficos.md#cena-3d-interativa-no-pc-e-na-web).

## Studio 3D

Em uma instalação do Python com suporte gráfico, execute `python -m pymtiger.studio3d`.
Para a prévia jogável e o jogo exportado, instale o complemento com
`python -m pip install panda3d-gltf==1.3.0`. O editor abre uma cena de
demonstração. Use **Aplicar** após editar e **Prévia 3D** para salvar e jogar.
O botão **WebGL** gera uma página estática dos volumes sem o complemento.
Consulte o [guia de cenas e distribuição](https://github.com/Romero-Softwares/pymtiger/blob/v3.1.1/docs/studio3d.md).

## Primeira pessoa — Estação Aurora

Execute `python -m exemplos.cenas.exemplo_primeira_pessoa` na raiz do projeto. Use WASD para
andar com aceleração e frenagem suaves. No Windows, a janela captura o mouse
ao receber foco e o libera ao perder foco. Mova o mouse sem clicar ou use as
setas para olhar ao redor. R reinicia a partida e Esc fecha o jogo.
Siga o minimapa até o portal dourado. O exemplo usa `GameWindow` e a câmera
de `pymtiger.first_person` para projetar um mapa 2D em perspectiva. As janelas
projetam faixas de sol e sombras no piso. Os reflexos são simulados com base
na profundidade das paredes visíveis. A iluminação é estática. Use `python -m exemplos.cenas.exemplo_primeira_pessoa --gl` para experimentar o cenário 3D em OpenGL.

## Sinuca

Na raiz do repositório, execute `python -m exemplos.cenas.exemplo_sinuca` no Windows ou Linux.
O exemplo usa `pymtiger.game.GameWindow` para janela, eventos e atualização
da física, e `pymtiger.drawing.Drawing` para desenhar cada quadro.
Encaçape as seis bolas coloridas com o menor número de tacadas. Arraste em
qualquer lugar da mesa no sentido oposto ao lançamento e solte. A distância
controla a força. A branca volta à mesa após uma falta. Use P para pausar e
R para reiniciar. Em `pymtiger.billiards`, use `Table.shoot(vx, vy)` em m/s
e `Table.advance(segundos)` a cada quadro. O modelo plano aproxima o atrito
e a perda de energia nas colisões, sem rotação ou efeito lateral.

## Telas e modelos 3D

| Sala ao entardecer | Maré · Ouro e cristal |
| --- | --- |
| ![Sala ao entardecer](3d/sala.png) | ![Joia de ouro e cristal](3d/joia.png) |
| `python -m exemplos.graficos.exemplo_sala` | `python -m exemplos.graficos.exemplo_joia` |

A prévia adaptativa mantém sombras e o primeiro reflexo durante a interação.

## Controlador MIDI

![Controlador MIDI Pulse 16 modelado em 3D na PyMTiger](3d/studio.png)

Execute `python -m exemplos.cenas.exemplo_studio` para girar o controlador, separar as peças e trocar a paleta.

## Coleção de xadrez

![Peão, torre e dama em 3D na vista de perfil](3d/xadrez.png)

Execute `python -m exemplos.cenas.exemplo_xadrez` para comparar as peças de perfil, de cima ou em vista elevada. Ative **Malha** para ver as arestas de cada modelo.

## Órbita

![Três anéis em 3D mostram a ocupação dos volumes Projetos, Mídia e Backups](3d/orbita.png)

Execute `python -m exemplos.cenas.exemplo_orbita` para comparar dois períodos simulados.
Alterne **Período** para atualizar anéis, barras e saldo. Em **Página**,
abra **Arcos** para comparar os percentuais do anel externo ao interno
(Projetos, Mídia e Backups) ou **Volumes** para consultar os valores em GB.
Em **Torres**, a altura dos prismas representa o uso de cada volume.
As placas superiores marcam 100 GB. O espaço até a placa indica a capacidade livre.
**Perspectiva**, **Malha** e **Girar 30°** afetam as três vistas 3D.

Use `scene.add(Mesh.box(), color="#75baff", wire_color="#75baff")` para manter a cor da legenda no modo Malha. Sem `wire_color`, as arestas usam a cor de destaque do tema.
**Retrato** alterna a tela lógica entre 1000 × 560 e 480 × 920.

## Escala e projeção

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
  Em `python -m exemplos.cenas.exemplo_orbita`, avance até **Distribuição** e alterne o período.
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

Execute `python -m exemplos.cenas.exemplo_xadrez` para alternar entre três vistas do peão, da torre e da dama. O botão **Malha** exibe as arestas. O exemplo usa `Grid(*componentes, columns=3, gap=16)` para distribuir colunas de igual largura, mantendo vazias as células restantes na última linha.

```python
from pymtiger import Grid, Mesh, Scene3D, Screen

vaso = Scene3D("Vaso")
vaso.add(Mesh.lathe([(.45, 0), (.7, .6), (.25, 1.4), (.35, 1.6)], segments=32))
bola = Scene3D("Esfera")
bola.add(Mesh.sphere(radius=1, segments=24, rings=12), color="#75baff")
Screen("Catálogo", Grid(vaso, bola)).run()
```

`Mesh.lathe` gira o perfil ao redor de Y e fecha as bases. Informe pares (raio, altura) com alturas estritamente crescentes. O raio pode ser zero nas pontas, com ao menos um raio positivo no perfil. Use no mínimo três segmentos por volta e, na esfera, duas faixas entre os polos.

Execute `python -m exemplos.cenas.exemplo_studio` para configurar um controlador MIDI virtual, separar as peças e consultar a composição. Use `--backend pc` para a janela nativa ou `--backend x11` no Linux com X11.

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

## Cópias de uma malha em OpenGL

Use `MeshInstance` para variar a escala e a orientação de cada cópia sem
duplicar os vértices. A escala atua nos eixos locais. A seguir vêm as rotações
em X, Y e Z, em radianos, em torno da origem local. A translação vem por último.

```python
from math import pi
from types import SimpleNamespace
from pymtiger.game_gl import MeshInstance, mesh_session

camera = SimpleNamespace(x=0, y=0, angle=0, pitch=0)
faces = [([(0, -.25, -.25), (0, .25, -.25), (0, 0, .25)], "#ff8020")]
copies = [
    (2, -.5, .5),
    MeshInstance(translation=(2, .5, .5), rotation=(pi/4, 0, 0), scale=(1, 1.5, 1)),
]
pixels = mesh_session(faces, (640, 480),
                      lambda r: r.pixels(camera, culling=True), instances=copies)
```

Com `culling=True`, em OpenGL 4.3 ou superior, a PyMTiger usa
`glMultiDraw*Indirect` para desenhar faixas separadas de uma malha ou um
subconjunto de instâncias em uma chamada. As instâncias ficam no buffer
original e a GPU reutiliza os comandos enquanto as faixas não mudarem.
Em OpenGL 3.3 ou sem a função indireta, a biblioteca mantém o desenho
direto e compacta as instâncias visíveis quando necessário.

Ao preparar a malha, `mesh_buffers` consulta cada código de cor uma vez.
Cores como `#abcdef` e `#ABCDEF` compartilham vértices na mesma posição
quando RGB, rugosidade e metalicidade coincidem em float32. A ordem dos
triângulos é preservada. Mantenha o mapa de materiais estável durante a geração.

Dentro do callback, use `update_instances(início, cópias)` para alterar uma
faixa consecutiva a partir do índice zero ou `set_instances(cópias)` para
substituir o lote e mudar sua quantidade. Por exemplo, para girar a segunda cópia
e processar um quadro por vez, use este callback no exemplo acima.

```python
def animar(renderer):
    for quadro in range(60):
        objeto = MeshInstance((2, .5, .5), (0, quadro*pi/60, 0))
        renderer.update_instances(1, [objeto])
        pixels = renderer.pixels(camera, culling=True)
        # Consuma os pixels aqui, enquanto a sessão está ativa.
    return pixels

ultimo = mesh_session(faces, (640, 480), animar, instances=copies)
```

O formato é fixo durante a sessão. Lotes iniciados só com tuplas XYZ
usam 12 bytes de atributos por cópia na GPU. Com pelo menos um `MeshInstance`,
todas as cópias usam matrizes de 3 × 4 com 48 bytes cada. Inclua `(0, 0, 0)`
para desenhar também a malha original. Com `culling=True`, o motor avalia
a caixa de cada cópia já transformada. Quando o buffer contém o lote completo,
uma atualização parcial envia só os dados alterados. Se o descarte compactou o
lote, o próximo desenho reavalia e envia as cópias visíveis conforme necessário.
