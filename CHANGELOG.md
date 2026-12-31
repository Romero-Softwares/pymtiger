# Histórico de versões

## v3.6.1

- A inspeção de sinais usa a janela nativa da PyMTiger, com barra própria e cursores A e B.
- A referência pública inclui DesktopScope, ScopeTrigger, scope_html e Tooltip.
- A instalação continua sem dependências externas.

## v3.6.0

- DesktopScope abre os gráficos sincronizados na janela nativa da PyMTiger com barra própria e cursores A e B.
- ScopeTrigger captura amostras antes e depois do disparo. Use scope_html para exportar a inspeção.
- Tooltip permite personalizar as dicas dos controles no desktop e na web.

## v3.5.5

- No Linux, o Remote procura uma libcrypto compatível nos diretórios do sistema quando o Python oculta os símbolos do OpenSSL e a biblioteca ainda não foi carregada.
- A emissão de certificados informa quando o provedor necessário está indisponível.
- O exemplo de medição encerra as sessões entre trocas completas e propaga erros das threads antes de apresentar os resultados.

## v3.5.4

- O Remote reutiliza a libcrypto carregada no Linux quando o Python oculta os símbolos do OpenSSL.
- O exemplo de medição calcula FPS pelos intervalos entre imagens recebidas, mesmo com mensagens intercaladas.
- Em ambientes sem ensurepip, a suíte sinaliza a ausência do recurso e mantém as verificações de integridade dos pacotes.

## v3.5.3

