# PyMTiger • roteiro de engenharia

## Estabilização local 1.5.1

- [x] Consolidar DataStream, serial, Modbus, FTDI e USB em uma distribuição
  distinta das três variantes locais 1.5.0. Gerar com `python -S backend.py`.
- [x] Gerar a [referência](docs/api.md) com `python -S -m tools.reference`
  usando a versão do manifesto. Conferir os nomes públicos e o caminho do
  wheel no teste de regressão.
- [x] Isolar o exemplo de boas-vindas no verificador, evitando acesso a USB.
  Instalações locais por fonte e wheel passaram no Windows 11 com Python 3.13.15.
- [x] Suíte local com 361 aprovações e 25 testes ignorados. No wheel,
  10 testes de comunicação passaram e um foi ignorado.
- [x] Ensaio curto de telemetria com 12 instrumentos em 10 s.
  Todas as 10.000 amostras foram aceitas, sem atraso de lote.
  Foram gerados 100 SVG, com p95 de 32,675 ms por lote e pico de
  2.360.249 bytes rastreados pelo Python.

### Validações em aberto

- [x] Conferir os novos módulos e testes no índice do Git. A instalação
  offline da 1.6.0.dev1 a partir de uma exportação limpa do índice
  passou em `tools/conferir_pacote.py` no Windows com Python 3.13.15.
- [x] Verificar também a prévia do índice com as alterações locais de
  edição, testes, telemetria e roteiro. O wheel instalado offline passou
  no verificador e nos 8 testes de comandos com Python 3.13.15 e `-I`.
  Para importar o exemplo, a cópia temporária de testes incluiu
  `exemplo_comandos.py` ao lado de `test_commands.py`.
- [x] Instalar o wheel e reinstalar pelo sdist local 1.6.0.dev1 em venv
  novo no Windows, sem índice ou dependências. Nos dois casos,
  `python -I tools/conferir_pacote.py` confirmou módulos, API e tutorial.
- [ ] Repetir a instalação a partir do commit de distribuição em checkout
  limpo, incluindo as alterações de edição e telemetria fora do índice.
- [x] Medir pintura no Windows com `python -m tools.benchmark_panel_fps --dwm`
  em pc-gl, 960 × 630 px, 150 quadros por cenário, durante a carga.
  Cursor, deslocamento (`--pan`) e zoom (`--zoom`) atingiram respectivamente
  74,4, 60,3 e 74,2 FPS em média. Os tempos p95 foram 21,094, 19,527 e
  17,809 ms, todos acima dos 16,67 ms por quadro a 60 FPS.
- [x] Repetir os três cenários com `--dwm --cpu` durante a carga, na mesma
  resolução e com 150 quadros por cenário. Cursor, deslocamento e zoom
  atingiram 16,4, 12,8 e 9,3 FPS, respectivamente. O p95 foi de 71,878,
  91,506 e 132,481 ms. O zoom teve o maior custo em CPU.
- [x] Comparar o Monitor local conectado em GDI (640 × 380) e Edge
  (900 × 640). Campo, ações, aviso e rodapé visíveis sem cortes.
  No HTML local após carregamento, seis verificações com eventos sintéticos
  passaram (dica, Escape, foco da paleta, filtro, Enter e Ctrl+J).
  Os envios foram interceptados antes de chegar ao servidor.
- [x] Conferir o relatório de uma hora no Windows 11 com Python 3.13.15,
  100 sinais a 10 Hz e 12 instrumentos. Foram aceitas 3.600.000 amostras
  sem descartes ou rejeições e gerados 36.000 SVG. O ensaio falhou com
  106 lotes fora do prazo de 100 ms (0,29%). P95 de 34,480 ms, p99 de
  54,403 ms e pico de 399,152 ms por lote. A memória rastreada cresceu
  10.569.383 bytes após o aquecimento e atingiu pico de 15.084.670 bytes.
- [x] Classificar cada lote vencido uma única vez pelo momento em que
  passou do prazo (antes do início, na aquisição ou na etapa SVG).
  Relógio simulado em `tests/test_carga.py`, com e sem instrumentos.
- [x] Conferir a segunda hora de telemetria sem benchmark simultâneo.
  Com 12 instrumentos, foram aceitas 3.600.000 amostras, sem descarte
  ou rejeição, e gerados 36.000 SVG. Dos 36.000 lotes, 2 perderam o prazo
  (0 antes do início + 0 na aquisição + 2 durante o SVG). P95 de 31,057 ms,
  p99 de 42,874 ms e pico de 95,138 ms por lote. O prazo considera também
  o atraso no início. O pico do SVG foi de 86,679 ms. Houve outras atividades
  na máquina, inclusive testes funcionais. A contagem caiu de 106 para 2,
  sem demonstrar a causa da diferença.
- [x] Reutilizar as abscissas de curvas de até 1.024 amostras e evitar
  a segunda cópia dos pares de coordenadas. Em duas execuções de 10 s
  com 12 instrumentos, a média por SVG passou de 7,197 para 6,093 ms
  e o p95 por lote de 13,452 para 12,073 ms. Ambas aceitaram 10.000
  amostras sem atraso. O ensaio curto não preenche todo o histórico.
