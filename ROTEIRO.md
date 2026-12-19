# PyMTiger • roteiro de engenharia

## Prioridades atuais — texto, Web e Linux

### Urgente — campos nativos (em andamento)

- [x] Posicionar o cursor e selecionar por arraste em campos simples de uma linha.
  Preservar Shift+setas, Ctrl+A/C/X/V e recolher a seleção com as setas.
- [x] No X11, manter UTF-8 via XIM, interpretar símbolos Unicode sem XIM
  e integrar a área de transferência via `xclip` opcional.
- [ ] Validar cópia e colagem entre aplicativos, teclas mortas, IME e layouts
  não latinos em Linux real. Tratar falhas da ferramenta de cópia.
- [x] Seleção por arraste entre linhas visíveis de TextArea, inclusive reversa.
- [ ] Tratar deslocamento horizontal, rolagem automática, mouse fora do campo e toque.

### Urgente — sessões Web (em andamento)

- [x] Tornar configuráveis os padrões de 256 sessões por processo e uma hora
  de inatividade. Vincular a sessão opcionalmente à identidade do servidor WSGI.
- [x] Login WSGI opcional via HTTPS, PBKDF2, bloqueio por conta,
  troca do identificador ao entrar, saída e revogação.
- [ ] Revisão independente de segurança, rotação periódica e sessões compartilhadas.
- [x] Estado JSON por conta WSGI em SQLite com transações, esquema inicial
  versionado e detecção de conflito entre sessões da mesma conta.
- [ ] Validar concorrência entre processos, migrações e recuperação de falhas.

O servidor HTTP embutido mantém sessões em memória. Login local exige WSGI com HTTPS.
Restringir o uso a ambientes locais ou redes internas controladas.

### Wayland direto — saída do experimental

- [ ] Validar sem XWayland em GNOME e KDE, com teclado, IME, clipboard,
  toque, redimensionamento, escala fracionária e troca de monitor.
- [x] Testar cancelamento de repetição, composição e controles ao perder foco.
- [ ] Automatizar regressões de reconexão e encerramento. Promover
  a estável após registrar os resultados em Linux físico e atualizar a documentação.

### Editores de texto complexos

- [x] Seleção por palavra e linha, recuo em bloco, busca literal e
  substituição por API com desfazer e refazer agrupados.
- [x] Painel nativo de busca literal (Ctrl+F) e substituição (Ctrl+H).
  Tab alterna campos e botões. Enter busca ou substitui a seleção atual,
  Shift+Enter volta à ocorrência anterior nos campos e Esc fecha o painel.
  O botão Todas substitui em uma operação, reversível com Ctrl+Z após fechar.
- [ ] Validar os atalhos em desktop real no Windows, X11 e Wayland.
- [x] Preparar apenas as linhas visíveis do TextArea nativo e reutilizar o
  índice de linhas em cliques e redesenhos. `python -S -m tools.benchmark_editor`
  compara a preparação anterior com a indexação inicial e os redesenhos.
- [x] Manter até 100 operações inversas por campo e atualizar o índice ao
  desfazer e refazer. O benchmark mede alocações Python retidas e pico
  durante 100 inserções. Substituir todo o documento ainda guarda o texto anterior.
- [x] Medir inserção e retrocesso perto do fim do texto com preparação das
  linhas visíveis. Validar grupos Unicode localmente na edição e na busca.
  Se mais de 4096 posições precisarem de deslocamento, reconstruir o índice
  no próximo acesso. Desfazer e refazer também usam reconstrução sob demanda.
- [ ] Medir latência até a pintura em tela, memória do histórico e acessibilidade.

### Gráficos científicos

- [x] Buffer circular, extremos incrementais, intervalos vinculados, cursor,
  zoom, deslocamento e FFT unilateral em Python puro.
- [ ] Medir latência até a tela em diferentes equipamentos e comparar
  com outras bibliotecas usando os mesmos dados e resolução.

## Jogos 3D com realismo e fluidez

