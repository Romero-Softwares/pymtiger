# Studio 3D

Use Python 3.10 ou superior com suporte gráfico e o código-fonte completo, incluindo
os exemplos. A biblioteca base continua sem dependências Python externas.
O wheel inclui o editor e a prévia estática. O jogo utiliza o exemplo
opcional do repositório ou do sdist e um driver OpenGL funcional.

```sh
python -m pip install panda3d-gltf==1.3.0
python -m pymtiger.studio3d
```

Selecione um objeto na árvore ou arraste na planta. Cada quadrícula equivale
a um metro. Edite XYZ, orientação em graus (direção, inclinação, rolagem)
e tamanho com três números separados por espaços. Z aponta para cima.
Escolha uma cor hexadecimal e clique em Aplicar. A planta mostra a projeção
simplificada dos objetos de raiz sem rotação. Salvar grava o JSON. Prévia
3D salva e inicia o jogo. Use Abrir para recuperar uma cena.

Caixas e esferas de massa zero são fixas. A esfera usa X como diâmetro de
colisão. Mantenha os corpos físicos e o jogador na raiz. Use um grupo como
pai de luzes e personagens. Os filhos usam coordenadas locais. O NPC busca
o jogador em uma grade de um metro com obstáculos fixos. Objetos móveis
não entram no cálculo da rota.

Use arquivos confiáveis na pasta do JSON com caminhos relativos e barras
normais. Prefira GLB autocontido. Também são aceitos glTF com buffers e
imagens locais. A textura opcional usa o primeiro canal UV. Use branco
para preservar a cor do material. Para personagens com esqueleto informe
o nome do clipe ou dois clipes como `Idle|Walk` para transição em 0,2 s.
Escolha um WAV mono no NPC ou use os passos gerados. Para música de fundo,
crie um item music com áudio.

Use WASD, setas laterais, Shift para correr, Espaço para saltar, Ctrl para
agachar e reduzir a velocidade, C para trocar a câmera, F3 para
ver colisões e Esc para sair. No chão, a cápsula passa de 1,32 m para
0,82 m. Ao soltar Ctrl sob um teto baixo, o jogador permanece agachado
até ter espaço para levantar.
Sem dispositivo de som use `python -m exemplos.cenas.exemplo_play3d cena.json --silent`.

No runtime, `resources.unload_texture(path)` remove a entrada do cache
para o mesmo caminho usado em `request(path, True)`. A próxima solicitação
relê o arquivo. Objetos que já usam a textura conservam sua referência.

**Exportar ZIP** inclui cena, recursos, leitor, exemplo e licença. Extraia,
instale com `python -m pip install -r requirements.txt` e execute
`python play.py`. O ZIP requer Python. **WebGL** exporta volumes da raiz
em HTML sem simulação, modelos importados ou áudio. A API anterior da
Aurora e os projetos existentes podem continuar sem migração.

## Instâncias na API OpenGL de primeira pessoa

Para repetir uma malha estática, passe as translações em coordenadas de mundo
ao abrir a sessão. Cada cópia usa 12 bytes de atributos na GPU. A malha é
enviada uma vez e as cópias visíveis são desenhadas em uma única chamada.

```python
from types import SimpleNamespace
from pymtiger.game_gl import mesh_session

camera = SimpleNamespace(x=0, y=0, angle=0, pitch=0)
faces = [([(0, -.2, 0), (0, .2, 0), (0, .2, 1), (0, -.2, 1)], "#ff8020")]
pixels = mesh_session(
    faces, (640, 360),
    lambda renderer: renderer.pixels(camera, culling=True),
    instances=[(3, y, 0) for y in range(-4, 5)],
)
```

Sem `instances`, a malha permanece na posição original. Uma lista vazia
desenha apenas o fundo. Inclua `(0, 0, 0)` para manter a original entre as
cópias. Com instâncias, `culling=True` testa a caixa de cada cópia na CPU
quando a câmera muda. Para cenas em que quase tudo fica visível, meça também
com o padrão `culling=False`. O contador `renderer.submitted` inclui todas as
cópias enviadas e vale três vezes o número de triângulos.