- A primeira repetição após a mudança nas curvas foi interrompida.
  Último registro aos 119,9 s, com 1.200 lotes e 120.000 amostras sem
  atrasos. Sem relatório final, não entra na comparação de uma hora.
  A nova execução registra o progresso em `.test-env/curvas_hora.log`
  e reserva `.test-env/curvas_hora.json` para o resultado completo.
  A repetição teve carga simultânea dos três percursos da Aurora.
  Nos próximos ensaios com `--progresso`, o log também informa o percentual
  e os segundos restantes a 10 lotes/s, inclusive no último período parcial.
  Aos 1.829,9 s, a repetição já tinha 1.830.000 amostras aceitas e sete
  prazos vencidos durante a etapa SVG. O instante do vencimento por si
  só não identifica a causa. Nas próximas execuções, `pior_atraso` no JSON
  separa o início em relação ao horário previsto, aquisição, geração SVG
  e excesso sobre o prazo do lote mais atrasado. Sem atraso, vale `null`.
- [x] Formatar cada par da curva SVG em uma operação. Com `tracemalloc`,
  1.000 formatações de 240 pontos passaram de 631 para 351 ms, com texto
  idêntico. O teste de regressão cobre arredondamento, expoentes e zero
  negativo. A mudança é posterior ao início de `curvas_hora.log` e exige
  outra execução para medir o efeito no prazo dos lotes.
- [x] Remover a referência circular da função recursiva em `Drawing.replay`.
  No CPython, com a coleta de ciclos desligada, nenhuma das 100 superfícies
  SVG de um painel de 12 instrumentos permaneceu viva após a liberação.
  O teste de regressão verifica também a abertura e o fechamento do grupo.
  A execução `curvas_hora` já estava em andamento antes desta correção.
- [ ] Reduzir atrasos durante a geração do SVG e repetir a prova de uma
  hora. O critério de zero lotes vencidos ainda falhou.
- [ ] Validar em bancada USB, FTDI, RS-232, temporização RTS de RS-485
  e reconexão Modbus em equipamentos físicos.

## Versão 1.6.0 • da menor para a maior criticidade

| Ordem | Entrega | Critério de aceite |
|---|---|---|
| 1 | Tooltips e avisos existentes | Verificar foco, duração e dispensa na Web e no desktop. |
| 2 | Barra de status | Exibir estado da conexão e atualizar sem perder o foco. |
| 3 | Barra de ferramentas | Reordenar e desativar ações sem duplicar callbacks. |
| 4 | Atalhos centralizados | Resolver conflitos preservando os atalhos de edição. |
| 5 | Paleta de comandos | Buscar e executar as ações disponíveis pelo teclado. |
| 6 | Central de notificações | Registrar avisos e limitar o histórico por sessão. |
| 7 | Histórico de ações | Testar desfazer e refazer sem repetir comandos físicos. |
| 8 | Edição e acessibilidade | Validar seleção, rolagem, IME e navegação por teclado. |

### Prévia local 1.6.0.dev1

- [x] Integrar atalhos, busca, barra reordenável, avisos e histórico local
  ao fluxo de ações. Exemplo em `exemplo_comandos.py` e testes em
  `tests/test_commands.py`. O histórico de estado é acessível por API.
- [x] Conferir capturas GDI em memória e Web no Edge do exemplo simulado.
- [x] Testar conflito de gravação entre processos, rollback de transação
  interrompida e renovação do identificador WSGI em GET.
- [ ] Conferir foco e dispensa em janelas reais, IME, leitor de tela e
  paridade do teclado nos navegadores e sistemas de destino.

As duas primeiras etapas do plano original, inventário e empacotamento,
foram antecipadas para a estabilização. As pendências específicas seguem abaixo.

## Prioridades atuais — texto, Web e Linux

### Urgente — campos nativos (em andamento)

- [x] Posicionar o cursor e selecionar por arraste em campos simples de uma linha.
  Preservar Shift+setas, Ctrl+A/C/X/V e recolher a seleção com as setas.
- [x] No X11, manter UTF-8 via XIM, interpretar símbolos Unicode sem XIM
  e integrar a área de transferência via `xclip` opcional.
- [x] Preservar a seleção e a cópia local se o xclip falhar. Distinguir
  uma leitura com erro de uma área de transferência vazia. Falhas simuladas
  em `tests/test_commands.py`.
- [ ] Validar cópia e colagem entre aplicativos, teclas mortas, IME e layouts
  não latinos em Linux real.
- [x] Seleção por arraste entre linhas visíveis de TextArea, inclusive reversa.
- [x] Cobrir deslocamento horizontal com acentos decompostos, rolagem automática
  nos dois sentidos e seleção fora do campo com mouse e toque Wayland simulado.
  Soltar uma seleção sobre outro campo preserva o conteúdo do destino.
- [ ] Conferir o arraste com mouse e tela sensível ao toque em hardware real.

### Urgente — sessões Web (em andamento)

- [x] Tornar configuráveis os padrões de 256 sessões por processo e uma hora
  de inatividade. Vincular a sessão opcionalmente à identidade do servidor WSGI.
- [x] Login WSGI opcional via HTTPS, PBKDF2, bloqueio por conta,
  troca do identificador ao entrar, saída e revogação.
