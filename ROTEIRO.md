# PyMTiger • roteiro de engenharia

## Beta 0.5.0b1

Aplicações de uso geral com páginas, formulários, ações e tabelas no desktop e na web local. Os exemplos são `exemplo_universal.py` e `exemplo_galeria.py`. A prévia inclui persistência JSON opcional, VectorView e os controles descritos no README.

A prévia inclui transporte Wayland direto experimental sem SDL2, abas com campos, navegação pelo catálogo de arquivos, transições de página, árvores de acessibilidade opcionais, renderização OpenCL de quadros com fonte própria e edição de grupos Unicode comuns. Consulte as opções no README.

### Validação restante

- Exercitar leitores de tela reais, ações acessíveis e edição de texto. Confirmar o comportamento de múltiplas janelas e a atualização das árvores com diálogos abertos.
- Validar em Linux físico, com diferentes compositores e monitores. No Wayland direto faltam integração de clipboard, IME, repetição de teclas e escala fracionária. O teste em WSL confirma a resposta do compositor após o envio do quadro.
- Ampliar a segmentação Unicode e a composição de escritas complexas. Comparar a qualidade e o custo de OpenCL e CPU em mais dispositivos. X11, texto do sistema e SVG bruto permanecem fora do renderizador OpenCL de quadros.

### Revisão de regressões

- Cobertos em testes de fonte e edição os acentos decompostos, larguras variáveis, linhas longas de diálogos, cursor e seleção, finais de linha CRLF e preservação de refazer após exclusão sem efeito.
- O decodificador de miniaturas verifica assinatura e posição do cabeçalho PNG.
- O editor indica conteúdo oculto à esquerda e agrupa acentos e sequências emoji comuns ao mover, selecionar e apagar.

## Entrega 0.5.0.dev1

- Disponíveis em prévia os símbolos de processo, seletor, grupos, telemetria, fila, transições e janela Qt opcional com edição de cor. Consulte `exemplo_processos.py`.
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