A Estação Aurora será a cena de referência. Aplicar os materiais ao piso, aos
painéis e aos vidros existentes. Preservar o modo vetorial e a API orbital.
Cada etapa deve incluir testes de regressão, um exemplo reproduzível e uma
comparação com a etapa anterior na mesma máquina.

### 1. Câmera e renderização nativa

- [x] 1.1 Capturar uma cena com a câmera do jogo em OpenGL ou CPU.
  Verificar movimento, inclinação, campo de visão, retorno à órbita e paridade
  de pixels em `tests/test_camera_render.py` com `PYMTIGER_TEST_GL=1`.
- [x] 1.2 Gerar malhas do mapa completo da Aurora. Piso e teto compartilham
  bases contíguas por linha. `tests/test_aurora_gl.py` confere as fronteiras
  de colisão e compara três pontos projetados, incluindo o portal.
- [ ] 1.3 Reutilizar contexto, shaders e geometria em WGL e GLX. Atualizar
  a câmera por quadro, medir o intervalo entre apresentações e testar
  redimensionamento, captura do mouse, perda de foco e Esc. Manter opção
  de voltar ao modo vetorial se o driver falhar.

Execute `python exemplo_primeira_pessoa.py --gl` para testar a etapa 1.3.
Sem a opção, a partida continua vetorial. O modo experimental mantém a malha
e os shaders no contexto OpenGL durante a partida. A resolução interna fica
em 960 × 600. A janela compõe a mira e o mapa após a leitura dos pixels.
O reflexo do piso é simulado e pode mostrar luzes atrás de paredes.

Medição local no Windows com WGL, incluindo atualização, leitura, HUD e
desenho em memória com FastSurface a 96 DPI. A câmera girou 0,01 rad por
quadro na posição inicial. Após cinco quadros de aquecimento, a média de
60 quadros foi 43,64 ms no modo vetorial e 32,75 ms no OpenGL. Os efeitos
visuais diferem entre os modos. Ainda faltam medir a apresentação na janela,
reduzir as cópias, validar GLX e conferir os eventos interativos da etapa 1.3.

### Avanço das etapas 1.3, 2 e 3 no Windows

Execute `python exemplo_primeira_pessoa.py --gl --pbr --stats`. Use WASD
para iniciar a medição. O painel mostra FPS médio e tempos p50, p95 e p99
dos últimos 600 intervalos ativos entre pinturas distintas (WM_PAINT).
Isso mede a entrega ao GDI, sem sincronização com a varredura do monitor.
Pausas não entram na média. O painel depende do backend Win32.

- [x] Ler BGRA no WGL e enviar ao GDI com StretchDIBits, incluindo escala
  e recorte. Ainda há leitura da GPU para a CPU.
- [x] Comparar `--gl` com `--light` (luz pontual que acompanha o jogador)
  e `--pbr` (mesma luz com GGX, rugosidade e metalicidade por cor).
  Use `--no-reflections` para remover o reflexo simulado do piso.
- [ ] Adicionar sombras, transmissão do vidro e reflexos com oclusão.
  A luz atual pode atravessar paredes. Validar GLX e a partida interativa.

Nova comparação local em memória nas mesmas condições acima, 960 × 600,
96 DPI, cinco quadros de aquecimento e média de 60 quadros com giro.
O caminho anterior mediu 26,27 ms e o BGRA mediu 10,74 ms sem luz móvel,
11,48 ms com luz difusa e 15,09 ms com PBR. O ensaio exclui a apresentação
na janela e não comprova o perfil de 60 FPS. Para testar a integração,
defina `PYMTIGER_TEST_GL=1` e execute
`python -m unittest discover -s tests -p test_aurora_gl.py -v`.

Exemplo de captura isolada. O mapa orienta o movimento. As malhas da cena
são fornecidas separadamente. A posição (x, y) vira (x, 0.5, y) em 3D.