- [x] Compartilhar sessões WSGI entre processos no mesmo host com
  `session_db` opcional em SQLite. Verificar troca de processo, rotação,
  expiração, limite global, revogação e conflitos em `tests/test_shared_sessions.py`.
- [ ] Revisão independente de segurança.
- [x] Estado JSON por conta WSGI em SQLite com transações, esquema inicial
  versionado e detecção de conflito entre sessões da mesma conta.
- [x] Validar conflito entre processos e rollback em `tests/test_commands.py`.
  Conferir criação e reabertura do esquema 1 e preservação de bancos alheios
  ou de versão futura em `tests/test_user_state_schema.py`.
- [ ] Validar migração com dados quando houver uma segunda versão do esquema.

O servidor HTTP embutido mantém sessões em memória. Login local exige WSGI com HTTPS.
Restringir o uso a ambientes locais ou redes internas controladas.

### Wayland direto — saída do experimental

- [ ] Validar sem XWayland em GNOME e KDE, com teclado, IME, clipboard,
  toque, redimensionamento, escala fracionária e troca de monitor.
- [x] Testar cancelamento de repetição, composição e controles ao perder foco.
- [x] Simular desconexão, nova conexão e encerramento repetido em
  `tests/test_wayland.py`, incluindo liberação de descritores recebidos
  quando a mensagem de controle chega truncada.
- [ ] Conferir reconexão e encerramento em Linux físico, registrar os
  resultados e atualizar a documentação antes de promover a estável.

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
- [x] Estimar a memória das pilhas após 100 inserções, 100 ações de desfazer
  e uma substituição integral isolada em `tools.benchmark_editor`. A soma de
  `getsizeof` exclui o texto atual e conta objetos compartilhados uma vez.
  Em 1.000 linhas, as estimativas foram 13,5 KiB, 13,5 KiB e 22,8 KiB,
  respectivamente. Esses valores dependem do interpretador.
- [x] Preservar sílabas Hangul decompostas e mistas nas setas e no
  retrocesso. Conferidas as 11.172 sílabas modernas decompostas em NFD
  e a recomposição de cada grupo em NFC. Isso não valida o IME.
- [x] Medir a latência da fila de mensagens até EndPaint no editor Win32
  com `python -m tools.benchmark_editor_win32`. Em 1.000 linhas, após 10
  eventos de aquecimento, 50 inserções e 50 retrocessos alternados tiveram
  mediana de 12,785 ms, p95 de 19,940 ms e p99 de 25,669 ms durante o
  ensaio de telemetria. Cada pintura foi conferida contra o texto esperado.
  A medição exclui teclado físico e varredura do monitor.
- [ ] Avaliar acessibilidade do editor e repetir a medição no Linux.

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
- [x] Exercitar em teste automatizado o reinício com R durante movimento
  e arraste e o pedido de fechamento com Esc em `tests/test_aurora_route.py`.
  O teste com teclado físico ainda está pendente.
- [x] Verificar em uma sessão WGL com PBR a redução para 720 × 480 e o
  retorno a 960 × 600. Em `tests/test_aurora_gl.py`, o buffer interno
  permanece em 960 × 600, o movimento relativo altera a imagem e R
  restaura os pixels iniciais. O teste chama os controles diretamente.
- [ ] 1.3 Reutilizar contexto, shaders e geometria em WGL e GLX. Atualizar
  a câmera por quadro, medir o intervalo entre apresentações e testar
  redimensionamento, captura do mouse, perda de foco e Esc. Manter opção
  de voltar ao modo vetorial se o driver falhar.

- [x] Percorrer a rota até o portal e reiniciar na mesma sessão OpenGL.
  Com `PYMTIGER_TEST_GL=1`, `test_portal_and_restart_in_one_session` usa
  controles simulados a 30 FPS e renderização PBR fora da tela a 160 × 100.
  Confere colisões, mensagem de vitória e restauração dos pixels e textos
  iniciais com R. A entrada física de teclado continua pendente nessa rota.

- [x] Testar a entrada da Aurora em uma janela Win32 oculta com WGL e PBR.
  `test_win32_keyboard_and_focus` envia mensagens sintéticas de teclado,
  perda de foco e temporizador. Confere a parada após perder o foco,
  o giro com a seta direita, a rota até o portal, R e o fechamento com Esc.

- [x] Em `test_win32_mouse_capture_recovery`, verificar o giro da câmera e
  a mudança dos pixels com WGL e PBR. Simular falhas de leitura e de
  recentralização do cursor, conferir a liberação e retomar a captura
  ao recuperar o foco. As chamadas de cursor são simuladas.

- [x] Conferir a tela da Aurora no Windows após a seta direita. Nas capturas
  de 19/12/2026 às 22h34min42s e 22h35min22s (1218 × 797), a cena mudou
  em 4.873 dos 6.084 pontos amostrados no corredor. Objetivo, minimapa e
  atalhos ficaram legíveis na segunda captura. A comparação não mede
  latência nem isola a entrada do mouse.