- O [Remote](https://github.com/Romero-Softwares/pymtiger/blob/v3.5.3/docs/remote.md) reaproveita regiões da tela que não mudaram durante a conversão de cores, reduzindo o processamento sem perder qualidade de imagem.
- No Windows, recusas temporárias de comandos de mouse ou teclado preservam a autorização de controle quando é possível liberar as entradas com segurança.
- O exemplo de acesso pela rede passa a usar resolução máxima de 1920 × 1080 por padrão.

## v3.5.2

- O [Remote por conta](https://github.com/Romero-Softwares/pymtiger/blob/v3.5.2/docs/remote-contas.md) recebe arquivos automaticamente durante a sessão, sem confirmação por transferência. Mantém o cancelamento e a proteção contra sobrescrita.
- A [API do Remote](https://github.com/Romero-Softwares/pymtiger/blob/v3.5.2/docs/pymtiger.remote.md) permite enviar vários arquivos e pastas em fila. No Windows, aceita arrastar e soltar e colar arquivos, pastas e texto. Atualize os dois computadores.
- O [exemplo para Windows](https://github.com/Romero-Softwares/pymtiger/blob/v3.5.2/exemplos/remote/rede.py) preserva a reconexão automática e elimina a atualização periódica que fazia a lista de PCs piscar.

## v3.5.1

- O emissor de certificados do Remote também funciona com o OpenSSL 1.1.1 do Python 3.10 para Windows.
- A ponte do Remote aceita pares de sockets locais no Linux. A opção de baixa latência TCP fica restrita às conexões IPv4 e IPv6.
- O [Remote por conta](https://github.com/Romero-Softwares/pymtiger/blob/v3.5.1/docs/remote-contas.md) mostra os três últimos PCs conectados e atualiza a disponibilidade a cada dez segundos.
- Encerrar a supervisão retorna à tela principal. Com conexão direta e login salvo, o destino pode voltar a aceitar conexões após a saída do supervisor.
- O [exemplo para Windows](https://github.com/Romero-Softwares/pymtiger/blob/v3.5.1/assistencia_remota.py) inclui tela cheia, bandeja e transferência de arquivos.
- O editor de layout preserva a rolagem durante o arraste.

## v3.4.0

- A API `Appearance` permite personalizar campos, textos e links no desktop e na web. Os campos aceitam prefixos, sufixos e cores de seleção.
- Melhorias na seleção de texto em campos simples e multilinha.
- O Android ganha o gesto de puxar para atualizar. O portal inclui guias de módulos.
- [Demonstração da personalização](https://github.com/Romero-Softwares/pymtiger/blob/v3.4.0/exemplos/interface/exemplo_personalizacao.py) no desktop e na web.
- A versão 3.4.0 introduziu a API de assistência remota `pymtiger.remote`.

- [PyMTiger Remote](https://github.com/Romero-Softwares/pymtiger/blob/v3.4.0/docs/remote.md) adiciona sessões consentidas de laboratório,
  transporte TLS mútuo, imagem sintética, captura de monitor no Windows e editor isolado.

## v3.3.1

- Android usa API 35 para compilar e como alvo, com API 24 como requisito mínimo. O APK inclui ARM64 e x86_64 por padrão.
- O [perfil Android](docs/perfil-android.md) permite configurar a API 37 e a identidade do aplicativo.

## v3.3.0

- A API `pymtiger.mobile.hardware` expõe dez funções para consultar capacidades, sensores, GPS, dispositivos pareados e USB, iniciar operações de GPS, RFCOMM, BLE GATT e USB Bulk e consultar o resultado por ticket.
- O [Tiger Diagnóstico](exemplos/mobile/android/DIAGNOSTICO.md) permite testar a camada Java no celular. O [guia mobile](docs/roteiro-mobile.md#validação-de-hardware) distingue os resultados do emulador e os testes em aparelho físico.
- O wheel continua sem dependências externas. Para compilar a ponte Android, use o projeto completo do repositório.

## v3.2.4

- A API pública carrega módulos sob demanda. A leitura de séries e o acesso a amostras arquivadas receberam melhorias de desempenho.
- A nova ponte entre Python e Android separa o ambiente de compilação da biblioteca. Consulte o [guia mobile](https://github.com/Romero-Softwares/pymtiger/blob/v3.2.4/docs/roteiro-mobile.md).
- O exemplo Tiger Campo combina sensores e leitura de QR Code e códigos de barras. O leitor próprio processa imagens fora da captura da câmera e corrige a perspectiva de QR Codes inclinados.

## v3.2.3

- Acesse a [documentação oficial](https://merotec.online/pymtiger/) pelo GitHub ou pelo PyPI para pesquisar módulos, consultar parâmetros e explorar exemplos de aplicativos.

## v3.2.2

- A apresentação no PyPI destaca a criação de aplicativos Android em Python e inclui um guia para gerar APK e AAB.

## v3.2.1

- A compilação Android para assinatura usa um diretório separado e limita o Gradle a um trabalhador para evitar conflitos ao gerar build-packages.zip.
- O exemplo Android inclui leitura de códigos pela câmera.

## v3.2.0

- O exemplo Android em Python suporta gestos de pinça, rotação, recriação da atividade e cancelamento de toque.
- Novo script de validação dos exemplos Android com ADB em `tools/validar_android.py`.
- O Tiger Campo oferece monitoramento, armazenamento em SQLite, filtros e exportação CSV.
- Melhorias nas transições de slides e na renderização de cenas 3D.
- O pacote-fonte inclui o hospedeiro iOS em desenvolvimento.

## v3.1.7

- Slides no desktop agora animam a transição por clique e arraste nos dois eixos. O recorte mantém as imagens dentro do componente.
- A renderização reutiliza fundos e sombras e reduz o custo de gradientes, círculos e polígonos. Em cenas 3D complexas, o modo padrão ainda pode apresentar baixa taxa de quadros. Consulte as [medições no Windows](https://github.com/Romero-Softwares/pymtiger/blob/v3.1.7/docs/desempenho-desktop.md).
- Novos exemplos e ferramentas experimentais para dispositivos móveis, incluindo a galeria e o projeto Android.

## v3.1.6

- Guia em inglês com exemplos de interface e telemetria, links no README e novos termos de busca nos metadados do pacote.
- Índice `llms.txt` e configuração do Context7 incluídos na distribuição de código-fonte.
- [Benchmark de telemetria](https://github.com/Romero-Softwares/pymtiger/blob/v3.1.6/docs/benchmarks.md) reproduzível sem bibliotecas adicionais.

## v3.1.5

- O README exibe o Estúdio de Materiais, a Sala ao Entardecer e a Joia de Ouro e Cristal. A [galeria 3D](https://github.com/Romero-Softwares/pymtiger/blob/v3.1.5/docs/motor_3d.md) reúne oito imagens com comandos para abrir as cenas.
- O pacote de código-fonte inclui as duas imagens de ícones usadas pelo guia de gráficos, ausentes na v3.1.4. Esta é a primeira versão com a galeria restaurada no PyPI.

## v3.1.4

- O README volta a exibir o Estúdio de Materiais, a Sala ao Entardecer e a Joia de Ouro e Cristal.
- A [galeria 3D](https://github.com/Romero-Softwares/pymtiger/blob/v3.1.4/docs/motor_3d.md) reúne oito imagens e os comandos para executar as cenas. Os guias de gráficos e 3D agora usam caminhos relativos para as imagens.

## v3.1.3

- Os dois scripts PowerShell de automação local foram substituídos por módulos Python. Quem usa a tarefa agendada do Windows deve [atualizar o executor](https://github.com/Romero-Softwares/pymtiger/blob/v3.1.3/docs/roteiro-local.md).

## v3.1.2

- Guias por assunto e três demonstrações no README.
- [Simulação de estoque compartilhado e telemetria](https://raw.githubusercontent.com/Romero-Softwares/pymtiger/main/docs/galeria/fluxos.gif).
- Preparação de rascunhos de release a partir deste histórico.

## v3.1.1

- Distribuição sob Apache License 2.0. O wheel e o pacote de fontes incluem a licença e o identificador SPDX `Apache-2.0`.
- A API da versão 3.1.0 foi mantida.

[Release v3.1.1](https://github.com/Romero-Softwares/pymtiger/releases/tag/v3.1.1)

## v3.1.0

- Tabelas com ações por registro e cadastros com pesquisa, edição e exclusão confirmada.
- Transações SQLite e detecção de conflitos entre edições simultâneas.
- Gestão integrada e Central de Chamados para desktop e web. A ação de atualizar consulta o banco compartilhado.

[Release v3.1.0](https://github.com/Romero-Softwares/pymtiger/releases/tag/v3.1.0)

## v3.0.0

- Interfaces Python, visualização de sinais em tempo real e supervisão de processos.
- Simulação de tanque para experimentar o controle da bomba e os alarmes sem equipamento físico.

[Release v3.0.0](https://github.com/Romero-Softwares/pymtiger/releases/tag/v3.0.0)