```python
from pymtiger.first_person import Camera
from pymtiger.scene import Mesh, Scene3D

camera = Camera(["....", "...#", "...."], 1.5, 1.5)
scene = Scene3D()
scene.add(Mesh.box(), position=(3.5, .5, 1.5))
rgba = scene.render_pc(camera=camera, width=160, height=90, driver="auto")
assert len(rgba) == 160 * 90 * 4
```

Os pixels começam na linha inferior. A captura recria recursos e lê pixels
de volta para a CPU. Reservar esse caminho para imagens e testes.

Ensaio curto na janela Win32 com PBR e painel ativos, sem captura do mouse,
giro de 0,01 rad por atualização e 100 intervalos desde a abertura. Média
de 39,87 FPS, p50 de 24,44 ms, p95 de 36,46 ms e p99 de 40,36 ms.
O p95 excedeu o orçamento de 16,67 ms. Falta executar o percurso completo.

### Etapas seguintes

| Ordem | Entrega | Critério de aceite |
|---|---|---|
| 2. Materiais e luz | Levar PBR, metais, vidro e luzes móveis à Aurora. Adicionar sombras suaves, reflexos dinâmicos, antisserrilhamento, SSAO, HDR, exposição, bloom, névoa e luz volumétrica em incrementos separados. | Comparar capturas com a câmera e a luz em movimento. Registrar custo e permitir desligar cada efeito. |
| 3. Fluidez | Monitor de FPS, descarte fora do campo de visão, LOD, instancing, batching, cache de geometria e materiais, resolução dinâmica, VSync e limite de FPS. | Medir cada otimização no percurso abaixo. Verificar que objetos fora da tela ainda contribuem para sombras e reflexos. |
| 4. Recursos | Importar glTF/GLB, modelos, UV, texturas, mapas de normal, relevo e rugosidade. Carregar em segundo plano e liberar o cache de texturas. | Abrir um modelo texturizado, reutilizá-lo e descarregá-lo. Testar arquivo inválido e textura ausente sem bloquear a janela. |
| 5. Física e animação | Passo fixo, corpos 2D/3D, gravidade, massa, atrito, elasticidade e colisões. Controlador com corrida, salto, agachamento, escadas e câmeras em primeira e terceira pessoa. Animação esquelética, clipes e transições. | Repetir o mesmo percurso em 30 e 120 FPS, comparar posições e testar transições sem atravessar paredes. Preservar a sinuca. |
| 6. Áudio, partículas e IA | Som espacial, música e mixagem, emissores com limite de partículas, navegação, busca de caminhos e estados de NPCs. | Um personagem desvia de obstáculos, produz som posicional e ativa partículas. Repetir sem dispositivo de áudio. |
| 7. Editor | Estender o Studio com hierarquia, seleção, transformações, inspetor de materiais, luzes, recursos, animação, desfazer, prévia, depuração e exportação. | Editar, salvar, reabrir e executar uma cena preservando referências e propriedades. |
| 8. Distribuição | Empacotar biblioteca, shaders, recursos e projeto exportado. Documentar drivers, compatibilidade e migração. | Instalar em ambientes limpos de Windows e Linux, testar OpenGL e CPU e verificar a exportação web nos recursos compatíveis. |

### Etapas 4 a 8 • integração experimental 1.4.0

O [Studio 3D](docs/studio3d.md) compartilha cenas JSON com a prévia Scene3D
e o exemplo opcional `exemplo_play3d.py`. A Aurora continua no motor original.

- 4. Importação assíncrona glTF/GLB, texturas e UV pelo complemento. Cache por
  sessão. Falta verificar mapas de relevo e descarregamento individual.
- 5. Bullet a 120 Hz, caixas, esferas, cápsula e animação Actor. Comparação
  30/120 para queda livre com contato. Faltam percurso completo, colisão
  agachada e integração de física 2D no editor.
- 6. NPC por grade, passos posicionais, música e até 128 partículas.
  Falta avaliar mixagem em equipamento de áudio real.