Execute `python exemplo_primeira_pessoa.py --gl` para testar a etapa 1.3.
Sem a opção, a partida continua vetorial. O modo experimental mantém a malha
e os shaders no contexto OpenGL durante a partida. A resolução interna fica
em 960 × 600. A janela compõe a mira e o mapa após a leitura dos pixels.
O reflexo do piso é simulado. No OpenGL, as paredes do mapa bloqueiam
o reflexo das luminárias e a luz direta. O vidro permanece visualmente
opaco, mas a luz externa atravessa os vãos dos caixilhos.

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
- [x] Bloquear luz direta e reflexos do piso nas paredes da Estação Aurora.
  O shader percorre a grade 2D (até 32 × 32 células). O teste
  `test_wall_occlusion` compara pixels com e sem barreira em OpenGL,
  incluindo luz difusa e PBR. Os 19 testes da Aurora passaram no Windows.
- [x] Simular a entrada de luz externa pelo vidro no piso com `--light`
  ou `--pbr`. A projeção respeita os montantes e a travessa.
  `test_window_light` compara pixels com e sem janelas ativas. Os 20
  testes da Aurora passaram no Windows com OpenGL.
- [x] Projetar sombras dos dois peitoris fora da grade com luz direta
  e luz das janelas no OpenGL. O motor aceita até oito caixas alinhadas
  aos eixos. `test_object_shadows` verifica cada fonte em modo difuso e PBR.
- [x] Projetar luz dinâmica das janelas no piso, nas paredes e nos peitoris.
  O ângulo varia em ciclos de 60 segundos de atualização do jogo, pausa
  quando a simulação para e volta ao início com R. O teste
  `test_dynamic_window_wall` verifica a incidência na parede em modo
  difuso e PBR. Os 22 testes da Aurora passaram no Windows com OpenGL.
- [x] Reutilizar a imagem 3D quando só o HUD ou o tamanho da janela muda.
  A Aurora mantém um quadro em memória por sessão. Para reduzir a leitura
  da GPU em movimento, use `python exemplo_primeira_pessoa.py --pbr --render-scale 75`.
  A escala por eixo aceita 50, 75 e 100 (padrão). O HUD mantém a resolução
  da janela. A cena pode perder nitidez nas escalas menores.
  Os 24 testes da Aurora passaram com OpenGL no Windows.
- [ ] Validar GLX e a partida interativa com teclado e mouse físicos.

Ensaio local Win32 com janela lógica de 1280 × 720, BGRA, PBR, reflexos
e sol variável. Medição de `Game.refresh()` em 120 quadros após 10 de
aquecimento, com câmera em `route(camera, i/12)` e fase solar `i/120`.

| Escala | Imagem 3D | Bytes por leitura | Média (ms) | p95 (ms) |
|---|---|---:|---:|---:|
| 100% | 1280 × 720 | 3.686.400 | 9,14 | 13,95 |
| 75% | 960 × 540 | 2.073.600 | 3,87 | 4,36 |
| 50% | 640 × 360 | 921.600 | 1,83 | 2,25 |

O ensaio exclui a pintura e a espera entre quadros.

- [x] Reutilizar o bitmap GDI da Aurora entre pinturas com a mesma região
  e DPI, redesenhando a cena e o HUD. O percurso agora inclui o ciclo solar.
- [x] Medir na janela com `python -m tools.benchmark_aurora --render-scale 75`.
  Iris Xe, driver 32.0.101.7088, janela 1280 × 720, cena 960 × 540,
  PBR e reflexos, sem perda de foco. Após 10 s de aquecimento, três
  percursos de 60 s. Tempos em ms, médias nas quatro últimas colunas.

| Percurso | Intervalos | FPS | p95 | Espera pelo timer | Preparação | Fila WM_PAINT | Pintura |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 2.381 | 39,67 | 34,50 | 8,89 | 10,20 | 0,15 | 5,96 |
| 2 | 2.379 | 39,64 | 34,20 | 9,28 | 9,92 | 0,15 | 5,87 |
| 3 | 2.375 | 39,58 | 34,74 | 9,11 | 9,87 | 0,15 | 6,13 |

- [x] Agendar a Aurora no Win32 com relógio monotônico a 60 Hz, descontando
  o trabalho do quadro e reiniciando o prazo após atrasos de um período.
  Mesmo comando e configuração acima, sem perda de foco. Tempos em ms.

| Percurso | Intervalos | FPS | p95 | Espera | Preparação | Fila WM_PAINT | Pintura |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 3.318 | 55,29 | 21,74 | 1,22 | 10,84 | 0,16 | 5,86 |
| 2 | 3.335 | 55,58 | 21,56 | 1,00 | 11,28 | 0,15 | 5,56 |
| 3 | 3.388 | 56,47 | 21,39 | 1,42 | 10,81 | 0,14 | 5,34 |

- [x] Agrupar as 69 células ocupadas do minimapa em 31 retângulos e reutilizar
  os comandos por escala. Marcador e direção permanecem dinâmicos.
  Windows, escala de 75%, PBR, reflexos e sol dinâmico, sem perda de foco.
  Três percursos de 60 s, tempos em ms.

| Percurso | Intervalos | FPS | p95 | Espera | Preparação | Fila WM_PAINT | Pintura |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 3.414 | 56,89 | 21,06 | 1,33 | 11,09 | 0,16 | 4,99 |
| 2 | 3.417 | 56,95 | 21,00 | 1,20 | 11,09 | 0,16 | 5,11 |
| 3 | 3.476 | 57,92 | 20,37 | 2,00 | 10,37 | 0,15 | 4,74 |

