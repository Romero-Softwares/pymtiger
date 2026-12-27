# PyMTiger • roteiro de engenharia

## Expansão móvel 3.2 a 4.0

O [roteiro móvel](docs/roteiro-mobile.md) registra os critérios de cada marco.
Android tem suporte estável para gestos e rotação no emulador API 34 x86_64. O aceite em ARM64 e a assinatura de produção seguem pendentes. O suporte a iOS está **em desenvolvimento**.
Os números dos marcos indicam metas de engenharia, sem garantir uma versão publicada.

## Execução contínua 1.7 a 3.0

Base 1.6.3. Seguir a questão indicada pelo executor local. Conferir o diff e
os testes antes de repetir trabalho interrompido. Dividir cada versão em
entregas verificáveis. Registrar resultados e próxima ação a cada entrega.
Preservar compatibilidade em 1.x, dependências opcionais e exemplos.
Validar interfaces visualmente. O aceite da biblioteca cobre a saída lógica
da B01 em bancada virtual. Para acionamento de hardware crítico, validar
o equipamento e suas proteções de forma independente.

Em 23/12/2026, a suíte isolada com OpenGL, Edge sem janela e bibliotecas
científicas executou 1.106 testes em 89,604 s. Foram 1.094 aprovações,
12 ignorados por requisitos de plataforma ou hardware e nenhuma falha.
Na revisão de 23/12/2026, a suíte isolada padrão no Windows executou
1.110 testes em 76,738 s, com 1.062 aprovações, 48 ignorados e nenhuma falha.
Para conferir os resultados e registrar o aceite, use
`python -m tools.validar_roteiro` conforme `docs/roteiro-local.md`.
As próximas ações dos registros anteriores são históricas.

Revisão da versão 3.0.0 em 23/12/2026, Windows e Python 3.13.15.
O validador executou 1.114 testes em 71,598 s, com 1.066 aprovações,
48 ignorados e nenhuma falha. O wheel reconstruído do pacote-fonte
passou na instalação limpa, no pip check e em tools/conferir_pacote.py.
Na repetição com Edge e Playwright, o validador executou 1.114 testes em
95,740 s, com 1.068 aprovações, 46 ignorados e nenhuma falha. O aceite de
Wayland foi registrado. A recapitulação de fala confirmou os anúncios
do Narrador em português e inglês.

Em 23/12/2026, a bancada virtual da B01 completou 3.600 ciclos em
malha fechada com três combinações de vazão e consumo. A tabela de
transições conferiu 6.561 sequências de quatro eventos a partir da
bomba ligada. O teste também cobriu a chegada de uma leitura válida
no instante da expiração. Os 30 testes de `python -m unittest
tests.test_b01_virtual tests.test_process tests.test_automacao` passaram.
O ensaio verifica a saída lógica do controlador de enchimento.

- [x] 1.7 Retirar lotes inteiros de DataStream sem recopiar a lista interna.
  Python 3.13.15, timeit, melhor de 7 séries de 500 ciclos push_many e drain
  com lista de 16.384 inteiros e max_per_frame=16384. De 142 para 75,8 µs.
  13 testes aprovados em test_datastream, test_stream_batches e test_streams.
- [x] 1.7 Retirada de vários lotes por quadro e descarte de lotes inteiros.
  Python 3.13.15, quatro listas de 4.096 zeros, capacidade e limite 16.384.
  Melhor de 5 séries de 500 ciclos de quatro push_many e um drain, de
  130,3 para 104,8 µs. Pico adicional do drain no tracemalloc de 163.972
  para 131.236 bytes. 16 testes passaram, incluindo latência e ordem com
  dois produtores (4.096 amostras sem perdas). Comparação FIFO com 32.000
  operações aleatórias (semente 17) passou nas duas políticas de descarte.
- [x] 1.7 Séries extensas. LivePlot.extend indexa listas numéricas em blocos.
  Python 3.13.15, capacidade 65.536, 4.096 floats, melhor de cinco séries
  de 50 chamadas após aquecimento, de 3,582 para 0,422 ms por lote.
- [x] 1.7 Ensaio assíncrono iniciado em 20/12 às 15h54 (Brasília).
  python -m tools.carga_async --json .test-env/async170.json
  1.000.000 recebidas e entregues em 1.000,020 s (999,98/s), sem
  descartes, pendências ou erros FIFO. Pico de 100 na fila. Atraso da
  fonte p95/máximo de 14,999/16,568 ms e latência da fila por retirada
  de 31,740/32,687 ms. Janela programada de 1.000 s mais drenagem final.
- [x] 1.7 Redesenho seletivo de cursores no painel CPU. Windows GDI,
  python -m tools.benchmark_panel_fps --cpu, 960 × 630, 150 quadros.
  De 25,4 FPS e p95 46,651 ms para 291,5 FPS e p95 4,870 ms.
  Sem --cpu, OpenGL com GDI atingiu 302,8 FPS e p95 4,735 ms.
  Sem sincronização DWM. Suíte local com 420 aprovações e 38 ignorados.
- [x] 1.7 Medir --pan e --zoom nas mesmas condições. OpenGL atingiu
  112,2 e 111,3 FPS (p95 11,660 e 11,289 ms), CPU atingiu 28,6 e
  12,7 FPS (p95 37,535 e 98,190 ms), respectivamente.
- [x] 1.7 Isolar custo das curvas com tools.benchmark_panel_memory, DIB
  960 × 630, 120 DPI, 150 quadros por percurso. Com --reference e depois
  Polyline GDI em curvas de 16+ pontos, pan 30,5 → 50,7 FPS (p95 41,998 →
  25,960 ms), zoom 15,5 → 49,7 FPS (79,721 → 27,481 ms). Suíte isolada
  458 testes, 38 ignorados, sem falhas. Próxima ação: preservar o fundo.
- [x] 1.7 Separar curvas móveis do fundo. Na mesma bancada em memória,
  mover apenas linhas longas deu p95 19,332 ms em pan e 21,713 ms em zoom.
  Incluindo pontos isolados e trechos curtos na camada móvel, pan 165,7 FPS
  (p95 7,411 ms), zoom 135,0 FPS (12,989 ms). Próxima ação: testar lacunas,
  retorno ao cursor e retenção de vértices.
- [x] 1.7 Evitar retenção das curvas no LRU global de 2.048 geometrias.
  DIB 120 DPI, pan 152,8 FPS (p95 9,148 ms), zoom 127,1 FPS (13,637 ms).
  Executor isolado da IDE, 422 aprovados, 38 ignorados, sem falhas.
  test_plot_cpu_cache cobre lacunas, pontos isolados e retorno ao cursor.
  Próxima ação: inspecionar captura do cursor e revisar cache GL.
- [x] 1.7 Inspeção visual em memória com tools.benchmark_panel_memory
  --capture .test-env/roteiro/cursor.png. Cursores alinhados em #32768,
  leituras legíveis e lacuna preservada na saída. Pan 104,6 FPS (p95
  14,646 ms), zoom 108,5 FPS (16,628 ms). Próxima ação: comparar na janela.
- [x] 1.7 Revisão de plot_gl. Programa compilado por PlotRenderer, um VBO
  para a geometria mais recente e uma imagem BGRA por instrumento ativo.
  Dois testes com renderizador simulado confirmam liberação por referência
  fraca e nova tentativa após erro de leitura. Suíte isolada de 20/12/2026
  com 462 testes em 30,606 s, 424 aprovados e 38 ignorados. Próxima ação:
  validar WGL real e revisar texturas dos demais renderizadores.
- [x] 1.7 Vértices GDI em buffer contíguo. DIB 960 × 630, 150 quadros,
  pan 182,0 → 193,2 FPS (p95 6,246 → 5,852 ms), zoom 131,5 → 139,3 FPS
  (12,917 → 12,334 ms). SHA-256 idêntico em .test-env/roteiro/cpu-pre.png
  e cpu-post.png após zoom e cursor. Nova falha de aprovação da janela.
  Próxima ação: testar persistência do renderizador nativo.
- [x] 1.7 native_gl.Renderer com GL simulado em test_native_gl_resources.
  Dez desenhos com redimensionamento e prévia alternada, um programa,
  duas compilações e uma carga de textura. Malha acima do limite rejeitada
  antes da alocação. Executor IDE 469 testes, 38 ignorados, zero falhas
  em 19,177 s. Próxima ação: conferir cobertura portátil do Wayland.
- [x] 1.7 Wayland direto. Contexto IME vazio para cursor ou âncora fora
  do campo após redução do texto. Testada seleção inversa de 4.000 bytes
  UTF-8. Executor isolado IDE no Windows, 471 testes em 33,575 s,
  433 aprovados e 38 ignorados. Próxima ação: validar troca de foco
  durante composição em GNOME e KDE e revisar tabelas virtuais 1.8.
- [x] 1.7 Revalidação CPU em memória, 20/12/2026. benchmark_panel_memory,
  GDI 960 × 630, 150 quadros por modo. Pan 197,7 FPS e p95 5,609 ms,
  zoom 138,4 FPS e p95 12,545 ms. Em .test-env/roteiro/recheck.png,
  cursores em #32768 e lacuna preservada. Nova tentativa em janela
  bloqueada na aprovação. Retomar em sessão gráfica autorizada.
- [x] 1.7 Revisão local de native_gl em 20/12/2026. WGL e GLX criam
  o renderer antes do ciclo de desenho. test_resize_and_preview_reuse_scene
  com chamadas simuladas confirma um programa, dois shaders e uma textura
  em dez desenhos. Próximo passo é conferir em GPU real e após recriar o contexto.
- [x] 1.7 Zoom e pan CPU em janela. <!-- roteiro:1.7-zoom-cpu -->
  Em 23/12/2026, capturas Win32 de zoom e pan em 960 × 630 mostraram
  cursores alinhados nos dois sinais, sem degraus que prejudicassem a leitura.
  A ondulação de alta frequência da entrada é parte do sinal simulado.
  O benchmark passou a identificar o intervalo inicial no cabeçalho.
  Com 150 quadros por modo, p95 de 9,390 ms no zoom e 6,867 ms no pan.
  Em 23/12/2026, `tools.benchmark_panel_fps --cpu` mediu 150 quadros
  por modo em 960 × 630. Pan atingiu 238,7 FPS e p95 de 5,117 ms.
  Zoom atingiu 179,1 FPS e p95 de 7,794 ms. Ambos atenderam à meta de
  60 FPS e p95 até 16,67 ms com GdiFlush.
- [x] 1.7 Painel de diagnóstico com FPS e p50/p95/p99. No Win32, usar
  `from pymtiger.diagnostics import FrameDiagnostics`, atribuir
  `window.frame_monitor = monitor = FrameDiagnostics()` antes de abrir
  a janela ou passar o FrameMonitor existente ao construtor. Na thread
  da interface, chamar `monitor.refresh()` uma vez por segundo e exibir
  `monitor.board` ou exportar `monitor.board.svg()`. Mede intervalos
  entre quadros distintos durante reprodução, incluindo espera.
  Cinco testes específicos passaram. Suíte isolada com 429 aprovações,
  38 ignorados e zero falhas. Validar visualmente o painel em janela.
- [x] 1.7 Linux e Wayland, teclado, foco, área de <!-- roteiro:1.7-wayland -->
  transferência e acessibilidade. Revisar cobertura e meta de 550+ testes.
  - 23/12/2026 — Em janela real no Ubuntu WSLg com wl-clipboard 2.2.1,
    `tools.validar_wayland` confirmou o recorte e a colagem de “ação 🐯”
    pelo sistema. O AT-SPI confirmou o foco em Origem, Destino e Origem
    durante a sequência Ctrl+A, Ctrl+X, Tab, Ctrl+V e Shift+Tab.
  - 23/12/2026 — Ubuntu 24.04 no WSLg, Python 3.12.3 e
    `PYMTIGER_TEST_WAYLAND=1`. Os 39 testes de `test_wayland*.py` passaram,
    inclusive teclas mortas e apresentação via shm.
  - 22/12/2026 (1/3) — 7 regressões em `tests/test_wayland_input.py` cobrem
    recorte e colagem no SDL2, teclas sem foco e foco AT-SPI simulado no
    SDL2 e no Wayland direto. Suíte isolada no Windows em 45,826 s,
    1.018 testes, 976 aprovados e 42 ignorados. Meta de 550+ atingida.
  - 8ª regressão em `tests/test_wayland_input.py` com teclado e área simulados
    no Wayland direto. Cobre recorte, Tab, colagem sem foco e Shift+Tab.
    Suíte isolada no Windows em 113,316 s. Dos 1.061 testes, 1.018 passaram
    e 43 foram ignorados. Meta de 550+ atingida.
  - Ubuntu/WSLg com Wayland direto e AT-SPI reais. Um segundo cliente confirmou
    os nomes dos dois campos e o foco inicial em Origem. A janela expirou sem
    receber a sequência de teclas. Controle de `msrdc.exe` sem permissão e
    `wl-copy` e `wl-paste` ausentes.
- [x] 1.8 DataTable nativa com iterável de tamanho conhecido sem índice.
  test_sized_iterable_stops_at_viewport, 100.000 linhas, até 17 leituras
  iniciais e até 117 após rolar 4.000 px. A fonte sequencial ainda percorre
  o prefixo. Executor IDE, 472 testes em 32,430 s, 434 aprovados e 38
  ignorados. Próxima ação: testar acesso por intervalo em rolagem profunda
  e conferir visualmente o alinhamento das linhas.
- [x] 1.8 DataTable nativa com len e rows_in_range(start, stop), fim
  exclusivo. test_native_range confirma uma consulta de até 17 registros
  no fim de 100.000 linhas e ID 99999 no SVG. Conferir alinhamento em janela.
- [x] 1.8 Paginação web pelo mesmo intervalo. test_web_range consulta
  [90000, 90011) e exibe só dez registros. Executor IDE em 20/12/2026,
  474 testes em 25,541 s, 436 aprovados, 38 ignorados. Próxima ação
  é verificar a última página e a redução da fonte durante a navegação.
- [x] 1.8 test_last_page e test_shrinking_pages validam 100.000 → 21 → 0
  linhas e offsets 99990 → 20 → 0 na web. Executor IDE em 20/12/2026,
  476 testes em 36,117 s, 38 ignorados, zero falhas. Conferir a navegação
  em navegador com a fonte mudando entre cliques.
- [x] 1.8 test_native_shrinking_range confirmou rolagem ajustada após
  100.000 → 21 → 0 linhas e nenhuma consulta à fonte vazia. IDE em
  20/12/2026, 480 testes em 28,456 s, 38 ignorados, zero falhas.
  Conferir alinhamento em janela durante a atualização.
- [x] 1.8 Layout responsivo, propriedades reativas, tabelas virtualizadas, <!-- roteiro:1.8-layout -->
  árvore, editor de propriedades, painéis acopláveis, barras configuráveis,
  transições, temas dinâmicos, internacionalização e leitores de tela.
  - 23/12/2026 — Dois testes de teclado e acessibilidade passaram no Edge.
    Em janela visível com o Narrador ativo, o foco chegou ao título da
    faixa nas nove ações de paginação e troca de idioma em português e
    inglês. A janela de recapitulação da fala (Narrador + Alt + X),
    consultada via UI Automation, confirmou 9 de 9 anúncios na ordem
    esperada. Em português, as faixas foram 3–4, 5–5, 3–4 e 1–2.
    Em inglês, 1–2, 3–4, 5–5 e 3–4. O retorno ao português anunciou
    “Linhas 1 a 2 de 5”. A prova verificou a transcrição, sem avaliar
    a qualidade do áudio. Registro local em `.test-env/roteiro/anuncios-narrador.txt`.
  - 22/12/2026 (1/3) — A DataTable web expõe a faixa traduzível, os índices
    absolutos e o total via ARIA. Em `tests/test_layout.py`, a página de
    90.001 a 90.010 consultou 11 linhas de 100.000. Também foram cobertas
    fontes sem tamanho declarado e a redução até zero linhas.
  - Suíte isolada da IDE em 56,25 s com código 0, 1.020 testes e 42 ignorados.
    Próximo passo da 1.8 — verificar com leitor de tela os anúncios da faixa
    ao trocar de página e de idioma.
  - 22/12/2026 (2/3) — A DataTable web redireciona para o título focalizável
    `#mt-range` ao paginar ou mudar de idioma. Em `tests/test_layout.py`, o
    teste WSGI conferiu seis redirecionamentos e as faixas em português e
    inglês, inclusive na última página. Atualizar manteve o destino `/`.
  - Suíte isolada da IDE em 45,38 s com código 0, 1.021 testes e 42 ignorados.
    O controle do Edge não foi autorizado e o navegador integrado estava
    indisponível. Falta conferir o foco e os anúncios no Narrador ao paginar
    e alternar o idioma.
  - 22/12/2026 (1/3) — A TreeView nativa ganhou navegação entre pai e filho,
    Home/End nos nós visíveis e rolagem até a seleção. O AT-SPI notifica
    mudanças do nome acessível traduzido. Três novos testes em
    `tests/test_treeview_navigation.py` cobrem ramos aninhados, janela de
    360 × 220 e eventos em barramento simulado.
  - A única execução isolada da IDE excedeu 120 s (código 124 no relatório),
    sem resultado final. Próximo passo da 1.8 — confirmar os três testes
    de navegação e acessibilidade da árvore em uma execução concluída.
  - 23/12/2026 — Os cinco testes de árvore passaram. No Edge sem janela,
    a troca de idioma e a paginação atualizaram o foco, o idioma do HTML
    e a descrição acessível da tabela, inclusive na última página.
    Falta ouvir os anúncios do Narrador em português e inglês.
- [x] 1.9 Histogram.counts() e Histogram.csv() com limites compartilhados
  pelo desenho. test_histogram_csv cobre lacunas, classe vazia e máximo
  inclusivo. test_histogram_fractional_cut confirma 0,58 na classe de
  índice 29 em 50 classes de 0 a 1. Executor IDE em 20/12/2026, 478 testes
  em 25,910 s, 440 aprovados, 38 ignorados. Próxima ação é comparar
  visualmente as barras com o CSV durante atualização do histórico.
- [x] 1.9 test_histogram_live_bars_match_csv compara seis atualizações
  com o desenho. Limites arredondados em conjunto preservam 2 px entre
  barras de três classes. Mesma suíte de 480 testes. Conferir em tela
  com escala fracionária e exportar o intervalo do LivePlot.
- [x] 1.9 LivePlot.csv() e write_csv(fluxo) exportam a seleção sem
  redução, com índices absolutos e lacunas vazias. test_csv_selection
  e test_csv_wrapped_stream cobrem seleção, anel e série vazia. IDE em
  20/12/2026, 482 testes em 33,028 s, 38 ignorados e zero falhas.
  Um milhão de valores 1.0, capacidade 1.048.576, destino contador
  sem disco, 1.000.001 escritas em 7,712 s com tracemalloc ligado
  após a carga, pico adicional de 131.978 bytes. Próxima ação é testar
  reimportação com lacunas e índices deslocados para reprodução.
- [x] 1.9 LivePlot.read_csv preserva índices e lacunas da seleção.
  tests/test_plot_replay.py cobre também cabeçalho, série vazia, índices
  repetidos ou descontínuos e valores inválidos. IDE em 20/12/2026,
  485 testes em 18,967 s, 38 ignorados e zero falhas. Próxima ação
  é reproduzir em lotes com origem deslocada e retenção circular.
- [x] 1.9 LivePlot.replay_csv avança por lote e informa índice original,
  índice local e tamanho. Testados anel, lote final parcial e falha
  após lote válido. IDE em 20/12/2026, 487 testes em 19,663 s,
  38 ignorados e zero falhas. Próxima ação é verificar cursores
  sincronizados em duas séries reproduzidas com a mesma origem.
- [x] 1.9 test_shared_cursor verificou índices 81 e 82 em dois gráficos
  inicialmente vazios com vista compartilhada e lacuna apenas em A.
  IDE em 20/12/2026, 488 testes em 26,402 s, 38 ignorados e zero falhas.
  Próxima ação é validar origens diferentes antes de aplicar lotes
  de uma sessão multicanal.
- [x] 1.9 LivePlot.replay_session rejeita origens e contagens locais
  divergentes antes da escrita. test_session_offsets, IDE 20/12/2026,
  489 testes em 27,173 s, 38 ignorados, zero falhas. Próxima ação
  é testar truncamento e erro após lote válido.
- [x] 1.9 test_session_incomplete_batch confirmou que truncamento,
  valor inválido e salto de índice preservam o lote anterior nos dois
  canais. IDE 20/12/2026, 490 testes em 40,878 s, 38 ignorados e zero
  falhas. Próxima ação é conferir lote final parcial com anéis distintos.
- [x] 1.9 test_session_retention confirmou lote final unitário, anéis
  de 4 e 8 posições e cursor no índice original 84 com lacuna em A.
  IDE 20/12/2026, 491 testes em 24,410 s, 38 ignorados e zero falhas.
  Próxima ação é exportar o intervalo comum retido para reabrir a sessão.
- [x] 1.9 LivePlot.write_session exporta a interseção das seleções.
  test_session_roundtrip reabriu índices locais 1 a 3 com lacuna.
  IDE 20/12/2026, 492 testes em 25,864 s, 38 ignorados e zero falhas.
  Próxima ação é preservar a origem externa na reexportação de sessões
  reproduzidas com deslocamento.
- [x] 1.9 write_session com index_offset preservou índices 81 a 84 e
  lacuna após a volta do anel em test_session_external_indices.
  IDE 20/12/2026, 493 testes em 24,249 s, 38 ignorados, zero falhas.
  Próxima ação é validar deslocamento negativo e rejeição antes de gravar.
- [x] 1.9 test_session_negative_offset recuperou índices 0 e 1 após
  duas amostras prévias. test_session_invalid_offset_before_write
  confirmou dois destinos intactos. IDE 20/12/2026, 495 testes em
  24,162 s, 38 ignorados, zero falhas. Próxima ação é uniformizar
  erros de sintaxe CSV com os erros de valor durante a reprodução.
- [x] 1.9 read_csv converte csv.Error em ValueError com linha e causa.
  test_session_malformed_quotes verificou linhas 1 e 3 e preservação
  do lote anterior nos dois canais. IDE 20/12/2026, 496 testes em
  24,414 s, 38 ignorados, zero falhas. Próxima ação é medir mínimo,
  máximo e média na seleção comum ignorando lacunas.
- [x] 1.9 LivePlot.selection_stats mede mínimo, máximo, média e contagem.
  test_selection_stats cobre seleção compartilhada, descarte e lacunas.
  IDE 20/12/2026, 497 testes em 35,204 s, 38 ignorados, zero falhas.
  Próxima ação é eliminar a lista temporária e validar extremos numéricos.
- [x] 1.9 selection_stats percorre a faixa sem materializar a lista.
  test_selection_stats_extremes confirmou média 1e308, cancelamento com
  média 1 e faixas vazias. IDE 20/12/2026, 498 testes em 35,321 s,
  38 ignorados, zero falhas. Próxima ação é medir o pico com tracemalloc
  em 512 e 65.536 amostras.
- [x] 1.9 IDE 20/12/2026, tracemalloc após aquecimento, alternando
  1,5 e 2,5. Média 2 confirmada e pico adicional de 2.072 bytes tanto
  com 512 quanto com 65.536 amostras. Próxima ação é retornar índices
  absolutos dos primeiros extremos para posicionar o cursor.
- [x] 1.9 IDE 20/12/2026, 17 testes de replay passaram. selection_stats
  com include_indices=True retorna min_index e max_index absolutos.
  Verificados empates, descarte circular e lacuna. Próxima ação é mover
  o cursor compartilhado ao extremo escolhido.
- [x] 1.9 IDE 20/12/2026, probe_extreme("min" ou "max") sincroniza
  o cursor com uma notificação por busca válida. Sem dados ou com opção
  inválida preserva o cursor. 500 testes em 25,959 s, 38 ignorados,
  zero falhas. Próxima ação é evitar calcular a média durante a busca.
- [x] 1.9 IDE 20/12/2026, busca direta sem média em probe_extreme.
  Seleção [1, 4) excluiu o primeiro máximo no índice 0 e posicionou
  o cursor no índice 3. 500 testes em 25,919 s, 38 ignorados, zero
  falhas. Próxima ação é medir a latência da busca em 65.536 pontos.
- [x] 1.9 IDE 20/12/2026, 65.536 pontos crescentes, aquecimento e
  21 buscas de máximo com índice 65.535 confirmado em todas. Mediana
  13,749 ms sem renderização. Próxima ação é comparar com uma varredura
  sem tupla por amostra e verificar empates em séries decrescentes com lacunas.
- [x] 1.9 IDE 20/12/2026, empates em série decrescente com lacunas,
  descarte e seleção. Suíte 501, 38 ignorados, sem falhas. Mediana de
  referência 14,089 ms em 21 buscas após aquecimento, 65.536 pontos.
  Próxima ação é eliminar as tuplas e repetir a medição.
- [x] 1.9 IDE 20/12/2026, probe_extreme sem tupla por amostra.
  Mediana 10,919 ms (queda de 22,5%), índice 65.535 confirmado nas
  21 buscas. Suíte 501, 38 ignorados, sem falhas. Próxima ação é comparar
  os índices com selection_stats em todas as seleções de uma série curta.
- [x] 1.9 IDE 20/12/2026, 72 comparações com selection_stats nas
  36 seleções de oito amostras, preservando cursor nas lacunas. Suíte
  502, 38 ignorados, sem falhas. Próxima ação é verificar a sincronização
  após descarte incremental em dois canais com capacidades distintas.
- [x] 1.9 IDE 20/12/2026, cursor compartilhado em 11 passos com
  capacidades 4 e 8 e seleção [1, 7). Suíte 503 em 34,161 s, 38 ignorados,
  sem falhas. Próxima ação é permitir a leitura conjunta do cursor
  distinguindo amostra descartada de lacuna.
- [x] 1.9 IDE 20/12/2026, PlotRange.cursor_readings distingue descarte,
  lacuna, índice indisponível, ausência de cursor e valor finito sem
  notificação. Suíte 504 em 24,330 s, 38 ignorados, sem falhas.
  Próxima ação é validar leituras durante replay em lotes.
- [x] 1.9 IDE 20/12/2026, replay CSV com origem 40 em lotes 2, 2 e 1.
  Cursor local 2 passou de indisponível a valor e depois descarte no
  canal curto, mantendo lacuna no longo. Suíte 505 em 24,177 s,
  38 ignorados, sem falhas. Próxima ação é documentar o uso de
  cursor_readings com conversão entre índice CSV e índice local.
- [x] 1.9 IDE 20/12/2026, uso verificado pelo teste
  test_cursor_readings_during_session_replay. Para cada tripla
  `(origem, local, tamanho)` de `LivePlot.replay_session`, se
  `origem <= alvo_csv < origem + tamanho`, use
  `a.view.probe(local + alvo_csv - origem)` e consulte
  `a.view.cursor_readings([a, b])` na mesma vista. No segundo lote,
  2 + 42 - 42 = 2. A ordem dos resultados segue a dos canais.
  Próxima ação é testar a conversão com canais já preenchidos antes
  do replay e origem CSV diferente de zero.
- [x] 1.9 IDE 20/12/2026, test_prefilled_session_cursor confirmou CSV 71
  no índice local 5 após quatro amostras prévias e origem 70. Capacidades
  corrigidas para 2 e 8. Suíte 506 em 26,046 s, 38 ignorados, sem falhas.
  Próxima ação é encapsular a conversão e preservar o cursor fora do lote.
- [x] 1.9 IDE 20/12/2026, PlotRange.probe_replay(lote, alvo_csv)
  notificou uma vez por alvo interno e preservou o cursor nos dois
  limites externos. Suíte 507 em 24,174 s, 38 ignorados, sem falhas.
  Próxima ação é validar o último lote parcial de replay_csv e a
  exportação da seleção após descarte no buffer circular.
- [x] 1.9 IDE 20/12/2026, test_partial_replay_export_after_eviction
  localizou CSV 94 no índice 6 apenas no lote final unitário. A seleção
  [1, 7) exportou índices 3 a 6 com lacuna em 4. Suíte 508 em 24,058 s,
  38 ignorados, sem falhas. Próxima ação é verificar a reimportação
  dessa seleção em dois canais com capacidades diferentes.
- [x] 1.9 IDE 20/12/2026, test_reimport_evicted_selection confirmou
  lacuna no canal de quatro posições e expiração no de duas para CSV 4.
  CSV 6 retornou 5 em ambos. Suíte 509 em 23,714 s, 38 ignorados.
  Próxima ação é oferecer exportação apenas do intervalo comum retido.
- [x] 1.9 IDE 20/12/2026, LivePlot.session_csv reutiliza write_session
  em memória. test_session_csv_common_range preservou índices 5 e 6,
  ordem e lacuna. Suíte 510 em 24,138 s, 38 ignorados, sem falhas.
  Próxima ação é validar replay de canais sem intervalo comum.
- [x] 1.9 IDE 20/12/2026, test_disjoint_session_roundtrip confirmou
  apenas cabeçalhos para intervalos adjacentes, zero lotes e contagens
  preservadas. Suíte 511 em 24,156 s, 38 ignorados, sem falhas.
  Próxima ação é testar session_csv com seleções independentes que
  se cruzam em uma única amostra e deslocamento negativo até índice zero.
- [x] 1.9 IDE 20/12/2026, test_single_common_sample_at_zero confirmou
  lacuna e valor no índice zero sem alterar seleções independentes.
  Corrigida capacidade do teste para 8. Suíte 512 em 23,739 s, 38 ignorados.
  Próxima ação é oferecer normalização automática da origem comum para zero.
- [x] 1.9 IDE 20/12/2026, zero_based=True em write_session e session_csv.
  test_zero_based_session confirmou intervalo local intacto após descarte,
  lacuna e rejeição de opções conflitantes antes da escrita. Suíte 513
  em 24,331 s, 38 ignorados, sem falhas. Próxima ação é validar replay
  normalizado em destinos já preenchidos com cursor sincronizado.
- [x] 1.9 IDE 20/12/2026, test_zero_based_replay_after_existing_samples
  confirmou índices 0 e 1 nos destinos 3 e 4 e cursor compartilhado com
  lacuna. Suíte 514 em 23,974 s, 38 ignorados, sem falhas.
  Próxima ação é implementar exportação CSV incremental de canais
  sincronizados em um arquivo com coluna de índice única.
- [x] 1.9 IDE 20/12/2026, write_table exporta o intervalo comum por linha.
  test_write_table verificou descarte, lacuna, vírgula no nome e origem zero.
  Suíte 515 em 24,413 s, 38 ignorados, sem falhas. Próxima ação é ler
  a tabela incrementalmente e validar cabeçalho e amostras.
- [x] 1.9 IDE 20/12/2026, read_table validou ordem, largura, continuidade
  e valores finitos em test_read_table. Suíte 516 em 24,334 s, 38 ignorados,
  sem falhas. Próxima ação é reproduzir a tabela em lotes sincronizados.
- [x] 1.9 IDE 20/12/2026, replay_table em test_replay_table preservou
  lacunas em destinos preenchidos e rejeitou lote inválido antes de aplicar.
  Suíte 517 em 24,272 s, 38 ignorados, sem falhas. Próxima ação é permitir
  mapear colunas por nome em ordem diferente dos destinos no replay.
- [x] 1.9 IDE 20/12/2026, test_replay_table_by_name verificou colunas
  invertidas, lacunas e cabeçalhos incompatíveis. Suíte 518 em 34,111 s,
  38 ignorados, sem falhas. Próxima ação é aceitar BOM UTF-8 na tabela.
- [x] 1.9 IDE 20/12/2026, test_table_bom validou BOM apenas no início,
  índice entre aspas e canal com vírgula em leitura incremental. Suíte 519
  em 24,108 s, 38 ignorados, sem falhas. Próxima ação é permitir selecionar
  um subconjunto de canais no replay com validação de nomes duplicados.
- [x] 1.9 IDE 20/12/2026, test_replay_subset verificou seleção por nome,
  canal ausente, duplicação e NaN fora da seleção. Suíte 520 em 23,911 s,
  38 ignorados, sem falhas. Próxima ação é recortar o replay por intervalo
  de índices originais, preservando as coordenadas dos lotes.
- [x] 1.9 IDE 20/12/2026, test_table_range verificou recorte [5, 8),
  lote parcial e fluxo aberto após corrigir fechamento por yield from.
  Suíte 521 em 24,090 s, 38 ignorados, sem falhas. Próxima ação é
  aplicar o intervalo a sessões alinhadas e CSV individual.
- [x] 1.9 IDE 20/12/2026, test_session_range e test_csv_range_bounds
  cobriram desalinhamento anterior ao recorte, origem local acumulada,
  limites inválidos e intervalo vazio. Suíte 523 em 24,543 s, 38 ignorados,
  sem falhas. Próxima ação é validar probe_replay após recorte e volta do anel.
- [x] 1.9 IDE 20/12/2026, test_range_cursor_after_wrap confirmou índice
  expirado, valor retido e limite exclusivo sem mover o cursor em anel de 8.
  Suíte 524 em 23,894 s, 38 ignorados, sem falhas. Próxima ação é testar
  reexportação do recorte com índice original após descarte no anel.
- [x] 1.9 IDE 20/12/2026, test_reexport_range_after_wrap recuperou índices
  93 a 96 e lacuna em 94 após descarte. Suíte 525 em 34,062 s, 38 ignorados,
  sem falhas. Próxima ação é permitir a mesma origem no CSV individual.
- [x] 1.9 IDE 20/12/2026, csv e write_csv aceitam index_offset e zero_based.
  test_single_csv_origin verificou seleção, lacuna e rejeição antes da escrita.
  Suíte 526 em 24,033 s, 38 ignorados, sem falhas. Próxima ação é verificar
  deslocamento negativo válido ao reproduzir sobre histórico local.
- [x] 1.9 IDE 20/12/2026, test_negative_offset_after_history confirmou
  deslocamento -8 no trecho reproduzido e rejeição com histórico anterior.
  Suíte 527 em 24,357 s, 38 ignorados, sem falhas. Próxima ação é testar
  reexportação multicanal com capacidades distintas e seleção parcial.
- [x] 1.9 IDE 20/12/2026, test_partial_table_after_wrap preservou índices
  12 a 14 e lacuna no canal B com capacidades 4 e 8. Suíte 528 em 33,883 s,
  38 ignorados, sem falhas. Próxima ação é oferecer table_csv em memória.
- [x] 1.9 IDE 20/12/2026, LivePlot.table_csv e test_table_csv_origins
  cobriram nome com vírgula, três origens e opções incompatíveis. Suíte
  529 em 24,312 s, 38 ignorados, sem falhas. Próxima ação é validar
  tabela sem interseção e reprodução de cabeçalho sem linhas.
- [x] 1.9 IDE 20/12/2026, test_table_csv_disjoint confirmou cabeçalho
  isolado, zero lotes e seleções preservadas. Suíte 530 em 24,542 s,
  38 ignorados, sem falhas. Próxima ação é testar reprodução parcial
  de table_csv com subset=True e colunas reordenadas.
- [x] 1.9 test_table_csv_reordered_subset confirma subset=True, nome com
  vírgula, lacuna e lote final incompleto. Corrigida expectativa decimal.
  IDE 20/12/2026, 531 testes em 24,121 s, 38 ignorados, sem falhas.
  Próxima ação é recortar índices com histórico no destino.
- [x] 1.9 test_subset_window_after_history confirma [22, 25), dois lotes,
  lacuna e descarte circular com histórico. IDE 20/12/2026, 532 testes
  em 25,000 s, 38 ignorados, sem falhas. Próxima ação é permitir
  exportar diretamente um subconjunto ordenado de canais em table_csv.
- [x] 1.9 LivePlot.table_csv e write_table aceitam columns. test_export_columns
  confirma ordem, canal omitido vazio, nome com vírgula e rejeição de
  seleção inválida antes da escrita. IDE 20/12/2026, 533 testes em
  24,693 s, 38 ignorados, sem falhas. Próxima ação é verificar a
  reimportação de colunas selecionadas com zero_based após descarte circular.
- [x] 1.9 test_selected_zero_based_roundtrip confirma intervalo comum [3, 6),
  lacuna e reordenação após descarte. IDE isolada 20/12/2026, 534 testes
  em 24,981 s, 38 ignorados, sem falhas. Próxima ação é permitir recorte
  por índice na exportação sem alterar a seleção visual.
- [x] 1.9 write_table e table_csv recortam [start, stop) antes de renumerar.
  test_export_window confirma seleção intacta e rejeição antes de gravar.
  IDE isolada 20/12/2026, 535 testes em 24,099 s, 38 ignorados, sem falhas.
  Próxima ação é estender o recorte a session_csv.
- [x] 1.9 session_csv, write_session, csv e write_csv aceitam start e stop.
  test_session_export_window confirma limite comum, deslocamento negativo,
  lacuna e intervalo vazio. IDE isolada 20/12/2026, 536 testes em 24,553 s,
  38 ignorados, sem falhas. Próxima ação é verificar equivalência entre
  exportação em janelas contíguas e integral para séries extensas.
- [x] 1.9 Em 20/12/2026, test_long_export_windows confirmou equivalência
  integral em série, tabela e sessão com 12.000 entradas, anel de 8.192,
  lacunas e janelas de 997. IDE isolada, 55 testes de reprodução em 0,121 s.
  Próxima ação é gravar janelas sem repetir o cabeçalho da série.
- [x] 1.9 write_csv aceita header=False para continuar no mesmo fluxo.
  test_append_csv preservou a lacuna. IDE isolada em 20/12/2026, 56 testes
  em 0,084 s sem falhas. Próxima ação é estender a tabelas e sessões.
- [x] 1.9 write_table e write_session aceitam header=False.
  test_append_channels confirmou janela vazia, ordem e deslocamento.
  IDE isolada 20/12/2026, 539 testes em 24,244 s, 38 ignorados, sem falhas.
  Próxima ação é validar reprodução incremental após novas inserções
  e volta do anel entre gravações.
- [x] 1.9 Em 20/12/2026, test_live_session_wrap reproduziu 18 amostras
  por canal em seis gravações com anel de quatro posições e lacunas.
  IDE isolada, 58 testes em 0,082 s sem falhas. Próxima ação é detectar
  perda por sobrescrita antes de anexar CSV, tabela ou sessão.
- [x] 1.9 Em 20/12/2026, require_start=True rejeitou início perdido
  sem escrever cabeçalhos ou dados nas três APIs. Recorte padrão mantido.
  IDE isolada, 59 testes em 0,084 s sem falhas. Próxima ação é validar
  retomada em novo segmento após perda com canais defasados.
- [x] 1.9 Em 20/12/2026, test_restart_table_after_overrun preservou
  o CSV anterior e reproduziu os índices 4 a 7 após alinhar os canais.
  IDE isolada, 542 testes em 24,038 s, 38 ignorados, sem falhas.
  Próxima ação é validar require_start com seleção de colunas e janela manual.
- [x] 1.9 Em 20/12/2026, test_require_start_selected_view confirmou
  que apenas colunas exportadas restringem o início e a seleção permanece
  intacta. IDE isolada, 61 testes em 0,083 s sem falhas. Próxima ação é
  documentar a captura contínua com rotação de arquivo após perda.
- [x] 1.9 Em 20/12/2026, docs/captura-continua.md demonstrou rotação
  após perda dos índices 2 e 3 e continuação até 9. Doctest isolado
  aprovado em 0,179 s. Próxima ação é distinguir início indisponível
  de outros erros de configuração para evitar rotações indevidas.
- [x] 1.9 Em 20/12/2026, StartUnavailableError preservou ValueError
  e expôs requested e available para CSV, tabela e sessão. IDE isolada,
  61 testes em 0,089 s sem falhas. Próxima ação é verificar índices
  e cabeçalhos dos dois arquivos físicos do guia.
- [x] 1.9 Em 20/12/2026, leitura dos arquivos confirmou cabeçalhos únicos
  e índices 0–1 e 4–9. Corrigida a ausência da exceção em docs/api.md.
  IDE isolada, 544 testes em 26,828 s, 38 ignorados, sem falhas.
  Próxima ação é validar a reprodução de segmentos com lacunas internas
  e valores diferentes por canal após duas rotações.
- [x] 1.9 Em 20/12/2026, o guia reproduziu três arquivos em ordem BA,
  com perdas 2–3 e 10–11 e células vazias em B5 e A13. Doctest da IDE
  aprovado em 0,226 s. Próxima ação é testar recorte entre arquivos
  quando os limites caem em índices perdidos.
- [x] 1.9 Em 20/12/2026, recorte [3, 11) recuperou somente 4–9.
  IDE isolada, 544 testes em 26,632 s, 38 ignorados, sem falhas.
  Próxima ação é detectar sobreposição de partes antes de reproduzir.
- [x] 1.9 Em 20/12/2026, validar(partes) no guia identificou as duas
  perdas e rejeitou parte repetida antes de carregar dados. Doctest
  isolado aprovado em 0,219 s. Próxima ação é testar sobreposição
  parcial e arquivo intermediário com apenas cabeçalho.
- [x] 1.9 Em 20/12/2026, arquivo só com cabeçalho preservou as perdas
  e a retomada sobreposta no índice 9 foi rejeitada. Doctest isolado
  aprovado em 0,273 s. Próxima ação é avaliar a extração da validação
  do guia para API reutilizável com fluxos CSV.
- [x] 1.9 Em 20/12/2026, validate_table_parts detectou a perda [6, 8)
  e rejeitou ordem inversa sem fechar os fluxos. IDE isolada, 62 testes
  em 0,088 s sem falhas. Próxima ação é integrar a API ao guia.
- [x] 1.9 Em 20/12/2026, guia de captura contínua migrado para
  validate_table_parts com um arquivo aberto por vez. Doctest isolado
  aprovado em 0,283 s. Próxima ação é verificar permutações e dados
  inválidos em canais omitidos na validação de partes.
- [x] 1.9 Em 20/12/2026, test_validate_part_columns confirmou ordem
  estrita, permutação por nome e rejeição de NaN em coluna omitida.
  IDE isolada, 546 testes em 26,763 s, 38 ignorados, sem falhas.
  Próxima ação é testar interrupção antes da parte seguinte em caso de erro.
- [x] 1.9 Em 20/12/2026, test_validation_stops_at_overlap preservou
  a linha seguinte e não solicitou a terceira parte. IDE isolada, 64 testes
  em 0,084 s sem falhas. Próxima ação é incluir o identificador da parte
  nos erros de leitura de cabeçalho e amostras, preservando a causa.
- [x] 1.9 Em 20/12/2026, test_invalid_part_context confirmou identificação
  do arquivo e causa original em cabeçalho e amostra inválidos. IDE isolada,
  548 testes em 26,836 s, 38 ignorados, sem falhas. Próxima ação é validar
  perdas nas extremidades quando o intervalo esperado da captura é conhecido.
- [x] 1.9 Em 20/12/2026, validate_table_parts detectou perdas nas duas
  extremidades e captura totalmente ausente com expected_start e expected_stop.
  IDE isolada, 66 testes de replay em 0,086 s sem falhas. Próxima ação
  é conferir limites inválidos e unilaterais.
- [x] 1.9 Em 20/12/2026, limites unilaterais, amostras externas e rejeição
  de intervalos inválidos antes da leitura passaram em 68 testes de replay
  na IDE isolada em 0,081 s. Próxima ação é integrar ao guia executável.
- [x] 1.9 Em 20/12/2026, guia executável de captura validou a perda
  das partes inicial e final e a ausência de todos os arquivos. Suíte
  completa da IDE isolada, 551 testes em 26,748 s, 38 ignorados, sem falhas.
  Próxima ação é preservar os índices originais no replay de partes com perdas.
- [x] 1.8 replay_table_parts preserva índices originais e locais entre
  perdas com recorte. IDE isolada, 69 testes de replay em 0,087 s.
  Próxima ação é verificar sobreposição e parada no limite exclusivo.
- [x] 1.8 Sobreposição rejeitada antes de duplicar dados e leitura interrompida
  sem abrir a parte seguinte no limite. IDE isolada, 71 testes em 0,094 s.
  Próxima ação é migrar o guia executável para replay_table_parts.
- [x] 1.8 Guia de captura migrado para replay_table_parts com reprodução
  integral e recortada. Suíte completa isolada, 554 testes em 26,630 s,
  38 ignorados, sem falhas. Próxima ação é verificar o cursor sincronizado
  nas lacunas entre partes após sobrescrita do anel.
- [x] 1.8 PlotRange.probe_original mantém o cursor nas perdas e distingue
  célula vazia de amostra expirada em anéis diferentes. IDE isolada,
  72 testes em 0,086 s. Próxima ação é demonstrar no guia de captura.
- [x] 1.8 Guia executável consulta os índices 5 e 10 em canais sincronizados.
  IDE isolada, 1 teste em 0,230 s. Próxima ação é validar coordenadas
  inválidas e ausência de notificações nas perdas.
- [x] 1.8 Coordenadas validadas com probe_replay. Perdas não notificam,
  posição zero notifica uma vez. Em 20/12/2026, suíte completa isolada
  com 556 testes em 26,702 s, 38 ignorados e nenhuma falha.
  Próxima ação é testar cursor com destino pré-preenchido e recorte entre partes.
- [x] 1.8 Segundo replay no mesmo destino confirma deslocamento local,
  recorte e limite exclusivo. IDE isolada, 73 testes em 0,087 s.
  Próxima ação é documentar no guia da API o uso de uma lista de lotes
  por sessão quando os índices originais se repetem.
- [x] 1.8 Em 20/12/2026, exemplo executável em docs/api.md separa sessões
  com índice 80 nas posições 0 e 2. IDE isolada, 2 testes em 0,283 s.
  Próxima ação é verificar o descarte da primeira posição após a volta do anel.
- [x] 1.8 A volta do anel produz expired na primeira sessão e valor 7 na
  segunda. IDE isolada, 2 testes em 0,309 s. Próxima ação é testar a busca
  durante reprodução parcial sem consumir o lote seguinte.
- [x] 1.8 Consulta parcial preserva cursor e contagem até chegar o índice
  82 com lacuna. IDE isolada em 20/12/2026, 558 testes em 26,560 s,
  38 ignorados, sem falhas. Próxima ação é verificar se a API de histogramas
  da 1.9 respeita recortes e lacunas após a volta do anel.
- [x] 1.9 LivePlot.selection_histogram usa as classes de Histogram no
  intervalo visível. IDE isolada, 75 testes em 0,086 s, incluindo recorte,
  volta do anel e lacunas. Próxima ação é validar a suíte completa.
- [x] 1.9 Em 20/12/2026, suíte completa isolada com 559 testes em
  27,471 s, 38 ignorados e nenhuma falha. Próxima ação é comparar
  histogramas de canais sincronizados com capacidades diferentes.
- [x] 1.9 Em 20/12/2026, canais com capacidades 8 e 4 preservam o recorte
  independente e zeram classes expiradas. IDE isolada, 76 testes em 0,096 s.
  Próxima ação é permitir comparação apenas sobre o intervalo comum.
- [x] 1.9 common_with limita o histograma à interseção retida sem mover
  a seleção. Vista distinta rejeitada, interseção vazia zerada. IDE isolada,
  76 testes em 0,084 s. Próxima ação é documentar lacunas e validar a suíte.
- [x] 1.9 Em 20/12/2026, exemplo em docs/api.md confirma totais 4 e 3
  com lacuna em apenas um canal. Suíte completa na IDE isolada, 560 testes
  em 25,274 s, 38 ignorados e nenhuma falha. Próxima ação é testar
  a interseção de três canais após pan e zoom em memória.
- [x] 1.9 Três canais com fins distintos preservam a interseção após
  zoom e pan em memória. IDE isolada, 77 testes em 0,101 s. Próxima ação
  é oferecer o mesmo recorte comum em selection_stats e validar os extremos.
- [x] 1.9 Em 20/12/2026, selection_stats aceita common_with. Após zoom e pan,
  extremos nos índices 5 e 6, média 5,5. IDE isolada, 77 testes em 0,085 s.
  Próxima ação é validar recorte vazio, lacunas e vista incompatível.
- [x] 1.9 IDE isolada, 78 testes em 0,096 s. Confirmados primeiro mínimo
  empatado, lacunas locais, seleção intacta, interseção vazia e rejeição
  de outra vista. Próxima ação é documentar a API e validar a suíte.
- [x] 1.9 Em 20/12/2026, exemplo de docs/api.md com 9 verificações
  aprovadas. Suíte completa na IDE isolada, 562 testes em 25,637 s,
  38 ignorados e nenhuma falha. Próxima ação é verificar a exportação CSV
  do intervalo comum com índices absolutos e lacunas.
- [x] 1.9 Em 20/12/2026, selection_csv preservou índices 2 a 4 e lacunas
  distintas após a volta do anel. Interseção vazia só com cabeçalho e vista
  incompatível rejeitada. IDE isolada, 79 testes em 0,083 s. Próxima ação
  é exportar a seleção diretamente em fluxo e testar zoom e pan.
- [x] 1.9 write_selection_csv grava linha a linha com cabeçalho opcional.
  Após zoom e pan em memória, três canais produziram índices comuns 5 e 6.
  IDE isolada, 79 testes em 0,088 s. Próxima ação é documentar e validar
  a suíte completa.
- [x] 1.9 Em 20/12/2026, docs/api.md com 14 verificações aprovadas.
  Suíte completa isolada, 563 testes em 25,478 s, 38 ignorados, zero
  falhas. Próxima ação é validar a reprodução sincronizada dos CSVs
  de seleção com lacunas diferentes por canal.
- [x] 1.9 Reprodução sincronizada confirmada nos lotes (2, 0, 2) e
  (4, 2, 1), preservando lacunas independentes. IDE isolada, 80 testes
  em 0,110 s. Próxima ação é aplicar o recorte da seleção à tabela CSV
  multicanal sem materializar uma string por canal.
- [x] 1.9 write_table(shared_view=True) valida as colunas antes de escrever.
  Recorte [2, 5), ordem B/A e lacunas confirmados em fluxo. IDE isolada,
  81 testes em 0,090 s. Próxima ação é expor a opção em table_csv.
- [x] 1.9 table_csv com shared_view confirmou rejeição e saída idêntica
  ao fluxo. IDE isolada, 81 testes em 0,085 s. Próxima ação é documentar
  o recorte e executar a suíte completa.
- [x] 1.9 Em 20/12/2026, exemplo de recorte multicanal em docs/api.md
  aprovado por doctest. Suíte completa isolada em 25,948 s, 565 testes,
  38 ignorados e zero falhas. Próxima ação é validar replay_table
  da seleção com colunas invertidas e índices renumerados desde zero.
- [x] 1.9 replay_table restaurou B,A por nome com lacunas e índices locais
  0 a 2 para originais 2 a 4. IDE isolada, 565 testes em 25,544 s,
  38 ignorados, zero falhas. Próxima ação é unificar a validação dos
  destinos em replay_table e replay_table_parts.
- [x] 1.9 _table_targets centraliza tamanho do lote, nomes e destinos
  distintos. IDE isolada, 81 testes em 0,092 s. Próxima ação é verificar
  rejeição de destinos duplicados antes de consumir qualquer fluxo.
- [x] 1.9 Destinos duplicados rejeitados sem consumir o CSV ou o iterador
  de partes e sem inserir amostras. IDE isolada, 566 testes em 25,957 s,
  38 ignorados e zero falhas. Próxima ação é testar retomada da seleção
  em destinos com histórico prévio e rotação do buffer circular.
- [x] 1.9 Com três amostras prévias e capacidade quatro, índices 2 a 4
  entraram em 3 a 5, preservando a lacuna e a última amostra anterior.
  IDE isolada, 83 testes em 0,100 s. Próxima ação é validar o mesmo
  deslocamento com replay_table_parts e capacidades diferentes.
- [x] 1.9 Duas partes com ordem de colunas variável e capacidades 4 e 8
  preservaram o alinhamento local e as lacunas. IDE isolada, 84 testes
  em 0,107 s. Próxima ação é validar a reexportação do intervalo comum
  após rotação desigual e executar a suíte completa.
- [x] 1.9 Reexportação após rotação desigual limitada aos índices 2 a 5
  com lacunas nos canais corretos. IDE isolada, 568 testes em 26,893 s,
  38 ignorados, zero falhas. Próxima ação é documentar em docs/api.md
  o mapeamento dos índices com histórico e retenção desigual.
- [x] 1.9 docs/api.md demonstra índices de origem e destino e retenção desigual.
  IDE isolada, 2 testes em 0,290 s. Próxima ação é verificar contagens iniciais diferentes.
- [x] 1.9 Tabelas simples e multipartes rejeitam contagens divergentes antes
  de consumir entradas. IDE isolada, 85 testes em 0,096 s. Próxima ação é
  aplicar a mesma proteção a replay_session e testar retomada.
- [x] 1.9 replay_session com check_history=True permite corrigir contagens
  e retomar sem rebobinar. A primeira suíte revelou regressão em sessão vazia.
  Validação antecipada opcional preserva esse caso. IDE isolada em 20/12/2026,
  570 testes em 26,296 s, 38 ignorados, zero falhas. Próxima ação é verificar
  compatibilidade de tabelas vazias com históricos divergentes.
- [x] 1.9 check_history=True agora também é opcional em tabelas simples e
  multipartes. Cabeçalho sem linhas e lista vazia preservam o comportamento
  padrão. IDE isolada, 570 testes em 26,570 s, 38 ignorados, zero falhas.
  Próxima ação é testar divergência introduzida entre lotes e confirmar
  que o lote rejeitado não altera nenhum canal.
- [x] 1.9 Em 20/12/2026, seis casos de divergência entre lotes preservaram
  contagens e amostras em tabela, multipartes e sessão, com e sem check_history.
  IDE isolada, 87 testes em 0,094 s. Próxima ação é centralizar a validação
  e a aplicação de lotes para os três formatos.
- [x] 1.9 replay_session usa _table_batches após alinhar os índices de origem.
  IDE isolada, 87 testes em 0,089 s. Próxima ação é documentar e testar a
  retomada após rejeição de um lote já lido.
- [x] 1.9 Retomada documentada em docs/api.md e verificada com start=7
  após lote lido e rejeitado. Sem duplicação, destino local 3. Em 20/12/2026,
  IDE isolada, 572 testes em 26,477 s, 38 ignorados, zero falhas. Próxima
  ação é verificar retomada multipartes com lacuna nos índices de origem.
- [x] 1.9 Retomada multipartes com start=7 após origem 6 encontrou a origem
  12 na posição local 2, mesmo com colunas invertidas. IDE isolada, 89 testes
  em 0,092 s. Próxima ação é testar retomada de sessão com arquivos separados
  e limite stop exclusivo dentro de uma lacuna.
- [x] 1.9 Sessão com dois CSV e cinco leituras vazias entre 6 e 12.
  Cortes exclusivos em 9 e 12 preservaram as cinco lacunas. O leitor
  rejeitou corretamente índices saltados no primeiro ensaio. Após corrigir
  os dados, 90 testes passaram em 0,089 s na IDE isolada. Próxima ação
  é verificar a lacuna de índices entre arquivos sucessivos.
- [x] 1.9 Dois pares de CSV com origens 6 e 12, corte em 9. Retomada
  na posição local 1 sem preencher o intervalo entre arquivos. IDE isolada,
  91 testes em 0,093 s. Próxima ação é documentar os dois tipos de lacuna
  e validar a suíte completa.
- [x] 1.9 docs/api.md explica a retomada e a diferença entre campos
  vazios e intervalos entre arquivos. IDE isolada, 575 testes em 26,111 s,
  537 aprovados, 38 ignorados e zero falhas. Próxima ação é testar
  retomada com descarte circular durante a lacuna.
- [x] 1.9 Retomada com capacidades 4 e 8 após descarte durante a lacuna.
  Intervalos finais [3,7) e [0,7), leitura 12 na posição 6 de ambos.
  IDE isolada, 91 testes em 0,089 s. Próxima ação é conferir a exportação
  do intervalo comum após essa retomada com origem externa 6.
- [x] 1.9 Exportação comum em tabela e por canal com origem 6 após
  descarte. Índices 9 a 11 vazios e 12 com 3.0 e 4.0. Corrigida a
  expectativa de inteiros no teste. IDE isolada, 91 testes em 0,089 s.
  Próxima ação é reimportar a tabela e conferir a seleção por índice.
- [x] 1.9 Reimportação de [10,13) com destinos invertidos e lotes
  de 2 e 1. Reexportação com origem 10 preservou as duas linhas vazias
  e os valores por nome. IDE isolada, 91 testes em 0,091 s. Próxima
  ação é documentar a origem após recorte e validar a suíte completa.
- [x] 1.9 docs/api.md documenta as origens 6 e 10 após descarte
  e recorte. IDE isolada, 575 testes em 26,344 s, 38 ignorados e zero
  falhas. Próxima ação é testar início anterior ao histórico disponível.
- [x] 1.9 Recorte desde 6 com primeira linha disponível em 9.
  O primeiro lote inteiramente vazio preservou a origem 9 e a tabela
  foi reproduzida integralmente. IDE isolada, 92 testes em 0,090 s.
  Próxima ação é validar o recorte equivalente em replay_session
  com arquivos separados e limites de lote diferentes.
- [x] 1.9 replay_session com dois arquivos e lotes de 1, 2, 3 e 8.
  Origem 9 preservada nas duas saídas. IDE isolada, 577 testes em
  26,126 s, 539 aprovados e 38 ignorados. Próxima ação é verificar
  a retomada com stop exclusivo antes da primeira linha disponível,
  sem mutação dos canais nem criação de amostras.
- [x] 1.9 replay_session com stop 8 e 9 antes da linha de índice 9 ou
  no seu limite exclusivo. Nenhum lote e CSV dos dois canais inalterado,
  inclusive lacunas. IDE isolada, 578 testes em 26,218 s, 38 ignorados,
  sem falhas. Próxima ação é testar os mesmos limites em replay_table
  e retomar na primeira linha sem duplicação.
- [x] 1.9 replay_table e replay_table_parts preservaram o histórico
  com stop 8 e 9. Retomadas [9,10) e [10,11) sem duplicação, colunas
  invertidas e lacunas conferidas por CSV. IDE isolada, 579 testes em
  26,060 s, 38 ignorados, sem falhas. Próxima ação é verificar a retomada
  após descarte em anel com capacidade menor que o lote.
- [x] 1.9 replay_table retomado no índice 26 após seis linhas em anel de
  quatro. CSV preservou 24 a 27 e lacunas. IDE isolada, 580 testes em
  27,500 s, 38 ignorados, sem falhas. Próxima ação é limitar a consulta
  do cursor aos trechos de lotes ainda presentes no anel.
- [x] 1.9 LivePlot.retained_batches recorta lotes para o cursor sem perder
  índices externos nem lacunas. IDE isolada, 582 testes em 26,593 s,
  38 ignorados, sem falhas. Próxima ação é conferir o cursor compartilhado
  entre anéis com capacidades diferentes.
- [x] 1.9 Cursor compartilhado em anéis de oito e quatro posições.
  replay_table_parts distinguiu descarte e lacuna na interseção dos
  históricos. IDE isolada, 583 testes em 26,198 s, 38 ignorados, sem
  falhas. Próxima ação é integrar o recorte de lotes às medições de
  intervalos externos separados por perdas entre partes.
- [x] 1.9 replay_stats mediu [10,21) após descarte e perda entre partes.
  Extremos nos índices externos 11 e 20, média 4. IDE isolada, 584 testes
  em 27,232 s, 38 ignorados, sem falhas. Próxima ação é medir a retenção
  comum entre canais de capacidades diferentes.
- [x] 1.9 replay_stats com common_with preservou o cursor e contou 2 e 1
  valores em anéis de 8 e 4 com lacuna. IDE isolada, 585 testes em
  25,736 s, 38 ignorados, sem falhas. Próxima ação é documentar o contrato
  e validar empates e intervalos vazios.
- [x] 1.9 Contrato de replay_stats em docs/api.md. Empate entre lotes
  preservou índice 30 e [31,31) retornou contagem zero e medidas None.
  IDE isolada, 586 testes em 25,314 s, 38 ignorados, sem falhas.
  Próxima ação é detectar lotes sobrepostos para evitar contagem dupla.
- [x] 1.9 replay_stats rejeitou lote repetido e sobreposições locais
  ou externas. IDE isolada, 587 testes em 26,049 s, 38 ignorados, sem
  falhas. Próxima ação é exportar por CSV o intervalo medido preservando
  índices originais descontínuos e lacunas.
- [x] 1.9 write_replay_csv preservou 11, 12 vazio e 20 após perda e
  volta do anel. IDE isolada, 103 testes em 0,101 s. Próxima ação é
  validar sobreposições antes de gravar o cabeçalho.
- [x] 1.9 Lotes repetidos ou sobrepostos em qualquer eixo deixaram a
  saída intacta. IDE isolada, 103 testes em 0,114 s. Próxima ação é
  validar retenção comum sem cabeçalho e documentar o contrato.
- [x] 1.9 Em 20/12/2026, retenção comum sem cabeçalho preservou 11
  com B vazio e 12 com A vazio. Contrato em docs/api.md. Suíte isolada
  da IDE, 588 testes em 26,071 s, 38 ignorados, sem falhas. Próxima ação
  é exportar os canais sincronizados em uma única tabela de replay.
- [x] 1.9 write_replay_table preservou lacunas em 11 e 12 na retenção
  comum de dois anéis. IDE isolada, 589 testes em 25,450 s, 38 ignorados,
  sem falhas. Próxima ação é testar continuação e falhas antes da escrita.
- [x] 1.9 Continuação sem cabeçalho e rejeição de vistas distintas e
  sobreposições sem escrita parcial. Contrato em docs/api.md. IDE isolada,
  590 testes em 25,382 s, 38 ignorados, sem falhas. Próxima ação é validar
  ida e volta de partes descontínuas com seleção de colunas.
- [x] 1.9 A leitura estrita recusou o salto 11 para 20 na linha 3.
  replay_table com allow_gaps=True recuperou dois lotes e o pico de B
  no índice 20 após seleção e reordenação. IDE isolada, 591 testes em
  23,951 s, 38 ignorados, sem falhas. Próxima ação é cobrir regressões
  e duplicatas de índice com allow_gaps e cortes por intervalo.
- [x] 1.9 Em 20/12/2026, após 10 e 20, allow_gaps recusou 20, 19
  e 10 na linha 4 sem alterar os dois lotes aplicados. IDE isolada,
  108 testes de replay em 0,097 s. Próxima ação é cortar intervalos
  nas lacunas e dentro dos lotes.
- [x] 1.9 Cortes em [11,21), [12,20), [15,22) e [10,16) confirmaram
  índices originais e contagens locais sem preencher saltos. IDE isolada,
  109 testes em 0,101 s. Próxima ação é detectar perdas internas na
  pré-validação de tabelas descontínuas.
- [x] 1.9 validate_table_parts com allow_gaps identificou perdas nas
  bordas, dentro e entre arquivos. Modo estrito preservado. IDE isolada,
  110 testes em 0,101 s. Próxima ação é reproduzir essas partes.
- [x] 1.9 Em 20/12/2026, replay_table_parts com allow_gaps separou
  10, 15, 16–17 e 22 por salto ou troca de arquivo. API documentada.
  Suíte isolada da IDE, 595 testes em 23,843 s, 38 ignorados, sem falhas.
  Próxima ação é testar sobreposição entre arquivos descontínuos
  com seleção de canais e limite de leitura.
- [x] 1.9 Em 20/12/2026, replay com seleção de B rejeitou sobreposição
  antes do início e parou na lacuna sem abrir outro arquivo. IDE isolada,
  597 testes em 24,375 s, 38 ignorados. Próxima ação é listar perdas
  incrementalmente sem acumular todos os intervalos em memória.
- [x] 1.9 Em 20/12/2026, iter_table_gaps entregou [0,2) e [3,6)
  antes de abrir a segunda parte e detectar sobreposição. API documentada.
  IDE isolada, 598 testes em 24,242 s, 38 ignorados. Próxima ação é
  medir memória com muitas perdas e verificar a contagem em fluxo.
- [x] 1.9 Em 20/12/2026, 20.000 perdas unitárias em fluxo, incluindo
  a final, com pico de alocações Python abaixo de 1 MiB no tracemalloc.
  IDE isolada, 599 testes em 24,174 s, 38 ignorados, sem falhas.
  Próxima ação é exportar intervalos de perdas em CSV incremental.
- [x] 1.9 Em 20/12/2026, write_table_gaps exportou três intervalos
  e somou seis amostras perdidas. API documentada. IDE isolada,
  600 testes em 24,724 s, 38 ignorados. Próxima ação é verificar
  escrita antes de erro tardio e saída sem perdas.
- [x] 1.9 Em 20/12/2026, CSV sem perdas retornou zero e só cabeçalho.
  A primeira linha já estava gravada antes da sobreposição na parte b.
  IDE isolada, 602 testes em 25,081 s, 38 ignorados. Próxima ação é
  medir memória da exportação com destino sem retenção.
- [x] 1.9 Em 20/12/2026, exportação de 20.000 perdas unitárias
  produziu 20.001 escritas com cabeçalho e pico Python abaixo de 1 MiB
  em destino sem retenção. IDE isolada, 602 testes em 25,362 s,
  38 ignorados. Próxima ação é verificar interrupção da leitura
  quando o destino CSV falha durante a escrita.
- [x] 1.9 Em 20/12/2026, com allow_gaps=True, falha na segunda perda
  propagou o OSError original sem ler outra linha. IDE isolada, 603 testes
  em 25,615 s, 38 ignorados. Próxima ação é detectar escrita parcial.
- [x] 1.9 Em 20/12/2026, escrita parcial no cabeçalho ou no intervalo
  lança OSError antes da próxima parte. API documentada. IDE isolada,
  604 testes em 25,061 s, 38 ignorados. Próxima ação é validar ida e
  volta dos intervalos CSV com índices superiores a 2**53.
- [x] 1.9 Em 20/12/2026, csv.DictReader e int recuperaram dois intervalos
  acima de 2**53 sem arredondamento e cinco perdas. IDE isolada,
  605 testes em 25,312 s, 38 ignorados. Próxima ação é verificar
  precisão dos índices na reprodução desses dados em LivePlot.
- [x] 1.9 Em 20/12/2026, reprodução esparsa acima de 2**53 preservou
  os dois lotes e o cursor ao consultar uma lacuna. IDE isolada,
  122 testes de replay em 0,835 s. Próxima ação é testar zoom e pan
  em coordenadas inteiras grandes na vista.
- [x] 1.9 Em 20/12/2026, zoom 2× iniciava uma amostra antes em
  2**53 + 1. Aritmética racional corrigiu o centro e a escala.
  Zoom, pan e retorno com âncora inteira em memória passaram.
  IDE isolada, 607 testes em 26,114 s, 38 ignorados. Próxima ação
  é testar reexportação esparsa e documentar a precisão.
- [x] 1.9 Em 20/12/2026, reexportação recortada preservou índices
  acima de 2**53 e omitiu linhas ausentes. Precisão documentada em
  docs/api.md. IDE isolada, 123 testes de replay em 0,782 s.
  Próxima ação é conferir arredondamento em meios índices no zoom.
- [x] 1.9 Em 20/12/2026, seis casos de empate no zoom confirmaram
  arredondamento para o par no início e na largura, inclusive junto
  a ±2**53. IDE isolada, 124 testes em 0,806 s. Próxima ação é
  verificar a precisão do recorte após descarte pelo histórico circular.
- [x] 1.9 Em 20/12/2026, histórico de quatro amostras descartou duas
  e preservou os dois segmentos esparsos acima de 2**53 e o cursor
  na primeira amostra válida. IDE isolada, 125 testes em 0,961 s.
  Próxima ação é validar a exportação comum com capacidades diferentes.
- [x] 1.9 Em 20/12/2026, CSV comum de canais com capacidades 8 e 4
  preservou três linhas acima de 2**53, excluindo descarte, lacuna e
  limite final. IDE isolada, 610 testes em 25,939 s, 38 ignorados.
  Próxima ação é conferir extremos no mesmo recorte.
- [x] 1.9 Em 20/12/2026, replay_stats nos dois canais confirmou
  médias 4 e 5 e índices originais dos extremos em ordem inversa.
  IDE isolada, 126 testes em 0,863 s. Próxima ação é verificar
  a escrita incompleta de linhas em write_replay_table.
- [x] 1.9 Em 20/12/2026, exportadores CSV de amostras e replay
  passaram a sinalizar OSError quando o destino informa escrita parcial.
  Testados cabeçalho e dados de replay individual e multicanal.
  IDE isolada, 611 testes em 25,489 s, 38 ignorados. Próxima ação
  é testar escrita parcial nas exportações diretas sem replay.
- [x] 1.9 Em 20/12/2026, write_csv e write_table detectaram escrita
  parcial com e sem cabeçalho. IDE isolada, 127 testes em 0,852 s.
  Próxima ação é testar destinos que retornam None e documentar
  o contrato de escrita CSV em docs/api.md.
- [x] 1.9 Em 20/12/2026, cinco exportadores produziram texto e retorno
  iguais aos de StringIO quando write retornou None. Contrato em docs/api.md.
  IDE isolada, 128 testes em 0,775 s. Próxima ação é unificar a verificação
  de escrita do relatório de perdas com a dos demais CSV.
- [x] 1.9 Em 20/12/2026, o relatório de perdas passou a usar _CSVOutput
  mantendo a mensagem específica. IDE isolada, 128 testes em 0,825 s.
  Próxima ação é verificar propagação de falha após a primeira amostra.
- [x] 1.9 Em 20/12/2026, quatro exportadores interromperam a escrita na
  segunda amostra e propagaram a exceção original sem novas tentativas.
  IDE isolada, 613 testes em 25,333 s, 38 ignorados, sem falhas.
  Próxima ação é verificar round-trip CSV com nomes de canais contendo
  aspas, vírgulas e quebras de linha.
- [x] 1.9 Em 20/12/2026, tabela direta e replay com vista compartilhada
  preservaram nome com aspas, vírgula e CRLF na leitura por nome em ordem
  inversa. IDE isolada, 130 testes em 0,835 s. Próxima ação é testar
  a leitura de partes com esses cabeçalhos e colunas reordenadas.
- [x] 1.9 Em 20/12/2026, replay_table_parts preservou índices e valores
  com CRLF, vírgula e aspas no nome e colunas invertidas na segunda parte.
  Corrigido argumento redundante no teste. IDE isolada, 131 testes em
  0,855 s. Próxima ação é verificar lacunas e ordem estrita na validação.
- [x] 1.9 Em 20/12/2026, validate_table_parts detectou [6, 9) por nome
  e rejeitou a inversão em ordem estrita. IDE isolada, 132 testes em
  0,833 s. Próxima ação é conferir números de linha após cabeçalho multilinha.
- [x] 1.9 Em 20/12/2026, quatro erros após cabeçalho de duas linhas
  apontaram a linha física 4 (amostra, índice, não finito e aspas abertas).
  IDE isolada, suíte completa em 25,370 s, 617 testes, 38 ignorados, sem
  falhas. Próxima ação é verificar se o erro identifica a parte de origem
  quando dois arquivos têm o mesmo número de linha.
- [x] 1.9 Em 20/12/2026, validação e reprodução identificaram a parte
  two, linha 3, mantendo os fluxos abertos e a amostra já reproduzida.
  IDE isolada, 618 testes em 25,711 s, 38 ignorados, sem falhas.
  Próxima ação é testar retomada pela segunda parte corrigida sem duplicar
  a primeira amostra, inclusive com histórico circular pequeno.
- [x] 1.9 Em 20/12/2026, retomada da parte corrigida no índice 6 sem
  duplicação, com cinco inserções e quatro valores retidos. IDE isolada,
  135 testes de replay em 0,837 s. Próxima ação é testar falha após um
  lote completo da segunda parte e retomada pelo último lote confirmado.
- [x] 1.9 Em 20/12/2026, erro no índice 9 deixou o lote 8–9 inteiro
  pendente em ambos os canais. Retomada em 8 com colunas invertidas
  preservou os pares. IDE isolada, 136 testes em 0,861 s. Próxima ação
  é documentar e testar a retomada com lacuna entre lotes.
- [x] 1.9 Em 20/12/2026, retomada documentada em docs/api.md.
  Com início 102, o índice 110 voltou na posição local 2 e a lacuna
  permaneceu sem cursor. IDE isolada, 621 testes em 25,179 s, 38
  ignorados, zero falhas. Próxima ação é validar retomada com stop
  exclusivo dentro de uma lacuna e leitura tardia da parte seguinte.
- [x] 1.9 Em 20/12/2026, retomada [101, 105) aplicou somente 101
  antes da lacuna até 110 sem solicitar a parte seguinte. IDE isolada,
  138 testes de replay em 0,826 s. Próxima ação é verificar a mesma
  seleção quando a lacuna atravessa a fronteira entre arquivos.
- [x] 1.9 Em 20/12/2026, [101, 105) entre arquivos aplicou só 101,
  sem ler a linha inválida após 110 nem pedir a terceira parte. IDE
  isolada, 139 testes em 0,854 s. Próxima ação é retomar em 105 até 111.
- [x] 1.9 Em 20/12/2026, [100, 105) seguido de [105, 111) preservou
  110 na posição 2 sem duplicação. IDE isolada, 140 testes em 0,843 s.
  Próxima ação é documentar limites adjacentes e validar a suíte completa.
- [x] 1.9 Em 20/12/2026, exemplo de intervalos adjacentes em docs/api.md.
  IDE isolada, 624 testes em 25,135 s, 38 ignorados e zero falhas.
  Próxima ação é verificar a exportação dos lotes reunidos em CSV
  após sobrescrita parcial do primeiro lote no buffer circular.
- [x] 1.9 Em 20/12/2026, CSV de lotes reunidos após sobrescrita parcial
  manteve 101, 102 vazio, 110 e 111. IDE isolada, 141 testes de replay
  em 0,810 s sem falhas. Próxima ação é validar retenção comum na tabela.
- [x] 1.9 Em 20/12/2026, tabela com capacidades 8 e 4 reimportada
  em ordem inversa por nome preservou vazios e dois blocos de duas linhas.
  IDE isolada, 142 testes em 0,836 s sem falhas. Próxima ação é documentar
  a retenção comum e validar a suíte completa.
- [x] 1.9 Em 20/12/2026, docs/api.md descreve retenção comum e
  reimportação com lacunas. IDE isolada, 626 testes em 25,385 s,
  38 ignorados e zero falhas. Próxima ação é validar a exportação
  com o primeiro lote totalmente sobrescrito e o segundo parcialmente retido.
- [x] 1.9 Em 20/12/2026, CSV descartou o primeiro lote e o índice 110,
  mantendo 111 a 114 com 112 vazio. IDE isolada, 143 testes de replay
  em 0,851 s. Próxima ação é conferir o mesmo corte na tabela multicanal.
- [x] 1.9 Em 20/12/2026, tabela sem cabeçalho nas duas ordens de canais
  reteve 111 a 113 com limite exclusivo 114 e vazios distintos. IDE isolada,
  144 testes em 0,848 s. Próxima ação é documentar o corte e rodar a suíte.
- [x] 1.9 Em 20/12/2026, docs/api.md exemplifica o descarte integral
  e parcial de lotes. Suíte completa na IDE isolada, 628 testes em
  25,484 s, 38 ignorados e zero falhas. Próxima ação é comparar
  replay_stats com o CSV sob a mesma retenção comum após descarte integral.
- [x] 1.9 Em 20/12/2026, replay_stats e CSV com common_with coincidiram
  após descarte integral. Média 5, mínimo em 113, máximo em 111 e lacuna
  em 112. IDE isolada, 145 testes de replay em 0,862 s. Próxima ação
  é validar cursores sincronizados no limite do lote descartado.
- [x] 1.9 Em 20/12/2026, LivePlot.probe_retained preservou o cursor em
  111 ao consultar índices descartados e distinguiu lacunas em 111 e 112.
  IDE isolada, 146 testes de replay em 0,782 s. Próxima ação é verificar
  a rejeição de lotes sobrepostos e vistas incompatíveis sem mover o cursor.
- [x] 1.9 Em 20/12/2026, sobreposição posterior ao alvo, vista distinta
  e índices inválidos geraram ValueError sem deslocar o cursor local zero.
  IDE isolada, 147 testes de replay em 0,885 s. Próxima ação é documentar
  probe_retained e executar a suíte completa.
- [x] 1.9 Em 20/12/2026, docs/api.md descreve a consulta do histórico
  comum. Suíte completa na IDE isolada, 631 testes em 24,783 s,
  38 ignorados e zero falhas. Próxima ação é validar notificações do
  cursor com três canais e retenção alterada após nova escrita.
- [x] 1.9 Em 20/12/2026, após escrita só em C, o índice 50 expirou
  sem notificação, 51 mostrou lacuna em B e 52 respeitou a desconexão.
  Corrigidas capacidades do teste para potências de dois. IDE isolada,
  148 testes em 0,823 s. Próxima ação é conferir o mesmo recorte
  em estatísticas e CSV após escrita assimétrica.
- [x] 1.9 Em 20/12/2026, o CSV C,A,B manteve 51 e 52 e as estatísticas
  de B contaram só 52. IDE isolada, 149 testes em 0,823 s. Próxima ação
  é verificar expiração total após zoom e pan e documentar notificações.
- [x] 1.9 Em 20/12/2026, com todos os lotes expirados em C após zoom
  e pan em memória, a vista manteve (1, 5), cursor 2 e zero eventos.
  CSV só com cabeçalho. Notificações documentadas em docs/api.md.
  IDE isolada, 634 testes em 25,309 s, 38 ignorados e zero falhas.
  Próxima ação é validar a retomada do cursor com novos lotes após
  expiração total dos anteriores.
- [x] 1.9 Em 20/12/2026, o segundo replay substituiu o histórico comum.
  O índice 82 retomou o cursor local 5 com uma notificação e lacuna em A.
  IDE isolada, 151 testes de replay em 0,823 s. Próxima ação é comparar
  o CSV e as medições dos dois replays com retenção parcial do primeiro.
- [x] 1.9 Em 20/12/2026, CSV comum reteve 51, 52, 80 e 81.
  A teve média 4 nas três amostras válidas e extremos em 80 e 52.
  IDE isolada, 636 testes em 24,948 s, 38 ignorados, zero falhas.
  Próxima ação é testar o cursor entre replays após zoom e pan.
- [x] 1.9 Em 20/12/2026, após zoom e pan o cursor preservou [1, 5)
  com eventos apenas em 1, 3 e 4. IDE isolada, 153 testes de replay
  em 0,845 s, zero falhas. Próxima ação é documentar o recorte comum.
- [x] 1.9 Em 20/12/2026, docs/api.md ganhou exemplo de retenção
  parcial com três canais. IDE isolada, 637 testes em 24,930 s,
  38 ignorados e zero falhas. Próxima ação é verificar a reimportação
  do CSV comum descontínuo com allow_gaps=True e comparar os extremos.
- [x] 1.9 Em 20/12/2026, reimportação com allow_gaps=True em lotes
  de 1, 3 e 256 preservou mínimos em 80 e máximos em 52 nos três canais.
  IDE isolada, 154 testes em 0,818 s. Próxima ação é comparar a segunda
  exportação e consultar o cursor no salto entre 52 e 80.
- [x] 1.9 Em 20/12/2026, segunda exportação idêntica após reimportação.
  Cursor local 1 em 52, mantido em 79 e atualizado para 2 em 80.
  IDE isolada, 639 testes em 24,565 s, 38 ignorados e zero falhas.
  Próxima ação é documentar a renumeração local e testar recorte [53, 81).
- [x] 1.9 Em 20/12/2026, docs/api.md explica os novos índices locais.
  No recorte [53, 81), CSV e extremos dos três canais apontaram só 80.
  IDE isolada, 156 testes de replay em 0,808 s. Próxima ação é validar
  a retomada incremental com novos dados após a reimportação e descarte
  do primeiro lote pelo buffer circular.
- [x] 1.9 Em 20/12/2026, após reimportação e entrada de 82 e 83,
  CSV reteve 80 a 83 e cursor descartou 52. IDE isolada, 157 testes
  de replay em 0,847 s. Próxima ação é conferir extremos após descarte.
- [x] 1.9 Em 20/12/2026, extremos após descarte usam índices de origem
  e a contagem exclui a lacuna de A. IDE isolada, 158 testes de replay
  em 0,871 s. Próxima ação é testar nova volta completa do buffer.
- [x] 1.9 Em 20/12/2026, após volta completa em lotes de 3 e 1,
  CSV contém somente 90 a 93, preservando o vazio de B em 91.
  IDE isolada, 643 testes em 25,210 s, 38 ignorados e zero falhas.
  Próxima ação é documentar como conservar os lotes na retomada.
- [x] 1.9 Em 20/12/2026, docs/api.md mostra como acumular lotes
  após restaurar uma sessão. IDE isolada, 159 testes de replay em
  0,813 s. Próxima ação é validar retomada com capacidades desiguais
  e exportação limitada ao intervalo comum dos canais.
- [x] 1.9 Em 20/12/2026, após corrigir capacidade inválida 6 no teste,
  alternar o menor buffer entre A, B e C (4, 8 e 16) exportou 80 a 82
  com fim exclusivo 83. IDE isolada, 160 testes de replay em 0,903 s.
  Próxima ação é comparar cursor individual e comum após a retomada.
- [x] 1.9 Em 20/12/2026, A ainda encontra 52, mas C já descartou
  esse índice. A busca comum preserva o cursor em 80 e aceita 81 mesmo
  sem valor em A. IDE isolada, 161 testes de replay em 0,939 s.
  Próxima ação é comparar medições individuais e comuns.
- [x] 1.9 Em 20/12/2026, corrigida a expectativa de mínimo de A
  no teste e escolhido B para distinguir os máximos. B tem 5 valores
  e máximo em 52, contra 4 e máximo em 81 no intervalo comum.
  IDE isolada, 646 testes em 27,280 s, 38 ignorados, zero falhas.
  Próxima ação é validar a reimportação do CSV comum com capacidade 2
  no menor canal e conferir os índices após novo descarte.
- [x] 1.9 Em 20/12/2026, reimportação em capacidades 2, 4 e 8
  manteve 81 em B e reexportou apenas 82 e 83 em comum. IDE isolada,
  163 testes de replay em 0,875 s. Próxima ação é conferir o zoom
  e o pan CPU sobre essa vista reimportada com descarte assimétrico.
- [x] 1.9 Em 20/12/2026, test_reimport_zoom_pan_envelopes confirmou
  A vazio em [0, 2) e os valores 9 e 3 em [2, 4). IDE isolada,
  164 testes em 0,911 s. Próxima ação é comparar quadros CPU com
  uma reconstrução após cada movimento.
- [x] 1.9 Em 20/12/2026, test_reimport_cpu_frames comparou os
  comandos de desenho, sem exigir ordem entre camadas, com painéis
  reconstruídos nas posições 1, 0, 2 e 1. IDE isolada, 165 testes
  em 0,935 s. Próxima ação é validar follow após novo descarte.
- [x] 1.9 Em 20/12/2026, test_reimport_follow_after_eviction
  confirmou a volta de A aos índices locais 4 e 5 e o início comum
  em 84 após follow. IDE isolada, 650 testes em 28,328 s, 38 ignorados,
  zero falhas. Próxima ação é validar a exportação SVG da vista
  deslocada com A vazio e B e C visíveis.
- [x] 1.9 Em 20/12/2026, test_reimport_svg_pan passou em 0,017 s na
  IDE isolada. Após zoom e pan para [0, 2), SVG sem curva em A,
  B com 2 e 5 e C com 3 e 6. Próxima ação é verificar o retorno
  das três curvas e do cursor sincronizado após pan para [2, 4).
- [x] 1.9 Em 20/12/2026, os dois testes reimport_svg passaram em
  0,013 s na IDE isolada. O cursor 82 voltou no índice local 2
  com leituras 9, 1 e 2 V e as três curvas corretas. Próxima ação
  é validar o SVG após novo descarte e follow.
- [x] 1.9 Em 20/12/2026, 168 testes de replay em 0,961 s na IDE
  isolada. A curva de A sumiu após descarte e voltou com 6 e 2 V
  após follow. Próxima ação é verificar o zoom com fator inteiro
  além do alcance de float.
- [x] 1.9 Em 20/12/2026, test_zoom_large_integer_then_pan reproduziu
  OverflowError com 10**400. O zoom agora evita converter inteiros
  e Fraction para float na validação. Confirmados [1, 2) e pan para
  [3, 4). IDE isolada, 653 testes em 26,555 s, 38 ignorados, zero
  falhas. Próxima ação é validar fatores fracionários extremos e
  preservação da vista ao rejeitar fatores inválidos.
- [x] 1.9 Em 20/12/2026, 9 testes de cache CPU em 0,034 s na IDE
  isolada. Fraction(10**400, 3) manteve uma amostra. Zero, negativos,
  infinito e NaN geraram ValueError sem alterar vista nem cursor.
  Próxima ação é validar a redução extrema de zoom com fator recíproco
  e retorno à escala original em canais com capacidades diferentes.
- [x] 1.9 Em 20/12/2026, filtro reciprocal_zoom na IDE isolada,
  3 testes em 0,063 s. A redução por 1/10**400 respeitou a retenção
  de cada canal e a volta a [1, 3) restaurou os três SVGs idênticos.
  Próxima ação é comparar a renderização CPU e SVG durante a redução
  com amostras ausentes entre segmentos.
- [x] 1.9 Em 20/12/2026, reciprocal_zoom_gaps passou na IDE isolada
  (3 testes em 0,083 s). CPU e SVG coincidiram ponto a ponto nas duas
  linhas e na amostra isolada. Próxima ação é testar pan sobre lacunas.
- [x] 1.9 Em 20/12/2026, pan_across_gaps passou na IDE isolada
  (3 testes em 0,050 s). O pan mostrou ponto, linha, intervalo sem
  valores e o ponto inicial. Próxima ação é verificar descarte circular.
- [x] 1.9 Em 20/12/2026, test_pan_after_ring_eviction confirmou que
  o descarte circular remove a linha antiga em CPU e SVG e o pan
  recupera a nova. Suíte isolada da IDE em 24,659 s, 658 testes,
  38 ignorados e zero falhas. Próxima ação é verificar lacunas sob
  redução do envelope em séries maiores que a largura em pixels.
- [x] 1.9 Em 20/12/2026, test_dense_gap_keeps_middle_sample confirmou
  três pontos separados em CPU e SVG com 1281 amostras. Corrigida a
  regressão de cache mantendo a chamada a envelope. Suíte isolada da IDE
  em 25,232 s, 659 testes, 38 ignorados e zero falhas. Próxima ação é
  validar zoom e pan nas bordas de blocos mistos.
- [x] 1.9 Em 20/12/2026, test_dense_pan_zoom_block_edges confirmou
  a linha entre blocos, o recorte pelo pan e o zoom em 319 intervalos
  em CPU e SVG. A leitura direta do anel evita consultas por amostra e
  reúne lacunas consecutivas dentro do bloco misto. Suíte isolada da IDE
  em 24,869 s, 660 testes, 38 ignorados e zero falhas. Próxima ação é
  medir o custo de preserve_runs com lacunas alternadas em séries longas.
- [x] 1.9 Em 20/12/2026, tools.benchmark_plot_gaps na IDE isolada,
  largura 280, mediana de 7 séries de 3 leituras com lacunas alternadas.
  Com preserve_runs, 16.384 e 131.072 amostras custaram 2,258 e 18,633 ms
  mantendo metade como pontos. Sem a opção, 0,056 e 0,057 ms com apenas
  256 pontos. Próxima ação é evitar tuplas duplicadas nos pontos isolados.
- [x] 1.9 Em 20/12/2026, _gap_points reutiliza o primeiro extremo e
  ordena por índice. test_mixed_block_extrema_in_acquisition_order cobre
  trechos constantes, isolados e extremos nas duas ordens. Mesma medição
  com preserve_runs em 1,938 e 14,894 ms. IDE isolada, 661 testes em
  25,493 s, 38 ignorados, zero falhas. Próxima ação é testar lacunas
  alternadas no pan e zoom após a volta do anel.
- [x] 1.9 Em 20/12/2026, test_alternating_gaps_after_wrap_zoom_and_pan
  validou 6.001 entradas no anel de 4.096, larguras 1, 280 e 4.096.
  Corrigida a expectativa do teste para zoom ancorado em 4.096.
  IDE isolada, 662 testes em 24,626 s, 38 ignorados, zero falhas.
  Próxima ação é medir memória dos segmentos CPU com lacunas alternadas.
- [x] 1.9 Em 20/12/2026, tools.benchmark_curve_memory na IDE isolada
  confirmou segmentos unitários e reuso do cache. Para 16.384 e 131.072
  entradas alternadas, tracemalloc registrou 1.501.488 e 11.944.704 bytes
  retidos sem o anel. Próxima ação é reduzir o custo dos pontos isolados.
- [x] 1.9 Em 20/12/2026, tuplas simples para círculos isolados reduziram
  a memória retida na mesma medição para 1.262.440 e 10.275.800 bytes.
  Picos de 1.329.736 e 10.838.360 bytes. Próxima ação é validar segmentos
  mistos com ponto final sem lacuna e executar a suíte.
- [x] 1.9 Em 20/12/2026, test_isolated_points_around_cached_line
  confirmou os dois círculos nas extremidades e o cache SVG da linha.
  IDE isolada, 663 testes em 24,839 s, 38 ignorados, zero falhas.
  Próxima ação é medir a retenção após pan com o cache já preenchido.
- [x] 1.9 Em 20/12/2026, tools.benchmark_curve_memory na IDE isolada
  corrigiu a capacidade para potência de dois e verificou quatro pans de
  duas amostras. Para 131.072 entradas visíveis, 10.486.080 bytes a frio,
  10.696.656 retidos após pan e pico de 21.534.888 com a curva anterior
  ainda referenciada. Próxima ação é medir o pico sem referência externa
  à curva anterior e avaliar a substituição do cache.
- [x] 1.9 Em 20/12/2026, tools.benchmark_curve_memory isolado, quatro pans
  com 131.072 entradas. Pico sem referência externa de 21.534.920 bytes
  e com referência de 21.534.976. Próxima ação é liberar o cache antigo
  antes de reconstruir a curva e repetir a comparação.
- [x] 1.9 Em 20/12/2026, descarte antecipado da curva CPU em troca de
  chave. 18 testes de cache passaram na IDE isolada. Mesmo ensaio,
  pico de 11.048.944 bytes sem referência externa e 21.534.744 com ela.
  Próxima ação é verificar a reconstrução após erro no zoom e a suíte.
- [x] 1.9 Em 20/12/2026, corrigida a seleção inicial do intervalo
  no novo teste de zoom. Falha simulada do envelope deixa o cache vazio
  e a tentativa seguinte reconstrói e reutiliza a curva. IDE isolada,
  665 testes em 24,810 s, 38 ignorados, zero falhas. Próxima ação é
  medir o pico durante zoom alternado com lacunas e escala Y automática.
- [x] 1.9 Em 20/12/2026, benchmark_curve_memory.alternating_zoom na IDE
  isolada, quatro mudanças de zoom com lacunas e Y automático. Picos de
  1.380.140 e 11.049.064 bytes para 16.384 e 131.072 entradas. Intervalos,
  extremos, segmentos e cache conferidos. Próxima ação é validar pan após
  zoom em janela sem dados válidos e retorno à escala automática.
- [x] 1.9 Em 20/12/2026, test_auto_y_pan_across_empty_zoom confirmou
  ausência de segmentos e extremos na lacuna e recuperação nos dois lados.
  IDE isolada, 666 testes em 25,272 s, 38 ignorados, zero falhas.
  Próxima ação é conferir escala e cache após substituição no buffer circular.
- [x] 1.9 Em 20/12/2026, test_zoom_pan_after_ring_overwrite confirmou
  descarte do mínimo antigo, recorte da janela e dois segmentos após pan
  na virada do buffer. IDE isolada, 667 testes em 24,725 s, 38 ignorados,
  zero falhas. Próxima ação é verificar se uma janela totalmente expirada
  libera a curva CPU durante draw e recupera a exibição ao voltar ao vivo.
- [x] 1.9 Em 21/12/2026, test_expired_draw_then_follow validou a liberação
  do cache CPU em draw e a nova escala ao voltar ao vivo. IDE isolada,
  668 testes em 30,933 s, 38 ignorados, zero falhas. Próxima ação é
  validar pan de uma janela expirada até uma única amostra e comparar CPU e SVG.
- [x] 1.9 Em 21/12/2026, test_pan_from_expired_to_single_sample confirmou
  o ponto (20, 60) em CPU e SVG e o descarte ao recuar. IDE isolada,
  23 testes de cache em 0,143 s, zero falhas. Próxima ação é testar
  expiração independente em duas curvas com a mesma janela.
- [x] 1.9 Em 21/12/2026, test_shared_pan_expires_only_short_ring confirmou
  que a curva longa conserva o cache e ambas voltam após pan. IDE isolada,
  24 testes em 0,141 s, zero falhas. Próxima ação é validar o cursor
  compartilhado durante a expiração e executar a suíte completa.
- [x] 1.9 Em 21/12/2026, test_shared_probe_survives_expired_draw confirmou
  cursor #1 apenas na série longa e #3 nas duas após nova seleção.
  IDE isolada, 671 testes em 25,918 s, 38 ignorados, zero falhas.
  Próxima ação é conferir a invalidação das camadas CPU do painel
  quando a janela expira durante atualização incremental.
- [x] 1.9 Em 21/12/2026, test_incremental_expiration_invalidates_panel
  confirmou a troca do fundo e a permanência apenas do cursor da série
  longa após descarte. IDE isolada, 26 testes CPU em 0,118 s sem falhas.
  Próxima ação é recuperar as duas curvas por pan.
- [x] 1.9 Em 21/12/2026, test_pan_recovers_expired_panel confirmou
  dois cursores após pan de duas posições e fundo estável ao mover o
  cursor. IDE isolada, 27 testes CPU em 0,122 s sem falhas.
  Próxima ação é testar zoom para fora após descarte.
- [x] 1.9 Em 21/12/2026, test_zoom_round_trip_after_expiration confirmou
  a restauração do fundo e do cursor após zoom 0,5× e 2× com centro zero.
  IDE isolada, 674 testes em 27,158 s, 38 ignorados e zero falhas.
  Próxima ação é validar o descarte simultâneo das duas séries e a
  retomada da atualização automática do painel.
- [x] 1.9 Em 21/12/2026, test_both_series_expire_before_redraw confirmou
  a remoção dos dois caches e cursores. Ajustado o leitor de quadros
  totalmente estáticos no teste. IDE isolada, 29 testes CPU em 0,123 s.
  Próxima ação é verificar follow e novas amostras nas duas séries.
- [x] 1.9 Em 21/12/2026, test_follow_after_both_series_expire confirmou
  a recuperação das duas curvas, atualização com novos dados e fundo
  estável ao mover o cursor. IDE isolada, 30 testes CPU em 0,155 s.
  Próxima ação é validar a suíte completa.
- [x] 1.9 Em 21/12/2026, suíte completa pelo project_test_runner.py
  da IDE com AppData isolado, 676 testes em 25,559 s, 38 ignorados,
  zero falhas. Próxima ação é testar follow com taxas de atualização
  distintas e amostras chegando em apenas uma curva por quadro.
- [x] 1.9 Em 21/12/2026, test_follow_uneven_updates verificou quatro
  quadros A/A/B/A, avanço individual e reuso do cache da série parada.
  IDE isolada, 31 testes CPU em 0,121 s. Próxima ação é verificar
  cursores com intervalos disjuntos e retorno à interseção.
- [x] 1.9 Em 21/12/2026, test_follow_disjoint_cursors confirmou
  1/0/1 linhas nos índices 5/6/7 e duas após a recuperação da série B.
  Corrigida a expectativa do teste para separar os quatro textos das
  linhas. IDE isolada, 32 testes CPU em 0,130 s. Próxima ação é
  validar a suíte completa.
- [x] 1.9 Em 21/12/2026, project_test_runner.py da IDE com AppData
  isolado, 678 testes em 25,917 s, 38 ignorados e zero falhas.
  Próxima ação é validar zoom e pan CPU entre séries disjuntas,
  incluindo retorno ao follow e comparação das leituras por canal.
- [x] 1.9 Em 21/12/2026, test_zoom_pan_disjoint_readings confirmou
  1/0/1 linhas em 5/6/8 e valores A=2 e B=3 após follow e recuperação.
  IDE isolada, 33 testes CPU em 0,174 s. Próxima ação é testar cursor
  fixo fora do recorte e retorno por pan com leituras preservadas.
- [x] 1.9 Em 21/12/2026, test_pan_keeps_offscreen_readings confirmou
  2/0/0/2 linhas com ambas as leituras em 5. IDE isolada, 34 testes CPU
  em 0,177 s. Próxima ação é verificar expiração fora do recorte e
  executar a suíte completa.
- [x] 1.9 Em 21/12/2026, test_expire_while_cursor_offscreen confirmou
  apenas B visível após descarte em A. Suíte completa na IDE isolada,
  681 testes em 25,707 s, 38 ignorados, zero falhas. Próxima ação é
  comparar exportação CSV por canal com o recorte após zoom e pan
  entre séries disjuntas e após follow.
- [x] 1.9 Em 21/12/2026, test_disjoint_csv_zoom_pan_follow confirmou
  índices 4 e 5 só em B, 7 só em A e quatro por canal após follow.
  IDE isolada, 36 testes CPU em 0,155 s. Próxima ação é verificar
  reimportação dos CSV recortados com índices absolutos e lacunas.
- [x] 1.9 Em 21/12/2026, test_disjoint_csv_roundtrip confirmou recortes
  vazios, índices 8 e 9 após pan e lacunas em 7 e 9 após follow.
  IDE isolada, 37 testes CPU em 0,138 s. Próxima ação é reproduzir
  os recortes em lotes e reexportar com os índices de origem.
- [x] 1.9 Em 21/12/2026, test_pan_replay_across_batches revelou rejeição
  do salto de 5 para 8. read_csv aceita allow_gaps=True e mantém a
  rejeição padrão. IDE isolada, 38 testes CPU em 0,155 s. Próxima ação
  é reproduzir o CSV descontínuo diretamente e validar a suíte.
- [x] 1.9 Em 21/12/2026, replay_csv com allow_gaps=True separou
  5 e 8–9 em dois lotes. test_replay_disjoint_clip corrigido para CRLF.
  IDE isolada, 685 testes em 25,409 s, 38 ignorados, zero falhas.
  Próxima ação é verificar rejeição de índices duplicados e regressivos
  com allow_gaps=True e preservação dos lotes já aplicados.
- [x] 1.9 Em 21/12/2026, test_gap_replay_rejects_nonincreasing_indices
  rejeitou 8 repetido e retorno a 7, preservando o primeiro lote.
  IDE isolada, 40 testes CPU em 0,136 s. Próxima ação é validar saltos
  sincronizados entre canais de replay_session e rejeitar divergências.
- [x] 1.9 Em 21/12/2026, test_session_common_gap confirmou lotes
  5 e 8–9 nos dois canais com allow_gaps=True, preservando o valor
  ausente em B. IDE isolada, 170 testes em 0,910 s. Próxima ação é
  verificar divergências e o modo estrito da sessão.
- [x] 1.9 Em 21/12/2026, test_session_gap_rejection confirmou rejeição
  padrão, divergência, repetição, regressão e fim antecipado sem perder
  o lote anterior. IDE isolada, 688 testes em 24,895 s, 38 ignorados.
  Próxima ação é reexportar os lotes descontínuos com índices absolutos.
- [x] 1.9 Em 21/12/2026, test_session_gap_export recuperou 5, 8, 9 e
  15 nos dois CSV após recorte [5, 16) e rotação do buffer. IDE isolada,
  172 testes em 0,916 s. Próxima ação é validar perda do início de um
  lote maior que a capacidade de um canal com require_start=True.
- [x] 1.9 Em 21/12/2026, test_session_gap_evicted_start confirmou
  StartUnavailableError antes de qualquer escrita e recuperação de 9–12
  no modo permissivo. IDE isolada, 173 testes em 0,923 s. Próxima ação
  é validar o mesmo recorte na exportação tabular multicanal.
- [x] 1.9 Em 21/12/2026, write_table rejeitou início perdido sem escrita e recuperou índices 9–12 no modo permissivo. IDE isolada, 174 testes de replay em 0,884 s. Próxima ação é validar seleção do canal que reteve o lote inteiro.
- [x] 1.9 Em 21/12/2026, seleção estrita de A preservou 8–12 apesar da perda em B. IDE isolada, 174 testes em 0,894 s. Próxima ação é expor require_start em table_csv.
- [x] 1.9 Em 21/12/2026, table_csv aceita require_start e detecta perda em B mantendo a exportação estrita de A. IDE isolada, suíte completa em 25,182 s, 691 testes, 38 ignorados, zero falhas. Próxima ação é oferecer a mesma opção em session_csv.
- [x] 1.9 Em 21/12/2026, session_csv com require_start rejeitou início perdido em B e recuperou 9–12 no limite disponível. IDE isolada, 174 testes em 0,832 s. Próxima ação é estender a opção a csv.
- [x] 1.9 Em 21/12/2026, csv aceita require_start após rotação e preserva o recorte com zero_based. API documentada. IDE isolada, 692 testes em 25,171 s, 38 ignorados, zero falhas. Próxima ação é validar os índices locais da exceção nas três exportações.
- [x] 1.9 Em 21/12/2026, test_csv_error_coordinates confirmou requested=1 e available=3 nas três exportações com deslocamento e origem zero. IDE isolada, 176 testes em 0,918 s. Próxima ação é testar retomada por available após nova rotação do buffer.
- [x] 1.9 Em 21/12/2026, test_csv_retry_after_second_rotation confirmou retomada 1 → 3 → 5 nas três exportações. IDE isolada, 177 testes em 0,883 s. Próxima ação é verificar os valores e índices recuperados com origem deslocada.
- [x] 1.9 Em 21/12/2026, retomada com index_offset=20 preservou índices 25–28 e valores distintos de A e B em csv, session_csv e table_csv. IDE isolada, 694 testes em 25,247 s, 38 ignorados, zero falhas. Próxima ação é documentar a retomada limitada após perda de amostras.
- [x] 1.9 Em 21/12/2026, docs/api.md documenta a perda e o limite de tentativas. Exemplo numérico coberto por test_csv_retry_after_second_rotation. IDE isolada, 2 testes de documentação em 0,226 s e git diff --check limpo nos dois Markdown. Próxima ação é validar retomada com stop fixo quando toda a faixa solicitada já saiu do buffer.
- [x] 1.9 Em 21/12/2026, retry_start(stop) devolveu None para limites 4 e 5 com início disponível 5 e permitiu retomar em 5 para limite 6 ou aberto. IDE isolada, 178 testes em 0,843 s. Próxima ação é conferir a linha restante e documentar o limite exclusivo.
- [x] 1.9 Em 21/12/2026, csv, session_csv e table_csv recuperaram apenas a amostra 5 com índice zero em [1, 6). Limites inválidos rejeitados e API documentada. IDE isolada, 696 testes em 25,571 s, 38 ignorados, zero falhas. Próxima ação é verificar expiração na segunda rotação sem escrita parcial.
- [x] 1.9 Em 21/12/2026, test_retry_expires_before_second_write confirmou retomada em 3 e expiração em 6 para stop=5 sem alterar os destinos dos três escritores. IDE isolada, 180 testes em 0,910 s. Próxima ação é incluir exemplo executável de retomada limitada no guia de captura.
- [x] 1.9 Em 21/12/2026, docs/captura-continua.md demonstrou perda limitada a [1, 4) e recuperação da linha 5 em [1, 6) com até duas tentativas. IDE isolada, 2 testes de documentação em 0,256 s. Próxima ação é verificar retomada de tabela com lacuna em apenas um canal e índice deslocado.
- [x] 1.9 Em 21/12/2026, test_retry_table_offset_with_one_missing_reading confirmou retomada em 3 e linhas 103 a 105 com B vazio em 104. IDE isolada, 181 testes em 0,941 s. Proxima acao: demonstrar retomada de tabela no guia.
- [x] 1.9 Em 21/12/2026, guia de captura validado com tabela deslocada e lacuna em B. IDE isolada, 698 testes em 25,695 s, 38 ignorados, zero falhas. Proxima acao: testar selecao de A antes da retomada.
- [x] 1.9 Em 21/12/2026, a coluna A isolada preservou 101 a 105 apesar do descarte em B. IDE isolada, 181 testes em 0,888 s. Proxima acao: verificar reimportacao da tabela deslocada com cursor sobre a lacuna.
- [x] 1.9 Em 21/12/2026, a reimportação em lotes unitários mapeou 104 para o cursor 1 com A=4 e lacuna em B. IDE isolada, 181 testes em 0,905 s. Próxima ação é navegar nessa tabela com zoom e pan CPU.
- [x] 1.9 Em 21/12/2026, o zoom CPU produziu [2, 5), por isso o teste usa pan de −2 para exibir [0, 3). Em 105 ambos os canais voltaram a 5. IDE isolada, 181 testes em 0,853 s. Próxima ação é demonstrar a navegação e a reexportação no guia.
- [x] 1.9 Em 21/12/2026, o guia de captura demonstrou a navegação e a reexportação de [103, 106) com CSV idêntico. IDE isolada, 2 testes em 0,221 s. Próxima ação é validar a suíte completa.
- [x] 1.9 Em 21/12/2026, a suíte completa isolada executou 698 testes em 24,647 s, 38 ignorados e zero falhas. Próxima ação é verificar a reexportação parcial após descarte da primeira linha no canal B reimportado.
- [x] 1.9 Em 21/12/2026, test_plot_replay confirmou que 103 permanece em A e a tabela comum conserva 104 com lacuna em B e 105 completo. IDE isolada, 698 testes em 25,651 s, 38 ignorados e zero falhas. Próxima ação é demonstrar no guia o descarte parcial e total.
- [x] 1.9 Em 21/12/2026, docs/captura-continua.md demonstrou o descarte parcial e a saída só com cabeçalho após expirar o intervalo comum. IDE isolada, 698 testes em 25,060 s, 38 ignorados e zero falhas. Próxima ação é validar a exportação sem cabeçalho em lotes consecutivos após descarte.
- [x] 1.9 Em 21/12/2026, test_append_replay_intervals_after_eviction confirmou cabeçalho único, linhas 104 e 105 e saída inalterada ao anexar intervalo vencido. IDE isolada, 699 testes em 25,263 s, 38 ignorados e zero falhas. Próxima ação é verificar as estatísticas comuns de A e B após descarte parcial e total.
- [x] 1.9 Em 21/12/2026, test_common_stats_after_eviction confirmou médias 4,5 e 5, extremos nos índices originais e contagens comuns zeradas após descarte total. A reteve três valores. IDE isolada, 183 testes em 0,886 s. Próxima ação é incluir as medições no exemplo do guia.
- [x] 1.9 Em 21/12/2026, o guia docs/captura-continua.md reproduziu médias, contagens e índices mínimos antes e depois da expiração. IDE isolada, dois testes em 0,259 s. Próxima ação é validar o caso intermediário em que B conserva apenas uma lacuna no recorte.
- [x] 1.9 Em 21/12/2026, test_common_stats_after_eviction confirmou que em [103, 105) A mantém 4 no índice 104 e B não tem valores nem extremos. IDE isolada, suíte completa em 25,242 s, 700 testes, 38 ignorados e zero falhas. Próxima ação é comparar as medições do recorte com as da tabela reimportada preservando os índices originais.
- [x] 1.9 Em 21/12/2026, test_reimport_common_stats_after_eviction comparou todas as medições de A e B em [103, 105) e [103, 106) após reimportação em lote de duas linhas. IDE isolada, 184 testes em 0,881 s. Próxima ação é demonstrar a comparação no guia.
- [x] 1.9 Em 21/12/2026, o guia de captura comparou os dois canais após reimportação e confirmou o mínimo de A em 104. IDE isolada, 2 testes em 0,272 s. Próxima ação é validar a suíte completa.
- [x] 1.9 Em 21/12/2026, suíte completa isolada da IDE com 701 testes em 25,268 s, 38 ignorados e zero falhas. Próxima ação é validar a sincronização dos cursores de A e B após reimportar somente 104 e 105 com zoom e pan CPU.
- [x] 1.9 Em 21/12/2026, test_shared_cursor_on_reimported_pair confirmou zoom e pan CPU com lotes de uma e duas linhas. O cursor preservou 105 ao deslocar a vista e identificou a lacuna de B em 104. IDE isolada, 185 testes em 0,881 s. Próxima ação é demonstrar a vista compartilhada no guia.
- [x] 1.9 Em 21/12/2026, o guia de captura reproduziu a navegação compartilhada em 104 e 105. IDE isolada, 2 testes em 0,199 s. Próxima ação é validar a suíte completa.
- [x] 1.9 Em 21/12/2026, suíte completa isolada da IDE com 702 testes em 25,228 s, 38 ignorados e zero falhas. Próxima ação é verificar a conversão das posições do cursor para coordenadas de tela após pan CPU.
- [x] 1.9 Em 21/12/2026, test_replay_cursor_edges_after_pan confirmou no SVG CPU o traço em x=340, 20 e 340 nos dois canais, inclusive sobre a lacuna. IDE isolada, 41 testes em 0,140 s. Próxima ação é conferir a suíte com essa regressão.
- [x] 1.9 Em 21/12/2026, suíte completa isolada com 703 testes em 25,096 s, 38 ignorados e zero falhas. Próxima ação é verificar se o SVG CPU remove o traço ao deslocar o cursor para fora do intervalo e o restaura ao voltar.
- [x] 1.9 Em 21/12/2026, test_replay_cursor_edges_after_pan confirmou ocultação e restauração do traço e rótulo nos dois sentidos, inclusive na lacuna de B. IDE isolada, 41 testes em 0,177 s. Próxima ação é validar a restauração por zoom.
- [x] 1.9 Em 21/12/2026, test_zoom_restores_shared_cursor_without_reprobing confirmou SVG idêntico nos dois canais após zoom 2× e 0,5× com cursores em 1 e 6. IDE isolada, 42 testes em 0,179 s. Próxima ação é validar a suíte completa.
- [x] 1.9 Em 21/12/2026, a suíte completa isolada da IDE executou 704 testes em 25,581 s, 38 ignorados e zero falhas. Próxima ação é conferir o cursor após zoom e pan combinados com descarte de amostras durante a navegação.
- [x] 1.9 Em 21/12/2026, test_eviction_during_zoom_and_pan confirmou que o cursor 2 reaparece apenas no canal de capacidade 16 após três novas amostras e descarte no canal de capacidade 8. IDE isolada, 705 testes em 25,157 s, 38 ignorados e zero falhas. Próxima ação é documentar a diferença entre cursor fora da vista e amostra expirada no guia de captura.
- [x] 1.9 Em 21/12/2026, docs/captura-continua.md demonstrou value fora da vista e expired após descarte. Dois doctests aprovados na IDE em 0,323 s. Próxima ação é verificar a transição de gap para expired durante o pan.
- [x] 1.9 Em 21/12/2026, test_gap_expires_at_capacity_boundary_during_pan confirmou gap nos dois canais após duas inserções e expired apenas no curto na terceira, inclusive após desfazer pan e zoom. Suíte isolada da IDE, 706 testes em 25,460 s, 38 ignorados e zero falhas. Próxima ação é validar o cursor futuro que recebe uma amostra durante a navegação.
- [x] 1.9 Em 21/12/2026, test_future_cursor_receives_channels_during_pan confirmou a chegada independente de valor e lacuna no índice 8 e o marcador SVG após pan. IDE isolada, 45 testes CPU em 0,156 s sem falhas. Próxima ação é executar a suíte completa com esse caso.
- [x] 1.9 Em 21/12/2026, a suíte completa isolada da IDE com os dois casos novos executou 707 testes em 25,385 s, 38 ignorados e zero falhas. Próxima ação é conferir a exportação CSV de canais com chegadas defasadas no índice do cursor.
- [x] 1.9 Em 21/12/2026, test_table_waits_for_late_channel_at_cursor confirmou apenas cabeçalho enquanto B aguarda o índice 8 e a linha com lacuna após pan. IDE isolada, 46 testes CPU em 0,188 s sem falhas. Próxima ação é exportar estados individuais do cursor em CSV.
- [x] 1.9 Em 21/12/2026, PlotRange.cursor_csv exportou os cinco estados fora da vista e preservou cursor, faixa e nome com vírgula. Suíte isolada da IDE, 709 testes em 25,555 s, 38 ignorados e zero falhas. Próxima ação é validar exemplo de descarte no guia.
- [x] 1.9 Em 21/12/2026, docs/captura-continua.md reproduziu expired e value no mesmo índice após pan. Dois doctests isolados aprovados em 0,199 s. Próxima ação é validar rejeição de vistas distintas na exportação do cursor.
- [x] 1.9 Em 21/12/2026, test_cursor_csv_rejects_independent_views_at_same_index confirmou rejeição sem mover os dois cursores. IDE isolada, 48 testes CPU em 0,205 s sem falhas. Próxima ação é validar a exportação de medições entre dois índices com lacunas e capacidades diferentes.
- [x] 1.9 Em 21/12/2026, test_measurement_csv_after_pan confirmou delta −2 em B e campo vazio para descarte, lacuna e índice futuro. IDE isolada, 49 testes CPU em 0,157 s. Próxima ação é demonstrar a medição no guia.
- [x] 1.9 Em 21/12/2026, o guia de captura reproduziu delta 4 no canal longo e campo vazio no curto. IDE isolada, dois testes em 0,265 s. Próxima ação é validar ordem inversa e entradas inválidas na suíte completa.
- [x] 1.9 Em 21/12/2026, test_measurement_csv_direction_and_validation confirmou delta −3 na leitura inversa e rejeição de índices inválidos e vistas independentes. Suíte completa isolada da IDE, 712 testes em 25,600 s, 38 ignorados e zero falhas. Próxima ação é validar as medições em índices originais após replay com deslocamento local.
- [x] 1.9 Em 21/12/2026, test_measurement_original_indices confirmou delta −5 de 104 para 103 após duas amostras locais, cursor preservado. IDE isolada, 51 testes CPU em 0,160 s sem falhas. Próxima ação é verificar saltos, descarte e lotes sobrepostos.
- [x] 1.9 Em 21/12/2026, test_measurement_replay_gaps_and_eviction distinguiu expired, gap e unavailable e rejeitou sobreposição local e original. IDE isolada, 52 testes CPU em 0,167 s sem falhas. Próxima ação é demonstrar batches no guia e executar a suíte completa.
- [x] 1.9 Em 21/12/2026, o guia de captura demonstrou medição inversa e índice ausente com batches. Suíte completa isolada da IDE, 714 testes em 25,080 s, 38 ignorados e zero falhas. Próxima ação é verificar a medição em replay_table_parts com saltos entre arquivos.
- [x] 1.9 Em 21/12/2026, test_measurement_across_parts confirmou delta −5 entre arquivos e índices 102 e 109 indisponíveis com lotes de 1 e 8. IDE isolada, 715 testes em 25,733 s, 38 ignorados, sem falhas. Próxima ação é medir após descarte na segunda parte.
- [x] 1.9 Em 21/12/2026, test_measurement_eviction_across_parts confirmou 101 expirado em A e delta 5 em B com replay incremental. IDE isolada, 716 testes em 25,145 s, 38 ignorados, sem falhas. Próxima ação é rejeitar lotes malformados com erro consistente.
- [x] 1.9 Em 21/12/2026, measurement_csv agora informa os três campos esperados em ValueError para cinco formatos inválidos em test_measurement_malformed_batch. IDE isolada, 717 testes em 25,159 s, 38 ignorados, sem falhas. Próxima ação é verificar medições após retomar uma parte corrigida com salto.
- [x] 1.9 Em 21/12/2026, test_resume_checkpoint_before_gap confirmou delta 2 de 101 a 111 após correção e retomada, cursor local 2 preservado. IDE isolada, 717 testes em 25,488 s, 38 ignorados, sem falhas. Próxima ação é documentar a reutilização dos lotes após retomada no guia de captura.
- [x] 1.9 Em 21/12/2026, o guia de captura documenta a união dos lotes após retomada em 102 com salto até 110. IDE isolada, 717 testes em 25,043 s, 38 ignorados, sem falhas. Próxima ação é validar medições com seleção parcial de canais e colunas reordenadas entre arquivos.
- [x] 1.9 Em 21/12/2026, test_measurement_reordered_subset_parts confirmou deltas -5 e 3 após compartilhar a vista entre canais. IDE isolada, 718 testes em 25,435 s, 38 ignorados, zero falhas. Próxima ação é demonstrar a seleção parcial no guia.
- [x] 1.9 Em 21/12/2026, o exemplo executável em docs/captura-continua.md confirmou a inversão dos deltas para 5 e -3 com os mesmos lotes. IDE isolada, 718 testes em 25,354 s, 38 ignorados, zero falhas. Próxima ação é impedir que uma vista incompatível consuma o replay antes de rejeitar a medição.
- [x] 1.9 Em 21/12/2026, measurement_csv passou a validar a vista antes de consumir lotes. test_measurement_invalid_view_preserves_replay confirmou históricos vazios e lote (6, 0, 1) disponível após rejeição. IDE isolada, 719 testes em 24,916 s, 38 ignorados, zero falhas. Próxima ação é validar a reutilização do mesmo iterador com a seleção corrigida.
- [x] 1.9 Em 21/12/2026, test_measurement_invalid_view_preserves_replay reutilizou o iterador para medir A no índice 6 após rejeição. Delta zero e uma amostra por canal, sem duplicação. IDE isolada, 719 testes em 24,868 s, 38 ignorados, zero falhas. Próxima ação é verificar a precisão do delta para valores extremos de sinais opostos.
- [x] 1.9 Em 21/12/2026, measurement_csv preservou o delta inteiro exato entre ±1e308 nos dois sentidos. IDE isolada, 720 testes em 25,435 s, 38 ignorados e zero falhas. Próxima ação é validar o limite com replay descontínuo e lacunas.
- [x] 1.9 Em 21/12/2026, replay em duas partes preservou índices 6 e 12, delta exato nos limites de binary64 e campo vazio no canal com lacuna. IDE isolada, 721 testes em 25,624 s, 38 ignorados e zero falhas. Próxima ação é documentar a leitura decimal do CSV de medição.
- [x] 1.9 Em 21/12/2026, docs/api.md validou a leitura de delta com Decimal e a distinção de lacunas por doctest. IDE isolada, 721 testes em 25,221 s, 38 ignorados e zero falhas. Próxima ação é validar medições em canais com capacidades diferentes após a volta do anel e descarte parcial.
- [x] 1.9 Em 21/12/2026, test_measurement_after_multiple_wraps confirmou descarte de 108 apenas em A e deltas inversos após 21 amostras em anéis de 4 e 8. IDE isolada, 56 testes CPU em 0,181 s sem falhas. Próxima ação é verificar a fronteira exata de retenção com lacuna.
- [x] 1.9 Em 21/12/2026, test_measurement_gap_at_retention_boundary confirmou a transição de gap para expired só em A após uma amostra. Suíte completa isolada da IDE, 723 testes em 25,330 s, 38 ignorados e zero falhas. Próxima ação é comparar os estados de cursor_csv e measurement_csv após esse descarte.
- [x] 1.9 Em 21/12/2026, cursor_csv e measurement_csv concordaram no índice 3, expirado em A e lacuna em B. IDE isolada, 57 testes CPU em 0,151 s sem falhas. Próxima ação é documentar no guia de captura como distinguir descarte de lacuna em canais com retenções diferentes.
- [x] 1.9 Em 21/12/2026, o guia de captura reproduziu expired em A e gap em B nos dois CSVs. IDE isolada, 2 doctests em 0,292 s sem falhas. Próxima ação é validar o descarte posterior em B mantendo o cursor fixo.
- [x] 1.9 Em 21/12/2026, após 6 e 7, índice 3 expirado nos dois canais e 4 retido só em B, cursor fixo. IDE isolada, 57 testes CPU em 0,218 s sem falhas. Próxima ação é disponibilizar a medição numérica sem serializar CSV.
- [x] 1.9 Em 21/12/2026, measurement_readings fornece estados, valores e delta por canal e alimenta measurement_csv. Suíte completa isolada da IDE, 724 testes em 25,443 s, 38 ignorados e zero falhas. Próxima ação é demonstrar a API numérica no guia.
- [x] 1.9 Em 21/12/2026, guia de captura demonstrou delta ausente e inverso com cursor preservado. IDE isolada, 2 doctests em 0,242 s sem falhas. Próxima ação é testar measurement_readings em replay de partes com índices originais descontínuos.
- [x] 1.9 Em 21/12/2026, test_numeric_measurement_discontinuous_parts confirmou delta 4, unavailable entre arquivos e gap em 110. IDE isolada, 190 testes em 0,934 s sem falhas. Próxima ação é demonstrar esses estados no guia.
- [x] 1.9 Em 21/12/2026, docs/captura-continua.md demonstrou os índices 109 e 110 e a reutilização dos lotes. IDE isolada, 2 doctests em 0,297 s sem falhas. Próxima ação é validar a suíte completa.
- [x] 1.9 Em 21/12/2026, suíte completa isolada da IDE, 725 testes em 25,752 s, 38 ignorados e zero falhas. Próxima ação é conferir precisão do zoom CPU com índices grandes.
- [x] 1.9 Em 21/12/2026, test_zoom_at_large_absolute_index_then_pan_to_data confirmou zoom em 10**400 + 1 e pan até [1, 5) com cursor 3. IDE isolada, 59 testes CPU em 0,175 s sem falhas. Próxima ação é validar a suíte completa com essa regressão.
- [x] 1.9 Em 21/12/2026, suíte completa isolada da IDE, 726 testes em 24,976 s, 38 ignorados e zero falhas. Próxima ação é validar medições no replay com origem acima de 2**53 após zoom e pan locais.
- [x] 1.9 Em 21/12/2026, test_large_origin_measurement_after_zoom_pan confirmou delta 3 entre lotes com origem 2**53 + 1, janela [2, 6) e cursor 3 preservados. IDE isolada, 191 testes de replay em 0,917 s sem falhas. Próxima ação é validar rótulos CSV em ordem inversa após descarte no anel.
- [x] 1.9 Em 21/12/2026, test_large_origin_reverse_csv_after_eviction confirmou rótulos inteiros, delta -3 e campos vazios após descarte. Corrigida a expectativa para expired conforme contrato. IDE isolada, 192 testes de replay em 0,883 s sem falhas. Próxima ação é executar a suíte completa.
- [x] 1.9 Em 21/12/2026, suíte completa isolada da IDE em 24,867 s, 728 testes, 690 aprovados, 38 ignorados e zero falhas. Próxima ação é verificar se replay_stats com include_indices preserva índices de extremos acima de 2**53 em lotes descontínuos.
- [x] 1.9 Em 21/12/2026, test_large_origin_extrema_across_discontinuous_batches confirmou o primeiro máximo empatado e o mínimo após lacuna acima de 2**53, inclusive com recorte. IDE isolada, 729 testes em 25,106 s, 38 ignorados e zero falhas. Próxima ação é validar reexportação multicanal com lacunas e retenção desigual nessa escala.
- [x] 1.9 Em 21/12/2026, test_large_origin_common_reexport confirmou recorte comum, lacunas alternadas e índices descontínuos acima de 2**53. Corrigida a vista compartilhada do teste. IDE isolada, 194 testes em 0,916 s sem falhas. Próxima ação é reimportar o recorte e conferir os lotes.
- [x] 1.9 Em 21/12/2026, a reimportação de test_large_origin_common_reexport recuperou dois lotes de 1 e 2 linhas e as três duplas de valores sem preencher o intervalo ausente. Suíte completa isolada da IDE, 730 testes em 24,624 s, 38 ignorados e zero falhas. Próxima ação é validar replay_stats por canal no recorte reimportado com lacunas alternadas.
- [x] 1.9 Em 21/12/2026, test_large_origin_common_reexport confirmou médias 3 e 3,5, contagens e extremos nos índices originais. IDE isolada, 194 testes em 0,899 s sem falhas. Próxima ação é calcular estatísticas multicanal no intervalo comum com lotes de passagem única.
- [x] 1.9 Em 21/12/2026, LivePlot.replay_table_stats reutilizou os intervalos retidos e produziu resultados iguais aos do CSV reimportado com um iterador de lotes. IDE isolada, 194 testes em 0,880 s sem falhas. Próxima ação é documentar a API e validar canais vazios e vistas incompatíveis.
- [x] 1.9 Em 21/12/2026, API multicanal documentada em docs/api.md. Coluna vazia e rejeição de vistas distintas verificadas. Suíte completa isolada da IDE em 25,743 s, 732 testes, 38 ignorados e zero falhas. Próxima ação é validar recorte multicanal após descarte total de um lote durante zoom e pan.
- [x] 1.9 Em 21/12/2026, visible_only em write_replay_table e replay_table_stats confirmou CSV e médias após descarte de dois lotes, zoom e pan CPU acima de 2**53. IDE isolada, 197 testes em 0,843 s sem falhas. Próxima ação é verificar vista vazia e documentar a opção.
- [x] 1.9 Em 21/12/2026, opção documentada em docs/api.md. test_visible_table_outside_history confirmou cabeçalho sem linhas, contagens zero e padrão preservado. Suíte completa isolada da IDE, 734 testes em 25,482 s, 38 ignorados e zero falhas. Próxima ação é validar índices de extremos com lacunas na seleção visível.
- [x] 1.9 Em 21/12/2026, test_large_origin_common_reexport confirmou mínimos nos deslocamentos 2 e 9 e máximos em 10 com lacunas na seleção [2, 5). IDE isolada, 198 testes em 0,876 s sem falhas. Próxima ação é verificar o recorte simultâneo por intervalo original e vista quando ambos cortam o mesmo lote.
- [x] 1.9 Em 21/12/2026, test_visible_table_single_batch_intersection confirmou CSV com deslocamentos 2 a 4 nos dois sentidos do recorte de um lote de sete linhas. IDE isolada, 199 testes em 0,957 s sem falhas. Próxima ação é conferir extremos invertidos por canal.
- [x] 1.9 Em 21/12/2026, as duas interseções mantiveram média 3 e extremos nos índices originais em ordem inversa entre A e B. IDE isolada, 199 testes em 0,873 s sem falhas. Próxima ação é testar limites adjacentes sem sobreposição.
- [x] 1.9 Em 21/12/2026, limites adjacentes nos dois sentidos produziram apenas cabeçalho CSV e contagens zero. Suíte completa isolada da IDE, 735 testes em 25,435 s, 38 ignorados e zero falhas. Próxima ação é verificar uma única linha comum após pan com descarte parcial do lote.
- [x] 1.9 Em 21/12/2026, test_visible_table_partial_eviction_after_pan confirmou somente a linha base+3 na vista [1,4) após descarte parcial. IDE isolada, 736 testes em 25,252 s, 38 ignorados e zero falhas. Próxima ação é conferir estatísticas e pan reverso com lacuna.
- [x] 1.9 Em 21/12/2026, após corrigir capacidades do teste para 8 e 4, pan reverso preservou a linha 12 com B vazio e contagem zero. Extremos da linha única confirmados. IDE isolada, 201 testes de replay em 0,863 s sem falhas. Próxima ação é aplicar visible_only ao CSV e às estatísticas individuais.
- [x] 1.9 Em 21/12/2026, visible_only implementado e documentado para write_replay_csv e replay_stats. Pan entre lotes retornou índices 11 e 12, padrão manteve quatro valores. IDE isolada, 202 testes em 0,879 s sem falhas. Próxima ação é validar common_with e lacunas contra a tabela na suíte completa.
- [x] 1.9 Em 21/12/2026, common_with após pan reverso confirmou CSV individual sem cabeçalho e estatísticas iguais à tabela nos dois canais, inclusive lacuna. Suíte completa isolada da IDE, 738 testes em 25,236 s, 38 ignorados e zero falhas. Próxima ação é integrar a seleção visível ao exemplo de captura contínua e verificar a reprodução do CSV recortado.
- [x] 1.9 Em 21/12/2026, zoom e pan CPU no exemplo de captura exportaram 101 e 110 com campo vazio. IDE isolada, 2 testes de documentação em 0,298 s sem falhas. Próxima ação é reimportar o recorte.
- [x] 1.9 Em 21/12/2026, reimportação em dois lotes unitários manteve 109 ausente e 110 vazio. IDE isolada, 2 testes em 0,265 s sem falhas. Próxima ação é comparar estatísticas e validar a suíte completa.
- [x] 1.9 Em 21/12/2026, estatísticas idênticas antes e depois do CSV, média 5 e máximo no índice 101. Suíte completa isolada da IDE, 738 testes em 25,182 s, 38 ignorados e zero falhas. Próxima ação é validar restauração do cursor por índice original após reimportação.
- [x] 1.9 Em 21/12/2026, cursor restaurado nas posições 1 e 0 pelos índices 110 e 101, sem movimento ao consultar 109. IDE isolada, 2 testes de documentação em 0,301 s sem falhas. Próxima ação é validar a exportação da posição restaurada em CSV multicanal com retenção desigual.
- [x] 1.9 Em 21/12/2026, test_restored_cursor_csv_unequal_retention confirmou valor e descarte na posição 0, lacuna e valor na posição 1. IDE isolada, 203 testes em 0,882 s sem falhas. Próxima ação é permitir exportar o índice original do cursor com batches.
- [x] 1.9 Em 21/12/2026, cursor_csv com batches exportou 110 no lugar de 1, rejeitou lotes sem o cursor e manteve a posição. Validação compartilhada com medições. IDE isolada, 203 testes em 0,843 s sem falhas. Próxima ação é documentar e testar índices acima de 2**53 na suíte completa.
- [x] 1.9 Em 21/12/2026, exemplo em docs/captura-continua.md e teste de precisão confirmaram 101 e 9007199254740993, com rejeição de lote duplicado. IDE isolada, 740 testes em 25,387 s, 38 ignorados e zero falhas. Próxima ação é verificar cursor indefinido e rejeição de vistas distintas antes de consumir lotes.
- [x] 1.9 Em 21/12/2026, cursor indefinido exportou índice vazio e estado unset. Vistas distintas foram rejeitadas antes de consumir o iterador. IDE isolada, 205 testes de replay em 0,923 s sem falhas. Próxima ação é validar a sincronização do cursor após reimportar arquivos com colunas reordenadas por nome.
- [x] 1.9 Em 21/12/2026, cursor compartilhado recuperou 4 e 3 no índice 12 e 1 e 8 no índice 6 em arquivos com colunas reordenadas e nome com vírgula. IDE isolada, 206 testes em 0,899 s sem falhas. Próxima ação é verificar o cursor após zoom e pan CPU nessa reimportação.
- [x] 1.9 Em 21/12/2026, zoom 2× e pan CPU nos dois sentidos mantiveram cursor e CSV visível sincronizados. Corrigido o limite exclusivo do teste para 13. IDE isolada, 206 testes em 0,960 s sem falhas. Próxima ação é documentar o intervalo e validar a suíte completa.
- [x] 1.9 Em 21/12/2026, intervalo exclusivo e coordenadas locais documentados em docs/captura-continua.md. IDE isolada, 742 testes em 24,666 s, 38 ignorados e zero falhas. Próxima ação é verificar o cursor fora da janela visível após pan entre arquivos.
- [x] 1.9 Em 21/12/2026, pan entre arquivos nos dois sentidos preservou o cursor fora da vista e filtrou a tabela. IDE isolada, 743 testes em 24,946 s, 38 ignorados, zero falhas. Próxima ação é validar a expiração desse cursor com capacidade limitada.
- [x] 1.9 Em 21/12/2026, com capacidade 2 o cursor 6 passou de value para expired sem perder o índice ao ler o arquivo seguinte. IDE isolada, 208 testes em 0,906 s sem falhas. Próxima ação é documentar e validar o exemplo executável.
- [x] 1.9 Em 21/12/2026, exemplo de expiração após pan em docs/captura-continua.md aprovado nas duas suítes de documentação em 0,285 s. Próxima ação é comparar canais de capacidades diferentes entre arquivos.
- [x] 1.9 Em 21/12/2026, cursor compartilhado no índice 6 após troca de arquivo e inversão das colunas manteve B=8 e A expirado. IDE isolada, 745 testes em 25,021 s, 38 ignorados e zero falhas. Próxima ação é validar a medição entre arquivos com expiração parcial por canal.
- [x] 1.9 Em 21/12/2026, medição de 6 a 12 entre arquivos confirmou delta vazio em A expirado e −5 em B. IDE isolada, 209 testes em 0,942 s sem falhas. Próxima ação é verificar a medição inversa e a preservação do cursor no exemplo executável.
- [x] 1.9 Em 21/12/2026, exemplo executável confirmou +5 V em B de 12 a 6, delta vazio em A e cursor inalterado. IDE isolada, 745 testes em 24,760 s, 38 ignorados e zero falhas. Próxima ação é distinguir índice ausente e expirado na mesma medição.
- [x] 1.9 Em 21/12/2026, CSV de 6 a 11 distinguiu expired em A, valor 8 em B e unavailable nos dois canais em 11. IDE isolada, 209 testes em 0,871 s sem falhas. Próxima ação é validar gap em campo vazio no limite entre arquivos com retenção parcial.
- [x] 1.9 Em 21/12/2026, test_boundary_gap_with_partial_retention confirmou A expirado em 6 e B com gap em 12 após inversão das colunas, ambos sem delta. IDE isolada, 210 testes em 0,978 s sem falhas. Próxima ação é conferir o cursor no gap e a retomada do valor na linha seguinte.
- [x] 1.9 Em 21/12/2026, cursor compartilhado confirmou B com gap em 12 e 5 V em 13, com A em 4 e 6 V. IDE isolada, 210 testes em 0,927 s sem falhas. Próxima ação é documentar a diferença entre os estados da medição e validar a suíte completa.
- [x] 1.9 Em 21/12/2026, docs/api.md documenta gap, unavailable e expired na troca de arquivos. IDE isolada, 746 testes em 25,588 s, 38 ignorados e zero falhas. Próxima ação é validar o delta entre extremos válidos separados por lacuna.
- [x] 1.9 Em 21/12/2026, B mediu −3 V de 6 a 13 e +3 V no sentido inverso apesar da lacuna interna. Cursor preservado em 13. IDE isolada, 210 testes em 0,902 s sem falhas. Próxima ação é explicitar a regra dos extremos na API e repetir a suíte completa.
- [x] 1.9 Em 21/12/2026, regra dos extremos documentada. Suíte completa confirmada em latest_run.json às 05:44:02 UTC, passed, código 0 em 25,828 s. O filtro PowerShell posterior falhou sem afetar o executor. Próxima ação é verificar exportação CSV da janela visível com lacuna após pan e retenção desigual.
- [x] 1.9 Em 21/12/2026, test_visible_boundary_gap_after_pan confirmou a linha 12 com B vazio e a inclusão de 13 após novo pan. IDE isolada, 211 testes em 0,922 s sem falhas. Próxima ação é comparar CSV e estatísticas após zoom CPU.
- [x] 1.9 Em 21/12/2026, zoom CPU 2× seguido de pan isolou 12 e 13. CSV e estatísticas concordaram com zero e uma amostra válida em B. IDE isolada, 211 testes em 0,851 s sem falhas. Próxima ação é documentar o recorte e executar a suíte completa.
- [x] 1.9 Em 21/12/2026, docs/api.md recebeu exemplo de retenção desigual e lacuna. Suíte IDE isolada, 747 testes em 25,113 s, 38 ignorados, código 0. Próxima ação é verificar se follow() restaura o histórico comum após zoom e pan sem recuperar linhas expiradas.
- [x] 1.9 Em 21/12/2026, follow() restaurou 12 e 13 na tabela e também 6 e 7 no CSV individual de B. IDE isolada, 211 testes em 0,931 s sem falhas. Próxima ação é validar a atualização da janela comum ao receber outro lote após follow().
- [x] 1.9 Em 21/12/2026, test_visible_boundary_gap_after_pan confirmou que o lote 14 após follow() desloca a tabela comum de 12–13 para 13–14. IDE isolada, 747 testes em 25,323 s, 38 ignorados, código 0. Próxima ação é conferir os extremos após expirar um lote completo e documentar o comportamento.
- [x] 1.9 Em 21/12/2026, docs/api.md documenta follow() e retenção desigual. Após substituir toda a janela de A, o mínimo ficou em 16 e o máximo em 15. B contou apenas 15 devido à lacuna em 16. IDE isolada, 747 testes em 25,532 s, 38 ignorados, código 0. Próxima ação é verificar o CSV individual de B após substituição e comparar com a tabela ao aplicar novo zoom CPU.
- [x] 1.9 Em 21/12/2026, test_visible_boundary_gap_after_pan confirmou B em 13–16 e concordância com a tabela em 15 e na lacuna 16 após zoom e pan CPU. IDE isolada, 747 testes em 25,306 s, 38 ignorados, código 0. Próxima ação é testar pan reverso fora da retenção comum.
- [x] 1.9 Em 21/12/2026, pan reverso de 16 para 14 manteve 14,8.0 em B e somente o cabeçalho na tabela comum. Exemplo em docs/api.md. IDE isolada, 747 testes em 25,114 s, 38 ignorados, código 0. Próxima ação é validar a exportação SVG da vista com lacuna isolada após zoom CPU.
- [x] 1.9 Em 21/12/2026, test_zoom_to_single_gap_svg confirmou que o zoom no índice 4 remove o ponto 5 da CPU e do SVG sem indicar intervalo vazio. Corrigido o índice inicial do teste. IDE isolada, 748 testes em 25,572 s, 38 ignorados, código 0. Próxima ação é verificar ponto e leitura no pan de ida e volta.
- [x] 1.9 Em 21/12/2026, test_svg_reading_after_pan_back_to_gap validou a sequência — V, 4 V, — V e a geometria CPU/SVG no pan 2→3→2. IDE isolada, 749 testes em 25,223 s, 38 ignorados, código 0. Próxima ação é validar o cursor compartilhado sobre lacuna em apenas um canal.
- [x] 1.9 Em 21/12/2026, test_shared_svg_cursor_with_one_missing_reading confirmou #2 com — V e 3 A, seguido de 4 V e 4 A sem marcador após pan. IDE isolada, 750 testes em 25,704 s, 38 ignorados, código 0. Próxima ação é conferir a posição horizontal do cursor SVG após zoom em canais com retenções diferentes.
- [x] 1.9 Em 21/12/2026, test_shared_cursor_zoom_unequal_retention passou isolado na IDE em 0,037 s após corrigir a capacidade e envolver o fragmento SVG. O índice 4 ficou em x=180 e x≈233,33 conforme a faixa retida. Próxima ação é testar pan nos dois sentidos.
- [x] 1.9 Em 21/12/2026, o teste de retenção desigual passou com pan reverso, saída e retorno do índice 4 em 0,024 s na IDE. Próxima ação é documentar e validar a expiração em apenas um canal.
- [x] 1.9 Em 21/12/2026, o índice 4 expirou apenas no canal de capacidade 4 e permaneceu marcado no de capacidade 8. Exemplo em docs/api.md. IDE isolada, 751 testes em 25,568 s, 38 ignorados, código 0. Próxima ação é comparar o cursor CPU com o SVG após follow() e expiração nos dois canais.
- [x] 1.9 Em 21/12/2026, CPU e SVG coincidiram no zoom, pan e follow() com retenções 4 e 8. Após expiração dupla, nenhum marcador e cursor preservado. IDE isolada, 3 testes em 0,066 s, código 0. Próxima ação é validar a recuperação do cursor na primeira amostra comum.
- [x] 1.9 Em 21/12/2026, LivePlot.probe_selection_start preservou o cursor sem interseção e recuperou #9 em x=20 e x≈202,86 após follow(). IDE isolada, 751 testes em 25,338 s, 38 ignorados, código 0. Próxima ação é documentar e testar lacuna inicial e vista incompatível.
- [x] 1.9 Em 21/12/2026, docs/api.md e test_probe_selection_start_gap_and_foreign_view confirmam #2 com lacuna e preservação de #3 diante de vista incompatível. IDE isolada, 64 testes em 0,171 s, código 0. Próxima ação é validar notificações do cursor na recuperação e na seleção vazia.
- [x] 1.9 Em 21/12/2026, test_probe_selection_start_notifications confirmou zero notificações com canal vazio e uma ao marcar #0. IDE isolada, 65 testes em 0,161 s, código 0. Próxima ação é comparar a exportação CSV do cursor com CPU e SVG após recuperação em lacuna.
- [x] 1.9 Em 21/12/2026, test_recovered_gap_cursor_csv_cpu_svg confirmou #2 em x=20 após zoom, gap em A e 3 A em B. IDE isolada, 66 testes em 0,226 s, código 0. Próxima ação é comparar o CSV fora da vista e no retorno por pan.
- [x] 1.9 Em 21/12/2026, pan de ida e volta ocultou e restaurou o marcador sem alterar o CSV. Nova seleção em #3 exportou 4,0 nos dois canais. Suíte IDE isolada, 754 testes em 24,986 s, 38 ignorados, código 0. Próxima ação é validar cursor_csv com índices originais de replay após recuperação em lacuna.
- [x] 1.9 Em 21/12/2026, cursor_csv mapeou #2 local para #40 original na transição entre lotes descontínuos, preservando cursor, lacuna e valor. IDE isolada, 66 testes em 0,183 s, código 0. Próxima ação é comparar a medição CSV entre lotes com o cursor recuperado.
- [x] 1.9 Em 21/12/2026, medição #11 a #40 confirmou o cursor recuperado, sem delta na lacuna de A e com delta +1 em B. Suíte IDE isolada, 754 testes em 24,797 s, 38 ignorados, código 0. Próxima ação é validar a medição inversa após pan.
- [x] 1.9 Em 21/12/2026, #40 a #11 preservou cursor #2 oculto e restaurado por pan, lacuna inicial em A e delta -1 em B. Suíte IDE isolada, 754 testes em 24,855 s, 38 ignorados, código 0. Próxima ação é medir de #11 a #41 após nova seleção em #3.
- [x] 1.9 Em 21/12/2026, nova seleção #3 após pan exportou #41 nos dois canais e medição desde #11 com deltas +3 em A e +2 em B. Suíte IDE isolada, 754 testes em 25,600 s, 38 ignorados, código 0. Próxima ação é validar a recuperação após descarte parcial do primeiro lote por retenção.
- [x] 1.9 Em 21/12/2026, test_recover_partial_batch_cpu recuperou #11 comum após descarte de #10 só em A. IDE isolada, 67 testes CPU em 0,177 s. Próxima ação é validar zoom e pan na lacuna após retenção parcial.
- [x] 1.9 Em 21/12/2026, zoom e pan ocultaram e restauraram #40 em x=20 no SVG dos dois canais, preservando lacuna em A e 3 em B. IDE isolada, 67 testes CPU em 0,178 s. Próxima ação é medir desde #10 expirado em A.
- [x] 1.9 Em 21/12/2026, medição #10 a #41 preservou cursor #40, sem delta em A expirado e com +3 em B. Suíte IDE isolada, 755 testes em 25,257 s, 38 ignorados, código 0. Próxima ação é verificar a recuperação após descarte integral do primeiro lote em A.
- [x] 1.9 Em 21/12/2026, test_recover_expired_batch_cpu confirmou #40 após descarte integral do primeiro lote em A, inclusive zoom e pan. IDE isolada, 68 testes CPU em 0,239 s. Próxima ação é limitar a seleção ao lote expirado.
- [x] 1.9 Em 21/12/2026, seleção #10–#11 por B sem amostra comum em A preservou #40 e o CSV. IDE isolada, 68 testes CPU em 0,183 s. Próxima ação é medir de #11 até o novo lote #43.
- [x] 1.9 Em 21/12/2026, medição #11–#43 preservou #40, sem delta em A e com −1 em B. Suíte IDE isolada, 756 testes em 25,728 s, 38 ignorados, código 0. Próxima ação é validar o cursor no limite direito #43 após pan.
- [x] 1.9 Em 21/12/2026, pan +2 trouxe #43 a x=340 em CPU e SVG, pan −1 ocultou o marcador mantendo CSV. IDE isolada, 68 testes CPU em 0,164 s. Próxima ação é validar a recuperação após expiração do cursor #43 nos dois canais.
- [x] 1.9 Em 21/12/2026, test_both_channels_expire_cursor_cpu confirmou #43 expirado nos dois canais e recuperação em #70 com lacuna em A e 3 em B. IDE isolada, 69 testes em 0,236 s. Próxima ação é conferir zoom e pan de #70 em CPU e SVG.
- [x] 1.9 Em 21/12/2026, zoom 2× e pan ±1 ocultaram e restauraram #70 em x=20 nos dois canais em CPU e SVG. IDE isolada, 69 testes em 0,167 s. Próxima ação é comparar medições nos dois sentidos entre #43 expirado e #70.
- [x] 1.9 Em 21/12/2026, medições CSV #43 ↔ #70 preservaram o cursor e omitiram os deltas nos dois canais. Suíte IDE isolada, 757 testes em 25,262 s, 38 ignorados, código 0. Próxima ação é validar a seleção comum ao avançar a retenção apenas em B após #70.
- [x] 1.9 Em 21/12/2026, avanço só em B manteve lacuna em A e expirou #70 em B. Seleção comum recuperou #71 com 4 nos dois canais. Corrigida expectativa de tupla no teste. IDE isolada, 69 testes CPU em 0,196 s. Próxima ação é validar o retorno à captura sincronizada após avanço unilateral.
- [x] 1.9 Em 21/12/2026, retomada desalinhada recusada sem alterar contagens ou cursor. Após completar A com lacuna, captura sincronizada recuperou #75 com A=3 e B=2. IDE isolada, 69 testes CPU em 0,177 s. Próxima ação é medir #75 a #76 após zoom e pan.
- [x] 1.9 Em 21/12/2026, zoom e pan ocultaram e restauraram #75 no SVG dos dois canais sem mudar os deltas +2 e -1 até #76. IDE isolada, 69 testes CPU em 0,201 s. Próxima ação é conferir a medição entre lotes #73 a #75 e a lacuna de índices.
- [x] 1.9 Em 21/12/2026, busca por #74 ausente preservou #75 e a medição #73 a #75 deu +1 em ambos os canais. Suíte IDE isolada, 757 testes em 25,958 s, 38 ignorados, código 0. Próxima ação é verificar a expiração de #73 após novo lote sincronizado e o retorno ao modo automático.
- [x] 1.9 Em 21/12/2026, modo automático preservou o cursor #75 após #77 e #78, com #73 expirado e sem deltas. IDE isolada, 69 testes CPU em 0,209 s. Próxima ação é verificar a exportação dos lotes retidos após a expiração de #75.
- [x] 1.9 Em 21/12/2026, exportação reteve #76 a #79 com lacuna em A e cursor #75 expirado nos dois canais. IDE isolada, 757 testes em 24,979 s, 38 ignorados. Próxima ação é reimportar o CSV e verificar a seleção visível.
- [x] 1.9 Em 21/12/2026, reimportação em dois lotes preservou #77 e #78 no recorte e #78 e #79 após pan, inclusive o campo vazio. IDE isolada, 69 testes CPU em 0,169 s. Próxima ação é validar as estatísticas da janela restaurada.
- [x] 1.9 Em 21/12/2026, estatísticas visíveis de #78 a #79 mantiveram médias 2 e 4, extremos nos índices originais e seleção intacta. IDE isolada, 757 testes em 25,801 s, 38 ignorados, código 0. Próxima ação é validar zoom sobre #79 com A inteiramente vazio e B válido.
- [x] 1.9 Em 21/12/2026, zoom 2× isolou #79 após reimportação, com contagem zero e estatísticas nulas em A e extremos 5 em B. IDE isolada, 69 testes CPU em 0,222 s. Próxima ação é conferir cursor e CSV no pan até #78 e de volta.
- [x] 1.9 Em 21/12/2026, pan #79 → #78 → #79 exportou uma linha por janela e preservou o cursor #79 com lacuna em A e 5 em B. Suíte IDE isolada, 757 testes em 25,291 s, 38 ignorados, código 0. Próxima ação é verificar zoom centrado no próprio índice #79.
- [x] 1.9 Em 21/12/2026, corrigido zoom centrado em #79. O arredondamento de 2,5 para 2 excluía o índice 3 do intervalo semiaberto. Suíte IDE isolada, 757 testes em 25,585 s, 38 ignorados, código 0. Próxima ação é cobrir diferentes centros e escalas.
- [x] 1.9 Em 21/12/2026, 135 combinações de centro, largura e escala preservaram a amostra e a largura esperada, inclusive em índices negativos e a partir de 2**54. IDE isolada, 70 testes CPU em 0,172 s. Próxima ação é comparar a projeção SVG e CPU no zoom centrado em uma única amostra.
- [x] 1.9 Em 21/12/2026, zoom 4× em quatro centros, inclusive lacuna, exibiu cursor em x=20 em CPU e SVG. IDE isolada, 71 testes em 0,212 s. Próxima ação é verificar pan de ida e volta nessa janela unitária.
- [x] 1.9 Em 21/12/2026, seis deslocamentos entre vizinhos ocultaram e restauraram o cursor CPU/SVG sem trocar o índice. IDE isolada, 759 testes em 25,523 s, 38 ignorados, código 0. Próxima ação é validar expiração da amostra durante o pan unitário.
- [x] 1.9 Em 21/12/2026, expiração de #0 durante pan unitário removeu o cursor apenas em A e #1 voltou nos dois canais. Corrigido auxiliar para inspecionar desenho vazio. IDE isolada, 72 testes CPU em 0,178 s. Próxima ação é conferir CSV do cursor após essa expiração.
- [x] 1.9 Em 21/12/2026, CSV confirmou #0 expirado em A e valor 1 em B, depois #1 com valor 2 em ambos. Suíte IDE isolada, 760 testes em 25,522 s, 38 ignorados, código 0. Próxima ação é ampliar a janela após expiração e comparar projeções com retenções diferentes.
- [x] 1.9 Em 21/12/2026, zoom de uma para três amostras após expiração projetou #1 em x=20 para A e x=180 para B em CPU e SVG. IDE isolada, 72 testes CPU em 0,173 s. Próxima ação é verificar convergência e retorno no pan.
- [x] 1.9 Em 21/12/2026, pan +1 alinhou #1 em x=20 nos dois canais e −1 restaurou x=20 e x=180 sem mover o cursor. IDE isolada, 760 testes em 25,915 s, 38 ignorados, código 0. Próxima ação é validar expiração de #1 com a janela ampliada em cache.
- [x] 1.9 Em 21/12/2026, após nova inserção, CPU e SVG removeram #1 apenas em A e CSV manteve 2 em B. IDE isolada, 72 testes CPU em 0,188 s. Próxima ação é conferir o esvaziamento completo de A e recuperação por pan.
- [x] 1.9 Em 21/12/2026, com A sem dados visíveis e B ainda em #1, pan +3 e seleção de #4 restauraram x=180 nos dois canais. IDE isolada, 72 testes CPU em 0,237 s. Próxima ação é validar estatísticas e exportação da janela recuperada com lacuna.
- [x] 1.9 Em 21/12/2026, após pan +3, médias 4,5 e 3, extremos absolutos e CSV de #3 a #5 distinguiram vazio em A de zero em B. IDE isolada, 72 testes CPU em 0,196 s. Próxima ação é isolar #5 por zoom e conferir o retorno por pan.
- [x] 1.9 Em 21/12/2026, zoom 3× em #5 e pan −1/+1 preservaram cursor, lacuna e zero. Em #4 ambos tiveram média 5 e cursor oculto. IDE isolada, 72 testes CPU em 0,170 s. Próxima ação é testar expiração da lacuna durante o zoom e executar a suíte completa.
- [x] 1.9 Em 21/12/2026, três inserções expiraram #5 apenas em A, preservando o mínimo zero em B e o zoom. Pan +1 recuperou #6 nos dois canais. IDE isolada, 760 testes em 25,676 s, 38 ignorados, código 0. Próxima ação é validar a medição entre #5 expirado e #6 retido nos dois canais.
- [x] 1.9 Em 21/12/2026, medições #5→#6 e #6→#5 deixaram diferença vazia em A e retornaram +1 e −1 em B sem mover janela ou cursor. IDE isolada, 72 testes CPU em 0,246 s. Próxima ação é validar reprodução do CSV com o índice original de #6 após expiração.
- [x] 1.9 Em 21/12/2026, a reprodução da janela após expiração mapeou #6 para a posição local 0 e o cursor exportou 1,0 nos dois canais com índice 6. IDE isolada, 72 testes CPU em 0,216 s. Próxima ação é conferir a reexportação integral e o índice ausente #5.
- [x] 1.9 Em 21/12/2026, a consulta de #5 ausente preservou o cursor e a reexportação de [5, 7) reproduziu exatamente o CSV original. IDE isolada, 760 testes em 25,111 s, 38 ignorados, código 0. Próxima ação é verificar a exportação visível após pan fora do lote e retorno.
- [x] 1.9 Em 21/12/2026, pan +1 fora do lote exportou apenas o cabeçalho visível e pan −1 recuperou #6 sem mover o cursor. IDE isolada, 72 testes CPU em 0,212 s. Próxima ação é validar estatísticas visíveis e extremos originais após o mesmo deslocamento.
- [x] 1.9 Em 21/12/2026, os dois canais ficaram sem amostras visíveis fora do lote e recuperaram média 1 e extremos em #6 ao retornar. IDE isolada, 72 testes CPU em 0,172 s. Próxima ação é reproduzir dois lotes não contíguos e conferir o pan sobre o intervalo ausente.
- [x] 1.9 Em 21/12/2026, pan local +1, +1 e −2 atravessou #101→#110 sem inventar linhas no CSV. Consulta de #105 preservou o cursor. IDE isolada, 73 testes CPU em 0,192 s. Próxima ação é verificar zoom nas duas bordas da lacuna.
- [x] 1.9 Em 21/12/2026, zoom 2× centrado em #101 ou #110 isolou uma amostra com média e índices dos extremos corretos. IDE isolada, 761 testes em 25,616 s, 38 ignorados, código 0. Próxima ação é documentar pan e zoom entre partes no guia executável.
- [x] 1.9 Em 21/12/2026, docs/api.md demonstra pan sobre a perda e zoom na posição local 2 de #110. IDE isolada, 2 testes de documentação em 0,252 s. Próxima ação é validar a janela e o CSV após descarte de uma parte inteira pelo anel durante o zoom.
- [x] 1.9 Em 21/12/2026, zoom 2× durante descarte de #100–101 manteve #110 no CSV e cursor local 2. IDE isolada, 74 testes CPU em 0,256 s. Próxima ação é conferir pan de ida e volta após o descarte.
- [x] 1.9 Em 21/12/2026, pan −1, +3 e −2 mostrou somente cabeçalho, depois #111–112 e novamente #110, mantendo cursor 2. IDE isolada, 74 testes CPU em 0,175 s. Próxima ação é comparar as estatísticas visíveis com essas linhas.
- [x] 1.9 Em 21/12/2026, contagens 0, 2 e 1 coincidiram com o CSV. Média 6,5 com mínimo em #112 e máximo em #111, depois média 7 em #110. Suíte IDE isolada, 762 testes em 25,506 s, 38 ignorados, código 0. Próxima ação é validar expiração de #110 com retenções diferentes durante o mesmo pan.
- [x] 1.9 Em 21/12/2026, zoom 2× e pan −1, +3, −2 com capacidades 4 e 8 preservaram #110 apenas em B e exportaram #111–112 em comum. IDE isolada, 75 testes CPU em 0,179 s. Próxima ação é comparar estatísticas comuns e individuais.
- [x] 1.9 Em 21/12/2026, estatísticas comuns acompanharam as contagens 0, 2, 0 e médias 6,5 e 5,5. B sozinho reteve duas amostras no retorno. IDE isolada, 75 testes CPU em 0,182 s. Próxima ação é inverter a ordem dos canais e conferir os índices.
- [x] 1.9 Em 21/12/2026, com B antes de A, mínimos em #112 e máximos em #111 nos dois canais, sem índices nas vistas vazias. Suíte IDE isolada, 763 testes em 25,477 s, 38 ignorados, código 0. Próxima ação é verificar a exportação CSV na ordem B,A após pan até #114.
- [x] 1.9 Em 21/12/2026, pan +4 exportou #113 e #114 na ordem B,A com pares (2,5) e (1,3). IDE isolada, 75 testes CPU em 0,183 s. Próxima ação é isolar #114 e testar o limite exclusivo.
- [x] 1.9 Em 21/12/2026, zoom 2× em #114 confirmou CSV e estatísticas vazios até 114 exclusivo e médias B=1 e A=3 até 115. IDE isolada, 75 testes CPU em 0,183 s. Próxima ação é reproduzir o CSV B,A e conferir índices e valores após pan.
- [x] 1.9 Em 21/12/2026, reprodução B,A mapeou #114 para posição 1 e preservou ambas as colunas em #114→#113→#114. Suíte IDE isolada, 763 testes em 25,666 s, 38 ignorados, código 0. Próxima ação é documentar a reprodução de recortes reordenados no guia executável.
- [x] 1.9 Em 21/12/2026, docs/api.md demonstra recorte [113,115), inversão B,A e recuperação de #114. IDE isolada, 2 testes de documentação em 0,248 s. Próxima ação é verificar se a medição #113→#114 sobre o recorte reproduz as diferenças originais na ordem B,A.
- [x] 1.9 Em 21/12/2026, medição #113→#114 idêntica antes e depois do recorte, B=−1 e A=−2. IDE isolada, 75 testes CPU em 0,188 s. Próxima ação é validar o recorte B,A com lacuna em um canal e zero no outro durante zoom e pan.
- [x] 1.9 Em 21/12/2026, o recorte B,A alternou zero e lacuna em #114→#113→#114 após zoom 2×. CSV, médias e índices de extremos conferidos. IDE isolada, 76 testes CPU em 0,270 s. Próxima ação é conferir as medições nos dois sentidos.
- [x] 1.9 Em 21/12/2026, as medições #113↔#114 mantiveram zero e lacuna na ordem B,A antes e depois do recorte, sem diferença numérica espúria. IDE isolada, 76 testes CPU em 0,240 s. Próxima ação é demonstrar o pan com lacunas no guia executável.
- [x] 1.9 Em 21/12/2026, docs/api.md demonstra médias B,A após zoom e pan entre zero e lacuna. Suíte IDE isolada, 764 testes em 27,906 s, 38 ignorados, código 0. Próxima ação é validar a retenção desigual dos canais após inserir novas amostras no recorte.
- [x] 1.9 Em 21/12/2026, após inserir 9 nos canais de capacidade 2 e 4, somente B perdeu #113. Pan com zoom 2× exportou só o cabeçalho em #113 e recuperou zero e lacuna em #114. IDE isolada, 77 testes CPU em 0,208 s. Próxima ação é validar estatísticas quando acaba a retenção comum.
- [x] 1.9 Em 21/12/2026, sem retenção comum, contagens zeradas e médias e índices ausentes nos dois canais. A isolado preservou média zero. IDE isolada, 77 testes CPU em 0,204 s. Próxima ação é demonstrar a expiração no guia executável.
- [x] 1.9 Em 21/12/2026, guia executável docs/api.md demonstra a expiração do recorte em B e a leitura individual em A. Suíte isolada da IDE, 765 testes em 28,261 s, 38 ignorados, código 0. Próxima ação é verificar o cursor sincronizado ao carregar um segundo recorte com os mesmos índices externos.
- [x] 1.9 Em 21/12/2026, cursor #114 alternou posições 1 e 3 e rejeitou o mapa do outro recorte. IDE isolada, 78 testes CPU em 0,219 s. Próxima ação é conferir zoom e pan entre recortes repetidos.
- [x] 1.9 Em 21/12/2026, zoom 2× e pan de −2 e +2 exportaram apenas o #114 visível, mantendo o cursor na posição 3. IDE isolada, 78 testes CPU em 0,198 s. Próxima ação é demonstrar a troca de mapa no guia executável.
- [x] 1.9 Em 21/12/2026, docs/api.md demonstra exportação do cursor #80 após pan e troca de captura. Suíte IDE isolada, 766 testes em 26,608 s, 38 ignorados, código 0. Próxima ação é validar a expiração da primeira captura sem perder o cursor da segunda.
- [x] 1.9 Em 21/12/2026, após duas inserções por canal, #114 expirou na primeira captura e preservou lacuna e 7 na segunda. IDE isolada, 78 testes CPU em 0,200 s. Próxima ação é conferir medições #113↔#114 nas capturas repetidas após expiração parcial.
- [x] 1.9 Em 21/12/2026, após uma inserção, #113 expirou e #114 manteve zero em B na primeira captura. Na segunda, A preservou deltas +2 e −2 e B ficou sem delta. IDE isolada, 78 testes CPU em 0,233 s. Próxima ação é validar o CSV após expirar ambos os extremos da primeira captura.
- [x] 1.9 Em 21/12/2026, CSV confirmou ambos os extremos expirados na primeira captura, lacuna em B e delta 2 em A na segunda, cursor em 3. IDE isolada, 78 testes CPU em 0,189 s. Próxima ação é documentar as medições no guia executável.
- [x] 1.9 Em 21/12/2026, docs/api.md demonstra delta ausente e subida de 1 V com índices repetidos. Suíte IDE isolada, 766 testes em 25,685 s, 38 ignorados, código 0. Próxima ação é conferir a expiração assimétrica de #113 apenas em B na segunda captura.
- [x] 1.9 Em 21/12/2026, #113 expirou só em B na segunda captura. A manteve delta 2 e o cursor #114 preservou lacuna e 7. IDE isolada, 78 testes CPU em 0,193 s. Próxima ação é verificar a exportação visível após pan para #113 com retenção desigual.
- [x] 1.9 Em 21/12/2026, pan para #113 gerou apenas cabeçalho comum e o retorno a #114 preservou lacuna e 7. IDE isolada, 78 testes CPU em 0,202 s. Próxima ação é comparar estatísticas comuns e individuais após pan.
- [x] 1.9 Em 21/12/2026, A isolado manteve 5 em #113 e 7 em #114. Média comum de A ausente e depois 7, B sem valores. IDE isolada, 78 testes CPU em 0,238 s. Próxima ação é documentar a diferença no exemplo executável.
- [x] 1.9 Em 21/12/2026, docs/api.md demonstra o pan entre #113 e #114 com retenção desigual e lacuna em B. Suíte IDE isolada, 766 testes em 25,550 s, 38 ignorados, código 0. Próxima ação é verificar se reduzir o zoom recupera somente #114 na tabela comum e ambos os índices em A.
- [x] 1.9 Em 21/12/2026, zoom 0,5× restaurou #113 e #114 em A, apenas #114 no CSV comum e manteve cursor 3. IDE isolada, 78 testes CPU em 0,201 s. Próxima ação é validar a média de A após reduzir o zoom com lacuna em B.
- [x] 1.9 Em 21/12/2026, zoom 0,5× confirmou média 6 em A isolado e 7 na janela comum, B sem média. IDE isolada, 78 testes CPU em 0,229 s. Próxima ação é demonstrar as médias no guia executável.
- [x] 1.9 Em 21/12/2026, docs/api.md demonstra médias após zoom com retenção desigual. IDE isolada, 766 testes em 25,680 s, 38 ignorados, código 0. Próxima ação é conferir se a chegada de dados fora da captura altera as médias após expirar #114 em B.
- [x] 1.9 Em 21/12/2026, após expirar #114 em B, a amostra 8 ficou fora do resumo comum vazio. A manteve média 6, janela e cursor estáveis. IDE isolada, 78 testes CPU em 0,193 s. Próxima ação é verificar o CSV visível após a expiração total em B.
- [x] 1.9 Em 21/12/2026, CSV comum só com cabeçalho nas duas ordens dos canais após expiração em B. A exportou #113 e #114. IDE isolada, 78 testes CPU em 0,182 s. Próxima ação é verificar a seleção do cursor por índice original usando os mapas retidos de A e B após expiração.
- [x] 1.9 Em 21/12/2026, mapa de A selecionou #113 e #114 após expiração em B. Buscas em B e na interseção preservaram cursor e zoom. IDE isolada, 78 testes CPU em 0,183 s. Próxima ação é demonstrar a seleção no guia executável.
- [x] 1.9 Em 21/12/2026, guia executável cobre CSV e cursor após expiração total de B. IDE isolada, 766 testes em 25,936 s, 38 ignorados, código 0. Próxima ação é verificar o CSV do cursor nos dois índices e a diferença medida em A.
- [x] 1.9 Em 21/12/2026, CSV do cursor confirmou B expirado e A com 5 e 7 V. Medições nos dois sentidos deram +2 e −2 V em A e nenhuma diferença em B. IDE isolada, 78 testes CPU em 0,192 s. Próxima ação é verificar a expiração progressiva de A e a preservação do cursor após perder os dois mapas.
- [x] 1.9 Em 21/12/2026, corrigida a contagem de inserções no teste de expiração de A. Média 7 antes da última expiração, depois mapas vazios e cursor 3 com ambos os canais expirados. IDE isolada, 78 testes CPU em 0,178 s. Próxima ação é verificar a retomada do replay com novos lotes após a expiração total.
- [x] 1.9 Em 21/12/2026, retomada em dois lotes após expiração total. O mapa antigo recusou #114 e o novo apontou para 9. Zoom 2× e pan separaram #113 e #114 no CSV. IDE isolada, 78 testes CPU em 0,220 s. Próxima ação é demonstrar a retomada no guia executável.
- [x] 1.9 Em 21/12/2026, docs/api.md demonstra retomada com capacidades diferentes, cursor 7 e CSV por índice. IDE isolada, 766 testes em 25,729 s, 38 ignorados, código 0. Próxima ação é conferir médias e medições após reduzir o zoom na nova captura.
- [x] 1.9 Em 21/12/2026, zoom 0,5× recuperou médias 3 e 6 V e deltas +6 e −6 V em B e A. Mapa antigo sem médias. IDE isolada, 78 testes CPU em 0,185 s. Próxima ação é verificar retomada após interrupção entre lotes com CSV inválido.
- [x] 1.9 Em 21/12/2026, corrigida capacidade do teste para 4. Após erro em B, retomada com start=41 preservou #40 e o cursor. Pan confirmou zero e lacuna sem duplicação. IDE isolada, 79 testes CPU em 0,224 s. Próxima ação é validar a suíte completa.
- [x] 1.9 Em 21/12/2026, suíte completa isolada da IDE com retomada após CSV inválido, 767 testes em 25,579 s, 38 ignorados, código 0. Próxima ação é verificar a retomada quando o erro interrompe um lote parcialmente preenchido, recomeçando no primeiro índice ainda não entregue.
- [x] 1.9 Em 21/12/2026, erro em #43 deixou ambos os canais com duas amostras. Retomada em #42 usou o valor corrigido 7 e preservou zero e lacuna após pan. IDE isolada, 80 testes CPU em 0,226 s. Próxima ação é documentar a retomada e validar zoom e exportação completa.
- [x] 1.9 Em 21/12/2026, documentada a retomada em replay_table. Corrigida a âncora do teste para a borda direita 4. Zoom 0,5× recuperou #40 a #43 sem duplicação e manteve cursor 1. Suíte IDE isolada, 768 testes em 25,163 s, 38 ignorados, código 0. Próxima ação é testar erro no primeiro lote sem entrega anterior.
- [x] 1.9 Em 21/12/2026, falha no primeiro lote de uma nova leitura preservou #39 e cursor 0. Reinício integral e zoom recuperaram #39 a #41 com zero e lacuna. IDE isolada, 81 testes CPU em 0,181 s. Próxima ação é validar a suíte completa com ambos os cenários.
- [x] 1.9 Em 21/12/2026, suíte completa com os dois cenários de retomada, IDE isolada, 769 testes em 25,033 s, 38 ignorados, código 0. Próxima ação é validar retomada em replay_table_parts quando o erro ocorre na segunda parte de um lote.
- [x] 1.9 Em 21/12/2026, replay_table_parts entregou duas linhas da primeira parte com lote de três. Erro em #43 identificou a segunda parte. Reinício em #42, pan e zoom preservaram cursor e CSV sem duplicação. IDE isolada, 82 testes CPU em 0,212 s. Próxima ação é documentar e testar a retomada com salto de índice entre partes.
- [x] 1.9 Em 21/12/2026, documentada a retomada entre partes em docs/api.md. Salto de #41 para #50 manteve posição local 2 e exportou zero e campo vazio após pan. IDE isolada, 83 testes CPU em 0,247 s. Próxima ação é validar a suíte completa.
- [x] 1.9 Em 21/12/2026, suíte completa isolada da IDE com retomada entre partes, 771 testes em 25,221 s, 38 ignorados, código 0. Próxima ação é validar zoom após retomada com salto e descarte por capacidade desigual entre canais.
- [x] 1.9 Em 21/12/2026, pan e zoom 0,5× após salto e retomada restauraram [0,4). Corrigida expectativa do CSV comum para #50 e #51. Cursor 1 expirado em A e 4 V em B. IDE isolada, 84 testes CPU em 0,227 s. Próxima ação é comparar a exportação individual de B antes e depois do zoom.
- [x] 1.9 Em 21/12/2026, CSV individual de B passou de duas para quatro linhas após zoom, preservando a lacuna em #50 e sem criar #42 a #49. IDE isolada, 84 testes CPU em 0,211 s. Próxima ação é validar a suíte completa.
- [x] 1.9 Em 21/12/2026, suíte completa isolada da IDE com descarte desigual após salto, 772 testes em 25,426 s, 38 ignorados, código 0. Próxima ação é verificar medições entre #41 e #51 após o zoom, com início expirado apenas em A.
- [x] 1.9 Em 21/12/2026, medição nas posições locais 1 e 3 (#41 e #51) omitiu delta expirado em A e calculou +2 V em B. IDE isolada, 84 testes CPU em 0,224 s. Próxima ação é validar a suíte com a medição.
- [x] 1.9 Em 21/12/2026, suíte completa isolada da IDE com medição após retomada, 772 testes em 25,824 s, 38 ignorados, código 0. Próxima ação é documentar no guia a diferença entre CSV comum e individual após descarte desigual.
- [x] 1.9 Em 21/12/2026, docs/api.md demonstra pan e zoom na retomada em #50. CSV de B mantém quatro linhas e o comum duas. IDE isolada, 2 testes de documentação em 0,386 s. Próxima ação é comparar as médias visíveis.
- [x] 1.9 Em 21/12/2026, após zoom, média individual de B passou de 6 para 13/3 V. No intervalo comum A manteve o zero na média de 2,5 V e B ignorou o vazio, com 6 V. IDE isolada, 84 testes CPU em 0,185 s. Próxima ação é validar a suíte completa.
- [x] 1.9 Em 21/12/2026, suíte completa isolada da IDE com guia e médias, 772 testes em 18,118 s, 38 ignorados, código 0. Próxima ação é testar pan inverso até a região expirada e retorno ao intervalo comum.
- [x] 1.9 Em 21/12/2026, zoom 2× e pan inverso recuperaram #40 e #41 em B com apenas cabeçalho no CSV comum. Pan de volta restaurou exatamente o CSV conjunto. IDE isolada, 84 testes CPU em 0,211 s. Próxima ação é validar a suíte completa.
- [x] 1.9 Em 21/12/2026, suíte completa isolada da IDE após pan inverso, 772 testes em 17,872 s, 38 ignorados, código 0. Próxima ação é verificar o recorte SVG dos canais na região expirada e após o retorno.
- [x] 1.9 Em 21/12/2026, pan inverso deixou A sem amostras e B com dois pontos. No retorno, CPU e SVG coincidiram na linha de A e no ponto isolado de B. Corrigido o teste que confundia o ícone com a curva. IDE isolada, 84 testes em 0,194 s. Próxima ação é conferir o zoom aberto com descarte parcial.
- [x] 1.9 Em 21/12/2026, zoom aberto preservou a lacuna de B e os dois valores retidos em A. Verificada precisão de seis dígitos significativos nas polilinhas SVG e precisão integral nos círculos. IDE isolada, 84 testes em 0,214 s. Próxima ação é validar a suíte completa.
- [x] 1.9 Em 21/12/2026, suíte completa isolada da IDE com recorte CPU e SVG, 772 testes em 20,392 s, 38 ignorados, código 0. Próxima ação é conferir se o cursor sincronizado sobre #51 coincide em ambos os canais com descarte parcial e zoom aberto.
- [x] 1.9 Em 21/12/2026, cursor #51 no CSV com A=5 e B=6, índice local #3 em x=340 na CPU e SVG dos dois canais. Corrigida a leitura das coordenadas planas no teste. IDE isolada, 84 testes em 0,232 s. Próxima ação é conferir saída e retorno do cursor no pan.
- [x] 1.9 Em 21/12/2026, pan ocultou #3 em ambos os SVGs e preservou #51 no CSV. No retorno, marcador CPU em x=340 e rótulo SVG restaurados. IDE isolada, 84 testes em 0,190 s. Próxima ação é validar a suíte completa.
- [x] 1.9 Em 21/12/2026, suíte completa isolada da IDE com cursor sincronizado após descarte parcial, 772 testes em 19,753 s, 38 ignorados, código 0. Próxima ação é validar a medição entre #50 e #51 com lacuna em B após o retorno do pan.
- [x] 1.9 Em 21/12/2026, medição #50 a #51 após pan confirmou delta 5 em A e lacuna inicial sem delta em B. IDE isolada, 84 testes em 0,258 s. Próxima ação é inverter os extremos.
- [x] 1.9 Em 21/12/2026, medição inversa confirmou delta -5 em A e lacuna final em B, mantendo cursor 3 e limites (2, 4). IDE isolada, 84 testes em 0,237 s. Próxima ação é validar a suíte completa.
- [x] 1.9 Em 21/12/2026, suíte completa isolada da IDE com medição nos dois sentidos após pan, 772 testes em 19,885 s, 38 ignorados, código 0. Próxima ação é verificar a medição #41 a #51 atravessando lotes com #41 expirado apenas em A.
- [x] 1.9 Em 21/12/2026, medição entre lotes #41 a #51 com iterador único confirmou expiração em A e delta 2 em B. IDE isolada, 772 testes em 19,372 s, 38 ignorados, código 0. Próxima ação é validar a consulta de um índice ausente entre lotes (#45) nos dois canais.
- [x] 1.9 Em 21/12/2026, após zoom e pan, CSV #45 a #51 marcou unavailable nos dois canais, sem delta. IDE isolada, 772 testes em 20,400 s, 38 ignorados, código 0. Próxima ação é verificar #42 e #49 e estabilidade do cursor.
- [x] 1.9 Em 21/12/2026, extremos #42 e #49 indisponíveis nos dois sentidos, cursor 3 e limites (2, 4) preservados. IDE isolada, 84 testes CPU em 0,196 s. Próxima ação é documentar e validar o uso de índices locais e originais após pan.
- [x] 1.9 Em 21/12/2026, guia corrigido e equivalência verificada após pan entre cursor local 3 e original 51 e medições (1, 3) e (41, 51). IDE isolada, 84 testes CPU em 0,254 s. Próxima ação é validar a suíte completa.
- [x] 1.9 Em 21/12/2026, suíte completa isolada da IDE após ajustes do guia e testes de cursor, 772 testes em 18,734 s, 38 ignorados, código 0. Próxima ação é validar a tradução do cursor após follow() e entrada de novo lote com descarte parcial.
- [x] 1.9 Em 21/12/2026, após follow() e lotes 60 e 70, cursor local 3 manteve #51 durante expiração parcial e total. IDE isolada, 84 testes CPU em 0,261 s. Próxima ação é selecionar #71 nos dois canais.
- [x] 1.9 Em 21/12/2026, seleção comum #71 confirmada em CSV e SVG local #7, preservada após recusa de #61. IDE isolada, 772 testes em 19,390 s, 38 ignorados, código 0. Próxima ação é validar a exportação da tabela visível após follow() com retenção desigual.
- [x] 1.9 Em 21/12/2026, após follow(), CSV comum reteve #70–71 e B isolado também #60–61. IDE isolada, 84 testes CPU em 0,225 s, código 0. Próxima ação é verificar zoom e pan sobre os novos lotes e retorno ao acompanhamento.
- [x] 1.9 Em 21/12/2026, zoom 2× e pan −2 isolaram #60–61 em B, CSV comum só com cabeçalho. follow() restaurou #70–71 mantendo cursor 7. IDE isolada, 84 testes CPU em 0,258 s. Próxima ação é validar a suíte completa.
- [x] 1.9 Em 21/12/2026, suíte completa isolada da IDE, 772 testes em 20,674 s, 38 ignorados, código 0. Próxima ação é documentar a retenção desigual após follow().
- [x] 1.9 Em 21/12/2026, guia docs/captura-continua.md atualizado com CSV conjunto e individual após pan e follow(). IDE isolada, 2 testes do guia em 0,288 s, código 0. Próxima ação é testar reimportação do CSV comum #70–71 e tradução do cursor para a nova posição local 1.
- [x] 1.9 Em 21/12/2026, reimportação comum em lotes unitários traduziu #71 de 7 para 1 com CSV do cursor idêntico. IDE isolada, 84 testes CPU em 0,209 s. Próxima ação é validar medição inversa e recusa de #61 na cópia.
- [x] 1.9 Em 21/12/2026, cópia recusou #61 e mediu −2 V em A e B de #71 a #70, preservando cursores 1 e 7. IDE isolada, 84 testes CPU em 0,228 s. Próxima ação é confirmar a reexportação e rodar a suíte completa.
- [x] 1.9 Em 21/12/2026, reexportação visível reproduziu cabeçalho e linhas #70–71. IDE isolada, 772 testes em 20,976 s, 38 ignorados, código 0. Próxima ação é documentar a tradução de índices na reimportação.
- [x] 1.9 Em 21/12/2026, guia de captura documenta a nova posição de #71 e ausência de #61. IDE isolada, 2 testes do guia em 0,272 s. Próxima ação é verificar reimportação individual de B com lacuna entre #61 e #70 e seleção de #61.
- [x] 1.9 Em 21/12/2026, B individual com allow_gaps=True recuperou #61 na posição 1 e recusou #62–69 sem mover o cursor. IDE isolada, 84 testes CPU em 0,197 s. Próxima ação é conferir a reexportação após zoom, pan e follow().
- [x] 1.9 Em 21/12/2026, zoom 2× e dois pans de −1 mostraram #70–71, #61 e #70, depois #60–61. follow() recuperou as quatro linhas. IDE isolada, 84 testes CPU em 0,186 s. Próxima ação é documentar a leitura descontínua e validar a suíte.
- [x] 1.9 Em 21/12/2026, docs/captura-continua.md documenta allow_gaps e posições locais contíguas. Suíte completa isolada da IDE, 772 testes em 20,437 s, 38 ignorados, código 0. Próxima ação é conferir estatísticas visíveis de B na janela #61 e #70 com índices originais.
- [x] 1.9 Em 21/12/2026, janela #61 e #70 em B confirmou média 9, mínimo em #70 e máximo em #61. IDE isolada, 84 testes CPU em 0,216 s. Próxima ação é validar estatísticas da tabela e intervalo vazio #62–69.
- [x] 1.9 Em 21/12/2026, tabela visível coincidiu com a série, [62, 70) sem amostras e médias 10 e 8 ao incluir cada borda separadamente. IDE isolada, 84 testes CPU em 0,259 s. Próxima ação é verificar extremos empatados após follow() e documentar.
- [x] 1.9 Em 21/12/2026, pan e follow() confirmaram 2 e 4 amostras e primeiros extremos #60 e #61 em empate. Guia atualizado. IDE isolada, 772 testes em 19,980 s, 38 ignorados, código 0. Próxima ação é tornar o exemplo do guia executável.
- [x] 1.9 Em 21/12/2026, exemplo autônomo em docs/captura-continua.md reproduz CSV descontínuo, zoom, pan e follow(). IDE isolada, 2 testes de documentação em 0,293 s. Próxima ação é verificar a distinção entre valor ausente e índice ausente nas estatísticas visíveis multicanal.
- [x] 1.9 Em 21/12/2026, após zoom e pan, #61 contou apenas em B, #70 apenas em A e [62, 70) em nenhum canal. IDE isolada, 85 testes CPU em 0,199 s, código 0. Próxima ação é expor a contagem opcional de células vazias por canal.
- [x] 1.9 Em 21/12/2026, replay_table_stats ganhou include_missing=True, com contagem por canal em intervalos parciais e vazios. IDE isolada, 85 testes CPU em 0,251 s, código 0. Próxima ação é validar exemplo executável e suíte completa.
- [x] 1.9 Em 21/12/2026, guia de captura com exemplo executável de missing e suíte completa isolada da IDE, 773 testes em 19,927 s, 38 ignorados, código 0. Próxima ação é conferir missing após descarte desigual e follow().
- [x] 1.9 Em 21/12/2026, retenção desigual e follow() confirmaram duas células vazias em B isolado e nenhuma em B no intervalo comum. IDE isolada, 86 testes CPU em 0,228 s, código 0. Próxima ação é conferir a preservação de missing ao exportar e reimportar o CSV visível.
- [x] 1.9 Em 21/12/2026, CSV visível após zoom e pan reimportado em lotes unitários preservou #61 e #70, uma célula vazia por canal e estatísticas. IDE isolada, 87 testes CPU em 0,214 s. Próxima ação é incluir a reimportação no guia executável.
- [x] 1.9 Em 21/12/2026, guia executável confirmou linhas #61 e #70 e igualdade do resumo após reimportação. IDE isolada, 2 testes em 0,329 s. Próxima ação é verificar exportação de linhas totalmente vazias após descarte desigual.
- [x] 1.9 Em 21/12/2026, descarte desigual gerou apenas cabeçalho na seleção vencida e preservou #70 totalmente vazia e #71 parcial após follow(). Suíte completa da IDE isolada, 776 testes em 18,837 s, 38 ignorados, código 0. Próxima ação é validar a reimportação da linha totalmente vazia nas estatísticas por canal.
- [x] 1.9 Em 21/12/2026, reimportação de #70 vazia contou uma ausência em cada canal e a inclusão de #71 elevou apenas B a duas ausências. IDE isolada, 88 testes CPU em 0,196 s. Próxima ação é verificar o cursor sincronizado sobre a linha vazia reimportada e sobre uma posição expirada.
- [x] 1.9 Em 21/12/2026, cursor reimportado em #70 indicou gap nos dois canais. Em #61, A expirou e B manteve 4 V. A busca comum recusou #61 sem mover o cursor. IDE isolada, 88 testes CPU em 0,251 s. Próxima ação é documentar a diferença em exemplo executável.
- [x] 1.9 Em 21/12/2026, guia docs/captura-continua.md reproduz gap e expired com capacidades 2 e 4. IDE isolada, 2 testes em 0,334 s. Próxima ação é verificar medições entre #70 e #71 nos dois sentidos após reimportação.
- [x] 1.9 Em 21/12/2026, medições #70–71 nos dois sentidos preservaram o cursor local 0 e deixaram a diferença vazia nos dois canais. Suíte isolada da IDE, 776 testes em 20,159 s, 38 ignorados, código 0. Próxima ação é verificar a representação SVG do cursor sobre a linha vazia após zoom e pan.
- [x] 1.9 Em 21/12/2026, após zoom e pan até #70, SVG dos dois canais mostrou um cursor tracejado, índice local #2 e — V. IDE isolada, 89 testes CPU em 0,216 s. Próxima ação é validar saída e retorno do cursor e leitura de #71.
- [x] 1.9 Em 21/12/2026, pan de ida ocultou o cursor e a volta restaurou ambos os SVGs integralmente. #71 mostrou 8 V em A e — V em B. IDE isolada, 89 testes CPU em 0,253 s. Próxima ação é demonstrar índices locais e originais no guia executável e validar a suíte.
- [x] 1.9 Em 21/12/2026, exemplo executável em docs/captura-continua.md confirmou #2 no SVG e 70,A,gap, no CSV. Suíte isolada da IDE, 777 testes em 18,948 s, 38 ignorados, código 0. Próxima ação é verificar coordenadas do traço SVG nas duas bordas após zoom e pan.
- [x] 1.9 Em 21/12/2026, análise XML confirmou traço único vertical de y=60 a 196 em x=20 para #70 e x=340 para #71 nos dois canais. IDE isolada, 89 testes CPU em 0,203 s. Próxima ação é validar o cursor no intervalo de uma única amostra vazia e a volta à escala anterior.
- [x] 1.9 Em 21/12/2026, zoom em #70 isolado manteve o traço em x=20 e — V nos dois canais. Zoom inverso restaurou ambos os SVGs. IDE isolada, 89 testes CPU em 0,213 s, código 0. Próxima ação é deslocar a janela unitária até #71 e conferir a troca de cursor e o retorno.
- [x] 1.9 Em 21/12/2026, janela unitária em #71 mostrou 8 V e — V em x=20. Pan até #70 ocultou o cursor e o retorno com zoom inverso restaurou os SVGs. IDE isolada, 89 testes CPU em 0,261 s, código 0. Próxima ação é documentar o zoom inverso nas duas bordas e validar a suíte.
- [x] 1.9 Em 21/12/2026, guia executável demonstrou a volta a [2, 4) pelas duas bordas. Suíte isolada da IDE, 777 testes em 19,640 s, 38 ignorados, código 0. Próxima ação é conferir o CSV visível nas janelas unitárias e após restaurar a escala.
- [x] 1.9 Em 21/12/2026, CSV visível com retenção desigual exportou 70,, e 71,8.0, separadamente e recuperou as duas linhas após zoom inverso. IDE isolada, 89 testes CPU em 0,197 s, código 0. Próxima ação é verificar o CSV ao deslocar a janela unitária para fora da retenção comum nos dois sentidos.
- [x] 1.9 Em 21/12/2026, fora da retenção comum, CSV trouxe apenas cabeçalho nos dois sentidos e recuperou cada linha no retorno. IDE isolada, 89 testes CPU em 0,201 s, código 0. Próxima ação é validar o recorte de intervalos unitários com novos lotes durante follow().
- [x] 1.9 Em 21/12/2026, test_unit_ranges_follow_new_batches confirmou que o CSV unitário descartou 70 e depois 71 durante follow(), mantendo 72 e 73. IDE isolada, 90 testes CPU em 0,226 s, código 0. Próxima ação é conferir contagens e lacunas nesses intervalos.
- [x] 1.9 Em 21/12/2026, estatísticas unitárias distinguiram linha expirada (0, 0) de lacuna retida (0, 1) nos dois canais. IDE isolada, 778 testes em 19,579 s, 38 ignorados, código 0. Próxima ação é testar zoom e pan após o último lote e retorno a follow().
- [x] 1.9 Em 21/12/2026, zoom isolou 72, pan isolou 73 e follow() restaurou ambas no CSV e nas estatísticas. IDE isolada, 90 testes CPU em 0,269 s, código 0. Próxima ação é validar o cursor na expiração parcial do lote.
- [x] 1.9 Em 21/12/2026, cursor 70 passou de gap/gap a expired/gap e a seleção de 73 recuperou 2 V e 3 V após follow(). IDE isolada, 778 testes em 20,616 s, 38 ignorados, código 0. Próxima ação é validar a medição entre 72 e 73 nos dois sentidos após follow().
- [x] 1.9 Em 21/12/2026, medição 72 ↔ 73 após follow() manteve cursor 3, delta vazio em A e −3/+3 V em B. IDE isolada, 778 testes em 19,974 s, 38 ignorados. Próxima ação é reimportar o CSV visível e comparar as medições.
- [x] 1.9 Em 21/12/2026, CSV visível reteve apenas 72 e 73 e reproduziu integralmente as duas medições. IDE isolada, 90 testes CPU em 0,219 s. Próxima ação é conferir a seleção de 73 no índice local 1 após reimportação e repetir zoom e pan.
- [x] 1.9 Em 21/12/2026, índice local 1 selecionou 73 na cópia. Zoom isolou 72 e pan isolou 73. Após follow(), CSV do cursor idêntico ao original. IDE isolada, 90 testes CPU em 0,200 s. Próxima ação é validar a suíte completa.
- [x] 1.9 Em 21/12/2026, suíte completa após reimportação e navegação CPU, 778 testes em 18,867 s, 38 ignorados, código 0 no executor isolado. Próxima ação é comparar estatísticas por canal antes e depois da reimportação com zoom ativo.
- [x] 1.9 Em 21/12/2026, estatísticas com índices e lacunas iguais na origem e na cópia sob zoom em 72 e pan até 73. IDE isolada, 90 testes CPU em 0,197 s. Próxima ação é verificar o agregado após follow().
- [x] 1.9 Em 21/12/2026, após follow(), A preservou média 2 e uma lacuna, B média 4,5 e extremos em 73 e 72. IDE isolada, 90 testes CPU em 0,207 s. Próxima ação é testar extremos empatados em lotes separados.
- [x] 1.9 Em 21/12/2026, extremos empatados em quatro lotes mantiveram o primeiro índice visível, inclusive no salto de 81 para 90 e no retorno. IDE isolada, 91 testes CPU em 0,268 s. Próxima ação é validar a suíte completa.
- [x] 1.9 Em 21/12/2026, suíte completa isolada com 779 testes em 19,003 s, 38 ignorados, código 0. Próxima ação é conferir o desempate após descarte parcial do primeiro lote por capacidade desigual.
- [x] 1.9 Em 21/12/2026, descarte parcial com capacidades 4 e 8 confirmou desempate comum em 81 e recorte após lacuna em 90. IDE isolada, 92 testes CPU em 0,266 s. Próxima ação é comparar B individual com zoom e pan compartilhados.
- [x] 1.9 Em 21/12/2026, zoom manteve 81–82, pan mostrou 90–91 e follow restaurou o intervalo comum. B sozinho manteve 80. IDE isolada, 92 testes CPU em 0,267 s. Próxima ação é validar a suíte completa.
- [x] 1.9 Em 21/12/2026, suíte completa isolada da IDE, 780 testes em 19,761 s, 38 ignorados, código 0. Próxima ação é verificar o CSV visível durante o pan após descarte parcial com empate.
- [x] 1.9 Em 21/12/2026, CSV visível com empate após descarte parcial exportou 81–82 no zoom e 90–91 no pan. IDE isolada, 92 testes CPU em 0,256 s. Próxima ação é conferir follow e reimportação com lacuna.
- [x] 1.9 Em 21/12/2026, follow exportou 81, 82, 90 e 91. Reimportação em lotes de dois com vista compartilhada preservou os primeiros extremos empatados. IDE isolada, 92 testes CPU em 0,264 s. Próxima ação é validar a suíte completa.
- [x] 1.9 Em 21/12/2026, suíte completa isolada da IDE, 780 testes em 18,792 s, 38 ignorados, código 0. Próxima ação é documentar o recorte comum do CSV e a preservação dos índices na reimportação.
- [x] 1.9 Em 21/12/2026, docs/api.md descreve o exemplo validado por test_tied_extrema_after_partial_batch_eviction. git diff --check em docs/api.md e ROTEIRO.md sem erros. Próxima ação é verificar a continuação do replay reimportado com novo descarte e empate.
- [x] 1.9 Em 21/12/2026, test_restored_replay_continues_with_ties confirmou descartes sucessivos, máximo passando de 81 a 91 e mínimo de 90 a 99. IDE isolada, 781 testes em 18,758 s, 38 ignorados, código 0. Próxima ação é navegar entre os dois pares restantes com zoom e pan CPU.
- [x] 1.9 Em 21/12/2026, zoom CPU isolou 91–92, pan avançou para 99–100 e voltou. follow() recuperou os quatro índices no CSV e os extremos de ambos os canais. IDE isolada, 93 testes CPU em 0,200 s, código 0. Próxima ação é documentar a continuação por lotes e validar a suíte completa.
- [x] 1.9 Em 21/12/2026, docs/api.md documenta as posições da vista após descarte e o desempate no recorte. Suíte completa isolada da IDE, 781 testes em 21,149 s, 38 ignorados, código 0. Próxima ação é validar a medição entre 92 e 99 após o descarte e comparar o CSV nos dois sentidos.
- [x] 1.9 Em 21/12/2026, medição CSV entre 92 e 99 após descarte retornou −5 V na ida e +5 V na volta em A e zero em B. IDE isolada, 93 testes CPU em 0,225 s, código 0. Próxima ação é validar a suíte completa com as novas asserções e conferir a seleção do cursor durante a chegada de outro lote com zoom ativo.
- [x] 1.9 Em 21/12/2026, suíte completa com medição bidirecional aprovada pela IDE isolada em 21,61 s, código 0. Próxima ação é testar o cursor em 99 com zoom e novos lotes.
- [x] 1.9 Em 21/12/2026, cursor local 5 manteve o índice 99 sob zoom após 101 e indicou expired nos dois canais após 102–103. IDE isolada, 93 testes CPU em 0,214 s. Próxima ação é validar follow e a nova seleção após descarte.
- [x] 1.9 Em 21/12/2026, follow recuperou 100–103 mantendo o cursor expirado. Recorte 102–103 confirmou extremos e cursor em 103 com 3 V e 4 V. IDE isolada, 93 testes CPU em 0,221 s. Próxima ação é validar a suíte completa.
- [x] 1.9 Em 21/12/2026, suíte completa isolada com novos lotes sob zoom, 781 testes em 20,393 s, 38 ignorados, código 0. Próxima ação é documentar o cursor expirado após follow.
- [x] 1.9 Em 21/12/2026, docs/api.md explica expired, posição local e follow com o caso 5 → 99 validado em test_restored_replay_continues_with_ties. git diff --check sem erros de espaços. Próxima ação é verificar histogramas no recorte 102–103 após descarte.
- [x] 1.9 Em 21/12/2026, histogramas comuns de 102–103 confirmaram A (1, 1) e B (2, 0) após descarte. IDE isolada, 93 testes CPU em 0,236 s. Próxima ação é exportar as classes da seleção em CSV.
- [x] 1.9 Em 21/12/2026, selection_histogram_csv exportou limites 0, 5 e 10 com frequências dos dois canais em 102–103. IDE isolada, 93 testes CPU em 0,271 s. Próxima ação é documentar lacunas e validar a suíte.
- [x] 1.9 Em 21/12/2026, docs/api.md inclui o CSV com lacuna. Suíte isolada com 781 testes em 19,739 s, 38 ignorados, código 0. Próxima ação é conferir os exemplos executáveis.
- [x] 1.9 Em 21/12/2026, dois testes de documentação passaram em 0,298 s na IDE isolada, incluindo frequências [1, 2] com lacuna. Próxima ação é verificar o CSV de histogramas com seleção comum vazia e máximo inclusivo.
- [x] 1.9 Em 21/12/2026, CSV sem interseção manteve duas classes zeradas. Ao ampliar [0, 3) para [0, 4), o máximo elevou a última frequência de 1 para 2. IDE isolada, 94 testes CPU em 0,269 s. Próxima ação é permitir gravação direta em fluxo de texto.
- [x] 1.9 Em 21/12/2026, write_selection_histogram_csv gravou duas séries de classes com cabeçalho único em StringIO nos quatro cenários. IDE isolada, 94 testes CPU em 0,269 s. Próxima ação é documentar o fluxo e validar a suíte.
- [x] 1.9 Em 21/12/2026, docs/api.md documenta a gravação direta e a seleção vazia. Suíte isolada da IDE, 782 testes em 19,001 s, 38 ignorados, código 0. Próxima ação é validar que classes inválidas e vistas incompatíveis deixam intacto o fluxo de destino.
- [x] 1.9 Em 21/12/2026, 95 testes CPU passaram na IDE isolada em 0,288 s. Classes 0, 81, True e canal com outra vista geraram ValueError sem escrever no destino. Próxima ação é comparar os CSVs de 1 e 80 classes após zoom e pan com descarte circular.
- [x] 1.9 Em 21/12/2026, CSV em memória e fluxo idênticos com 1 e 80 classes após zoom, pan e descarte, incluindo lacuna e máximo. IDE isolada, 96 testes CPU em 0,256 s. Próxima ação é conferir retenções diferentes.
- [x] 1.9 Em 21/12/2026, com capacidades 4 e 8, ambos os histogramas comuns acompanharam as 0, 2 e 0 linhas visíveis do replay durante o pan. IDE isolada, 96 testes CPU em 0,211 s. Próxima ação é validar a suíte completa.
- [x] 1.9 Em 21/12/2026, suíte completa isolada da IDE com 784 testes em 19,074 s, 38 ignorados, código 0. Próxima ação é verificar os limites numéricos das 80 classes em escalas negativas após pan.
- [x] 1.9 Em 21/12/2026, pan corrigido no teste de 82 para 62 após zoom com centro 41. Vista [82, 164) e 80 classes negativas conferidas em CSV. IDE isolada, 97 testes CPU em 0,212 s. Próxima ação é testar vizinhos representáveis dos cortes.
- [x] 1.9 Em 21/12/2026, 98 testes CPU passaram na IDE isolada em 0,276 s. Pan por 81 limites negativos conferiu cada corte e seus dois vizinhos float. Próxima ação é verificar escalas finitas cuja amplitude excede o máximo float.
- [x] 1.9 Em 21/12/2026, corrigido estouro da amplitude de −1e308 a 1e308 por interpolação ponderada. Após zoom e pan, contagens passaram de (5, 0, 0, 0) para (1, 1, 1, 2), com limites CSV finitos. IDE isolada, 99 testes CPU em 0,279 s. Próxima ação é validar a suíte completa.
- [x] 1.9 Em 21/12/2026, suíte completa na IDE isolada com 787 testes em 25,622 s, 38 ignorados, código 0. Próxima ação é verificar os cortes assimétricos de escalas extremas com 80 classes e descarte circular.
- [x] 1.9 Em 21/12/2026, 80 cortes CSV conferidos com referência racional após descarte circular, zoom e pan de −1,2e308 a 8e307. Corrigido arredondamento intermediário com Fraction apenas em caso de estouro. IDE isolada, 100 testes CPU em 0,224 s. Próxima ação é revalidar a suíte.
- [x] 1.9 Em 21/12/2026, suíte isolada da IDE com 788 testes em 25,406 s, 38 ignorados, código 0. Próxima ação é validar a classificação de amostras exatamente nos cortes assimétricos durante pan de canais com retenções distintas.
- [x] 1.9 Em 21/12/2026, 101 testes CPU na IDE isolada em 0,289 s. Zoom e pan conferiram os 81 limites assimétricos em sentidos opostos e a exclusão do índice 152 com capacidades 128 e 256. Próxima ação é verificar perda de precisão no corte zero com amplitude finita.
- [x] 1.9 Em 21/12/2026, corrigido corte zero em escalas que cruzam a origem com interpolação racional. Após zoom e pan de −7 a 18 com 25 classes, zero e vizinhos passaram de (3, 0) para (1, 2). IDE isolada, 790 testes em 25,786 s, 38 ignorados, código 0. Próxima ação é verificar o custo dos cortes repetidos na exportação CSV.
- [x] 1.9 Em 21/12/2026, write_csv passou de duas chamadas de _cuts para uma por exportação, compartilhando os limites com a contagem. IDE isolada, 790 testes em 25,029 s, 38 ignorados, código 0. Próxima ação é medir custo de redesenho de histogramas com escala fixa cruzando zero e 80 classes.
- [x] 1.9 Em 21/12/2026, IDE isolada, mediana de 112,06 ms em cinco séries de 1000 chamadas draw com saída simulada, 2 leituras retidas de 104, escala −7 a 18 e 80 classes. Próxima ação é reutilizar cortes por escala e repetir a medição.
- [x] 1.9 Em 21/12/2026, cache LRU de 64 escalas por limites e classes, sem guardar contagens. IDE isolada, 103 testes CPU em 0,218 s. Signal com 104 leituras confirmadas, mesma escala e saída simulada, mediana de cinco séries de mil desenhos de 131,10 ms sem cache para 25,81 ms com cache. Próxima ação é validar a suíte completa.
- [x] 1.9 Em 21/12/2026, suíte isolada da IDE com 791 testes em 25,981 s, 38 ignorados, código 0. Próxima ação é validar a expulsão de escalas após 64 entradas e a estabilidade do CSV.
- [x] 1.9 Em 21/12/2026, ensaio isolado com 66 escalas e 80 classes, 64 entradas retidas, novo cálculo da primeira escala e CSV idêntico para −7, 0 e 18. Próxima ação é comparar o CSV da seleção após pan com histórico circular e cache renovado.
- [x] 1.9 Em 21/12/2026, 104 testes CPU passaram na IDE isolada em 0,272 s. Após zoom, pan e descarte circular, o CSV de 80 classes permaneceu idêntico após 64 outras escalas, com zero na classe de índice 22 e máximo na 79. Próxima ação é verificar pan reverso após novo descarte com escala reutilizada.
- [x] 1.9 Em 21/12/2026, após segundo descarte, pan reverso e retorno produziram 1, 0 e 3 leituras no CSV. IDE isolada, 104 testes CPU em 0,245 s. Próxima ação é conferir cortes positivos inteiros em 80 classes.
- [x] 1.9 Em 21/12/2026, regressão reproduzida após pan de 80 leituras entre 1 e 801. A classe de índice 10 recebia duas leituras. Cálculo racional com arredondamento apenas no corte final restaurou uma por classe. IDE isolada, 793 testes em 27,006 s, 38 ignorados, código 0. Próxima ação é medir o custo de escalas variáveis sem acertos no cache.
- [x] 1.9 Em 21/12/2026, IDE isolada, mediana de 106,45 ms por mil escalas de 80 classes em cinco séries, mínimo 1 e máximos de 801 a 1800. Cache com 5000 faltas, zero acertos e 64 entradas. Próxima ação é comparar interpolação por numeradores inteiros com a referência racional para limites inteiros.
- [x] 1.9 Em 21/12/2026, interpolação inteira igual à referência Fraction em 320 combinações de escalas e classes, inclusive ±10³⁰⁸. Mesma medição caiu de 106,45 para 5,87 ms por mil escalas inteiras. IDE isolada, 793 testes em 27,401 s, 38 ignorados, código 0. Próxima ação é medir escalas de ponto flutuante variáveis e validar os vizinhos dos cortes no CSV.
- [x] 1.9 Em 21/12/2026, IDE isolada, mediana de 163,85 ms em cinco séries de mil escalas de 0,1 até i + 0,3 para i de 801 a 1800, 80 classes e 5000 faltas. Próxima ação é validar vizinhos no CSV e comparar denominador comum.
- [x] 1.9 Em 21/12/2026, 106 testes CPU na IDE isolada em 0,238 s. CSV após zoom e pan igual à referência racional nos 79 cortes internos e vizinhos de três escalas fracionárias. Próxima ação é otimizar o cálculo e repetir a medição.
- [x] 1.9 Em 21/12/2026, denominador comum binário reduziu a mediana de 163,85 para 12,67 ms por mil escalas, sem acertos no cache. IDE isolada, 794 testes em 27,046 s, 38 ignorados, código 0. Próxima ação é comparar escalas mistas e subnormais com Fraction.
- [x] 1.9 Em 21/12/2026, 400 combinações de 1 a 80 classes iguais a Fraction na IDE isolada, incluindo limites mistos, 5e−324 e ±1e308. Próxima ação é verificar a inclusão do mínimo quando cortes subnormais coincidem no CSV da seleção.
- [x] 1.9 Em 21/12/2026, IDE isolada, após zoom e pan entre 0 e 5e−324, CSV preservou ambas as amostras nos índices 40 e 79, respeitando intervalos semiabertos e máximo inclusivo. Próxima ação é conferir a reprodução dos mesmos limites após salvar e reabrir a sessão.
- [x] 1.9 Em 21/12/2026, 212 testes de reprodução passaram na IDE isolada em 0,960 s. Sessão CSV reaberta em lotes unitários com escala 0 a 5e−324 reaplicada e zoom e pan em [1, 3) preservou o CSV e as contagens nas classes 40 e 79. Próxima ação é validar dois canais com lacuna e descarte circular.
- [x] 1.9 Em 21/12/2026, 213 testes de reprodução passaram em 0,919 s na IDE isolada. Corrigida capacidade do teste para 8. Com capacidades 8 e 4, índices 100 a 105 e pan para [2, 5), a lacuna reduziu apenas o segundo canal de três para duas leituras. Próxima ação é conferir a reexportação do trecho comum e a suíte completa.
- [x] 1.9 Em 21/12/2026, reexportação comum idêntica ao CSV original dos índices 102 a 105, incluindo lacuna. Suíte completa na IDE isolada, 796 testes em 27,530 s, 38 ignorados, código 0. Próxima ação é verificar o pan para fora do intervalo comum após descarte e o retorno à seleção anterior.
- [x] 1.9 Em 21/12/2026, pan de [2, 4) para [0, 2) manteve duas leituras locais e zerou a contagem comum. Retorno restaurou o CSV integral. IDE isolada, 213 testes em 0,916 s. Próxima ação é testar o retorno após novas amostras deslocarem o início comum.
- [x] 1.9 Em 21/12/2026, retorno do pan a [2, 4) após avanço do início comum para 3. Uma leitura máxima em A, lacuna em B e duas leituras locais em A. IDE isolada, 214 testes de reprodução em 0,939 s sem falhas. Próxima ação é conferir a exportação após descarte total da seleção.
- [x] 1.9 Em 21/12/2026, descarte total em B zerou as duas classes comuns no fluxo CSV sem cabeçalho e preservou o CSV local de A. IDE isolada, 215 testes de reprodução em 0,903 s sem falhas. Próxima ação é reduzir o custo da leitura do anel nos histogramas.
- [x] 1.9 Em 21/12/2026, leitura direta do anel por memoryview em uma ou duas partes, com fallback para subclasses. Contagens e CSV iguais à leitura por sample nos 36 intervalos não vazios de oito posições. IDE isolada, 799 testes em 25,303 s, 38 ignorados, zero falhas. Com 65.536 amostras retidas de 72.000 (0, 1, lacuna, 4), escala 0 a 4 e 40 classes, melhor média de cinco séries de cinco chamadas caiu de 15,53 para 6,36 ms. Próxima ação é verificar o caminho de subclasses com sample personalizado e a exportação em fluxo após a volta do anel.
- [x] 1.9 Em 21/12/2026, após a volta do anel, contagem e fluxo CSV sem cabeçalho deram (2, 2) na classe base e (1, 1) na subclasse que filtra índices ímpares em sample. IDE isolada, 217 testes de reprodução em 0,931 s sem falhas. Próxima ação é comparar os histogramas de canais com capacidades distintas em séries extensas e seleção parcial após várias voltas.
- [x] 1.9 Em 21/12/2026, 40 mil amostras por canal, capacidades 4096 e 1024. Em [38000, 39900), A local (475, 950), A comum (231, 462) e B comum (462, 231). IDE isolada, 218 testes em 0,984 s sem falhas. Próxima ação é verificar o CSV comum após avanço assíncrono de B.
- [x] 1.9 Em 21/12/2026, 512 novas leituras em B preservaram o CSV local de A. CSV comum igual ao recorte [39488, 39900), com (103, 206). IDE isolada, 801 testes em 25,637 s, 38 ignorados, zero falhas. Próxima ação é testar o fim comum com B adiantado.
- [x] 1.9 Em 21/12/2026, fim comum em 40000 limitou B a (256, 128). Zoom e pan para [40000, 40512) preservaram 512 máximos locais e zeraram a contagem comum. IDE isolada, 218 testes em 0,944 s sem falhas. Próxima ação é conferir a recuperação parcial quando A alcançar metade da janela.
- [x] 1.9 Em 21/12/2026, A avançou em dois lotes de 256 com lacunas alternadas. B recuperou 256 e 512 máximos comuns, A contou 128 e 256 mínimos e o CSV comum de B voltou a coincidir com o local. IDE isolada, 218 testes em 0,981 s sem falhas. Próxima ação é comparar a exportação em fluxo de três canais com retenções distintas.
- [x] 1.9 Em 21/12/2026, CSV em fluxo dos três canais com capacidades 32, 16 e 8 coincidiu com o recorte [56, 60). IDE isolada, 219 testes em 1,023 s sem falhas. Próxima ação é concatenar os histogramas com um único cabeçalho e verificar o descarte do intervalo comum.
- [x] 1.9 Em 21/12/2026, após C descartar [24, 32), B e C gravaram classes zeradas sem duplicar o cabeçalho ou mover a seleção. IDE isolada, 803 testes em 25,356 s, 38 ignorados, zero falhas. Próxima ação é testar a recuperação no mesmo fluxo.
- [x] 1.9 Em 21/12/2026, C recuperou 3 e 6 máximos no mesmo fluxo de 11 linhas, inclusive com lacunas em B. IDE isolada, 220 testes de reprodução em 0,927 s sem falhas. Próxima ação é validar a troca do canal limitante durante pan com três canais.
- [x] 1.9 Em 21/12/2026, test_pan_switches_limiting_channel confirmou os recortes [28,32), [30,34), [33,36) e [33,34) por contagens durante pan e retorno. IDE isolada, 221 testes em 0,970 s sem falhas. Próxima ação é expor e validar os limites comuns exatos.
- [x] 1.9 Em 21/12/2026, LivePlot.selection_bounds documentado e validado nos quatro recortes e no retorno sem sobreposição. IDE isolada, 804 testes em 25,470 s, 38 ignorados, código 0. Próxima ação é distinguir lacunas de ausência de sobreposição e conferir vistas incompatíveis.
- [x] 1.9 Em 21/12/2026, Seis lacunas comuns mantiveram [4,10) com histograma zerado. Descarte retornou None e vista incompatível gerou ValueError. IDE isolada, 222 testes em 0,953 s sem falhas. Próxima ação é comparar os limites com os índices da tabela CSV após restaurar uma sessão.
- [x] 1.9 Em 21/12/2026, sessão restaurada em lotes de três, zoom e pan confirmaram [8,13) na tabela com lacuna em 9. IDE isolada, 223 testes em 0,961 s sem falhas. Próxima ação é conferir origem zero e deslocamento.
- [x] 1.9 Em 21/12/2026, origem zero e deslocamento +100 produziram índices 0 a 4 e 108 a 112 sem alterar valores ou limites. IDE isolada, 223 testes em 0,972 s sem falhas. Próxima ação é unificar a interseção de intervalos da tabela e da seleção.
- [x] 1.9 Em 21/12/2026, seleção e CSV passaram a calcular a interseção em uma passagem sem lista intermediária. IDE isolada, 806 testes em 25,851 s, 38 ignorados, código 0. Próxima ação é validar descarte integral após restauração.
- [x] 1.9 Em 21/12/2026, cinco novas leituras em B eliminaram a seleção comum, preservaram [5,13) em A e deixaram só o cabeçalho. require_start rejeitou a retomada sem escrever. IDE isolada, 223 testes em 0,962 s sem falhas. Próxima ação é verificar retomada incremental no mesmo fluxo após pan para dados novos.
- [x] 1.9 Em 21/12/2026, pan de três posições retomou [13,16) no mesmo CSV com uma lacuna e cabeçalho único. IDE isolada, 223 testes em 0,975 s sem falhas. Próxima ação é conferir retomada sem dados e avanço do canal atrasado.
- [x] 1.9 Em 21/12/2026, retomada vazia preservou o fluxo e cinco leituras em A completaram [16,21). CSV incremental idêntico ao integral. IDE isolada, 223 testes em 0,970 s sem falhas. Próxima ação é validar rejeição de pan fracionário sem alterar a vista.
- [x] 1.9 Em 21/12/2026, pan exige int como select e rejeita inclusive booleanos sem mover o zoom ou alterar o CSV. IDE isolada, 807 testes em 28,464 s, 38 ignorados, zero falhas. Próxima ação é verificar escala booleana e centro não finito no zoom CPU.
- [x] 1.9 Em 21/12/2026, zoom rejeita escala e centro booleanos ou textuais e centro infinito ou NaN com ValueError sem alterar [3,11). IDE isolada, 808 testes em 27,984 s, 38 ignorados, zero falhas. Próxima ação é documentar os tipos aceitos e conferir zoom com centro racional após pan negativo.
- [x] 1.9 Em 21/12/2026, tipos de zoom e pan documentados. Pan de −5 com escala 3/2 e centro relativo 5/2 confirmou arredondamento par nas bases 0 e ±2⁵⁴. IDE isolada, 226 testes em 0,989 s. Próxima ação é reduzir o custo do zoom inteiro centrado e comparar com a fórmula racional.
- [x] 1.9 Em 21/12/2026, zoom inteiro pelo ponto médio calcula diretamente as duas frações finais. 425 combinações coincidiram com a escala racional. IDE isolada, 227 testes em 1,036 s. Próxima ação é incluir centros inteiros e verificar a retenção da última amostra.
- [x] 1.9 Em 21/12/2026, zoom com centro inteiro usa a fração final diretamente e preserva a última amostra após pan de −3 nas três bases testadas. Suíte completa na IDE isolada, 811 testes em 28,071 s, 38 ignorados, código 0. Próxima ação é medir o custo das duas rotas de zoom com e sem centro.
- [x] 1.9 Em 21/12/2026, IDE isolada, melhor média de cinco séries de 10 mil select(0,1000) + zoom. Escala 2 inteira e Fraction(2) levaram respectivamente 1,48 e 4,37 µs pelo ponto médio, 1,66 e 5,39 µs no centro 999. Próxima ação é verificar centros fora da seleção e notificações da vista compartilhada.
- [x] 1.9 Em 21/12/2026, centros externos −4 e 10 com pan intermediário emitiram exatamente [0,4), [−2,2) e [4,6). Nenhum evento após desconexão. IDE isolada, 229 testes em 1,022 s. Próxima ação é validar medições sincronizadas após zoom externo com retenção desigual.
- [x] 1.9 Em 21/12/2026, zoom externo em [0,4) manteve cursor 3, início expirado no canal curto e delta −3 no longo. IDE isolada, 107 testes em 0,279 s, código 0. Próxima ação é verificar CSV invertido após pan e segundo zoom externo.
- [x] 1.9 Em 21/12/2026, pan −2 e zoom no centro 10 produziram [4,6), cursor 3 e deltas −1 e +1 no CSV de 5 para 4. IDE isolada, 813 testes em 26,742 s, 38 ignorados, código 0. Próxima ação é validar expiração durante a seleção fixa com lacuna no canal longo.
- [x] 1.9 Em 21/12/2026, após três entradas, a medição em [4,6) distinguiu expiração e lacuna, sem delta residual. IDE isolada, 108 testes em 0,250 s. Próxima ação é integrar o caso à validação completa.
- [x] 1.9 Em 21/12/2026, suíte completa com os dois novos testes CPU na IDE isolada, 814 testes em 28,688 s, 38 ignorados, código 0. Próxima ação é validar a retomada de follow após expiração com canais de comprimentos diferentes.
- [x] 1.9 Em 21/12/2026, follow preservou o cursor 4 e recuperou [5,9) e [0,8), com CSV comum [5,8). IDE isolada, 109 testes CPU em 0,319 s, código 0. Próxima ação é validar a atualização do intervalo comum quando o canal atrasado recebe uma lacuna.
- [x] 1.9 Em 21/12/2026, a lacuna no índice 8 ampliou o CSV comum para [5,9), com campo vazio e delta ausente apenas em B. IDE isolada, 109 testes CPU em 0,274 s, código 0. Próxima ação é integrar à suíte completa.
- [x] 1.9 Em 21/12/2026, suíte completa isolada da IDE com retomada de follow, 815 testes em 28,110 s, 38 ignorados, código 0. Próxima ação é verificar nova seleção e pan após follow com a lacuna na borda esquerda.
- [x] 1.9 Em 21/12/2026, nova seleção com zoom e pan após follow manteve [8,10), exportou a lacuna 8 e o valor 9 e excluiu 10. IDE isolada, 109 testes CPU em 0,280 s, código 0. Próxima ação é comparar os extremos da seleção com o CSV após o pan.
- [x] 1.9 Em 21/12/2026, corrigida a importação de csv no teste, os índices dos extremos coincidiram com as linhas numéricas dos dois canais. IDE isolada, 109 testes CPU em 0,294 s, código 0. Próxima ação é validar a integração completa após o pan.
- [x] 1.9 Em 21/12/2026, integração de follow, zoom, pan e extremos aprovada na IDE isolada, 815 testes em 27,320 s, 38 ignorados, código 0. Próxima ação é validar o histograma comum após deslocar a vista para uma faixa só com lacunas.
- [x] 1.9 Em 21/12/2026, após corrigir a capacidade do teste para 8, zoom e pan por duas lacunas zeraram os histogramas comuns e o retorno restaurou as contagens. IDE isolada, 110 testes CPU em 0,254 s, código 0. Próxima ação é comparar o CSV em fluxo durante pan parcial.
- [x] 1.9 Em 21/12/2026, o CSV sem cabeçalho preservou as classes de 0 a 5 e de 5 a 10 com uma amostra por canal no pan parcial e zero nas lacunas. IDE isolada, 110 testes CPU em 0,293 s, código 0. Próxima ação é integrar à suíte completa.
- [x] 1.9 Em 21/12/2026, integração do histograma e CSV após zoom e pan aprovada na IDE isolada, 816 testes em 26,756 s, 38 ignorados, código 0. Próxima ação é verificar a retenção comum após sobrescrita apenas no canal de menor capacidade.
- [x] 1.9 Em 21/12/2026, CSV e histograma após zoom e pan acompanharam oito posições do anel menor até perder a interseção. IDE isolada, 230 testes em 1,004 s, código 0. Próxima ação é validar recuperação bilateral após novos dados e pan.
- [x] 1.9 Em 21/12/2026, Após pan e chegada de três amostras, o CSV de ambos os canais recuperou os índices 8 a 10 e preservou a lacuna local em 9. IDE isolada, 230 testes em 1,028 s, código 0. Próxima ação é integrar à suíte completa.
- [x] 1.9 Em 21/12/2026, Integração da retenção assimétrica e recuperação após pan aprovada na IDE isolada, 817 testes em 27,028 s, 38 ignorados, código 0. Próxima ação é verificar os índices dos extremos por canal após recuperação com lacuna local.
- [x] 1.9 Em 21/12/2026, Extremos recuperados nos índices absolutos 8 e 10, médias 3 e 9 com duas e três amostras respectivamente. IDE isolada, 230 testes em 1,047 s, código 0. Próxima ação é validar persistência dessa vista em sessão exportada e reaberta.
- [x] 1.9 Em 21/12/2026, selection_session_csv preservou 8 a 10 e lacuna em A ao reabrir e reexportar com origem 8. IDE isolada, 231 testes em 1,058 s, sem falhas. Próxima ação é validar vista vazia e gravação em fluxo.
- [x] 1.9 Em 21/12/2026, vista sem amostras exportou só os cabeçalhos nos dois canais e write_session enviou cada linha ao fluxo conforme leu a amostra, inclusive a lacuna. Dois testes direcionados e executor IDE, 820 testes em 45,63 s, 38 ignorados, código 0. O primeiro cenário foi corrigido para usar uma fonte vazia e respeitar CRLF. Próxima ação: verificar se falha de wl-copy preserva o clipboard interno.
- [x] 1.7 Em 21/12/2026, falha simulada de wl-copy e ausência de wl-paste mantiveram o clipboard Unicode interno utilizável. Teste direcionado aprovado; executor IDE, 821 testes em 51,56 s, 38 ignorados, código 0. A contagem supera a meta de 550; dead keys e apresentação Wayland seguem condicionadas ao Linux real. Próxima ação executável: testar pesos da grade responsiva larga e estreita.
- [x] 1.8 Em 21/12/2026, a grade empilha abaixo do limiar de 332 px e distribui o espaço extra em proporção 1:2 na largura de 500 px, preservando 12 px de intervalo. Dois testes direcionados e executor IDE, 823 testes em 49,12 s, 38 ignorados, código 0. Próxima ação: verificar propriedade enabled reativa e override por sessão em nativo e Web.
- [x] 1.8 Em 21/12/2026, enabled(state) atualizou a ação nos renderizadores nativo e Web após mudança de estado; set_enabled(false) prevaleceu e set_enabled(None) restaurou a regra reativa. Teste direcionado aprovado; executor IDE, 824 testes em 46,25 s, 38 ignorados, código 0. Próxima ação: verificar se textos calculados da barra de estado acompanham mudanças na sessão.
- [x] 1.8 Em 21/12/2026, Bar calculada a partir do estado mudou de AGUARDANDO para PRONTO após refresh, refletida no SVG nativo em memória e no HTML. Dois testes direcionados e executor IDE, 825 testes em 42,99 s, 38 ignorados, código 0. Próxima ação: conferir papel status e escape do conteúdo dinâmico no Web.
- [x] 1.8 Em 21/12/2026, a barra Web expôs role=status e escapou texto dinâmico com marcação HTML. Três testes direcionados e executor IDE, 826 testes em 32,74 s, 38 ignorados, código 0. Próxima ação: conferir ida e volta de dados IEEE 754 na sessão CSV.
- [x] 1.9 Em 21/12/2026, dois canais exportados com origem 40 e reproduzidos em lotes preservaram -0.0, 5e-324 e 1.2345678901234567. Três testes direcionados e executor IDE, 827 testes em 49,57 s, 38 ignorados, código 0. Próxima ação: testar extensão de vetor NumPy float64 como integração opcional sem dependência obrigatória.
- [x] 1.9 Em 21/12/2026, o teste de `array('d')` deixou de depender do NumPy que não usa e passou sempre; a verificação real de `numpy.ndarray` foi ignorada porque NumPy não está instalado na `.venv`. Executor IDE, 828 testes em 48,79 s, 38 ignorados, código 0. A interoperabilidade NumPy permanece sem evidência neste ambiente. Próxima ação: verificar troca de tema em memória no nativo e no Web.
- [x] 1.8 Em 21/12/2026, alternar `Session.theme` de LIGHT para DARK e atualizar o desenho substituiu a cor de fundo no SVG nativo e no HTML. Quatro testes direcionados; executor IDE, 829 testes em 39,94 s, 38 ignorados, código 0. Próxima ação: validar recolhimento e navegação por teclado da TreeView.
- [x] 1.8 Em 21/12/2026, TreeView recolheu e expandiu o ramo A por Left/Right; Up/Down percorreu apenas A e D enquanto os descendentes estavam recolhidos. Teste direcionado e executor IDE, 830 testes em 45,83 s, 38 ignorados, código 0. Próxima ação: atualizar as métricas CPU em DIB para pan e zoom mantendo a inspeção em janela pendente.
- [x] 1.7 Em 21/12/2026, três passagens DIB GDI de 960×630 e 150 quadros: pan 162,6/166,6/119,4 FPS, p95 7,215/8,380/13,031 ms; zoom 106,7/122,7/115,1 FPS, p95 18,061/14,375/14,736 ms. Mediana do p95: 8,380 ms pan e 14,736 ms zoom; uma passagem de zoom excedeu 16,67 ms, duas ficaram abaixo. Sem alteração de código. Próxima ação: verificar o recolhimento do ramo TreeView por ponteiro em memória.
- [x] 1.8 Em 21/12/2026, clique no indicador da TreeView recolheu e expandiu A sem depender de janela externa. Dois testes direcionados e executor IDE, 831 testes em 44,33 s, 38 ignorados, código 0. Próxima ação: conferir anúncio acessível do estado expandido/recolhido.
- [x] 1.8 Em 21/12/2026, o leitor anunciou “Destino, A, expandido/recolhido” após as teclas Left/Right; teste direcionado e executor IDE, 831 testes em 48,62 s, 38 ignorados, código 0. Próxima ação: documentar exportação de sessão em fluxo e o cabeçalho único.
- [x] 1.9 Em 21/12/2026, `docs/api.md` descreve write_session em fluxo, faixa local, cabeçalho em intervalo vazio e retomada sem cabeçalho. `test_capture_docs` e `test_plot_session_stream`: cinco testes aprovados em 0,36 s pelo executor IDE. Próxima ação viável: separar uma entrega portátil de editor de propriedades e manter abertas as validações de janela, Linux físico e NumPy indisponível.
- [x] 1.9 Gráficos científicos, calor, superfícies 3D, histogramas, séries <!-- roteiro:1.9-graficos -->
  extensas, cursores sincronizados, medições, NumPy, Pandas e SciPy opcionais,
  dados incrementais, PNG, SVG, PDF, CSV e reprodução de sessões.
  Em 23/12/2026, `plot_export.render_png` e `render_pdf` exportaram o
  mesmo quadro usado pelo SVG. O RGB do PDF de uma página coincidiu com
  o PNG, inclusive após novos lotes, com lacunas, cursor, mapa 64×64,
  histograma e superfície 3D. Executor isolado da IDE, 7 testes aprovados
  em 0,441 s (`test_plot_export` e `test_optional_imports`), código 0.
  Em 23/12/2026, os 20 testes científicos e de exportação passaram com
  NumPy 2.5.5, Pandas 3.1.2 e SciPy 1.18.1 em diretório isolado. Cobertura
  de FFT, lacunas, retenção circular, séries anuláveis e execução sem extras.
- [x] 2.0 Nova arquitetura e migração documentada. <!-- roteiro:2.0-arquitetura -->
  - 23/12/2026 (3/3) — Leitura incremental de CSV separada de `LivePlot` em
    `table_data`. Conversão optativa CSV 1.x ↔ JSON `pymtiger.table` v2
    documentada em `docs/migracao-2.0.md`. Sete testes em `test_table_migration.py`
    cobrem ida e volta, lacunas, precisão, entradas inválidas e proteção da origem.
    Suíte isolada da IDE em execução única, 1.075 testes em 83,536 s, 43
    ignorados, sem falhas.
  - 23/12/2026 — 16 testes de migração aprovados. A conversão de cena
    1.x para `pymtiger.project` v2 e de volta preservou hierarquia, física
    e recursos compartilhados. Contrato e limites em `docs/migracao-2.0.md`.
- [x] 2.1 Designer visual. <!-- roteiro:2.1-designer -->
  - 22/12/2026 (1/3) — `LayoutDesigner.drag_preview` destaca em memória a origem,
    o destino válido e a borda de acoplamento. Três testes novos verificam os
    quatro lados, alvos inválidos e preservação de `redo`. Suíte isolada da IDE
    com 1.024 testes em 34,159 s, 42 ignorados e código 0.
  - 22/12/2026 (2/3) — `LayoutDesigner.editor` atualiza a prévia ao mover o
    ponteiro, confirma uma única edição na soltura válida e preserva `redo`
    ao cancelar. Cinco testes em memória cobrem eventos SDL, acoplamento,
    cancelamento, alvos inválidos e rolagem. Suíte isolada da IDE com 1.029
    testes em 24,065 s, 42 ignorados e código 0.
  - 22/12/2026 (3/3) — As setas trocam a borda durante o arraste na mesma
    janela e atualizam a prévia com o ponteiro parado. Backspace volta à
    reordenação de irmãos. Cada gesto começa com o `side` original. Quatro
    testes novos cobrem as quatro bordas via SDL, cancelamento, histórico
    e acoplamento em janela Win32 oculta. Suíte isolada da IDE com 1.033
    testes em 39,852 s, 42 ignorados e código 0.
- [x] 2.2 Automação industrial. <!-- roteiro:2.2-automacao -->
  - 23/12/2026 — LT01 simulado por Modbus TCP com histórico SQLite e
    exportação CSV em ordem cronológica. Testes cobrem lacuna, recuperação,
    rearme, destino existente, banco incompatível e horário duplicado.
  - 22/12/2026 (1/3) — `FillController` e `exemplos/automacao/exemplo_automacao.py` simulam a bomba B01. Liga a 30%, desliga a 80% e exige rearme após alarme, perda de sinal ou leitura fora da escala.
  - Seis testes em `tests/test_automacao.py` cobrem o ciclo, as falhas e o painel SVG. Suíte isolada da IDE em 42,90 s, com 1.039 testes, 42 ignorados e nenhuma falha.
  - Validação limitada à simulação. Próximo passo — alimentar o controlador por Modbus TCP local simulado e verificar o bloqueio e o rearme na reconexão.
  - 22/12/2026 (2/3) — `python -m exemplos.automacao.exemplo_automacao --modbus` lê o LT01 por Modbus TCP local simulado (função 04, endereço 0). A queda bloqueia a B01 no primeiro ciclo com erro. A reconexão a 30% mantém a bomba desligada até o rearme manual.
  - Dois novos testes em `tests/test_automacao.py` verificam também a recusa do rearme sem sinal ou com alarme. Suíte isolada da IDE em 70,19 s, com 1.041 testes, 42 ignorados e nenhuma falha.
  - Próximo passo — simular uma resposta Modbus atrasada além do tempo limite e confirmar que a B01 permanece bloqueada até nova leitura válida e rearme.
  - 22/12/2026 (3/3) — Em `python -m exemplos.automacao.exemplo_automacao --modbus`, “Atrasar resposta” faz o LT01 responder após o dobro do prazo. Em `tests/test_automacao.py`, dois atrasos de 400 ms com limite de 200 ms geraram dois `TimeoutError`. A B01 desligou no primeiro, recusou o rearme sem sinal e só religou após nova leitura de 30% e rearme manual.
  - Suíte isolada da IDE em 68,15 s, com 1.042 testes, 42 ignorados e nenhuma falha. Validação limitada ao Modbus TCP local simulado.
  - Próximo passo — simular uma resposta de exceção Modbus do LT01 e verificar o bloqueio da B01 até leitura válida e rearme.
  - 23/12/2026 (1/3) — Em `python -m exemplos.automacao.exemplo_automacao --modbus`, “Exceção Modbus” faz o LT01 responder com função `0x84` e código `0x04`. Em `tests/test_automacao.py`, duas exceções na mesma sessão TCP bloquearam a B01 desde a primeira resposta. O rearme foi recusado até nova leitura de 30%. Só o rearme manual religou a bomba.
  - Suíte isolada da IDE em 69,63 s, com 1.076 testes, 43 ignorados e nenhuma falha. Validação limitada ao Modbus TCP local simulado.
  - Próximo passo — simular uma resposta do LT01 com identificador de transação incorreto e verificar se a B01 permanece bloqueada até leitura válida e rearme.
  - 23/12/2026 (2/3) — Em `python -m exemplos.automacao.exemplo_automacao --modbus`, “ID de transação incorreto” faz o LT01 responder com o ID anterior. Em `tests/test_automacao.py`, o cliente rejeitou os IDs 1 e 0 nos pedidos 2 e 1. A B01 parou na primeira falha e recusou o rearme sem dados. Após a reconexão a 30%, só religou com rearme manual.
  - Suíte isolada da IDE em 74,51 s, com 1.077 testes, 43 ignorados e nenhuma falha. Validação limitada ao Modbus TCP local simulado.
  - Próximo passo — simular uma resposta do LT01 com identificador de unidade incorreto e verificar o bloqueio da B01 até leitura válida e rearme.
  - 23/12/2026 (3/3) — Em `python -m exemplos.automacao.exemplo_automacao --modbus`, “ID de unidade incorreto” faz o LT01 responder como unidade 2 a pedidos da unidade 1. Em `tests/test_automacao.py`, o cliente rejeitou as leituras de 40% e 35%. A B01 parou na primeira falha, recusou o rearme sem dados e só religou com rearme manual após leitura válida de 30%.
  - Suíte isolada da IDE em 74,33 s, com 1.078 testes, 43 ignorados e nenhuma falha. Validação limitada ao Modbus TCP local simulado.
  - 23/12/2026 — 13 testes de automação aprovados. No simulador TCP, a B01
    bloqueou na primeira resposta 03 ao pedido 04 e recusou o rearme após
    a segunda. Só religou após leitura válida de 30% e rearme manual.
  - Aceite (2026-12-23T12:36:35-03:00, 1111 aprovados, 12 ignorados) — Aceite de software autorizado pelo responsável pelo projeto. A bancada virtual da B01 confirmou o bloqueio e o rearme manual em 3.600 ciclos e 6.561 sequências de eventos, com cobertura da expiração do sinal e da comunicação Modbus TCP simulada.
- [x] 2.3 Plataforma web. <!-- roteiro:2.3-web -->
  - 23/12/2026 — Em `tests/test_web_keyboard.py`, Playwright com
    `PYMTIGER_TEST_BROWSER=msedge` confirmou a ordem de Tab e Enter em
    `/painel/` no Edge sem janela. Após dois avanços e dois retornos,
    `#mt-range` recebeu foco dentro da área visível com contorno sólido
    de 2 px em cada página. O teste usa um perfil temporário e HTTP local.
  - 22/12/2026 (1/3) — O WSGI preserva o prefixo de `SCRIPT_NAME` nos retornos de navegação, paginação (`#mt-range`), entrada e saída. GET sem barra final redireciona antes de abrir a sessão.
  - Três testes em `tests/test_web_mount.py` cobrem prefixo acentuado, sessão e contas simuladas. Suíte isolada da IDE em 43,58 s, 1.045 testes, 42 ignorados, código 0.
  - 22/12/2026 (2/3) — Adicionado contorno em `#mt-range:focus` e teste de avanço e retorno em `tests/test_web_mount.py`. Por HTTP local, as linhas 1–2 → 3–4 → 5 → 3–4 → 1–2 mantiveram a sessão. Os quatro POSTs retornaram 303 para `/painel/#mt-range` e Resumo voltou a `/painel/`.
  - Suíte isolada da IDE em 70,13 s, 1.046 testes, 42 ignorados, código 0.
  - Bloqueio — sem permissão para controlar Chrome ou Edge. Próximo passo — confirmar no navegador o foco visível em `#mt-range` após Próxima e Anterior e a sequência de Tab em `/painel/`.
  - 23/12/2026 (1/3) — Em `tests/test_web_mount.py`, o teste de `/painel/` confere a regra CSS de contorno de `#mt-range:focus` e, na página inicial e após quatro mudanças de página, a ordem no HTML, o `tabindex` e os vínculos ARIA dos botões de paginação.
  - Suíte isolada da IDE em 69,05 s, 1.078 testes, 43 ignorados, código 0.
  - Bloqueio — serviço de acesso ao navegador indisponível e nenhuma janela de navegador acessível. Falta confirmar em `/painel/` o foco visível em `#mt-range` após Próxima e Anterior e a sequência real de Tab.
- [x] 2.4 Motor gráfico 3D. <!-- roteiro:2.4-motor -->
  - Tentativa 1/3 (22/12/2026). Corrigida a triangulação de faces planas côncavas em `pymtiger/optics.py`. Em `tests/test_optics.py`, a face em U preservou o recorte na imagem por CPU e produziu seis triângulos com área total 10 e orientação correta nos três planos, nos dois sentidos.
  - Suíte isolada da IDE em 71,26 s, com 1.048 testes, 42 ignorados e nenhuma falha. Falta verificar se o recorte também deixa passar a luz na projeção de sombras.
  - Tentativa 2/3 (22/12/2026). Em `tests/test_optics.py`, a projeção por CPU coincidiu com a referência nos 576 pixels, nos dois sentidos dos vértices. A luz atravessou os 96 pixels do recorte e a face em U sombreou 160 pixels.
  - Suíte isolada da IDE em 40,18 s, com 1.049 testes, 42 ignorados e nenhuma falha. Falta verificar a sombra após rotação e escala não uniforme da face.
  - Tentativa 3/3 (22/12/2026). Em `tests/test_optics.py`, a sombra da face em U com rotação de 45° em X e 90° em Z e escala (1.2, 0.9, 1) coincidiu por CPU com a referência geométrica nos 576 pixels, nos dois sentidos dos vértices. Foram 122 pixels de sombra e 90 iluminados no recorte.
  - Suíte isolada da IDE em 49,46 s, com 1.050 testes, 42 ignorados e nenhuma falha. Falta comparar a máscara de sombra dessa cena em OpenGL com a da CPU.
  - Tentativa 1/3 (23/12/2026). Em `tests/test_optics.py`, as máscaras da face em U rotacionada e com escala não uniforme coincidiram em 575 dos 576 pixels nos dois sentidos dos vértices. A CPU classificou 122 pixels como sombra e o OpenGL, 123. A única divergência foi (linha 2, coluna 2), com índices a partir de zero, na diagonal do plano receptor e fora da projeção do U.
  - Suíte isolada da IDE com `PYMTIGER_TEST_GL=1` em 75,17 s, com 1.079 testes, 17 ignorados e duas falhas no novo teste, uma por sentido. Próximo passo é verificar esse pixel em OpenGL com o plano iluminado sem o U para isolar a origem da divergência.
  - Tentativa 2/3 (23/12/2026). Sem o U, o shader anterior mostrava o céu em (2, 2), mesmo com sombras desligadas. Em `pymtiger/optics.py`, uma tolerância de 2⁻²³ nas coordenadas baricêntricas fechou a falha na diagonal. Em `tests/test_optics.py`, os 576 pixels do plano ficaram iluminados com e sem sombras. Com o U transformado, CPU e OpenGL coincidiram nos 576 pixels, com 122 de sombra nos dois sentidos dos vértices.
  - Suíte isolada da IDE com `PYMTIGER_TEST_GL=1` em 94,88 s, com 1.081 testes (incluindo um controle temporário já removido), 17 ignorados e nenhuma falha. Falta verificar se a tolerância preserva uma fresta real entre duas faces próximas.
  - Tentativa 3/3 (23/12/2026). Em `pymtiger/optics.py`, a tolerância de 2⁻²³ passou a valer só para arestas com os mesmos índices de vértices na mesma malha. Em `tests/test_optics.py`, CPU e OpenGL preservaram uma fresta de 2⁻²⁰ unidades tanto na visão direta quanto na projeção de sombras. Os 9 pixels centrais mantiveram a iluminação de referência e os outros 72 ficaram mais escuros.
  - Suíte isolada da IDE com `PYMTIGER_TEST_GL=1` em 83,59 s, com 1.083 testes, 17 ignorados e nenhuma falha.
  - 23/12/2026 — Com índices distintos, o pixel (2, 2) falhava nos dois
    modos de sombra. Após identificar vértices por coordenadas locais exatas,
    os 576 pixels ficaram iluminados em ambos os modos. 14 testes de óptica aprovados.
- [x] 2.5 Física e simulação: passo fixo, colisões, limites da mesa e entradas inválidas validados por CPU; suíte final com 901 testes aprovados e 38 ignorados.
- [x] 2.6 Studio 3D. <!-- roteiro:2.6-studio -->
  Em 22/12/2026 (1/3), sincronizei árvore, planta e inspetor ao excluir,
  desfazer e reabrir cenas. Trocar a seleção cancela o arraste. Três testes
  novos em `tests/test_studio3d.py` cobrem o editor Tk e a cena reaberta
  no Panda3D com hierarquia, luz e física. Executor isolado da IDE, código 0,
  1.053 testes em 38,933 s, 42 ignorados. Falta validar a renderização da
  cena reaberta na Prévia 3D com OpenGL.
  Em 22/12/2026 (2/3), validei a cena reaberta na Prévia 3D com Panda3D
  e OpenGL (WGL) fora da tela. Em `tests/test_studio3d.py`,
  `test_reopened_preview_renders_saved_box_in_opengl` confirmou o vermelho
  no centro do quadro e sua redução ao ocultar a caixa. Executor isolado
  da IDE com `PYMTIGER_TEST_GL=studio`, código 0, 1.054 testes em 68,129 s,
  41 ignorados. As capturas passaram apesar do aviso de framebuffer.
- [x] 2.7 Inteligência artificial: busca de rota em grade com obstáculo e limites do explorador inválidos cobertos por 16 testes de Studio; suíte final com 901 testes aprovados e 38 ignorados.
- [x] 2.8 Ecossistema e distribuição. <!-- roteiro:2.8-ecossistema -->
  Em 22/12/2026 (1/3), o sdist 1.6.3 passou a seguir `MANIFEST.in` e
  excluiu o roteiro e sua automação local. `tests/test_distribution.py`
  conferiu 31 exemplos e confirmou conteúdo idêntico em cada arquivo do
  wheel direto e do reconstruído do sdist com `-I -S`. Executor isolado
  da Merotec_IDE, 1.055 testes em 75,955 s, 43 ignorados, código 0.
  Em 22/12/2026 (2/3), `tests/test_distribution.py` instalou o wheel e o
  sdist 1.6.3 offline em duas venvs limpas com Python 3.13.15, sem índice
  nem cache. Em ambas, `pip check` passou e `tools/conferir_pacote.py`
  com `-I` confirmou a origem em `site-packages`, os 81 nomes públicos
  de `__all__` e a resposta “Olá, Ana!” do tutorial do README.
  Executor isolado da Merotec_IDE, 1.056 testes em 115,846 s,
  43 ignorados, código 0.
- [x] 2.9 Estabilização geral. <!-- roteiro:2.9-estabilizacao -->
  22/12/2026 (1/3) — `SampleArchive.close()` libera os cursores de `read` e
  `read_aligned` suspensos. O teste `test_archive_close_releases_suspended_readers`
  confirmou gravação imediata por outra conexão SQLite e releitura após reabrir.
  Executor isolado Merotec_IDE, 1.057 testes em 98,322 s, 43 ignorados, zero falhas.
  Próximo passo em 2.9 é verificar a liberação dos cursores quando uma das
  origens de `read_aligned` falha durante a leitura.
  22/12/2026 (2/3) — `test_read_aligned_releases_cursors_on_source_error`
  confirmou que `read_aligned` propaga o `ValueError` por qualidade inválida
  em uma origem e fecha os três cursores. Outra conexão SQLite corrigiu a
  amostra sem espera e a leitura alinhada funcionou sem reabrir o arquivo.
  Executor isolado Merotec_IDE, 1.058 testes em 81,864 s, 43 ignorados, zero falhas.
  Próximo passo em 2.9 é verificar se uma leitura independente já suspensa
  pode continuar após a falha de `read_aligned` no mesmo arquivo.
  22/12/2026 (3/3) — Adicionado `test_read_aligned_error_preserves_suspended_read`
  para verificar se `read("a")` mantém o cursor e entrega as quatro amostras
  restantes após erro de qualidade em `b` durante `read_aligned` na mesma conexão.
  O executor isolado Merotec_IDE interrompeu a suíte aos 120 s (código 124).
  Sem resultado individual ou causa confirmada. Validação bloqueada.
  Próximo passo em 2.9 é confirmar o resultado do novo teste e concluir a suíte.
  23/12/2026 (1/3) — `test_read_aligned_error_preserves_suspended_read` passou.
  Após o erro em `b`, os dois cursores de `read_aligned` estavam fechados.
  `read("a")` entregou as quatro amostras restantes e outra conexão SQLite
  corrigiu a amostra sem espera. Executor isolado Merotec_IDE, 1.083 testes
  em 64,186 s, 46 ignorados, zero falhas (código 0).
  Próximo passo em 2.9 é verificar se uma segunda leitura alinhada suspensa
  de `a` e `c` continua após erro em `b` na leitura de `a` e `b`.
  23/12/2026 (2/3) — `test_read_aligned_error_preserves_suspended_aligned_read`
  confirmou que o erro de qualidade em `b` fechou só os cursores da leitura
  de `a` e `b`. A leitura de `a` e `c` manteve os dois cursores e entregou as
  quatro linhas restantes, inclusive as lacunas de `c`. Outra conexão SQLite
  corrigiu a amostra sem espera. Executor isolado Merotec_IDE, 1.084 testes
  em 61,840 s, 46 ignorados, zero falhas (código 0).
  Próximo passo em 2.9 é verificar se fechar o gerador de `a` e `c` logo após
  o erro, sem consumir o restante, libera a escrita por outra conexão.
  23/12/2026 (3/3) — `test_closing_suspended_aligned_read_after_error_unblocks_writer`
  confirmou que, após o erro em `b`, a leitura suspensa de `a` e `c` ainda
  bloqueava a escrita. `close()` liberou os dois cursores sem consumir as
  quatro linhas restantes. Outra conexão SQLite corrigiu a amostra com
  `timeout=0` e o arquivo aberto permitiu relê-la. Executor isolado Merotec_IDE,
  1.085 testes em 62,002 s, 46 ignorados, zero falhas (código 0).
  23/12/2026 — Erro na primeira amostra de `b` liberou os cursores antes
  da primeira linha. Outra conexão corrigiu a amostra com `timeout=0` e a
  releitura devolveu as cinco linhas. 12 testes de persistência aprovados.
  Suíte isolada com OpenGL em 85,120 s, 1.104 testes, 17 ignorados e zero falhas.
- [x] 3.0 Plataforma integrada e validação de ponta a ponta. <!-- roteiro:3.0-integracao -->
  23/12/2026 — `tests.test_alarm_window --interactive` em janela Win32 real.
  Tab e Enter automatizados acionaram Reconhecer → Reenviar → Lacuna →
  Recuperar, com foco e primeiro plano verificados em cada ação. Capturas
  confirmaram 9 V reconhecidos sem duplicata, “Sem dados” e retorno a 4 V.
  O teste confirmou três registros no SQLite e as três linhas de dados no CSV.
  22/12/2026 (1/3) — `test_http_alarm_survives_failed_collection_and_archive_retry`
  confirmou o reconhecimento de 9 V por POST (303). Após lote inválido e
  reabertura do SQLite, o reenvio manteve o reconhecimento sem duplicar
  leituras. O CSV registrou 9 V, lacuna e 4 V. Executor isolado da IDE,
  1.060 testes em 94,786 s, 43 ignorados e nenhuma falha. A janela ficou
  sem foco. Falta validar o reconhecimento e a recuperação na janela ativa.
  23/12/2026 (1/3) — `tests/test_alarm_window.py` confirmou por Tab e Enter
  no painel em memória que o reconhecimento de 9 V sobreviveu ao lote
  inválido e ao reenvio após reabrir o SQLite. Sem duplicatas. O painel
  passou por “Sem dados” e voltou a 4 V. CSV com 9 V, lacuna e 4 V.
  Executor isolado da IDE, 1.086 testes em 68,931 s, 46 ignorados, sem falhas.
  A janela abriu, mas o controle do computador não tinha permissão para
  interagir com o Python. O modo `--interactive` expirou em 120 s. Falta
  confirmar as quatro ações com a janela em primeiro plano.
- [x] 1.8 Em 21/12/2026, `PropertyEditor` expõe propriedades tipadas de
  componentes imutáveis, cria campos compartilhados por nativo e Web e aplica
  valores com validação do componente. Callbacks dinâmicos ficam somente para
  leitura. `test_property_editor`: 12 aprovados, incluindo substituição do
  componente e redesenho SVG/HTML; `test_release_docs`: 1 aprovado.
  Executor isolado da IDE, suíte completa com 843 testes em 43,796 s,
  38 ignorados, código 0. Próxima ação executável: acrescentar visualização
  científica de matriz com lacunas ao Dashboard; inspeções de janela e Linux
  permanecem abertas.
- [x] 1.9 Em 21/12/2026, `Heatmap` desenha até 64×64 amostras em ordem
  temporal, aplica as cores aos limites de `Signal` e deixa lacunas vazias.
  `Dashboard` renderizado em SVG, matriz rolante e dimensões inválidas cobertos
  por cinco testes. `test_release_docs` aprovado; executor IDE, suíte completa
  com 848 testes em 42,659 s, 38 ignorados, código 0. Próxima ação executável:
  integrar a matriz ao gerador de malha 3D em memória e manter abertas as
  verificações de superfície em janela e hardware real.
- [x] 1.9 Em 21/12/2026, `Heatmap.mesh(height_scale)` gera faces 3D voltadas
  para cima e não interpola através de células perdidas; matrizes sem uma
  região completa retornam `None`. Nove testes do Heatmap verificaram também
  a integração no `Scene3D` e a preservação do recorte em SVG.
  `test_release_docs` aprovado. Executor IDE, suíte completa com 852 testes
  em 45,366 s, 38 ignorados, código 0. Próxima ação executável: exportar a
  matriz em CSV com lacunas vazias; WGL e GPU real permanecem pendentes.
- [x] 1.9 Em 21/12/2026, `Heatmap.csv()` e `write_csv()` exportam o recorte
  atual por linha, com cabeçalho opcional, ordem e lacunas vazias preservadas.
  Onze testes direcionados e `test_release_docs` passaram. Executor IDE,
  suíte completa com 854 testes em 49,865 s, 38 ignorados, código 0.
  Próxima ação executável: definir e documentar o contrato de compatibilidade
  1.x para migração 2.0; validações WGL e GPU real permanecem pendentes.
- [x] 2.0 Em 21/12/2026, `docs/migracao-2.0.md` registra o contrato local
  de compatibilidade 1.x e os limites para um futuro esquema: versão explícita,
  conversão sem sobrescrever a origem e rejeição antes da gravação. Um teste
  documental passou; executor IDE, suíte completa com 855 testes em 33,328 s,
  38 ignorados, código 0. A migração executável permanece pendente até existir
  um segundo esquema concreto. Próxima ação independente: prototipar rearranjo
  e prévia de layout 2.1 sem abrir janela.
- [x] 2.1 Em 21/12/2026, `LayoutDesigner` move e substitui filhos da grade
  principal sem alterar a grade anterior, acompanha os pesos e cria prévias
  nativas em SVG e Web em memória. Cinco testes direcionados e
  `test_release_docs` passaram; executor IDE, suíte com 860 testes em
  46,863 s, 38 ignorados, código 0. Próxima ação executável: permitir edição
  por caminho de componentes em grades aninhadas; arraste e inspeção em janela
  seguem pendentes.
- [x] 2.1 Em 21/12/2026, `move(..., path=...)` e `replace(..., path=...)`
  editam grades aninhadas, movem os pesos correspondentes e preservam ramos
  irmãos. Sete testes do designer e `test_release_docs` passaram. Executor IDE,
  suíte completa com 862 testes em 47,748 s, 38 ignorados, código 0.
  Próxima ação executável: expor geometria de prévia em larguras estreita e
  larga; arraste real ainda depende da janela.
- [x] 2.1 Em 21/12/2026, `LayoutDesigner.geometry(width)` informa caixas e
  altura para a prévia. A grade de três campos ficou em uma linha a 700 px e
  empilhou o terceiro campo a 400 px. Nove testes do designer e
  `test_release_docs` passaram; executor IDE, suíte com 864 testes em
  47,558 s, 38 ignorados, código 0. Próxima ação independente: validar entradas
  finitas na física 2.5 e comparar o mesmo percurso em 30, 60 e 120 FPS.
- [x] 2.5 Em 21/12/2026, `Ball` rejeita identificador inválido e coordenadas
  ou velocidades não finitas. O mesmo percurso produziu estado idêntico em
  30, 60 e 120 FPS e ao dividir 100 ms em cem passos. Oito testes de bilhar
  passaram; executor IDE, suíte completa com 866 testes em 46,137 s,
  38 ignorados, código 0. Próxima ação: verificar conservação tangencial e
  restituição numa colisão diagonal.
- [x] 2.5 Em 21/12/2026, a colisão diagonal conservou a velocidade tangencial,
  aplicou restituição 0,96 na normal e separou as bolas a dois raios. Nove
  testes de bilhar e a suíte completa passaram: 867 testes em 44,568 s,
  38 ignorados, código 0 pelo executor IDE. Próxima ação: validar o rebote nas
  bordas sem deixar a bola cruzar o limite físico.
- [x] 2.5 Em 21/12/2026, quatro percursos próximos às bordas refletiram
  velocidade e mantiveram a bola entre `RADIUS` e os limites da mesa. O
  cenário evitou os bolsões de canto e centro. Dez testes de bilhar e a suíte
  completa passaram: 868 testes em 42,395 s, 38 ignorados, código 0.
  Próxima ação: testar colisão rápida para detectar atravessamento entre passos.
- [x] 2.5 Em 21/12/2026, duas bolas a 5 m/s colidiram no passo fixo de
  1/480 s sem atravessamento e inverteram o sentido. Onze testes de bilhar
  passaram; executor IDE, suíte completa com 870 testes em 42,701 s,
  38 ignorados, código 0. Próxima ação executável: comparar uma sequência
  multibola mais longa em 30, 60 e 120 FPS.
- [x] 2.5 Em 21/12/2026, a partida com colisões múltiplas chegou ao mesmo
  estado após dois segundos em 30, 60 e 120 FPS. Doze testes de bilhar
  passaram; executor IDE, suíte com 871 testes em 43,140 s, 38 ignorados,
  código 0. Próxima ação executável: verificar o limite de recuperação depois
  de uma pausa longa e rejeitar tempo inválido sem avançar o estado.
- [x] 1.8 Em 21/12/2026, o editor também atualiza `Row` e `Column`, cujos
  construtores usam assinaturas próprias; `Column` expõe apenas o intervalo
  editável. Treze testes de `PropertyEditor` passaram. A suíte final passou
  com 870 testes em 42,701 s e 38 ignorados. Próxima ação: manter aberta a
  inspeção visual do editor em janela.
- [x] 2.5 Em 21/12/2026, a recuperação após 2 s avançou exatamente como o
  teto de 250 ms; `NaN`, infinito e tempo negativo foram rejeitados sem mudar
  bolas, contadores ou resto do passo. Quatorze testes de bilhar passaram;
  executor IDE, suíte completa com 873 testes em 44,564 s, 38 ignorados,
  código 0. Próxima ação executável: rejeitar tipo inválido em `Table.shoot`
  sem alterar a partida.
- [x] 2.5 Em 21/12/2026, `Table.shoot` recusou booleanos, texto, tempos não
  finitos e velocidade nula sem alterar a partida. Quinze testes de bilhar
  passaram; executor IDE, suíte completa com 874 testes em 43,989 s,
  38 ignorados, código 0. Próxima ação executável: confirmar que o teto de
  5 m/s preserva a direção da tacada.
- [x] 2.5 Em 21/12/2026, velocidades de entrada 5 e 10 m/s resultaram em
  tacadas de 5 m/s, com a proporção entre os eixos preservada. Dezesseis
  testes de bilhar passaram; executor IDE, suíte completa com 875 testes em
  43,283 s, 38 ignorados, código 0. Próxima ação executável: descartar tempo
  residual enquanto a mesa estiver parada, sem avançar antes da tacada.
- [x] 2.5 Em 21/12/2026, tempo ocioso não foi incorporado à primeira tacada;
  após uma tacada terminar, resto abaixo de um passo também é descartado.
  Dezessete testes de bilhar passaram; executor IDE, suíte completa com 876
  testes em 44,691 s, 38 ignorados, código 0. Próxima ação executável:
  rejeitar booleano e texto em `Table.advance` sem modificar o estado.
- [x] 2.5 Em 21/12/2026, `Table.advance` agora rejeita também booleano e
  texto com `ValueError`, preservando bolas, contadores e resto temporal.
  Dezessete testes de bilhar passaram; executor IDE, suíte completa com 876
  testes em 44,788 s, 38 ignorados, código 0. Próxima ação independente:
  isolar operações de edição e desfazer do Studio 3D para teste sem janela.
- [x] 2.6 Em 21/12/2026, `SceneDocument` valida commits antes de atualizar,
  guarda hierarquia para desfazer e limpa o histórico ao carregar uma cena.
  O editor usa essa camada sem interface. Dez testes de Studio passaram
  (um teste opcional ignorado); suíte completa com 879 testes em 43,979 s,
  38 ignorados, código 0 pelo executor IDE. Próxima ação executável: testar
  conversão de arraste da planta para coordenadas XYZ sem janela.
- [x] 2.6 Em 21/12/2026, arraste da planta converteu pixels em metros,
  inverteu o eixo vertical e preservou Z. Onze testes de Studio passaram
  (um opcional ignorado); executor IDE, suíte completa com 880 testes em
  45,087 s, 38 ignorados, código 0. Próxima ação executável: mover e desfazer
  uma posição com o ciclo do documento sem criar janela.
- [x] 2.6 Em 21/12/2026, movimento de objeto via conversão da planta foi
  gravado em `SceneDocument` e desfeito, restaurando a posição anterior.
  Doze testes de Studio passaram (um teste opcional ignorado); executor IDE,
  suíte completa com 881 testes em 44,096 s, 38 ignorados, código 0.
  Próxima ação executável: salvar e reabrir edição mantendo a hierarquia.
- [x] 2.6 Em 21/12/2026, edição de cena salva em JSON e reaberta preservou
  os nomes e as referências de pai; a nova sessão começou sem desfazer antigo.
  Treze testes de Studio passaram (um opcional ignorado); executor IDE,
  suíte completa com 882 testes em 45,092 s, 38 ignorados, código 0.
  Próxima ação independente: conferir que o ZIP exportado contém a cena
  editada com as referências reabertas.
- [x] 2.8 Em 21/12/2026, o ZIP exportado após salvar e reabrir a edição
  preservou o nome do grupo e o vínculo de pai do objeto filho. Treze testes
  de Studio passaram (um opcional ignorado); executor IDE, suíte completa com
  882 testes em 43,868 s, 38 ignorados, código 0. Próxima ação executável:
  extrair e testar sem Tk a lógica de renomeação e atualização dos filhos.
- [x] 2.6 Em 21/12/2026, renomear um grupo atualizou a referência do filho
  sem alterar a lista anterior; seleção desatualizada foi rejeitada. Quinze
  testes de Studio passaram (um opcional ignorado); executor IDE, suíte
  completa com 884 testes em 43,931 s, 38 ignorados, código 0. Próxima ação
  independente: integrar leitura, matriz científica, cena e exportação em um
  percurso CPU sem hardware para 3.0.
- [x] 3.0 Em 21/12/2026, um sinal com lacuna percorreu matriz Heatmap, CSV,
  malha 3D e SVG CPU; a célula vazia permaneceu sem uma face atravessando a
  lacuna. `test_continuous_e2e`: um aprovado; executor IDE, suíte completa
  com 885 testes em 47,275 s, 38 ignorados, código 0. Próxima ação executável:
  integrar edição de propriedade à prévia de layout nativa e Web.
- [x] 3.0 Em 21/12/2026, a propriedade editada fluiu pelo `LayoutDesigner`
  para prévias SVG nativa e HTML Web, preservando o componente anterior.
  Dois testes E2E passaram; executor IDE, suíte completa com 886 testes em
  47,895 s, 38 ignorados, código 0. Próxima ação executável: cobrir busca de
  rota NPC ao redor de uma barreira e o limite do explorador.
- [x] 2.7 Em 21/12/2026, busca em largura contornou barreira de três células
  em seis passos determinísticos, sem ocupar obstáculo; orçamento menor que a
  rota retornou vazio. Dezesseis testes de Studio passaram (um opcional
  ignorado); executor IDE, suíte completa com 887 testes em 48,107 s,
  38 ignorados, código 0. Próxima ação: rejeitar limites inválidos do explorador.
- [x] 2.7 Em 21/12/2026, limite zero, negativo, booleano, fracionário ou
  textual agora é rejeitado antes da busca. Dezesseis testes de Studio
  passaram (um opcional ignorado); executor IDE, suíte completa com 887
  testes em 47,923 s, 38 ignorados, código 0. Próxima ação independente:
  validar o formulário de propriedade pelo servidor Web local e seu estado.
- [x] 2.3 Em 21/12/2026, o formulário de propriedade foi submetido pelo
  servidor HTTP local: GET 200, POST 303 e novo GET com estado `Tamanho 48`.
  O componente original continuou em 32. Três testes E2E passaram; executor
  IDE, suíte completa com 888 testes em 46,540 s, 38 ignorados, código 0.
  Próxima ação executável: reenviar token antigo e verificar que a sessão
  mantém o último valor válido.
- [x] 2.3 Em 21/12/2026, reenvio do token consumido foi recusado com 403;
  GET seguinte preservou `Tamanho 48`. Quatro testes E2E passaram; executor
  IDE, suíte completa com 888 testes em 47,624 s, 38 ignorados, código 0.
  Próxima ação executável: confirmar restauração do estado com o armazenamento
  `session_db` após reiniciar o servidor local.
- [x] 2.3 Em 21/12/2026, sessão com `session_db` recuperou `Tamanho 48`
  após parar e recriar o servidor WSGI local. Quatro testes E2E passaram;
  executor IDE, suíte completa com 889 testes em 49,369 s, 38 ignorados,
  código 0. Próxima ação independente: continuar validações integradas CPU;
  janela real, Linux e GPU permanecem pendentes.
- [x] 3.0 Em 21/12/2026, quatro GETs ao servidor local do `Dashboard`
  refletiram atualizações incrementais do `Heatmap`: 1/4, 2/4, 3/4 e 3/4
  após a volta do anel. A lacuna permaneceu na primeira célula após descartar
  a amostra antiga, com cores e matriz final verificadas. `test_continuous_e2e`
  passou com seis testes em 0,543 s. Executor IDE: suíte completa com 891
  testes em 51,115 s, 38 ignorados e código 0. Próxima ação: estender a prova
  persistente da sessão para rejeição e recuperação de propriedade.
- [x] 2.3 Em 21/12/2026, `session_db` restaurou `Tamanho 48` após um POST
  inválido e reinício do servidor, junto à mensagem de validação. A submissão
  válida seguinte atualizou para 64 e limpou o erro; o componente imutável
  original continuou em 32. Coberto em `test_continuous_e2e`; a suíte completa
  passou com 891 testes, 38 ignorados e código 0. Próxima ação viável:
  manter abertas a inspeção CPU em janela, Linux físico e validação GPU.
- [x] 2.8 Em 21/12/2026, o backend local gerou wheel e sdist 1.6.3 sem rede.
  Ambos foram instalados em destinos isolados sob `.test-env/roteiro` e
  `tools/conferir_pacote.py` passou com Python `-I`, conferindo módulos,
  API pública e tutorial. SHA-256 do wheel:
  `73139FA457F9540EEBDF822CA7145051CAA46A4E2CA0BCB3410C62828FBB39EA`;
  do sdist: `C1766F045743F5E584859175604C154E91B7C5A3F14C86B192D0665AB43A95A2`.
  A repetição a partir de commit em checkout limpo permanece aberta; não criei
  commit. Próxima ação: verificar somente quando houver commit de distribuição.

### Retomada de 22/12/2026 após a suíte de 901 testes

- [x] 1.7 e 1.9 Corrigida a normalização da escala do `LivePlot` em zoom
  e pan. Antes, a faixa de −1,2e308 a 8e307 achatava a curva na base
  ou gerava NaN. A escala automática também perdia as margens com
  subnormais. Três testes reproduziram quatro falhas e passaram após o
  ajuste, incluindo cores e alturas 3D de `Heatmap`. Executor isolado da
  IDE, 904 testes em 49,185 s, 38 ignorados, nenhuma falha.
  GDI DIB 960×630, 150 quadros por modo, pan 171,7 FPS e p95 7,597 ms,
  zoom 124,7 FPS e p95 14,052 ms. Inspeção de `.test-env/roteiro/cpu-scale.png`
  confirmou cursor #32768 e lacuna na saída. SHA-256 igual ao de
  `cpu-current.png`. A janela segue pendente. Próxima ação executável é
  medir pan e zoom de curvas fragmentadas só em trechos curtos.

- [x] 1.7 Acrescentado `--fragmented` a `tools.benchmark_panel_memory`.
  Dois sinais de 512 amostras com lacuna a cada oito e janela inicial
  de 128 pontos. GDI DIB 960×442, 120 DPI, 150 quadros por percurso.
  Pan 73,9 FPS e p95 16,754 ms, zoom 10,4 FPS e p95 137,112 ms.
  `short-before.png` em `.test-env/roteiro` mostra os dois cursores em
  #256. Próxima ação é aplicar o limite de 16 vértices ao conjunto de
  trechos do gráfico e comparar desempenho e separação das linhas.

- [x] 1.7 O painel CPU agora escolhe GDI pelo total de vértices das
  linhas do cartão. Cada trecho continua separado. Na mesma bancada
  `--fragmented`, pan 544,6 FPS e p95 2,858 ms, zoom 255,7 FPS e p95
  6,755 ms. O teste de zoom, pan e retorno ao cursor passou com oito
  trechos de sete pontos, depois nove trechos. Executor IDE, 119 testes
  direcionados, dois ignorados, sem falhas. No exemplo normal, pan e
  zoom tiveram p95 6,736 e 13,994 ms e captura igual a `cpu-scale.png`.
  Em `short-after.png` as lacunas estão abertas e #256 alinhado, mas o
  traço está mais grosso e serrilhado. Próxima ação é testar suavização
  em DIB com escala fracionária e recorte, preservando o caminho GDI.

- [x] 1.7 Primeira passagem com GDI+ no DIB, mantendo Polyline como
  alternativa. O teste de recorte conferiu pixels intermediários, vão
  vazio e igualdade com o quadro completo em 96, 120, 144 e 192 DPI.
  Seis testes de camadas Win32 passaram pelo executor IDE. As capturas
  `cpu-smooth.png` e `short-smooth.png` mostram traços suavizados e
  cursores alinhados. P95 de pan e zoom no exemplo normal de 4,288 e
  7,773 ms. No fragmentado, 3,995 e 20,096 ms. Próxima ação é reutilizar
  contexto e caneta entre linhas consecutivas e testar a alternativa GDI.

- [x] 1.7 Uma caneta e um contexto GDI+ por grupo consecutivo do mesmo
  estilo. Em caso de falha, Polyline retoma apenas as linhas restantes.
  Os pixels de ambas as capturas ficaram idênticos aos da primeira
  suavização (SHA-256). Em 150 quadros por percurso, pan e zoom normais
  atingiram 284,5 e 209,8 FPS, p95 4,207 e 6,585 ms. Com `--fragmented`,
  624,1 e 378,9 FPS, p95 2,093 e 3,608 ms. Executor IDE, 907 testes
  em 50,804 s, 38 ignorados e zero falhas. Validar em janela só com
  acesso novo. Próxima ação viável em 1.9 é permitir FFT real opcional
  sem importação e comparar resultados com uma DFT independente.

- [x] 1.9 `spectrum`, `spectrogram` e `spectral_peak` aceitam `rfft=`
  sem importação obrigatória. DFT direta e FFT interna coincidiram para
  17 frequências, com e sem remoção da média, nas janelas retangular e
  Hann, inclusive no pico interpolado. Janelas com lacuna não chamaram
  a função. A taxa 1e308 manteve Nyquist em 5e307. Executor IDE, 15
  testes em 0,903 s, 13 aprovados incluindo o processo sem site-packages
  e dois ignorados (NumPy e SciPy reais). Contrato em `docs/api.md`.
  Próxima ação é aceitar sentinela de leitura ausente como `pandas.NA`
  sem perder a posição na série e preparar a validação com Pandas.

- [x] 1.9 `LivePlot.extend(..., missing=sentinela)` preserva posições
  por identidade mesmo se a sentinela proibir comparação e conversão
  booleana. Testados anéis de 4 e 128 posições, extremos e CSV.
  Executor isolado IDE, 915 testes em 51,301 s, 42 ignorados e nenhuma
  falha. Quatro novos testes opcionais aguardam ambiente compatível
  (Pandas anulável, NumPy com 16.384 valores e FFT de NumPy e SciPy).
  Próxima ação executável em 2.1 é preservar os tipos Row e Column
  ao mover ou substituir um componente na grade aninhada.

- [x] 2.1 O teste de edição aninhada reproduziu a conversão de
  `Column` em `Grid`. Corrigida a cópia para manter `Column` e `Row`,
  intervalos de 18 e 5 px, largura mínima de 95 px, pesos (7, 2) e
  propriedades editáveis após mover, substituir, desfazer e refazer.
  Executor IDE, 32 testes aprovados em 0,025 s. Próxima ação é localizar
  componentes por coordenadas na prévia e reordenar irmãos por arraste
  em memória, com histórico.

- [x] 2.1 `LayoutGeometry.hit_test` e `LayoutDesigner.drag` usam a mesma
  altura de componente que a grade. A 700 e 400 px, arrastar A sobre C
  produziu B, C, A e pesos (4, 6, 2), com desfazer e refazer. Testadas
  bordas, lacunas, rótulos iguais, campos internos de abas e destino em
  outro contêiner. Executor IDE, 36 testes aprovados em 0,027 s. Arraste
  físico segue aberto. Próxima ação é conferir após arraste e refazer
  a ordem na prévia SVG, no HTML e no servidor HTTP local.

- [x] 3.0 Arraste na prévia a 400 px, desfazer e refazer com pesos
  (4, 6, 2). Confirmada a ordem Pressão, Saída, Entrada, Reserva no
  SVG nativo, no HTML e no GET local com resposta 200. O layout desfeito
  voltou à ordem original. Executor IDE, 30 testes aprovados em 0,524 s.
  Próxima ação independente é revisar perda de foco durante composição
  no Wayland com eventos simulados, sem exigir um compositor.

- [x] 1.7 Wayland direto. Um commit IME de “你” durante Ctrl+K
  reproduziu escrita no campo de fundo. A paleta agora suspende o IME
  daquele campo e o acesso ao clipboard. Tecla composta “á” alimentou
  a paleta e, após Escape, o campo. Cobertos ainda commit atrasado e
  troca de campo com exclusão UTF-8 pendente na volta do serial de 32 bits.
  Executor IDE, 34 testes em 0,332 s, dois ignorados e nenhuma falha.
  GNOME e KDE reais seguem abertos. Próxima ação é verificar ida e
  volta de foco dentro de um único lote de eventos do socket.

- [x] 1.7 Simulação do ciclo completo de eventos Wayland em uma única
  leitura. Antes da correção, Ctrl+K e Escape recebidos juntos mantinham
  “antigo” no campo. Agora a sincronização ocorre a cada troca de foco
  por teclado, ponteiro ou toque e apenas “novo” é aceito. Verificado
  fechamento do transporte. Executor IDE, 35 testes em 0,429 s, dois
  ignorados e nenhuma falha. Próxima ação em 2.9 é repetir a medição
  CPU com suavização em três passagens independentes por cenário e
  conferir a suíte completa.

- [x] 2.9 Três passagens independentes em GDI DIB a 120 DPI, 150
  quadros por modo. P95 em ms no painel 960×630, pan 4,130 / 6,623 /
  5,041 e zoom 7,399 / 5,203 / 5,257. Com `--fragmented` em 960×442,
  pan 2,855 / 4,671 / 2,829 e zoom 4,857 / 5,185 / 5,714. Todos abaixo
  de 16,67 ms em memória. Executor IDE, 925 testes em 50,447 s,
  883 aprovados, 42 ignorados e nenhuma falha. Próxima ação é verificar
  as novas APIs em instalações isoladas de wheel e sdist do workspace.

- [x] 2.8 Distribuições locais em `.test-env/roteiro/package-20261222-0707`.
  Instalações separadas com `--no-index --no-build-isolation --no-deps`.
  O executor da IDE com `-I` confirmou o módulo instalado, o tutorial,
  a API e 189 testes por instalação, com cinco ignorados e zero falhas
  em 0,305 e 0,308 s. SHA-256 do wheel
  `6BA7D1AEA9564B901B7F44DC0AB0CFE4B9E47914214283CA4158E9047A139B22`
  e do sdist
  `1ABD89275E6E335463D2C3BABEE22F2732DE817BC81339BEABA47841893B80DD`.
  São artefatos do workspace desta etapa. Continua pendente verificar
  o commit de distribuição limpo. Próxima ação independente em 2.2 é
  integrar qualidade das leituras de telemetria e lacunas no gráfico
  usando uma fonte simulada.

- [x] 2.2 `Telemetry` e `AnalyzedTelemetry` aceitam `plot=LivePlot(...)`.
  Dados simulados com SQLite em memória e fila. O arquivo preservou os
  valores originais e o gráfico mostrou lacunas para leituras vencidas,
  ausentes, ruins ou incertas. Rejeitadas três chegadas fora de ordem,
  repetidas ou futuras. Expiração inseriu uma lacuna mesmo após duas
  drenagens vazias. Reconexão retornou ao estado normal. Executor IDE,
  24 testes aprovados em 1,076 s. Sem hardware. Próxima ação em 3.0 é
  verificar expiração e reconexão no mapa de calor e na exportação CSV
  por meio do ciclo de atualização HTTP local.

- [x] 3.0 Cinco GETs locais avançaram o relógio simulado e drenaram
  `Inbox`. No indicador de telemetria, alarme a 9 V, expiração aos
  dois segundos, amostra ruim com 10 V e reconexão normal a 4 V.
  A leitura antiga saiu do indicador de valor atual e permaneceu no
  histórico. Mapa de calor e CSV conservaram as duas lacunas consecutivas.
  Executor IDE, 17 testes aprovados em 0,589 s. Próxima ação em 2.9 é
  conferir na suíte e nas distribuições atualizadas o percurso da fila
  até a exportação, sem conectar dispositivo.

- [x] 2.8 e 2.9 `.test-env/roteiro/package-20261222-0711` contém as
  distribuições com telemetria integrada. O teste inicial isolado do
  wheel teve dois erros de carregamento. Com `exemplos/dados/exemplo_analytics.py` e
  `exemplos/automacao/exemplo_processos.py` lidos do sdist e a origem da biblioteca
  instalada conferida em `-I`, o verificador e 220 testes por instalação
  passaram em 0,996 e 1,001 s, cinco ignorados em cada uma. SHA-256
  do wheel `F0093F45F425335C3480C3247E3163D41E7E691093AE80AE22F94ECEAC8093B8`
  e do sdist `5124DC3820FC3675F9DD2384E27F980631654660DC3EE35712012E2F8C0B46C5`.
  Executor IDE, suíte do projeto em 52,026 s, 929 testes, 887 aprovados,
  42 ignorados e zero falhas. Próxima ação é medir objetos GDI do próprio
  processo após recriar painéis CPU em memória.

- [x] 1.7 Executor IDE, seis recriações de painel fragmentado em
  memória, alternando zoom e pan com 150 quadros medidos por passagem.
  `GetGuiResources` no próprio processo após `GdiFlush` e `gc.collect()`
  retornou 4, 4, 4, 4, 4, 4 objetos GDI e caiu para 3 ao liberar o DC
  de controle. A contagem não mede toda a memória do GDI+. Próxima ação
  é capturar também o fim do pan e medir a 96, 144 e 192 DPI em DIB.

- [x] 1.7 `tools.benchmark_panel_memory` passou a aceitar `--dpi` e
  `--capture-pan`. O PNG do pan informa o intervalo final [0, 8192).
  Executor IDE, DIB em 96 / 144 / 192 DPI, 150 quadros por percurso.
  Pan 346,2 / 236,5 / 188,4 FPS e p95 3,852 / 5,077 / 6,096 ms.
  Zoom 217,0 / 190,3 / 161,4 FPS e p95 6,235 / 7,218 / 7,762 ms.
  Inspecionadas as seis imagens `pan-<dpi>.png` e `zoom-<dpi>.png` em
  `.test-env/roteiro`. Cursores alinhados em #4096 e #32768 e lacuna
  preservada após zoom. Próxima ação é conferir a escala intermediária
  de 168 DPI e a compatibilidade da captura padrão de 120 DPI.

- [x] 1.7 Com o DPI padrão de 120, 285,2 FPS no pan e 190,2 FPS no
  zoom, p95 3,949 e 7,416 ms. SHA-256 de `zoom-120.png` igual ao de
  `cpu-group.png`. A 168 DPI, 1344×882, pan 214,5 FPS e zoom 181,3 FPS,
  p95 5,470 e 6,690 ms. Inspeção das capturas confirmou os dois índices,
  intervalos e a lacuna da saída no zoom. Sem janela e sem compositor.
  Próxima ação é conferir novamente a suíte após a extensão da bancada
  e registrar o estado da retomada.

- [x] 2.9 Verificação de 22/12/2026 com a bancada atualizada. Executor
  isolado da Merotec_IDE, Python da `.venv` do projeto, timeout 120 s,
  `-m unittest discover -s tests -q`, 929 testes em 52,548 s, 887
  aprovados, 42 ignorados, código 0. AppData e temporários dos testes
  em `.merotec_system_ai/test_runtime`. `git diff --check` sem erros nos
  arquivos editados.

- [x] 2.2 A fila de capacidade dois descartou quatro de seis leituras.
  A consulta por origem em `SampleArchive.read` recuperou os seis
  registros em ordem, com lacunas para as duas qualidades inválidas.
  O sinal ao vivo manteve o alarme reconhecido, os dois valores recentes,
  as transições e os contadores. Exemplo em `docs/api.md`. Executor IDE,
  11 testes aprovados em 0,893 s.

- [x] 2.9 e 3.0 Em 22/12/2026, regressão de recuperação por SQLite
  incluída. Executor isolado da IDE, 930 testes em 50,643 s,
  888 aprovados, 42 ignorados, código 0. O pacote local de 07h11
  contém o código da biblioteca testado. As extensões posteriores da
  bancada, do guia e dos testes estão no workspace.
  Próxima ação prioritária de 1.7, quando houver autorização nova,
  é comparar em janela o traço suavizado e o cursor com
  `.test-env/roteiro/pan-120.png` e `zoom-120.png` e medir os percursos
  reais.

- [x] 1.7 Em 22/12/2026, `tools.benchmark_panel_memory --isolated`
  alterna amostras e lacunas nos dois canais. O teste de zoom reproduziu
  zero dos 32 pontos esperados na camada móvel. O painel agora reutiliza
  o fundo também com muitos pontos isolados e volta a fixá-los ao mover
  só o cursor. Executor IDE, 114 testes de cache aprovados em 0,230 s.
  Em DIB 960×442 a 120 DPI, 150 quadros por percurso, p95 do pan de
  19,689 para 11,468 ms e do zoom de 192,074 para 164,496 ms. Capturas
  `isolados-antes-*.png` e `isolados-cache-*.png` em `.test-env/roteiro`
  com SHA-256 idêntico por percurso. Próxima ação é acelerar o desenho
  dos pontos mantendo as lacunas e testar falha parcial do GDI+.

- [x] 1.7 A partir de 16 pontos isolados no cartão, o Win32 usa um
  pincel GDI+ por sequência da mesma cor e desenha cada círculo separado.
  No erro da segunda elipse, o caminho anterior retomou da segunda
  sem duplicar a primeira e liberou o pincel. Recortes iguais ao quadro
  completo em 96/120/144/168/192 DPI. Executor IDE, 123 testes em 0,288 s
  sem falhas. Mesmo cenário `--isolated`, pan 597,0 FPS e p95 2,166 ms,
  zoom 345,4 FPS e p95 4,206 ms. Inspeção de `isolados-gdi-pan.png` e
  `isolados-gdi-zoom.png` confirmou pontos separados e cursores em #64
  e #256 nos dois sinais. Próxima ação é verificar o painel padrão e
  o fragmentado, inclusive o custo de alternar linhas e pontos.

- [x] 1.7 A bancada `--mixed` intercala pontos e linhas de cinco
  amostras. Sete comandos de duas cores usavam sete contextos, quatro
  pincéis e três canetas. Agora usam dois de cada, preservando a ordem
  e a troca de espessura. Executor IDE, 124 testes em 0,276 s, sem
  falhas. GDI em memória a 120 DPI e 150 quadros por percurso. P95 do
  pan e zoom mistos de 5,778 e 29,459 para 2,417 e 6,443 ms. Padrão
  4,855 e 6,255 ms, `--fragmented` 3,330 e 4,484 ms, `--isolated`
  2,804 e 4,370 ms. SHA-256 idêntico por percurso nas capturas mistas
  antes e depois, nas isoladas após GDI+ e nas padrão em relação a
  `pan-120.png` e `zoom-120.png`. Zoom misto com #256 e lacunas visíveis.
  Próxima ação é conferir a suíte completa e em 2.2 recuperar séries
  simultâneas do SQLite sem alinhar por engano leituras de horas distintas.

- [x] 2.9 Executor isolado da Merotec_IDE em 22/12/2026, timeout de
  120 s, `.venv` do projeto, `-m unittest discover -s tests -q`. Após
  as alterações no painel CPU, 934 testes em 51,730 s, 892 aprovações,
  42 ignorados, código 0. A validação em janela permanece aberta.
  Próxima ação viável é testar a união dos horários de duas origens
  no arquivo SQLite, inclusive amostra ausente e qualidade ruim.

- [x] 2.2 `SampleArchive.read_aligned` consulta as origens em fluxo,
  preserva o valor e a qualidade e diferencia ausência de leitura nula.
  Duas marcas de tempo vizinhas em ponto flutuante geraram linhas
  distintas. A primeira linha consumiu só quatro registros de duas
  fontes de mil e a interrupção fechou ambas. Executor IDE, 16 testes
  em 1,142 s sem falhas, incluindo o exemplo executável de `docs/api.md`.
  Próxima ação em 3.0 é reabrir o SQLite depois de descartes em duas
  filas, conferir cursor, zoom, pan e CSV e preservar o alarme ao vivo.

- [x] 3.0 Reabertura de um arquivo SQLite local com onze amostras,
  sete descartes em duas filas e oito horários distintos. Corrigido o
  teste para passar os gráficos ao cursor. No zoom, #3 mostrou lacuna
  e 6 V. Após pan, um GET local mostrou #6 nos dois canais. Ambos os
  CSVs preservaram a linha de duas lacunas. Alarme reconhecido, eventos
  e contadores permaneceram intactos. Executor IDE, 25 testes aprovados
  em 1,723 s. Próxima ação independente em 1.8 e 2.1 é acoplar painéis
  de grades distintas pelo designer em memória com desfazer e refazer.

- [x] 1.8 e 2.1 `LayoutDesigner.dock` acopla componentes e painéis
  pelos quatro lados, inclusive entre ramos distintos. A edição preserva
  o peso do destino e a identidade de cada componente, remove a origem
  vazia e pode ser desfeita em um passo. Testadas larguras de 500 e
  300 px, rótulos iguais, ciclos, índices inválidos, histórico e pesos.
  Executor IDE, 39 aprovações em 0,019 s. Próxima ação é integrar o
  acoplamento ao arraste opcional na prévia e conferir a composição
  em SVG, HTML e GET local depois de desfazer e refazer.

- [x] 2.1 e 3.0 Arraste com `side="right"` em duas grades. O modo
  anterior continua restrito a irmãos. Após desfazer e refazer, SVG,
  HTML e GET local confirmaram a ordem Entrada, Saída, Pressão. Inspeção
  das capturas em DIB `acoplado-840.png` e `acoplado-320.png` confirmou
  os dois últimos campos lado a lado na prévia larga e empilhados na
  estreita. Executor IDE, 39 testes em 0,690 s, sem falhas. Pendente
  arraste físico. Próxima ação em 1.8 é verificar índices inválidos na
  barra configurável e a associação de comandos em cada superfície.

- [x] 1.8 A barra aceitava `(False, True)` e `(0, 1.0)` como índices
  e falhava ao ordenar texto e inteiro. `Session.reorder` passou a
  validar os tipos antes de guardar a ordem. Verificados identificadores
  na paleta e no HTML, comandos desativados, troca de página e acionamento
  único por posição em 320 e 840 px. Executor IDE, 17 testes aprovados em
  0,341 s. Próxima ação em 2.8 é montar e verificar wheel e sdist locais
  com as mudanças de desenho, telemetria, designer e barra de ações.

- [x] 2.8 Em `.test-env/roteiro/package-20261222-073210`, criados
  wheel e sdist locais, instalados sem índice, cache ou dependências
  em dois ambientes vazios. Conferidos todos os módulos Python byte a
  byte com o workspace e a origem de importação em `-I`. A seleção de
  231 testes extraída do sdist terminou com código 0 nas duas instalações.
  SHA-256 do wheel
  `FC1D306D82B6F27EEF15493A4E3F8BC113968F497691AE2212811F76898F1CB8`
  e do sdist
  `63E0142068AAB6A183772AA6FB8D3FE560B1CE1943E166ECB5EA5BA16A7616E9`.
  Continua pendente o commit limpo. Próxima ação em 1.7 é medir o zoom
  próximo ao limite de 16 vértices em uma curva de grande amplitude.

- [x] 1.7 Criado `--sharp` para duas curvas de grande amplitude entre
  12 e 32 amostras. A regressão reproduziu perda de aceleração com
  15, 12 e 2 vértices. O traço Win32 agora usa o mesmo renderizador
  em todo zoom. O limite de vértices para mover a camada considera
  o painel inteiro. Executor IDE, 130 testes aprovados em 0,224 s.
  Em 150 quadros, p95 de pan e zoom em ms a 192 DPI de 29,078 e
  12,695 para 8,078 e 11,344. A 120 DPI de 15,438 e 14,872 para
  8,817 e 12,685. Em `curva-depois-pan.png`, #6 alinhado nos dois
  picos e intervalo [0, 12). Próxima ação é medir a alternância entre
  camadas quando o percurso visita a mesma posição em quadros seguidos.

- [x] 1.7 No percurso `--sharp`, o fundo mudava 78 vezes a cada
  150 quadros no pan e também no zoom, com a curva em movimento em
  apenas 40 quadros. Agora os quadros repetidos preservam a camada
  móvel até mudar só o cursor. Após aquecimento, zero mudanças de fundo
  nos 150 quadros de cada percurso. Executor IDE, 131 testes aprovados
  em 0,221 s. P95 de pan e zoom de 1,917 e 2,314 ms a 120 DPI, 3,299
  e 4,055 ms a 192 DPI. As quatro capturas `curva-final-*.png` têm
  SHA-256 iguais às de antes dessa correção. Próxima ação em 2.9 é
  verificar os cinco cenários em sequência, contagem GDI e liberação
  da camada ao mudar de painel.

- [x] 2.9 Em 22/12/2026, suíte inicial do executor isolado da IDE com
  949 testes em 48,164 s, 42 ignorados, sem falhas. Reproduzida a
  retenção do bitmap ao substituir um painel por outro no mesmo modo
  CPU ou GL simulado. A troca agora descarta a camada antes da nova
  pintura. Após a correção, 134 testes direcionados, dois ignorados e
  zero falhas. Em `tools.benchmark_panel_memory --sequence --dpi 120`,
  dez percursos de 150 quadros em DIB 960×630, quatro objetos GDI
  ativos e três após cada troca, sem forçar coleta. P95 de pan e zoom
  em ms no normal 6,502 e 5,563, fragmentado 3,069 e 3,800, isolado
  10,897 e 19,245, misto 9,894 e 19,302 e grande amplitude 9,272 e
  11,345. Próxima ação em 1.7 é identificar o custo do zoom isolado e
  misto acima de 16,67 ms na sequência e comparar com passagens avulsas.

- [x] 1.7 No zoom isolado avulso o p95 foi 4,995 ms em 960×442 e
  8,623 ms em 960×630. O perfil da sequência indicou custo em
  `_smooth_curves`, `_curve` e `_cpu_plots`. O envelope com preservação
  de trechos agora lê pares alinhados sem alocar o primeiro nível do
  índice. Em 512 amostras, melhor de cinco séries de 400 leituras,
  isolado de 135,32 para 37,76 µs e misto de 95,40 para 40,66 µs.
  Conferidas 6.300 faixas contra `_gap_points` com semente 170, anéis
  de 2 a 512 posições. Executor IDE, 364 testes de gráficos, cinco
  ignorados e nenhuma falha. Na sequência a 120 DPI, zoom isolado e
  misto com p95 de 18,540 e 20,727 ms. Próxima ação é reduzir cópias
  na composição da camada CPU e conferir a ordem e os pixels dos cartões.

- [x] 1.7 A composição CPU agora recorta as partes fixas entre
  intervalos de curvas sem consultar a identidade de cada comando duas
  vezes. Com larguras alternadas de 512 e 508, melhor de cinco séries
  de 80 quadros, composição isolada de 1.081,90 para 970,23 µs e mista
  de 1.067,96 para 980,08 µs. Verificados três cartões com grupo,
  lacunas, botão e retorno ao cursor. Executor IDE, 136 testes, dois
  ignorados, zero falhas. Os seis PNGs `fatias-*.png` são idênticos
  byte a byte às referências. P95 do zoom isolado, misto e normal de
  3,400, 5,192 e 21,410 ms nessa ordem. O teste com sinal periódico
  revelou que o pan de um período inteiro volta a incorporar curvas
  ao fundo quando só o índice muda na tela. Próxima ação é distinguir
  essa mudança de intervalo de um movimento exclusivo do cursor.

- [x] 1.7 Pan de sinais periódicos. O painel usa os intervalos
  realmente desenhados de cada cartão para distinguir repetição da
  curva e troca exclusiva de cursor. Com períodos de quatro amostras e
  passos alternados de uma e quatro, a camada de fundo mudou em 150 de
  150 quadros antes e em zero depois. P95 de 10,859 para 1,698 ms em
  DIB 960×442 a 120 DPI. Executor IDE, 137 testes, dois ignorados e
  zero falhas. Na sequência 960×630, persistem p95 de 18,227 e 18,635 ms
  no zoom isolado e misto. Próxima ação é medir o zoom misto na passagem
  de 16 para 15 pontos isolados e testar a continuidade da suavização.

- [x] 1.7 Em zoom misto entre 120 e 128 amostras o caminho GDI+
  perdia os 30 pontos isolados quando restavam 15 por cartão. Pontos
  e linhas agora compartilham o lote em todos os níveis. Executor IDE,
  138 testes, dois ignorados, sem falhas. Em 150 quadros alternados,
  p95 nos 75 quadros com 15 pontos de 6,336 para 1,806 ms a 120 DPI e
  de 13,448 para 2,904 ms a 192 DPI. Nas imagens `pontos-depois-*-120.png`
  o cursor #60 está alinhado e os pontos separados das linhas. SHA-256
  das duas imagens com 16 pontos inalterados. Próxima ação em 1.7 é
  verificar o custo de recompor o fundo com menos de 16 vértices no
  painel inteiro, inclusive durante a passagem por uma lacuna completa.

- [x] 1.7 O limite de 16 vértices inicia a camada móvel sem
  interromper o zoom quando sobra uma amostra ou nenhuma leitura
  válida. Testado o retorno ao cursor depois da lacuna. Executor IDE,
  139 testes, dois ignorados e zero falhas. Em 150 quadros alternando
  32 a uma amostra e atravessando uma lacuna, de 120 trocas de fundo
  para zero em cada DPI. P95 de 4,156 para 1,323 ms a 120 DPI e de
  4,610 para 2,064 ms a 192 DPI. Próxima ação em 2.9 é comparar o DIB
  em cache com uma pintura completa independente, inclusive recortes,
  ausência total de leituras, retorno da curva e mudança de escala.

- [x] 2.9 O novo teste Win32 zerou o destino e comparou a pintura
  em cache com um painel novo sem cache, também após apagar só parte
  da curva. As 60 comparações do DIB coincidiram em 96, 120, 144,
  168 e 192 DPI, em seis níveis e posições incluindo lacuna e retorno.
  Executor isolado da Merotec_IDE, suíte completa de 956 testes em
  45,575 s, 914 aprovados, 42 ignorados e nenhuma falha. A confirmação
  em janela permanece aberta. Próxima ação independente em 1.8 é
  permitir idioma e tradução da barra de ações e da paleta por sessão
  sem alterar os identificadores, a busca e a ordem dos comandos.

- [x] 1.8 `Session.set_language` copia um catálogo por sessão com
  retorno ao texto original. A barra, a grade, as dicas, a paleta,
  os anúncios de foco e os nomes da árvore de acessibilidade usam a
  tradução. Verificados filtros, Ctrl+J, ação desativada, ordem, HTML
  escapado, idioma inválido e duas sessões da mesma aplicação. Executor
  IDE, 61 testes, dois ignorados, nenhuma falha. API registrada em
  `docs/api.md`. Próxima ação em 1.8 é estender o catálogo a páginas,
  campos e tabelas sem alterar valores de entrada, chaves e dados.

- [x] 1.8 Páginas, menus, campos, textos estáticos, cabeçalhos e
  paginação usam o catálogo por sessão. O cache da tabela considera
  os cabeçalhos traduzidos mesmo em `refresh(reuse=True)` e na troca
  de catálogo do mesmo idioma. O formulário manteve a chave `nome`,
  o valor Salvar e as opções originais. Células e textos calculados
  não foram traduzidos. Executor IDE, 63 testes, dois ignorados e
  zero falhas. Próxima ação em 2.3 e 3.0 é testar a troca de idioma
  por ação em dois clientes HTTP locais, com reabertura de sessão
  SQLite, e verificar a mesma transição em uma prévia nativa em DIB.

- [x] 2.3 e 3.0 Novo `exemplos/interface/exemplo_idiomas.py` com troca por Ctrl+J.
  A aplicação guarda apenas a escolha do idioma no estado e reaplica
  o catálogo ao reconstruir a sessão. Dois clientes HTTP locais, cinco
  GETs, dois POSTs e nova instância WSGI com o mesmo SQLite temporário.
  Só a sessão selecionada passou a inglês e voltou a português. O valor
  Estação permaneceu intacto. Executor IDE, 23 aprovações em 2,498 s.
  Inspeção das prévias `idioma-320-*.png` e `idioma-840-*.png` em DIB
  confirmou os rótulos e a tabela. Retorno idêntico nas duas larguras.
  Próxima ação em 2.8 é verificar os módulos e o exemplo nos pacotes
  locais e validar as regressões de zoom, idiomas e sessões instaladas.

- [x] 2.8 Pacotes do workspace em `.test-env/roteiro/package-20261222-114512`.
  Duas instalações em ambientes vazios sem índice, dependências ou
  cache. O verificador em `-I` conferiu módulos byte a byte, API e
  tutorial. Exemplo de idiomas conferido no sdist. Por instalação,
  196 testes extraídos do sdist com 194 aprovações, dois ignorados e
  zero falhas em 6,213 e 6,435 s. SHA-256 do wheel
  `e13f542059b9fcafc31a476e786d3b7b8a578c8684d4fb3cae85ad6fb98a1dfd`
  e do sdist
  `ef0884e4be3077349c88aff953515cac35bf246bb6b54a776bc88ae5d2a7012e`.
  Sem publicação. Próxima ação em 2.9 é integrar as mudanças de idioma
  à suíte completa e medir os cinco cenários CPU em ordem inversa
  para distinguir a influência da posição de cada teste no percurso.

- [x] 2.9 Suíte completa do executor isolado da Merotec_IDE após
  internacionalização, 962 testes em 48,575 s, 920 aprovados e 42
  ignorados, código 0. Incluído `--reverse` em `--sequence` na bancada
  local depois do empacotamento. Em DIB 960×630 a 120 DPI, 1.500 quadros
  medidos por ordem, p95 do pan e zoom normais em ms de 4,234 e 7,961
  no início e 17,616 e 21,673 no fim. Zoom isolado e misto de 19,100
  e 17,910 na ordem direta para 4,294 e 7,690 na inversa. Objetos GDI
  de quatro para três nas 20 trocas. A variação acompanha a ordem,
  sem causa física determinada. Próxima ação em 1.7 é medir o custo
  de copiar o DIB inteiro e verificar a pintura parcial das curvas
  com fundo em cache durante pan e zoom prolongados.

- [x] 1.7 DIB completo e faixa lógica de y=72 até 322. Medianas de
  cópia do fundo de 0,216 e 0,087 ms a 120 DPI em passagens separadas.
  Ao comparar pinturas alternadas dos mesmos dados, o recorte mudou a
  cor de um ou dois pixels tanto no pan quanto no zoom a 120 e 192 DPI.
  No segundo quadro de pan a 120 DPI, a cor BGR foi de (61,44,33) para
  (67,48,36) em (218,286). O recorte automático fica pendente.
  Próxima ação é reproduzir com a curva densa e corrigir a diferença
  de coordenadas fracionárias entre pintura completa e parcial.

- [x] 1.7 e 2.9 O teste denso reproduziu a divergência até com
  translação no GDI+. Quando o DIB em cache cobre o pedido na mesma
  escala e dimensão, a superfície CPU agora mantém a origem e limita
  apenas o BitBlt ao destino. Conferidos os pixels externos ao recorte.
  Executor IDE, 141 testes, dois ignorados, sem falhas. Nos percursos
  pareados, 600 comparações completas coincidiram a 120 e 192 DPI.
  P95 da pintura no zoom a 192 DPI de 22,307 ms completa e 20,847 ms
  com recorte. A meta de 16,67 ms continua aberta. Próxima ação é
  verificar o primeiro recorte antes de existir um DIB, inclusive após
  a troca de DPI e de painel, sem exigir uma janela.

- [x] 1.7 Primeiro recorte. Três divergências ao trocar de painel
  sem bitmap anterior foram reproduzidas e corrigidas mantendo a origem
  também no primeiro desenho. Para um recorte interno sem cache o DIB
  vai até as bordas direita e inferior pedidas, com cópia só na região
  invalidada. Conferidos 30 recortes de sinais densos em 120, 192, 144,
  96 e 168 DPI, em três posições de pan, com e sem bitmap anterior.
  Executor IDE, 141 testes em 1,455 s, dois ignorados, nenhuma falha.
  Próxima ação em 2.9 é conferir as mudanças de pintura na suíte e
  nos pacotes reconstruídos, incluindo a alternativa sem GDI+.

- [x] 2.8 e 2.9 Em 22/12/2026, executor isolado da Merotec_IDE com
  timeout de 120 s e Python da `.venv` do projeto,
  `-m unittest discover -s tests -q`, 963 testes em 52,503 s,
  921 aprovados, 42 ignorados e zero falhas. Mais três testes de
  pintura aprovados com GDI+ desativado. Nos dois ambientes locais
  de `.test-env/roteiro/package-20261222-115343`, verificador da API,
  tutorial e módulos conferidos em `-I`. Por instalação, 197 testes,
  195 aprovados e dois ignorados, sem falhas em 8,956 e 8,522 s.
  SHA-256 do wheel
  `51c3b40098356856b41ce2b7d95cc10f169198e90c816710b4f13aaa53aae876`
  e do sdist
  `08fdda6cc1b96d156d2ee9f6476af25046f67935ec9e2275990b9691b2717779`.
  Próxima ação viável em 1.7 é separar os tempos de preparação,
  rasterização e cópia no zoom prolongado do painel normal e medir
  o custo dos cursores em DIB. O p95 sustentado e a validação em
  janela continuam pendentes. Não criar a pausa de conclusão.

- [x] 1.7 Seis séries consecutivas de zoom normal, 150 quadros
  medidos por série a 120 DPI em DIB 960×630 no executor IDE.
  Medianas em ms da primeira para a sexta série, preparação 1,163
  para 5,090, desenho restante 2,632 para 9,510, segmentos dos
  cursores 0,287 para 1,408, restauração do fundo 0,226 para 0,785
  e BitBlt com GdiFlush 0,291 para 0,726. P95 total das séries de
  5,944, 7,736, 6,069, 21,952, 21,797 e 22,390 ms. A variação afeta
  todas as etapas. Próxima ação em 1.7 é comparar a conversão de
  coordenadas densas em float com e sem deslocamento de origem,
  preservando os pixels do zoom e as imagens recortadas.

- [x] 1.7 O caminho GDI+ agora preenche o vetor de floats
  diretamente sem uma tupla por vértice. No trecho de 512 pontos
  do zoom normal a 120 DPI, melhor de cinco séries de 200 conversões,
  de 91,15 para 45,64 µs. Vetores idênticos de 96 a 192 DPI.
  Executor IDE, 141 testes em 1,413 s, dois ignorados e nenhuma falha.
  As seis capturas de pan e zoom `pares-*.png` permaneceram idênticas
  às referências. P95 de zoom isolado, misto e normal de 5,372, 3,838
  e 21,254 ms nessa ordem. Próxima ação em 2.9 é confirmar a revisão
  completa na suíte e nas distribuições com a conversão otimizada.

- [x] 2.9 e 2.8 Revisão de 22/12/2026 após a conversão direta.
  Executor isolado da Merotec_IDE, suíte completa com 963 testes em
  51,882 s, 921 aprovados e 42 ignorados, código 0. Em
  `.test-env/roteiro/package-20261222-115720`, instalações locais
  separadas, verificação em `-I` e 197 testes por instalação, dois
  ignorados e nenhuma falha em 8,957 e 8,660 s. SHA-256 do wheel
  `c8c1c7a57e5fd334571d210a3d784f8f8e9e573da32e79d179ad2f41bcc862ff`
  e do sdist
  `dc7aa9167e5a910769cd763004ff490b09f851a357b246cf0f436c52c01b4e13`.
  Próxima ação viável em 1.7 é isolar o tempo de GdipDrawLines nas
  seis séries de zoom, comparar com o tempo de geração do envelope e
  verificar a variação em quadros de 8.192 e 65.536 amostras. Em 1.8,
  conferir idioma de diálogos e mensagens de validação sem traduzir
  entradas do usuário. A meta sustentada, a janela, as demais provas
  físicas e os marcos abertos até 3.0 impedem a pausa de conclusão.

- [x] 1.7 Em 22/12/2026, `tools.benchmark_panel_memory --profile zoom`
  e `--profile pan` no executor IDE, DIB 960×630 a 120 DPI. Cada
  percurso mede seis séries de 150 quadros após aquecimento. No zoom,
  medianas de GdipDrawLines por série de 2,060, 1,948, 1,926, 6,482,
  6,515 e 6,072 ms. Envelope com coleta em tupla de 0,315, 0,266,
  0,272, 0,913, 0,961 e 1,002 ms. De 8.192 a 65.536 amostras, seis
  quadros por extremo, medianas das linhas de 2,681 para 5,709 ms e
  do envelope de 0,568 para 0,475 ms. P95 total instrumentado na sexta
  série de 22,900 ms no zoom e 18,828 ms no pan. Meta sustentada em
  aberto. 134 testes de camadas e CPU aprovados em 1,719 s. Próxima
  ação em 1.8 é conferir títulos e botões de diálogos nos dois modos
  e na acessibilidade, preservando as mensagens da aplicação. Em 1.7,
  comparar o custo da projeção dos pontos e conferir a imagem em DIB.

- [x] 1.8 Títulos e botões de Dialog e MessageBox usam o catálogo
  na janela lógica, no HTML, nos anúncios e na árvore AT-SPI. Troca
  de idioma com diálogo aberto, foco por Tab, confirmação por Enter,
  caracteres especiais e mensagem de erro igual a uma chave do catálogo
  cobertos. Corpo e valores originais preservados. Executor IDE, 31 testes
  em 1,585 s, zero falhas. Próxima ação é traduzir os erros internos de
  campos e conferir as imagens de diálogo e validação em memória.

- [x] 1.8 Validação de campos obrigatórios, opções, escala e datas
  pelo catálogo da sessão. Entrada malformada de data agora produz
  mensagem estável sem repetir o valor. Validadores personalizados e
  callbacks mantêm seu texto. 33 testes em 1,595 s no executor IDE.
  Inspeção das quatro imagens `.test-env/roteiro/validation-*.png` a
  320 e 840 px mostrou o erro em inglês, foco em Cancel e a entrada
  “Salvar” intacta no corpo do diálogo. Janela real segue pendente.
  Próxima ação em 1.7 é medir a projeção de pontos na escala fixa
  e preservar coordenadas nos limites e no recorte.

- [x] 1.7 LivePlot reutiliza os limites e a amplitude da escala fixa
  ao projetar uma curva. Na entrada de exemplo com 512 pontos do
  envelope já coletados, melhor de cinco séries de 200 chamadas
  sem cache de curva, de 154,88 para 88,85 µs em 8.192 amostras e de
  158,05 para 86,78 µs em 65.536. Escalas extremas, subnormais e
  personalizadas cobertas. Executor IDE, 147 testes em 1,667 s,
  três ignorados, nenhuma falha. Seis PNGs `projection-*.png` de pan
  e zoom idênticos aos `pares-*.png`. P95 de 4,371 e 6,985 ms no
  painel normal em percursos curtos. A medição sustentada continua
  aberta. Próxima ação em 2.9 e 2.8 é validar a suíte completa e
  os dois pacotes com os novos testes de idioma e projeção.

- [x] 2.9 Em 22/12/2026, executor isolado da Merotec_IDE,
  `--timeout 120` e Python da `.venv` do projeto com
  `-m unittest discover -s tests -q`, 970 testes em 53,572 s,
  928 aprovados, 42 ignorados e código 0. Próxima ação em 2.8 é
  conferir módulos, tutorial e regressões nas instalações locais.

- [x] 2.8 Distribuições locais em `.test-env/roteiro/package-20261222-120640`.
  Executor IDE, instalações sem índice, sem dependências e em ambientes
  separados. Com `-I`, módulos conferidos byte a byte, API e tutorial
  aprovados. Testes extraídos do sdist, 446 aprovados por instalação
  em 7,453 e 7,511 s. SHA-256 do wheel
  `88aedca8411cd58ab46c0834d3e5fae33854cd63229ed054deb2a1d642f1be29`
  e do sdist
  `149b2e4318a6cdfe9279525cdf77f7aa381329360d7ca1d938914e5755045db3`.
  Próxima ação em 2.3 e 3.0 é integrar a validação e a confirmação
  ao exemplo de idiomas e reabrir a sessão com o diálogo pendente.

- [x] 2.3 e 3.0 Em `exemplos/interface/exemplo_idiomas.py`, Aplicar valida a estação
  e abre uma confirmação. O teste reabre a aplicação WSGI sobre SQLite
  em cada requisição. A tabela preservou A-12 ao cancelar e passou a
  exibir “Cancelar” após confirmar, com os botões em inglês. Mesma
  sequência na janela lógica. Executor IDE, 28 aprovações em 2,267 s.
  Próxima ação é evitar que Ctrl+J aplique um nome ainda não confirmado
  e verificar a preservação do rascunho ao reabrir a sessão.

- [x] 2.3 e 3.0 Ctrl+J preserva o rascunho sem alterar a estação
  confirmada. Sessões antigas iniciam com a estação já salva. A tabela
  só muda após confirmar. Conferidos cancelamento, rascunho vazio,
  dois clientes HTTP, SQLite e teclado na janela lógica. Executor IDE,
  29 testes aprovados em 2,367 s. Próxima ação em 1.7 é medir seis
  séries sem instrumentar o gerador nem o GDI+ após a nova projeção.

- [x] 1.7 Seis séries de zoom seguidas de seis de pan no mesmo
  processo, 150 quadros medidos por série sem instrumentar as chamadas,
  DIB normal 960×630 a 120 DPI. P95 de zoom de 5,041, 7,095, 5,153,
  20,278, 20,124 e 21,579 ms. P95 de pan de 16,400, 16,163, 15,849,
  15,650, 15,811 e 15,769 ms. O pan ficou abaixo de 16,67 ms nesta
  medição em memória. Zoom sustentado e janela continuam abertos.
  Próxima ação é medir a rasterização de segmentos verticais dos
  cursores e verificar a equivalência dos pixels em DPI fracionário.

- [x] 1.7 Composição BGRA sem laço por canal no rasterizador.
  Segmento tracejado de 136 unidades, 75 posições fracionárias a 120 DPI,
  melhor de cinco séries de 150 desenhos, de 134,14 para 121,57 µs.
  Com posição repetida, de 105,20 para 94,31 µs. A 192 DPI a posição
  repetida variou de 159,32 para 165,37 µs. Cobertos os 256 alfas e
  as seis referências PNG. Executor IDE, 158 testes em 1,711 s,
  três ignorados, nenhuma falha. Próxima ação é separar a fase do
  tracejado da posição horizontal na máscara do cursor e comparar
  com a cobertura geral entre 96 e 192 DPI.

- [x] 1.7 A máscara vertical reutiliza até 32 sequências de linhas
  do tracejado independentemente de x. Em 20 posições a 96, 120, 144,
  168 e 192 DPI, cinco cálculos e 15 reutilizações com os mesmos bytes
  da cobertura geral. No percurso de 75 posições, tempo por segmento
  de 121,57 para 96,79 µs a 120 DPI e de 206,00 para 172,17 µs a
  192 DPI. Executor IDE, 159 testes em 1,703 s, três ignorados e zero
  falhas. Próxima ação em 2.9 é validar a suíte, as imagens de pan e
  zoom e o exemplo de idiomas instalado a partir do sdist.

- [x] 2.9 Em 22/12/2026, executor isolado da Merotec_IDE, timeout
  120 s e Python da `.venv` do projeto, `-m unittest discover -s tests -q`,
  974 testes em 51,934 s, 932 aprovados, 42 ignorados, código 0. As
  seis imagens de pan e zoom coincidiram com as referências. Inspeção
  das seis imagens `station-*.png` em DIB de 320 e 840 px confirmou
  a validação, o foco e a mudança de A-12 só após a confirmação.
  Próxima ação em 2.8 é validar os dois pacotes reconstruídos com a
  nova máscara, a entrada de estação e a compatibilidade de sessões.

- [x] 2.8 Em `.test-env/roteiro/package-20261222-121351`,
  instalações separadas e sem índice com executor IDE. Em `-I`,
  módulos, API e tutorial conferidos. Incluídos testes de rasterização
  e exemplo de idiomas extraído do sdist. Por instalação, 460 testes
  aprovados em 7,495 e 7,367 s. SHA-256 do wheel
  `2d6b09c7ba2a0917a3a29a4e0ac4994f6b1475dbca56bc071c0ae78b4c752d13`
  e do sdist
  `c0e3e5b7f14e7d099b7648a25d2f13837df6dba2ed4ee0d4ae306c8ba9df5498`.
  Próxima ação em 1.7 é medir a nova máscara sob carga prolongada,
  primeiro pan e depois zoom, sem o custo de instrumentação.

- [x] 1.7 Nova máscara, DIB normal 960×630 a 120 DPI em um
  processo, seis séries de 150 quadros medidos por percurso. P95 do
  pan de 4,185, 6,317, 4,191, 4,104, 15,305 e 15,582 ms. Zoom na
  sequência com p95 de 19,734, 20,091, 20,355, 20,167, 20,578 e
  20,872 ms. Meta de 16,67 ms excedida no zoom. Próxima ação é
  agrupar o custo por faixa de amostras e quantidade de vértices
  para localizar os quadros mais lentos.

- [x] 1.7 Executor IDE, 1.200 quadros registrados em
  `.test-env/roteiro/zoom-por-faixa.csv`, com contagem de vértices.
  Nas últimas quatro séries, 173 de 600 quadros passaram de 16,67 ms.
  De 8.192 a 16.383 amostras foram 6 de 84 e de 57.344 a 65.535
  foram 43 de 80. Maior mediana por passo, 18,892 ms com 37.246
  amostras e 1.198 vértices, seguida de 18,887 ms com 64.006 e 1.010.
  Próxima ação é comparar nesses dois passos o traço nativo atual e
  a construção explícita do caminho GDI+, verificando bytes e tempo
  antes de decidir sobre qualquer mudança.

- [x] 1.7 Comparação de GdipDrawLines e GdipCreatePath com
  GdipAddPathLine2 e GdipDrawPath no executor IDE. Quarenta pares
  alternados por caso em DIB com 37.246 e 64.006 amostras, a 120 e
  192 DPI. Os quatro pares de imagens coincidiram. A 120 DPI as
  medianas foram 2,356/2,345 e 2,903/3,131 ms e a 192 DPI foram
  3,175/3,169 e 4,276/4,263 ms. Mantido o traço direto. Próxima
  ação é medir os canais separadamente e estimar o limite de ganho
  de desenhá-los ao mesmo tempo, antes de criar recursos adicionais.

- [x] 1.7 Canais em DIBs separados a 120 DPI, 100 pares
  alternados no executor IDE. Para 37.246 amostras, medianas de 1,632
  e 0,678 ms por canal. Para 64.006, de 2,083 e 1,108 ms. A soma em
  série e a execução com uma thread auxiliar mediram 2,319/2,403 e
  3,225/3,343 ms, ainda sem custo de juntar as imagens. As duas metades
  coincidiram com o desenho completo. Sem ganho, mantido um só DIB.
  Próxima ação viável em 1.7 é localizar o custo do canal de entrada
  por faixa de frequência e verificar se há vértices redundantes que
  possam sair sem alterar extremos, lacunas ou pixels. Em 1.8, conferir
  tradução dos controles de data e dos botões da barra de título.
  Zoom sustentado, janela e validações físicas seguem pendentes.

- [x] 1.7 Para os 76 passos distintos de zoom da entrada a
  120 DPI, nenhum dos 35.475 vértices em float repetiu o anterior e
  não houve três pontos consecutivos colineares. Em 25 desenhos por
  caso, medianas de 1,742 e 1,881 ms para o sinal composto a 37.246
  e 64.006 amostras. Com apenas a senoide lenta, 0,827 e 1,192 ms.
  Com a rápida, 1,282 e 1,127 ms. Não há pontos redundantes nesse
  percurso para remover sem aproximar a curva. Preservar o traçado.
  Próxima ação viável em 1.8 é conferir o idioma dos nomes acessíveis
  dos botões da janela e do calendário em memória.

- [x] 1.8 Calendário e barra de título. As iniciais dos dias
  acompanham o catálogo e os anúncios e a árvore AT-SPI identificam
  a data ISO e a troca entre Maximizar e Restaurar. Corrigida a
  configuração do teste para ativar o cabeçalho nativo. Quatro prévias
  `calendar-*.png` em DIB a 320 e 840 px conferidas com 29/02/2024
  selecionado nos dois idiomas. Executor IDE, 64 testes em 0,488 s,
  dois ignorados e zero falhas. Próxima
  ação em 2.9 é validar a suíte após alterar o papel de acessibilidade
  e conferir a importação em instalações independentes.

- [x] 2.9 Em 22/12/2026, executor isolado da Merotec_IDE com
  `--workspace` no projeto, `--timeout 120` e Python da `.venv`
  com `-m unittest discover -s tests -q`. 976 testes em 51,016 s,
  934 aprovados e 42 ignorados, código 0. `git diff --check` sem
  erros nos arquivos rastreados desta revisão. Próxima ação em 2.8
  é validar os pacotes com a galeria, calendário e barra de título.

- [x] 2.8 Em `.test-env/roteiro/package-20261222-122033`,
  executor IDE com duas instalações isoladas sem índice ou dependências.
  Verificação em `-I` dos módulos instalados, API e tutorial. Galeria,
  calendário, idiomas, rasterização, CPU e integração incluídos nos
  472 testes aprovados em cada instalação, em 7,755 e 7,511 s.
  SHA-256 do wheel
  `7da4e22046cc85f8fbe1ab16ef56785e94d2723268e320ef9fa83ac3216f8718`
  e do sdist
  `a959e09bab0110b351c103bb2e1e2dbe902d0797384b55a6dcf3918f25a18d74`.
  Próxima ação viável em 1.7 é medir separadamente a pintura de texto
  dos dois cursores e a criação das fontes no zoom denso, verificando
  a liberação de objetos GDI após mudar o DPI. Em 1.8, verificar os
  rótulos da busca de texto e avisos do editor no catálogo da sessão.
  P95 sustentado de zoom, janela real, Linux e bancada permanecem
  abertos. A seção até 3.0 ainda não justifica a pausa de conclusão.

- [x] 1.7 Em 22/12/2026, fontes dos cursores CPU reutilizadas com o
  bitmap quando a grade permanece igual. Em 100 quadros alternando
  37.246 e 64.006 amostras a 120 DPI, mediana dos quatro textos de
  113,9 para 91,8 µs, incluindo criação de fontes de 13 para 0 µs.
  Nas trocas 120, 192, 96 e 120 DPI, oito objetos GDI ativos, cinco
  após liberar a camada. Os 20 DIBs de pan e zoom entre 96 e 192 DPI
  coincidiram com os hashes em `.test-env/roteiro/cursores-antes.json`.
  Executor IDE, 137 testes aprovados após simular a cópia sem janela.
  Em `--sequence --dpi 120`, seis objetos com camada e três sem ela
  nos dez percursos. P95 normal 4,183/6,882 ms em pan/zoom. Zoom com
  pontos isolados e mistos ainda acima da meta em 17,505 e 18,880 ms.
  Próxima ação em 1.8 é traduzir a busca e os avisos da área de
  transferência. Em 1.7, medir o custo dos círculos em ambas as cenas.

- [x] 1.8 Busca e substituição nativas. Rótulos, instruções, posição,
  contagem e falhas de cópia e colagem usam o catálogo. A busca aberta
  acompanha a troca de idioma sem modificar os termos. Corrigidos
  cortes em “Replace with” e nos botões a 320 px com duas fileiras.
  Prévias `busca-*.png` em DIB a 320 e 840 px conferidas. Executor IDE,
  54 testes em 0,158 s, dois ignorados, sem falhas. Próxima ação em 1.7
  é medir o desenho de pontos isolados e mistos. Depois, em 1.8,
  expor o foco e os comandos da busca à acessibilidade em memória.

- [x] 1.7 DIB 960×630 a 120 DPI, três pares de zoom alternados
  no mesmo processo pelo executor IDE. P95 de 4,085/4,475, 5,496/3,702
  e 3,990/18,157 ms para isolados/mistos. No último misto, 80 círculos
  e 80 linhas por quadro na mediana, com 1,206 e 2,473 ms nas chamadas
  nativas contra 0,287 e 0,662 ms no primeiro. CPU do processo dividida
  pelo tempo decorrido de 0,998 no último. A lentidão também atingiu
  as linhas. Próxima ação é medir o orçamento de desenho sob cadência
  de 60 Hz, separando espera e tempo de trabalho em pan e zoom.

- [x] 1.7 `tools.benchmark_panel_memory --paced pan` e `--paced zoom`
  separam trabalho e atraso da espera a 60 Hz. Quinze testes de
  camadas aprovados. Em um processo IDE a 120 DPI, seis séries de
  150 quadros por percurso. Pan de 59,9 a 60,0 FPS, p95 de trabalho
  de 11,874 a 16,219 ms, 9/900 acima de 16,67 ms e 37/900 atrasados.
  Zoom de 57,0 a 57,6 FPS, p95 de trabalho de 19,861 a 20,606 ms,
  323/900 acima do orçamento e 359/900 atrasados. P95 de intervalo
  acima da meta nos dois percursos. Próxima ação em 1.7 é medir o
  custo de recompor cada canal em recortes, sem mover a origem do DIB.
  Em 1.8, corrigir o Ctrl+X do Win32 que remove o texto antes de saber
  se a cópia foi aceita. Depois verificar o foco acessível da busca.

- [x] 1.7 Em 22/12/2026, `tools.benchmark_panel_memory --clips pan`
  e `--clips zoom` alternam quadro inteiro e metades sem deslocar o DIB.
  O Win32 descarta curvas dinâmicas totalmente externas ao recorte e
  preserva a camada fixa. Executor IDE, 150 quadros por percurso a 120 DPI.
  Medianas em ms (inteiro, esquerda, direita) no pan de 2,337/2,212/2,206
  para 2,733/2,335/1,456 e no zoom de 3,701/3,555/3,684 para
  3,151/2,398/1,559. Sem ganho demonstrado no pan à esquerda. São tempos
  de repintura sem geração do quadro. 17 testes em 2,067 s, incluindo
  as metades recompostas pixel a pixel a 96, 120, 144, 168 e 192 DPI.
  Próxima ação em 1.8 é proteger o Ctrl+X no Win32 e conferir o foco da
  busca. Em 1.7, medir se a geração ou a pintura domina o zoom a 60 Hz.

- [x] 1.8 Em 22/12/2026, Ctrl+X no Win32 só recorta após confirmação
  da cópia pelo sistema. Ctrl+C e Ctrl+V também usam os avisos do editor
  ativo. Seleções com NUL são recusadas para evitar truncamento. Executor
  IDE, sete testes de busca em 0,100 s. Falhas simuladas de abertura e
  transferência preservaram texto, seleção e cópia anterior em memória.
  Conferidos liberação do buffer e desfazer após sucesso. Próxima ação
  é expor os campos e comandos da busca ao AT-SPI e ao UI Automation.

- [x] 1.8 Em 22/12/2026, a busca expõe dois campos e cinco botões
  com nomes traduzidos, foco único e anúncio de estado sem revelar
  os termos. AT-SPI simulado executou Todas e Fechar e rejeitou uma
  ação após o fechamento. UI Automation em memória conferiu foco e
  coordenadas a 320 e 840 px, 120 e 192 DPI. Dez testes de busca
  passaram em 0,127 s no executor IDE. Leitor real continua pendente.
  Próxima ação em 1.7 é separar geração e pintura nos quadros acima
  do orçamento a 60 Hz.

- [x] 1.7 e 2.9 Em 22/12/2026, suíte isolada IDE após as alterações de
  recortes, edição e acessibilidade, 987 testes em 55,340 s, 42 ignorados,
  zero falhas. Em seguida, `--paced` separou geração e pintura, com 17
  testes de camadas em 2,073 s. DIB 960×630 a 120 DPI, seis séries de
  150 quadros por percurso a 60 Hz. Trabalho acima de 16,67 ms em 16/900
  no pan e 343/900 no zoom, sempre com pintura mais longa. Nos excessos
  do zoom, medianas por série de 4,816 a 5,176 ms na geração e 13,486
  a 14,098 ms na pintura. P95 de trabalho de 19,988 a 22,410 ms no zoom.
  Próxima ação é medir a restauração do fundo estático por faixa e a
  cópia ao destino, mantendo a referência de pixels inteira.

- [x] 1.7 Em 22/12/2026, a restauração do fundo CPU copia apenas
  as linhas do recorte sem alterar a origem do DIB. Executor IDE,
  18 testes em 2,069 s, primeira e última linha, faixas sobrepostas,
  ordem inversa e quadro completo posterior de 96 a 192 DPI.
  `.test-env/roteiro/faixas_cpu.py`, 150 pares alternados por percurso,
  terço central a 120 DPI. Medianas da restauração em µs no pan de
  174,9 para 49,4 e no zoom de 186,9 para 50,8. BitBlt com GdiFlush
  de 73,7 para 56,3 e de 76,6 para 58,3 µs. A 192 DPI, restauração
  do zoom de 2.232,2 para 702,4 µs, cópia final de 531,0 para 607,8.
  Ganho restrito a recortes. Próxima ação portátil em 1.7 é verificar
  se a composição IME do Wayland respeita o foco da busca sem expor
  nem alterar o documento por engano.

- [x] 1.7 Em 22/12/2026, reproduzido no Wayland simulado um lote
  IME antigo inserido na busca reaberta. Cada abertura agora cria
  campos próprios. Verificados contexto UTF-8, preedição, troca
  entre campos e suspensão nos botões sem enviar o documento.
  Executor IDE, 29 testes Wayland em 0,132 s com dois ignorados e
  dez de busca em 0,418 s sem falhas. Próxima ação é proteger o
  recorte no Wayland quando wl-copy falha e preservar o modo interno
  quando o utilitário está ausente.

- [x] 1.7 Em 22/12/2026, Ctrl+X no Wayland confirma wl-copy antes
  de remover texto. Falha ou demora excessiva preserva a seleção e
  informa o editor ativo. Ctrl+C ainda conserva a cópia interna na
  falha e a ausência dos utilitários mantém o recorte e a colagem
  internos. Adaptador temporário compartilhado com Win32. Executor
  IDE, 31 testes Wayland em 0,081 s com dois ignorados, dez da busca
  em 0,131 s e nenhuma falha. Próxima ação em 2.9 é revalidar a
  suíte completa após a restauração por faixa e os ajustes de IME.

- [x] 2.9 Em 22/12/2026, executor isolado da Merotec_IDE com
  `-m unittest discover -s tests -q`, 992 testes em 58,901 s,
  950 aprovados e 42 ignorados. Código 0. Documentados foco, edição,
  contexto do IME e falhas de transferência em `docs/api.md` e
  `docs/v1.md`. Quatro testes de documentação em 0,069 s e
  `git diff --check` sem erros. Próxima ação em 1.7 é verificar
  se o cálculo da região alterada pode limitar a repintura ao
  movimento de curvas e cursores quando a grade permanece fixa.

- [x] 1.7 Em 22/12/2026, o cálculo automático de dano Win32 usa
  uma faixa que cobre traços antigos e novos, cursores e rótulos
  quando a grade CPU não muda. Invalidações explícitas continuam
  respeitando a área solicitada. Executor IDE, 19 testes em 4,842 s.
  Comparação de pixels em 90 quadros nos cinco DPIs. Em
  `.test-env/roteiro/dano_cpu.py`, 150 pares alternados por percurso.
  A faixa ocupou 43,2% da altura a 120 DPI. Mediana de pintura em ms
  com cálculo de dano no pan de 2,701 para 2,552 e no zoom de 2,971
  para 2,819. A 192 DPI, p95 do zoom de 21,555 para 19,678 ms.
  Próxima ação em 1.7 é validar a faixa com lacunas, pontos isolados,
  mudanças de tema e troca de painel, seguida da suíte completa.

- [x] 1.7 e 2.9 Em 22/12/2026, os 20 testes de camadas em 7,371 s
  incluem comparação de pixels em 162 quadros com sinais densos,
  fragmentados, isolados, mistos e de grande amplitude. A troca
  de tema ou painel recompôs o fundo inteiro. Executor isolado IDE,
  suíte completa com 994 testes em 62,684 s, 952 aprovados e 42
  ignorados, código 0. Próxima ação é comparar a faixa automática
  e o desenho inteiro sob a mesma cadência de 60 Hz em memória.

- [x] 1.7 Em 22/12/2026, `.test-env/roteiro/cadencia_faixa.py`
  comparou desenho inteiro e faixa automática em três séries de
  150 quadros por modo a 60 Hz, alternando a ordem a 120 DPI. Zoom
  acima do orçamento de 162/450 para 114/450, p95 de trabalho de
  19,724–20,531 para 18,959–19,546 ms. No pan, excessos de 0/450
  para 7/450, atrasos incluindo espera de 26/450 para 10/450.
  O pan não melhorou de forma consistente. A meta do zoom continua
  aberta. Modos `--clips` e `--paced` documentados no README e
  conferidos no `--help`, quatro testes de documentação em 0,055 s.
  Próxima ação em 1.7 é verificar se excluir rótulos idênticos do
  cálculo da faixa reduz o custo do zoom sem deixar pixels antigos
  quando o cursor se move, muda de valor ou cruza uma lacuna.

- [x] 1.7 Em 22/12/2026, o Win32 compara os rótulos em ordem
  sem depender do número de segmentos. Quando mudam, a faixa inclui
  as leituras antigas e novas. 21 testes de camadas em 10,106 s,
  incluindo transição do cursor para uma lacuna e comparação de
  pixels com o quadro inteiro. A 120 DPI, a altura média no zoom
  caiu de 43,2% para 28,3%. Na nova comparação de 450 quadros por
  modo, zoom inteiro e faixa excederam o orçamento em 205 e 157,
  pan em 34 e 24. P95 de trabalho no zoom por faixa de 19,380
  a 20,811 ms. A variação entre rodadas impede atribuir ganho de
  tempo aos rótulos isoladamente. Próxima ação em 2.9 é validar a
  suíte com esta redução de área e conferir o diff final.

- [x] 2.9 Em 22/12/2026, após a revisão dos rótulos, suíte completa
  com a venv da Merotec_IDE e o Python da .venv do projeto em
  `-m unittest discover -s tests -q`. 995 testes em 64,517 s,
  953 aprovados e 42 ignorados. Código 0 e `git diff --check` limpo.
  Próxima ação em 1.7 é conferir a mesma comparação de pixels por
  faixa com o GDI+ indisponível, usando o desenho alternativo GDI.

- [x] 1.7 Em 22/12/2026, seis testes de repintura em 10,520 s
  com `_plot_gdiplus` indisponível apenas no processo de teste.
  O GDI preservou os pixels dos recortes, inclusive nas lacunas,
  na troca de DPI e no retorno à pintura completa. Executor IDE,
  código 0. Próxima ação viável em 1.7 é medir separadamente no
  zoom o custo de calcular a faixa e de converter os vértices para
  GDI+, verificando se os limites verticais podem ser obtidos
  durante a projeção sem uma segunda passagem pelos pontos.
  Em 1.8, conferir o foco da busca ao abrir e fechar uma caixa
  de diálogo com UI Automation e AT-SPI simulados. A meta de
  16,67 ms, a janela real, Linux físico e a bancada permanecem
  em aberto. A seção até 3.0 ainda não foi concluída.

- [x] 1.7 Em 22/12/2026, `tools.benchmark_panel_memory --profile zoom
  --dpi 120` passou a separar cálculo da faixa e conversão para PointF
  na repintura automática. Seis séries de 150 quadros após aquecimento,
  medianas por série de 0,105 a 0,490 ms para a faixa, de 0,182 a
  0,839 ms para os vértices e de 2,058 a 6,191 ms para GdipDrawLines.
  Executor isolado IDE, 21 testes de camadas em 14,267 s, código 0.
  Próxima ação é obter os extremos verticais ao transladar a curva
  para o painel e comparar o custo combinado da translação e do dano.

- [x] 1.7 Em 22/12/2026, curvas com pelo menos 16 vértices guardam
  os extremos verticais ao passar para coordenadas da janela. A faixa
  e o recorte Win32 reutilizam esses limites. Trechos curtos continuam
  sem metadados. 146 testes de cache CPU e camadas em 9,816 s, incluindo
  pixels em cinco DPIs. Em `.test-env/roteiro/limites_cpu.py`, três
  séries alternadas de 150 pares por percurso deram faixas idênticas.
  Medianas de geração mais dano em ms no zoom de 0,925/0,941/3,938
  para 0,871/0,877/3,664 e no pan de 1,212/0,914/4,242 para
  1,126/0,857/3,929. Sem pintura nessa comparação. O p95 oscilou.
  Próxima ação em 2.9 é rodar a suíte completa e em 1.8 conferir o
  foco da busca durante a abertura e o fechamento de diálogos.

- [x] 2.9 Em 22/12/2026, suíte completa após os limites verticais,
  997 testes em 61,842 s, 955 aprovados e 42 ignorados. Executor
  isolado da Merotec_IDE, código 0 e `git diff --check` limpo.
  Próxima ação em 1.8 é reproduzir a perda de foco ao fechar o
  diálogo sobre a busca e conferir pedidos de foco atrasados.

- [x] 1.8 Em 22/12/2026, testes simulados reproduziram a perda do
  foco no AT-SPI e o retorno indevido a um botão de diálogo antigo
  na UI Automation. A busca continua fechando ao abrir o diálogo.
  Ao sair do último, o editor de origem recupera o foco se continuar
  disponível na mesma página. AT-SPI avisa quando o nó em foco sai
  da árvore. UI Automation descarta pedidos da árvore anterior à
  troca do diálogo. Documentado em `docs/api.md`. Executor IDE,
  31 testes em 0,892 s, código 0. Leitores reais seguem pendentes.
  Próxima ação em 1.7 é comparar conversões para PointF nos mesmos
  quadros de zoom e pan, exigindo igualdade byte a byte em cinco DPIs.

- [x] 1.7 Em 22/12/2026, conversão de PointF com `struct.pack`
  para o traço GDI+ síncrono. Executor IDE, 23 testes de camadas em
  8,595 s. Em `.test-env/roteiro/pointf_cpu.py`, 150 quadros por
  percurso e DPI (96 a 192), 1.500 comparações com bytes idênticos.
  Mediana/p95 da conversão em µs no pan de 133,1/182,4 para
  99,8/137,8 e no zoom de 112,8/176,1 para 86,6/134,9. O ganho
  custa memória temporária. No traço mais longo, 645 vértices, o
  pico no tracemalloc subiu de 6.021 para 60.542 bytes. Próxima
  ação é medir novamente a cadência de 60 Hz com faixa automática
  e verificar se há crescimento de memória após várias séries.

- [x] 1.7 Em 22/12/2026, `--paced pan --bands` e `--paced zoom
  --bands` medem o painel com faixa a 60 Hz em memória. A 120 DPI,
  seis séries de 150 quadros por modo. Pan com p95 de trabalho de
  12,049 a 14,885 ms e 1/900 acima de 16,67 ms. Zoom de 11,474
  a 19,983 ms, 151/900 acima e cinco séries com p95 fora da meta.
  Quatro testes de medição e documentação em 0,273 s. Executor IDE,
  `.test-env/roteiro/memoria_faixa.py`, oito percursos alternados,
  113,13 s. Após coleta, do segundo ao quarto zoom o tracemalloc
  passou de 3.331.408 a 3.337.656 bytes. Maior pico de 3.805.183.
  Próxima ação é localizar o crescimento residual em amostras de
  alocação e revalidar a suíte completa na etapa 2.9.

- [x] 1.7 Em 22/12/2026, o rastreamento iniciado após a criação
  da janela atribuía a diferença a `plot.py` na projeção de pares.
  Rastrear desde a carga dos sinais excedeu 120 s na análise final.
  Em `.test-env/roteiro/origem_faixa.py`, iniciando antes da criação
  do painel e depois da carga dos sinais, seis pares de 30 quadros
  de pan e zoom em 34,28 s. Do segundo ao sexto par, projeção de
  103.376 a 102.984 bytes e total de 3.320.311 a 3.318.759 bytes.
  Sem crescimento persistente nessa amostra. Teste de liberação por
  referência fraca passou em 0,124 s com sinais fragmentados. Próxima
  ação em 2.9 é validar o conjunto de alterações com a suíte completa.

- [x] 2.9 Em 22/12/2026, executor isolado da Merotec_IDE,
  `--workspace` no projeto e `--timeout 120`, Python da `.venv`
  com `-m unittest discover -s tests -q`. 1.004 testes em 64,521 s,
  962 aprovados e 42 ignorados, código 0. `git diff --check` limpo.
  Próxima ação em 1.8 é conferir em DIB o foco antes, durante e
  depois do diálogo, comparando a apresentação com a árvore AT-SPI.

- [x] 1.8 Em 22/12/2026, `.test-env/roteiro/foco_dialogo.py`
  verificou Trocar por, Cancelar e Texto na árvore AT-SPI. Três DIBs
  de 360 × 430 confirmaram o cancelamento e o foco no documento.
  A prévia inicial revelou dois cursores simultâneos na busca e no
  documento. Próxima ação é ocultar o cursor do documento durante
  a busca, preservando a seleção das ocorrências e a rolagem.

- [x] 1.8 Em 22/12/2026, reproduzidos dois cursores em SVG. O
  documento agora conserva a posição e os marcadores da seleção sem
  exibir foco ou cursor de edição enquanto a busca está aberta.
  Teste com Field e TextArea após oito linhas, incluindo Tab e Esc.
  Executor IDE, 60 testes em 0,196 s com dois ignorados. Refeitas e
  inspecionadas as prévias `.test-env/roteiro/foco-dialogo-0.png`,
  `-1.png` e `-2.png`. Um cursor em Trocar por, foco no botão Cancelar,
  depois cursor somente no documento. Próxima ação em 2.9 é validar
  a suíte após essa correção visual e revisar o diff.

- [x] 2.9 Em 22/12/2026, suíte completa após a correção dos dois
  cursores com a venv da Merotec_IDE, executor isolado e Python da
  `.venv` do projeto. 1.005 testes em 63,592 s, 963 aprovados e
  42 ignorados, código 0. `git diff --check` sem erros. Próxima ação
  viável em 1.7 é cronometrar GdipDrawLines por canal nos quadros
  de zoom acima de 16,67 ms a 60 Hz com faixa, separando geração,
  conversão e pintura sem materializar o gerador de envelope. Comparar
  com o percurso sem instrumentação. Janela real, Linux, leitores de
  tela e bancada continuam pendentes. A seção até 3.0 segue aberta.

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
  `exemplos/interface/exemplo_comandos.py` ao lado de `test_commands.py`.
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
  ao fluxo de ações. Exemplo em `exemplos/interface/exemplo_comandos.py` e testes em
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

### Wayland direto — critérios de validação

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

Execute `python -m exemplos.cenas.exemplo_primeira_pessoa --gl` para testar a etapa 1.3.
Sem a opção, a partida continua vetorial. O modo OpenGL mantém a malha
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

Execute `python -m exemplos.cenas.exemplo_primeira_pessoa --gl --pbr --stats`. Use WASD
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
  da GPU em movimento, use `python -m exemplos.cenas.exemplo_primeira_pessoa --pbr --render-scale 75`.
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
`python -m exemplos.cenas.exemplo_primeira_pessoa --pbr --render-scale 75 --render-lead-ms 15 --stats`.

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
`python -m exemplos.cenas.exemplo_primeira_pessoa --pbr --render-scale 75 --render-lead-ms 14 --target-fps 66 --stats`.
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

### Etapas 4 a 8 • integração 1.4.0

O [Studio 3D](docs/studio3d.md) compartilha cenas JSON com a prévia Scene3D
e o exemplo opcional `exemplos/cenas/exemplo_play3d.py`. A Aurora continua no motor original.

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

Aplicações de uso geral com páginas, formulários, ações e tabelas no desktop e na web local. Os exemplos são `exemplos/interface/exemplo_universal.py` e `exemplos/interface/exemplo_galeria.py`. A prévia inclui persistência JSON opcional, VectorView e os controles descritos no README.

A prévia inclui transporte Wayland direto sem SDL2, abas com campos, navegação pelo catálogo de arquivos, transições de página, árvores de acessibilidade opcionais, renderização OpenCL de quadros com fonte própria e edição de grupos Unicode comuns. Consulte as opções no README.

### Validação restante

- Exercitar leitores de tela reais, ações acessíveis e edição de texto. Confirmar o comportamento de múltiplas janelas e a atualização das árvores com diálogos abertos.
- Validar em Linux físico, com diferentes compositores e monitores. Na 1.1.0, testar a integração com wl-clipboard, IMEs e escalas fracionárias em sessões distintas. O teste em WSL confirma a resposta do compositor após o envio do quadro.
- Ampliar a segmentação Unicode e a composição de escritas complexas. Comparar a qualidade e o custo de OpenCL e CPU em mais dispositivos. X11, texto do sistema e SVG bruto permanecem fora do renderizador OpenCL de quadros.

### Revisão de regressões

- Cobertos em testes de fonte e edição os acentos decompostos, larguras variáveis, linhas longas de diálogos, cursor e seleção, finais de linha CRLF e preservação de refazer após exclusão sem efeito.
- O decodificador de miniaturas verifica assinatura e posição do cabeçalho PNG.
- O editor indica conteúdo oculto à esquerda e agrupa acentos e sequências emoji comuns ao mover, selecionar e apagar.

## Entrega 0.5.0.dev1

- Disponíveis em prévia os símbolos de processo, seletor, grupos, telemetria, fila, transições e janela nativa com edição de cor. Consulte `exemplos/automacao/exemplo_processos.py`.
- Pendências para estabilização incluem métricas reais de fonte, leitor de tela, ensaio contínuo de uma hora com latência e memória, comparação de imagens e confirmação da matriz de testes no GitHub Actions.

Objetivo: criar interfaces industriais componíveis em Python. A aplicação fornece dados e ações. A biblioteca define componentes, desenho, disposição, temas e eventos. A superfície de exibição fica isolada.

## 0.2 • Primeiro núcleo independente

- Preservar Signal, histórico limitado, limites e três paletas. Eliminar a dependência de Tcl/Tk.
- Compor instrumentos em Dashboard, desenhar em SVG e permitir extensões por Instrument. Oferecer visualização local opcional com comandos Python.
- Aceite: instalar o wheel em diretório limpo, gerar SVG sem monitor, verificar XML, perda de dados, alarmes e comandos da simulação. Inspecionar a interface em navegador separadamente.

## 0.3 • Desktop Linux e acessibilidade

- Controle Toggle disponível no navegador e no X11 com estado textual, ativação por teclado e exemplo de pausa em `exemplos/interface/exemplo_controles.py`. O navegador expõe o estado por `aria-pressed`. A verificação com leitor de tela continua pendente.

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
- [x] Retomada 21/12/2026: executor isolado da Merotec_IDE, usando a venv
  da IDE e a .venv do projeto, passou 891 testes em 51,115 s, com 38
  ignorados e código 0; AppData ficou em `.merotec_system_ai/test_runtime`.
  Os E2E CPU cobrem refresh do Heatmap com lacuna após volta do anel e
  persistência/recuperação de validação em `session_db`. Não repetido
  `async170.json`; executor local não modificado. A inspeção em janela do
  zoom/pan CPU, Linux físico e GPU continuam pendentes. Wheel e sdist do
  workspace passaram pelo verificador isolado; repetir a partir de commit
  limpo só depois de existir um commit de distribuição. Próxima ação:
  retomar as verificações condicionadas quando surgir acesso novo.

- [x] 3.0 Em 21/12/2026, `Heatmap` passou a aceitar `LivePlot` e ler as
  amostras mais recentes retidas após a volta do anel. Uma sessão de dois
  canais com origem 800 foi reproduzida em lotes 7/7/6; o cursor ficou no
  mesmo índice com uma lacuna apenas no canal A. A matriz 4×3 preservou a
  lacuna no CSV e a superfície SVG CPU emitiu dois polígonos válidos. O E2E
  direcionado passou com 7 testes em 0,521 s. Executor isolado IDE: suíte
  completa com 892 testes em 51,735 s, 38 ignorados, código 0. Próxima ação:
  confirmar atualização do mesmo Heatmap `LivePlot` pela interface HTTP local;
  janela, Linux físico e GPU continuam pendentes.

- [x] 3.0 Em 22/12/2026, a atualização HTTP do `Dashboard` alimentou um `Heatmap` ligado a `LivePlot` com capacidade 4. Quatro GETs avançaram o anel; a lacuna permaneceu na matriz final `((None, 10.0), (4.0, 7.0))`, enquanto o valor inicial descartado não reapareceu no SVG HTML. O teste E2E direcionado passou (8 testes em 0,593 s); o executor isolado da IDE passou 893 testes em 62,004 s, 38 ignorados, código 0. Corrigida uma asserção inicial que esperava a cor do valor já descartado. Próxima ação executável: confirmar que CSV e malha 3D derivados do mesmo estado HTTP preservam a lacuna.

- [x] 3.0 Em 22/12/2026, o E2E percorreu atualização HTTP, `LivePlot` circular de capacidade 8, `Heatmap` 2×3, CSV e `Scene3D`/SVG a partir das mesmas oito atualizações. A retenção removeu a amostra inicial; a lacuna permaneceu na primeira célula da matriz e do CSV, e a malha manteve uma face no retângulo completo adjacente. Os 8 testes E2E passaram em 0,736 s; executor isolado da IDE: 893 testes em 54,386 s, 38 ignorados, código 0. Próxima ação executável: validar a alimentação do mesmo percurso pelo `DataStream` em lotes, sem hardware.

- [x] 3.0 Em 22/12/2026, a alimentação do E2E veio de `DataStream.push_many`; quatro GETs drenaram lotes de duas amostras para `LivePlot.extend`. Estatísticas finais: 8 recebidas, 8 entregues, zero descartes e fila vazia. Matriz, CSV e malha 3D/SVG mantiveram a mesma lacuna após retenção circular. Os 8 E2E passaram em 0,564 s; executor isolado da IDE: 893 testes em 54,699 s, 38 ignorados, código 0. Próxima ação portátil: provar a inicialização e o percurso básico sem tentativas de importar NumPy, Pandas ou SciPy opcionais.

- [x] 1.9 Em 22/12/2026, uma subprocesso `python -S` instalou um bloqueador de importação e percorreu `DataStream` → `LivePlot` → `Heatmap` → CSV/SVG. Não houve tentativa de importar NumPy, Pandas ou SciPy; lacuna e valores permaneceram corretos sem site-packages. O teste isolado passou em 0,263 s; executor IDE: 894 testes em 52,541 s, 38 ignorados, código 0. Próxima ação executável em 2.1: tornar operações imutáveis de mover/substituir reversíveis por desfazer/refazer e validar a restauração dos pesos em grade aninhada.

- [x] 2.1 Em 22/12/2026, `LayoutDesigner` passou a manter histórico imutável de snapshots para `move` e `replace`, expor `can_undo`/`can_redo` e restaurar operações aninhadas com os pesos originais. A API foi documentada em `docs/api.md`. Dez testes de designer passaram em 0,025 s; executor isolado da IDE: 895 testes em 52,197 s, 38 ignorados, código 0. Próxima ação executável: verificar que uma edição feita após `undo` descarta a ramificação antiga de `redo`.

- [x] 2.1 Em 22/12/2026, `test_edit_after_undo_discards_the_old_redo_branch` confirmou que uma substituição após `undo` limpa o `redo` anterior, preserva os pesos e pode ser desfeita e refeita como a nova ramificação. Os 11 testes de designer passaram em 0,025 s; executor isolado da IDE, suíte completa com 896 testes em 50,297 s, 38 ignorados e código 0. A primeira execução apontou uma expectativa incorreta sobre `can_redo` após desfazer a nova ramificação; a asserção foi corrigida e ambos os percursos ficaram cobertos. Próxima ação executável: confirmar que a prévia nativa e Web renderiza a ramificação refeita.

- [x] 2.1 Em 22/12/2026, `test_preview_renders_the_reapplied_branch_on_both_surfaces` confirmou que SVG nativo e HTML Web refletem a substituição após `undo` e `redo`, sem manter o texto anterior. Os 12 testes de designer passaram em 0,024 s; executor isolado da IDE, suíte completa com 897 testes em 51,713 s, 38 ignorados e código 0. Próxima ação executável: verificar a ramificação de uma edição aninhada com pesos e irmãos preservados.

- [x] 2.1 Em 22/12/2026, `test_nested_branch_keeps_weights_and_sibling_layout` confirmou que mover após `undo` em grade aninhada descarta o `redo` antigo, preserva o irmão externo e aplica pesos `(2, 6, 4)` ao refazer. Treze testes de designer passaram em 0,031 s; executor isolado da IDE, suíte completa com 898 testes em 52,051 s, 38 ignorados e código 0. Próxima ação executável: atualizar a medição CPU de pan e zoom DIB em memória; validação em janela continua pendente.

- [x] 1.7 Em 22/12/2026, nova medição `tools.benchmark_panel_memory` em GDI DIB, 960×630 e 150 quadros por percurso, sem janela: pan 168,2 FPS, mediana 5,918 ms e p95 6,575 ms; zoom 126,8 FPS, mediana 7,394 ms e p95 13,522 ms. O p95 de zoom ficou abaixo de 16,67 ms. Próxima ação: capturar e inspecionar o percurso CPU em memória; verificação na janela permanece pendente.

- [x] 1.7 Em 22/12/2026, `tools.benchmark_panel_memory --capture .test-env/roteiro/cpu-current.png` capturou o percurso de zoom em DIB. A inspeção visual em memória confirmou cursor `#32768` alinhado nos dois gráficos e lacuna preservada no sinal de saída. Na captura, pan ficou em 175,1 FPS/p95 6,426 ms e zoom em 129,8 FPS/p95 13,650 ms. A imagem valida a composição DIB, sem substituir a inspeção em janela, que segue pendente. Próxima ação executável: impedir que uma substituição sem mudança descarte um `redo` válido do designer.

- [x] 2.1 Em 22/12/2026, `LayoutDesigner.replace` passou a retornar a mesma instância quando o novo componente é igual ao atual, preservando o `redo` após `undo`; a referência pública foi documentada. Dezesseis testes de designer e documentação passaram em 0,111 s; executor isolado da IDE, suíte completa com 899 testes em 50,388 s, 38 ignorados e código 0. Próxima ação executável: verificar o mesmo no-op de substituição em uma grade aninhada, preservando a ramificação e os irmãos.

- [x] 2.1 Em 22/12/2026, `test_equal_nested_replacement_preserves_redo_and_sibling` confirmou que substituição igual após `undo` retorna o mesmo designer, mantém a operação disponível para `redo` e conserva pesos `(5, 3)` e irmão externo. Quinze testes de designer passaram em 0,027 s; executor isolado da IDE, suíte completa com 900 testes em 51,601 s, 38 ignorados e código 0. Próxima ação executável: servir por HTTP local uma prévia do layout depois de desfazer e refazer.

- [x] 3.0 Em 22/12/2026, `test_reapplied_layout_branch_is_served_over_local_http` percorreu `LayoutDesigner.replace` → `undo` → `redo` → `App` → WSGI local. GET retornou 200 e exibiu “Depois”, sem o texto antigo “Antes”. O E2E direcionado passou em 0,034 s; executor isolado da IDE, suíte completa com 901 testes em 51,949 s, 38 ignorados e código 0. Próxima ação executável: comparar a referência GDI com o desenho seletivo atual em DIB para pan e zoom CPU; janela real continua pendente.

- [x] 1.7 Em 22/12/2026, comparação de 150 quadros em GDI DIB: a referência completa mediu pan 11,6 FPS/p95 146,488 ms e zoom 5,1 FPS/p95 250,427 ms; o desenho seletivo mediu pan 178,5 FPS/p95 6,641 ms e zoom 129,3 FPS/p95 13,325 ms. O p95 caiu 95,5% no pan e 94,7% no zoom, ambos abaixo de 16,67 ms nesta execução em memória. A validação em janela segue pendente. Próxima ação executável: registrar os marcos 2.5 e 2.7 cujos testes determinísticos passaram na suíte local.

- [x] 2.5 e 2.7 Em 22/12/2026, fechados os marcos de simulação determinística e busca NPC: a suíte final passou com 901 testes e 38 ignorados, sem falhas. Permanecem pendentes os marcos que dependem de janela real, Linux/Wayland, GPU física, revisão independente, segundo esquema ou commit de distribuição. Próxima ação viável: validar cursor/serrilhamento e benchmark CPU em janela quando houver uma nova autorização; não repetir a tentativa enquanto esse acesso faltar.

- [x] 1.9 Em 22/12/2026, a consulta à `.venv` retornou `numpy=False`, `pandas=False` e `scipy=False`. As integrações com essas dependências permanecem abertas; a prova sem site-packages já passou em `python -S`. Próxima ação: executar cada integração opcional quando a dependência correspondente estiver disponível no ambiente.

> A continuação de 22/12/2026 está na subseção “Retomada de 22/12/2026 após a suíte de 901 testes” de **Execução contínua 1.7 a 3.0**. Consulte ali as evidências da suíte de 930 testes e as próximas ações.