- 7. Editor Tk, hierarquia, inspetor, desfazer, prévia, depuração e JSON.
  A planta é simplificada e não há edição de ossos.
- 8. ZIP de jogo, WebGL estático, wheel e sdist. Verificar a publicação
  separadamente. Testes em `tests/test_studio3d.py`.

### Medição de desempenho

A malha estática da Aurora usa índices OpenGL de 16 ou 32 bits quando
economizam espaço. Na cena inicial, os buffers de geometria passaram
de 1.625.664 para 1.187.428 bytes, incluindo índices. A montagem usa
um dicionário temporário na CPU. Para comparar os pixels com a
triangulação anterior, execute a suíte com PYMTIGER_TEST_GL=1
(tests/test_mesh_buffers.py). A economia de bytes não mede FPS.

Com `renderer.pixels(camera, culling=True)`, a câmera testa caixas de
até 96 triângulos contra os seis planos de visão. Intervalos adjacentes
são unidos e reutilizados enquanto a câmera e a projeção permanecem
iguais. Consulte `renderer.submitted // 3` após o desenho para contar os
triângulos enviados. Na posição inicial da Aurora a 640 × 400, foram
11.366 de 16.934. O recurso é opcional porque o custo de testar caixas
e emitir várias chamadas de desenho pode superar a economia na GPU.

Metas por perfil, ainda sem medição em partida completa. Econômico 30 FPS
(33,33 ms), equilibrado 60 FPS (16,67 ms), alto desempenho 120 FPS (8,33 ms)
e competitivo 144 FPS (6,94 ms). Priorizar o equilibrado.

Após 10 s de aquecimento, repetir três vezes um percurso de 60 s a 1280×720
com caminhada, giro e passagem pelo vidro. Registrar GPU, driver, CPU, VSync,
resolução interna, efeitos, FPS médio e tempos p50, p95 e p99 entre apresentações.
Considerar o perfil atendido quando o p95 ficar dentro do orçamento em cada
execução. Reportar separadamente o tempo de preparação em Python.

## Beta 0.5.0b1

Aplicações de uso geral com páginas, formulários, ações e tabelas no desktop e na web local. Os exemplos são `exemplo_universal.py` e `exemplo_galeria.py`. A prévia inclui persistência JSON opcional, VectorView e os controles descritos no README.

A prévia inclui transporte Wayland direto experimental sem SDL2, abas com campos, navegação pelo catálogo de arquivos, transições de página, árvores de acessibilidade opcionais, renderização OpenCL de quadros com fonte própria e edição de grupos Unicode comuns. Consulte as opções no README.

### Validação restante

- Exercitar leitores de tela reais, ações acessíveis e edição de texto. Confirmar o comportamento de múltiplas janelas e a atualização das árvores com diálogos abertos.
- Validar em Linux físico, com diferentes compositores e monitores. Na 1.1.0, testar a integração com wl-clipboard, IMEs e escalas fracionárias em sessões distintas. O teste em WSL confirma a resposta do compositor após o envio do quadro.
- Ampliar a segmentação Unicode e a composição de escritas complexas. Comparar a qualidade e o custo de OpenCL e CPU em mais dispositivos. X11, texto do sistema e SVG bruto permanecem fora do renderizador OpenCL de quadros.

### Revisão de regressões

- Cobertos em testes de fonte e edição os acentos decompostos, larguras variáveis, linhas longas de diálogos, cursor e seleção, finais de linha CRLF e preservação de refazer após exclusão sem efeito.
- O decodificador de miniaturas verifica assinatura e posição do cabeçalho PNG.
- O editor indica conteúdo oculto à esquerda e agrupa acentos e sequências emoji comuns ao mover, selecionar e apagar.

## Entrega 0.5.0.dev1

- Disponíveis em prévia os símbolos de processo, seletor, grupos, telemetria, fila, transições e janela nativa com edição de cor. Consulte `exemplo_processos.py`.
- Pendências para estabilização incluem métricas reais de fonte, leitor de tela, ensaio contínuo de uma hora com latência e memória, comparação de imagens e confirmação da matriz de testes no GitHub Actions.