- [x] Reutilizar o buffer de leitura e a função glReadPixels por renderizador.
  A saída permanece uma cópia imutável. Windows, escala de 75%, PBR, reflexos
  e sol dinâmico, três percursos de 60 s, tempos em ms. A pintura também
  variou entre sessões, portanto o ganho isolado do buffer é desconhecido.

| Percurso | Intervalos | FPS | p95 | Espera | Preparação | Fila WM_PAINT | Pintura |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 3.601 | 60,00 | 18,24 | 5,51 | 7,75 | 0,12 | 3,29 |
| 2 | 3.601 | 60,00 | 18,14 | 5,70 | 7,60 | 0,11 | 3,25 |
| 3 | 3.601 | 60,00 | 18,33 | 5,43 | 7,91 | 0,12 | 3,20 |

- [x] Medir o p95 por etapa e as médias nos intervalos iguais ou superiores
  ao p95 do percurso. Nova sessão Win32 a 75% na Iris Xe, três percursos
  de 60 s sem perda de foco. Os 10.447 intervalos tiveram medição completa.
  As quatro últimas colunas mostram médias em ms apenas no grupo lento.

| Percurso | FPS | p95 (ms) | Lentos | Espera | Preparação | Fila WM_PAINT | Pintura |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 57,61 | 20,39 | 173 | 0,64 | 13,49 | 0,18 | 6,95 |
| 2 | 58,04 | 20,21 | 175 | 0,81 | 13,20 | 0,18 | 6,98 |
| 3 | 58,44 | 20,01 | 176 | 0,94 | 13,10 | 0,18 | 6,69 |

- [x] Separar o tempo de CPU em `pixels` fora de `read` (envio), em
  `read` (leitura) e no restante da preparação. Win32, Iris Xe, 75%,
  três percursos de 60 s sem perda de foco. As quatro últimas colunas
  são médias em ms dos intervalos a partir do p95 de cada percurso.

| Percurso | FPS | p95 (ms) | Envio | Leitura | Restante | Pintura |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 58,56 | 19,77 | 0,07 | 12,44 | 0,14 | 6,34 |
| 2 | 58,81 | 19,66 | 0,07 | 12,85 | 0,14 | 6,24 |
| 3 | 58,49 | 19,85 | 0,07 | 12,79 | 0,14 | 6,47 |

- [x] Medir a cena na GPU até antes de ler os pixels com `GL_TIME_ELAPSED`.
  Use `python -m tools.benchmark_aurora --render-scale 75 --gpu-time`.
  Win32, Iris Xe, três percursos de 60 s sem perda de foco. Houve 10.486
  amostras em 10.486 intervalos. Tempos em ms. As três últimas colunas
  mostram médias nos quadros a partir do p95 do intervalo.

| Percurso | FPS | p95 do intervalo | GPU média | GPU p95 | GPU lenta | Leitura nos lentos | GDI nos lentos |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 58,13 | 20,12 | 6,78 | 9,98 | 8,29 | 13,01 | 6,57 |
| 2 | 58,23 | 19,98 | 6,84 | 9,67 | 8,45 | 13,13 | 6,55 |
| 3 | 58,40 | 19,90 | 6,74 | 9,74 | 8,20 | 12,77 | 6,51 |

A leitura inclui espera pela GPU, transferência e cópia para bytes.
Há sobreposição com o tempo da GPU. A diferença entre os dois tempos
não isola a transferência. A consulta é opcional e pode afetar o intervalo.

- [x] Separar escala, HUD e BitBlt na pintura GDI.
- [x] Testar leitura BGRA empacotada em little-endian e reutilizar até
  16 fontes do HUD por bitmap de apresentação.
- [ ] Reduzir a variação entre apresentações e confirmar p95 de até 16,67 ms.

`python -m tools.benchmark_aurora --render-scale 75` sem consulta de GPU,
Iris Xe, janela 1280 × 720, cena 960 × 540, três percursos de 60 s.
Houve 10.801 amostras GDI. O aviso de perda de foco apareceu após o
encerramento do terceiro percurso. Tempos em ms, com médias nas últimas
quatro colunas para os intervalos iguais ou superiores ao p95.

| Percurso | Intervalos | FPS | p95 | Leitura | Escala | HUD | BitBlt |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 3.601 | 60,00 | 18,43 | 10,07 | 1,03 | 1,29 | 0,84 |
| 2 | 3.600 | 60,00 | 18,32 | 10,04 | 1,04 | 1,28 | 0,85 |
| 3 | 3.600 | 60,00 | 18,39 | 10,11 | 1,14 | 1,44 | 0,92 |

As medições cobrem as chamadas GDI sem sincronização adicional. A pintura
também inclui preparação e liberação de recursos. O ensaio não isola o
ganho de cada mudança. A leitura inclui a espera da GPU e continua sendo
a etapa mais longa. Nenhum percurso atingiu a meta de p95.

Suíte de Aurora, janela de jogo, primeira pessoa, camadas Win32 e rasterização
com OpenGL habilitado. Windows passou em 55 testes. Ubuntu via WSL 2 passou
em 48 e ignorou 7. Linux físico, teclado e mouse físicos seguem pendentes.

### Aurora no Win32 com preparação antecipada

Ensaio na Iris Xe a 75%, três percursos de 60 s por modo após aquecimento.
Primeiro foi executado `python -m tools.benchmark_aurora --render-scale 75 --render-lead-ms 15`
e depois o controle sem `--render-lead-ms`. Cada execução teve uma perda de foco.

| Percurso | p95 padrão (ms) | p95 antecipado (ms) | FPS padrão | FPS antecipado |
|---|---:|---:|---:|---:|
| 1 | 18,43 | 17,32 | 60,01 | 60,00 |
| 2 | 18,40 | 17,28 | 59,99 | 60,00 |
| 3 | 18,34 | 17,26 | 60,00 | 60,00 |

Foram 10.802 intervalos no controle e 10.801 com antecipação. A espera
antes do BitBlt entra no tempo total de pintura e fica fora do tempo da cópia.
O p95 continua acima de 16,67 ms. O padrão permanece em 0 ms até avaliar
a latência com teclado e mouse físicos. Para experimentar no jogo, use
`python exemplo_primeira_pessoa.py --pbr --render-scale 75 --render-lead-ms 15 --stats`.

### Custo da antecipação no Aurora

O benchmark registra `update_to_present_ms` (média), `update_to_present_p95_ms`
e `update_to_present_slow_ms` (média nos intervalos a partir do p95).
O tempo vai do início da atualização até o retorno da pintura do mesmo quadro.
Inclui a espera antes do BitBlt. A entrada física e a exibição no monitor
ficam fora da medição.

Nova rodada na Intel Iris Xe, escala de 75%, três percursos de 60 s por
configuração, primeiro com 0 ms e depois com 15 ms de antecipação.

| Percurso | p95 entre quadros (0 / 15 ms) | Atualização até pintura, média (0 / 15 ms) | Atualização até pintura, p95 (0 / 15 ms) |
|---|---:|---:|---:|
| 1 | 18,50 / 17,34 ms | 11,34 / 15,94 ms | 15,56 / 16,77 ms |
| 2 | 18,53 / 17,47 ms | 11,77 / 15,97 ms | 16,03 / 16,88 ms |
| 3 | 18,29 / 17,69 ms | 11,47 / 16,05 ms | 15,67 / 17,20 ms |

Foram 10.802 intervalos com uma perda de foco no controle e 10.793 com
duas perdas de foco na antecipação. A taxa ficou entre 59,90 e 60,01 FPS.
A antecipação melhorou a regularidade, mas acrescentou cerca de 4,46 ms
em média da atualização ao fim da pintura. Manter 0 ms como padrão.
Ainda faltam atingir p95 de 16,67 ms entre quadros, medir a resposta com
teclado e mouse físicos e validar em Linux nativo.

### Aurora com 13 ms de antecipação

Na Iris Xe, `python -m tools.benchmark_aurora --render-scale 75 --render-lead-ms 13`
registrou 10.801 intervalos em três percursos de 60 s, com resolução interna
de 960 × 540 e uma perda de foco na execução.

| Percurso | FPS | p95 entre quadros | Atualização até pintura, média | Atualização até pintura, p95 |
|---|---:|---:|---:|---:|
| 1 | 60,00 | 17,38 ms | 13,95 ms | 15,18 ms |
| 2 | 60,00 | 17,44 ms | 13,97 ms | 15,58 ms |
| 3 | 60,00 | 17,40 ms | 13,98 ms | 15,73 ms |

A média dos três percursos foi de 13,97 ms da atualização à pintura.
Em relação à rodada anterior, são 2,02 ms a menos que com antecipação de
15 ms e 2,44 ms a mais que com 0 ms. A comparação entre sessões é indicativa.
### Comparação na mesma sessão e otimização da Aurora

Na Iris Xe a 75%, a sequência 13 → 0 → 15 ms somou 29.037 intervalos,
com três percursos de 60 s por configuração e uma perda de foco por janela.
O experimento incluiu espera ativa nos últimos 0,5 ms da cópia antecipada.
Essa espera foi removida. O custo da leitura aumentou durante a sessão,
o que limita a comparação entre configurações. O padrão permanece em 0 ms.

| Antecipação | FPS por percurso | p95 por percurso (ms) |
|---|---|---|
| 13 ms | 55,46 / 55,11 / 55,94 | 21,90 / 21,99 / 21,77 |
| 0 ms | 55,38 / 54,47 / 52,74 | 21,62 / 22,18 / 22,21 |
| 15 ms | 52,21 / 50,41 / 52,13 | 23,98 / 23,97 / 23,91 |

Depois dessa comparação, a Aurora passou a desenhar primeiro a profundidade
no modo PBR com BGRA do Windows. O shader também descarta caixas fora dos
limites do raio de sombra. As imagens coincidiram em 110 posições do percurso
no ensaio isolado a 960 × 540.