Objetivo: criar interfaces industriais componíveis em Python. A aplicação fornece dados e ações. A biblioteca define componentes, desenho, disposição, temas e eventos. A superfície de exibição fica isolada.

## 0.2 • Primeiro núcleo independente

- Preservar Signal, histórico limitado, limites e três paletas. Eliminar a dependência de Tcl/Tk.
- Compor instrumentos em Dashboard, desenhar em SVG e permitir extensões por Instrument. Oferecer visualização local opcional com comandos Python.
- Aceite: instalar o wheel em diretório limpo, gerar SVG sem monitor, verificar XML, perda de dados, alarmes e comandos da simulação. Inspecionar a interface em navegador separadamente.

## 0.3 • Desktop Linux e acessibilidade

- Controle Toggle disponível no navegador e no X11 com estado textual, ativação por teclado e exemplo de pausa em `exemplo_controles.py`. O navegador expõe o estado por `aria-pressed`. A verificação com leitor de tela continua pendente.

- Implementado no código em desenvolvimento — lista de desenho para Dashboard, Metric, Gauge, Tank e Trend, renderizador SVG separado e exemplo de bateria solar.
- Protótipo disponível — janela X11 via libX11 e ctypes, com Cairo e librsvg. A libX11 gerencia o protocolo e a conexão. O exemplo solar aceita `--backend x11`. Wayland direto segue em estudo.
- Implementados foco, teclado, clique com cancelamento e redimensionamento proporcional. Pendentes métricas tipográficas, acessibilidade e validação visual em múltiplas escalas.
- Aceite: abrir e fechar sem navegador no Linux, percorrer controles por Tab, testar 100%, 150% e 200% com nomes longos, alto contraste e leitor de tela.

## 0.4 • Sinóticos e componentes

- Criar bomba, válvula, motor, tubulação e seletor com estados desconhecido, manual, automático e falha. Adicionar grade com agrupamentos e editor de paleta.
- Aceite: montar dois processos diferentes pela API pública, testar símbolos em três temas e distinguir falhas sem depender de cor.

## 0.5 • Telemetria e alarmes

- Diagnóstico por fila com `Inbox.stats()`. No Windows 11 com Python 3.14, o ensaio de 30 s com 12 instrumentos gerou 300 SVG e processou 30.000 amostras sem descartes, rejeições ou atrasos. Média de 9,216 ms por lote, incluindo 7,726 ms de SVG. A pintura em tela permanece pendente.

- Reconhecimento bloqueado no vencimento da leitura, com regressão de reconexão. Ensaio reproduzível em `tools/carga_telemetria.py`. A execução curta de 30 segundos no Windows processou 30.000 amostras sem perdas ou atrasos. A execução de uma hora permanece pendente.

- Introduzir amostras com horário, qualidade e origem, expiração, histerese, reconhecimento e registro de transições. Separar aquisição e desenho por fila limitada.
- Aceite: reproduzir atraso, duplicação, perda e reconexão sem mostrar valor antigo como atual. Medir memória e latência com 100 sinais a 10 Hz por uma hora em hardware identificado.

## 1.0 • Estabilização

- Validar Linux e Windows em integração contínua, publicar referência de API, galeria, política de compatibilidade e guia de migração.
- Aceite: instalar em ambiente limpo, executar exemplos e comparar imagens de referência. Integrações reais exigem projeto independente de autorização e segurança operacional.

## Decisões visuais

Cabeçalho curto e ações agrupadas conforme [GNOME Header Bars](https://developer.gnome.org/hig/patterns/containers/header-bars.html). Ícones monocromáticos de traços simples inspirados em [GNOME UI Icons](https://developer.gnome.org/hig/guidelines/ui-icons.html). Visão geral antes do histórico e unidades explícitas conforme as [práticas do Grafana](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/best-practices/).