Na versão final, com 13 ms de antecipação e escala de 75%, os três percursos
de 60 s registraram 10.802 intervalos e uma perda de foco. A média foi de
60,00 FPS em cada percurso. O p95 foi de 18,35 / 18,17 / 18,05 ms e o tempo
médio da atualização à pintura foi de 14,60 / 14,46 / 14,38 ms.
A meta de p95 de 16,67 ms não foi atingida. Os testes automatizados de
entrada e o Ubuntu via WSL não comprovam uso de periféricos físicos ou
execução em Linux nativo.

### Encerramento da rodada de otimização de Aurora em 20/12/2026

No Windows, `python -m tools.benchmark_aurora --render-scale 75 --render-lead-ms 14`
registrou 10.798 intervalos e uma perda de foco. O início da medição coincidiu
com o fim da regressão no WSL. A comparação com 13 ms é entre sessões.

| Percurso de 60 s | FPS médio | p95 entre apresentações | Atualização até pintura (média) |
|---|---:|---:|---:|
| 1 | 60,00 | 17,30 ms | 14,88 ms |
| 2 | 59,96 | 17,22 ms | 14,80 ms |
| 3 | 60,00 | 17,22 ms | 14,75 ms |

O p95 ficou de 0,55 a 0,63 ms acima da meta de 16,67 ms. Os três percursos
tiveram p95 menor e tempo médio até a pintura maior que na sessão com 13 ms.
A antecipação continua opcional, com padrão de 0 ms. A rodada termina com
essa limitação registrada. Permanecem em aberto as verificações de teclado
e mouse físicos e a execução em Linux nativo.

Após corrigir o corte da dica “Nome da estação” na interface nativa, a suíte
completa passou nos dois ambientes. Dos 442 testes, o Windows aprovou 406
e ignorou 36. O Ubuntu via WSL com `PYMTIGER_TEST_GL=1` aprovou 403 e ignorou 39.

### Aurora — controles X11 e temporização Win32 em 20/12/2026

No X11, a Aurora passou a tratar pressão e soltura de teclas, interromper
movimento e arrasto na perda de foco e fechar com Esc. No Ubuntu WSL2,
o teste de integração enviou eventos sintéticos pelo servidor X11 à janela
do jogo. Linux nativo e periféricos físicos continuam pendentes.

No Windows, a versão anterior reservava até 0,6 ms de espera ativa antes
do BitBlt, com possível aumento de CPU. O padrão continua em 0 ms de
antecipação. Com escala de 75% e antecipação de 14 ms, foram medidos
10.802 intervalos, com uma perda de foco. Houve testes em paralelo durante
parte da medição. A diferença entre sessões não comprova ganho sustentado.

| Percurso de 60 s | FPS médio | p95 | Atualização até pintura (média) |
|---|---:|---:|---:|
| 1 | 60,00 | 17,15 ms | 14,46 ms |
| 2 | 60,00 | 17,22 ms | 14,53 ms |
| 3 | 60,00 | 17,18 ms | 14,51 ms |

Nenhum percurso atingiu o p95 de 16,67 ms. Com `PYMTIGER_TEST_GL=1`,
dos 444 testes o Windows aprovou 432 e ignorou 12, e o Ubuntu WSL2
aprovou 405 e ignorou 39. Não houve falhas.

### Aurora — espera sem laço ativo no Win32 em 20/12/2026

A espera antes do BitBlt usa apenas sleep. O padrão permanece em 60 FPS
sem antecipação. Para reproduzir o perfil opcional no jogo, use
`python exemplo_primeira_pessoa.py --pbr --render-scale 75 --render-lead-ms 14 --target-fps 66 --stats`.
Para medir, use `python -m tools.benchmark_aurora --render-scale 75 --render-lead-ms 14 --target-fps 66`
e repita com 60. Cada execução teve uma perda de foco e três percursos de 60 s.

| FPS médios | Intervalos | p95 por percurso (ms) | CPU do processo por quadro (ms) |
|---|---:|---|---|
| 66,00 | 11.882 | 15,86 / 15,78 / 15,76 | 5,61 / 5,35 / 5,29 |
| 60,00 | 10.800 | 17,22 / 17,21 / 17,23 | 4,87 / 4,94 / 4,83 |

Somente a 66 FPS o p95 entre pinturas ficou abaixo de 16,67 ms.
A cadência maior consumiu mais CPU. A medição não verifica a atualização
física do monitor nem isola a economia da remoção da espera ativa.
Com OpenGL, o Windows aprovou 434 testes e ignorou 12. O Ubuntu WSL2
aprovou 407 e ignorou 39. Faltam Linux nativo e teclado e mouse físicos.

### Medição em memória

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
O p95 excedeu o orçamento de 16,67 ms.

Em `python -m tools.benchmark_aurora`, após 10 s de aquecimento, a câmera
percorreu o corredor junto ao vidro com giro, por três períodos de 60 s.
Janela e renderização 1280 × 720, PBR e reflexos, Intel64 Family 6 Model 154
Stepping 4, Iris Xe, OpenGL 4.6.0 build 32.0.101.7088, GDI sem controle de
VSync. Houve uma perda de foco. A câmera automática continuou, sem o painel
de FPS. Os tempos estão em ms e a preparação inclui a leitura da GPU.

| Percurso | FPS | p50 | p95 | p99 | Preparação média |
|---|---:|---:|---:|---:|---:|
| 1 | 36,70 | 28,44 | 34,63 | 37,91 | 12,64 |
| 2 | 36,81 | 26,95 | 32,61 | 35,44 | 13,09 |
| 3 | 36,57 | 27,24 | 32,59 | 36,96 | 13,15 |

Nenhum percurso atingiu o p95 de 16,67 ms. Investigar o tempo de espera
entre pinturas e a apresentação GDI. O percurso automático posiciona a
câmera diretamente e não verifica os controles físicos.

O benchmark Win32 agora informa a média da chamada de pintura em
`paint_ms` e o tempo médio do fim da pintura anterior até o início da
próxima em `between_paints_ms`. Este último inclui a preparação e eventuais
repinturas do mesmo quadro. `paint_samples` conta os intervalos medidos
entre quadros distintos. O retorno da pintura não mede a exibição física
no monitor.

- [x] Repetir os três percursos com os indicadores de pintura. Mesma GPU,
  driver, resolução e efeitos da tabela anterior, com telemetria simultânea
  e uma perda de foco. Tempos em ms, com médias nas três últimas colunas.

| Percurso | Intervalos | FPS | p50 | p95 | p99 | Preparação | Pintura | Entre pinturas |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 2.321 | 38,68 | 26,70 | 33,42 | 37,08 | 10,45 | 6,58 | 19,28 |
| 2 | 2.364 | 39,38 | 28,12 | 33,11 | 35,60 | 9,63 | 4,76 | 20,63 |
| 3 | 2.372 | 39,53 | 27,09 | 32,99 | 34,70 | 9,80 | 4,87 | 20,43 |

Os 7.057 intervalos tiveram medição de pintura. Mesmo excluindo a pintura,
o intervalo médio excedeu 16,67 ms em cada percurso. A preparação já entra
nesse intervalo.

- [x] Medir a espera pelo temporizador e a fila até WM_PAINT. A tentativa
  interrompida no segundo percurso ficou fora da tabela. A repetição
  completa, com telemetria simultânea, registrou 6.913 intervalos com
  temporizador e pintura, sem perdas de foco. Mesma GPU, driver, resolução
  e efeitos. Tempos em ms, com médias nas quatro últimas colunas.

| Percurso | Intervalos | FPS | p95 | Espera pelo timer | Preparação | Fila WM_PAINT | Pintura |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 2.243 | 37,38 | 36,81 | 4,84 | 11,40 | 0,23 | 10,28 |
| 2 | 2.314 | 38,54 | 33,76 | 5,24 | 11,72 | 0,17 | 8,80 |
| 3 | 2.356 | 39,27 | 33,74 | 6,55 | 10,88 | 0,16 | 7,87 |

Mesmo sem as duas esperas, a soma das médias de preparação e pintura
superou 16,67 ms nos três percursos. Separar o custo da leitura da GPU,
da composição do painel e da cópia para a janela na próxima medição.
O benchmark agora informa o tempo restante a cada 15 s após o aquecimento
e registra as métricas de cada percurso concluído no stderr.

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

- 4. Importação assíncrona glTF/GLB, texturas e UV pelo complemento.
  Testado o carregamento de normalTexture e a remoção individual de
  texturas externas do cache com releitura do arquivo alterado. Falta
  conferir o relevo visual sob luz móvel e mapas de altura.
- 5. Bullet a 120 Hz, caixas, esferas, cápsula e animação Actor. Queda
  livre e passagem baixa a 30/120 FPS em `tests/test_studio3d.py`.
  Ctrl reduz a cápsula e a saída do agachamento verifica o teto.
  Transição de clipes testada com WGL fora da tela. Na Aurora,
  `tests/test_aurora_route.py` percorre o trajeto até o portal a 30/120
  FPS simulados e verifica parede e perda de foco. Faltam validação
  interativa e integração de física 2D no editor.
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

- Reconhecimento bloqueado no vencimento da leitura, com regressão de reconexão. Ensaio reproduzível em `tools/carga_telemetria.py`. A execução curta de 30 segundos no Windows processou 30.000 amostras sem perdas ou atrasos. O resultado de uma hora consta em Validações em aberto.

- Introduzir amostras com horário, qualidade e origem, expiração, histerese, reconhecimento e registro de transições. Separar aquisição e desenho por fila limitada.
- Aceite: reproduzir atraso, duplicação, perda e reconexão sem mostrar valor antigo como atual. Medir memória e latência com 100 sinais a 10 Hz por uma hora em hardware identificado.

## 1.0 • Estabilização

- Validar Linux e Windows em integração contínua, publicar referência de API, galeria, política de compatibilidade e guia de migração.
- Aceite: instalar em ambiente limpo, executar exemplos e comparar imagens de referência. Integrações reais exigem projeto independente de autorização e segurança operacional.

## Decisões visuais

Cabeçalho curto e ações agrupadas conforme [GNOME Header Bars](https://developer.gnome.org/hig/patterns/containers/header-bars.html). Ícones monocromáticos de traços simples inspirados em [GNOME UI Icons](https://developer.gnome.org/hig/guidelines/ui-icons.html). Visão geral antes do histórico e unidades explícitas conforme as [práticas do Grafana](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/best-practices/).
