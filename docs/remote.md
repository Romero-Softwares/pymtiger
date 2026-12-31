# PyMTiger Remote • laboratório

A API de assistência remota está disponível desde a versão 3.4.0 e requer Python 3.10 ou posterior.
A interface de exemplo usa a própria PyMTiger. A biblioteca e o Remote dispensam
pacotes adicionais. Para emitir credenciais temporárias, use uma distribuição
do Python com OpenSSL 3 compartilhado e acessível pelo módulo ssl. O emissor
também aceita o OpenSSL 1.1.1 do Python 3.10 para Windows. A função
`pymtiger.remote.credentials.issue` usa ctypes para acessar esse provedor.
No Linux, se o módulo não expõe os símbolos necessários, o emissor tenta
reutilizar a libcrypto da versão correspondente já carregada no processo
com RTLD_NOLOAD. Se ela não estiver carregada, tenta a mesma ABI
(`libcrypto.so.3` ou `libcrypto.so.1.1`) por caminhos absolutos nos diretórios
de sistema lib, lib64 e multiarch. Se o Python oculta os símbolos e não há
biblioteca compartilhada compatível, a emissão falha antes de criar a pasta.
Não é necessário instalar o utilitário openssl ou cryptography. PyInstaller
é usado apenas para empacotar o executável.
O Python usa ssl, secrets, socket, zlib e threading. No Windows, user32, GDI e
WTS pertencem ao sistema. Não há serviço residente, instalação de CA ou regra de firewall.

## Acesso por conta

Execute `python assistencia_remota.py` na raiz do projeto. Consulte o [guia de contas](remote-contas.md) para configurar permissões, reconhecer os PCs recentes e interromper a espera por conexões.

## Transferência de arquivos no Windows

Com a tela compartilhada, solte arquivos e pastas do Explorador na janela de qualquer
um dos dois PCs. O envio e o recebimento são automáticos na sessão autorizada.
Com controle autorizado, solte na imagem remota sobre a Área de Trabalho,
o painel de uma pasta aberta no Explorador ou uma subpasta. Sobre um arquivo
comum, vale a pasta aberta. O receptor consulta diretamente o Shell e a UI Automation via ctypes
e recusa destinos ambíguos ou incompatíveis. A posição dos ícones depende do Windows.
No sentido inverso, a janela do Supervisionado não mostra uma tela remota.
Nesse caso e nos envios sem coordenadas, o padrão é `~/Downloads/PyMTiger`.
Use Cancelar durante a transferência.
Atualize os dois lados para dispensar a confirmação em ambas as direções.

No Windows, copie arquivos ou pastas no Explorador e pressione Ctrl+V no Remote.
Com controle ativo, clique antes no fundo da pasta remota para escolher o destino.
Sem foco na imagem ou em campos locais, o envio usa Downloads/PyMTiger.
Para colar texto local, clique no campo remoto e use Ctrl+V. O texto é enviado
como entrada Unicode, em blocos, sem substituir a área de transferência remota.
Use Ctrl+Shift+V para repassar o atalho ao aplicativo remoto.

O canal TLS v4 envia a seleção em fila. Atualize os dois PCs para enviar pastas
e arquivos acima de 1 GiB. Pastas preservam subpastas vazias e aceitam até
100 mil entradas e 128 níveis, sem links ou junções. A transferência
confere SHA-256, não substitui arquivos nem os abre. Cancelar, pausar, mudar
o estado de controle ou desconectar interrompe o envio. Pares antigos continuam
com o protocolo anterior, sem transferência.

Use `endpoint.files.send(caminho)` e acompanhe `endpoint.files.status`.
Defina `endpoint.files.folder` com um `Path` local antes de iniciar a sessão.
Para receber manualmente, passe `auto_receive=False` a `RemoteHost` ou
`RemoteViewer`. Na fase `pending`, use `files.destination(pasta)` se necessário
e então `files.accept()` ou `files.cancel()`.

### Integração com uma ponte de rede

A aplicação pode entregar um socket TCP já conectado a cada ponta.
Em processos separados, chame `host.run(connection=socket_host)` e
`viewer.run(token, connection=socket_viewer)`. Cada chamada bloqueia e assume
o fechamento do socket. Sem esse argumento, permanece a conexão direta.
A ponte deve encaminhar bytes nos dois sentidos sem terminar o TLS.
Configure o IP do viewer conforme o certificado do host, independentemente
do endereço da ponte. O convite temporário, os certificados e a autorização
local para imagem e controle continuam obrigatórios.
O cadastro, a autenticação de contas e o serviço de relay ficam a cargo
da aplicação. Não envie chaves privadas ao serviço.

## Controle em projetos Windows

Use `RemoteSession.desktop()` no Supervisionado para selecionar o primeiro
monitor e aceitar pedidos de mouse e teclado. Compartilhar a imagem e
autorizar o controle continuam sendo decisões locais separadas.

```python
from pymtiger.native_ui import show_window
from pymtiger.remote import RemoteHost, RemoteSession, RemoteWindow


def compartilhar(fingerprint_viewer, ca, certificado, chave, **rede):
    session = RemoteSession.desktop()
    host = RemoteHost(session, fingerprint_viewer, ca, certificado, chave, **rede)
    janela = RemoteWindow(host, fingerprint_viewer)
    try:
        janela.start()
        show_window(janela)
    finally:
        janela.close()
        if janela.worker:
            janela.worker.join(6)
```

No Supervisor, use `show_window(RemoteWindow(viewer, fingerprint_viewer))`
com um `RemoteViewer` configurado. Cole o convite e conecte. Após autorização,
a janela integra hover, cliques, arraste, botões laterais, rolagem nos dois
eixos, teclas e atalhos. Clique na imagem para direcionar o teclado.
Shift+Esc libera a captura. As restrições do Windows continuam válidas.

Use `RemoteSession.desktop(control=False)` para oferecer somente visualização.
Para escolher a tela, passe um `Monitor(monitors()[indice])` como primeiro
argumento. O construtor genérico `RemoteSession(source)` mantém a entrada
desativada por padrão.

## Teste rápido em dois PCs Windows

Abra `dist/Remote/PyMTiger-Remote.exe` nos dois PCs da mesma rede privada.
Escolha **Supervisionado** para mostrar o primeiro monitor e **Supervisor**
no outro PC. Compare os códigos nas duas telas e só clique em **Compartilhar**
se coincidirem. Para controle, habilite os pedidos antes de escolher Supervisionado
e aprove separadamente. Esc encerra a sessão. A descoberta usa broadcast UDP
48631 e a conexão usa TCP 48631 e 48630. O IP e as credenciais são automáticos.

## Painel de assistência manual em Python

Abra `assistencia_remota.py` com F5 ou execute `python -m exemplos.remote.assistencia`
na raiz. Na aba **Supervisionado**, selecione o monitor ou a imagem sintética.
No Windows o primeiro monitor disponível vem selecionado. Oculte dados privados
e notificações. Para permitir pedidos de controle do Windows, marque **Monitor real**
antes de abrir a sessão. Para testar localmente, clique em **Abrir os dois perfis
neste computador**. O painel gera credenciais temporárias e usa 127.0.0.1
com a porta indicada. Mantenha o painel aberto até fechar as duas janelas.

1. No **Supervisionado**, clique no convite, use Ctrl+A e Ctrl+C. Cole na
   **Supervisão**, confira a impressão digital nas duas janelas e clique em
   **Conectar** em até dois minutos.
2. No Supervisionado clique em **Compartilhar**. Na Supervisão, clique em
   **Solicitar controle**. O Supervisionado decide separadamente se autoriza
   o editor ou o mouse e teclado, conforme a opção escolhida no painel.
3. Clique na imagem para digitar. Com o editor descartável, confira o texto
   no Supervisionado. Com o controle do Windows, clique em uma janela de teste
   no monitor compartilhado. No mesmo PC pode ocorrer efeito de espelho e o
   clique muda o foco local. Use duas máquinas para avaliar a digitação remota.
   Na Supervisão do Windows, **Tela cheia** amplia a imagem e Esc volta à janela.
   Com controle v3 ativo, Tab e Esc seguem para o outro PC. Shift+Esc libera
   o teclado e sai da tela cheia. Envie chat com Enter e navegue por **Anterior**
   e **Próxima**.
4. Experimente **Negar / revogar**, **Pausar**, **Retomar** e Esc.
   Feche as duas janelas antes de iniciar outro teste.

Para dois computadores em LAN privada, informe o IPv4 do Supervisionado
nos dois painéis. Na aba Supervisionado, cole o caminho de uma pasta privada e clique em **Gerar pastas host e viewer** uma única vez. Use um local fora do
Git, onde ainda não exista a subpasta Remote. Use Remote/host no Supervisionado
e transfira somente Remote/viewer por canal seguro para a Supervisão.
Na aba do perfil, cole o caminho da pasta correspondente. Confira a porta em ambos.
Clique em **Criar convite** e, no outro computador, **Conectar com convite**.
Transmita o convite por canal privado. Comece pela imagem sintética.
Para compartilhar a tela no Windows, selecione o monitor antes de criar
o convite e retire informações pessoais da tela. Remova as credenciais
de teste após o uso. Veja abaixo os requisitos e cuidados do laboratório.

## Verificação local

Na raiz, com o Python do projeto ativo, execute no PowerShell.

```powershell
python -m exemplos.remote.local
python -m unittest discover -s tests -p "test_remote*.py" -v
python -m exemplos.remote.assistencia monitors
```

O exemplo local usa dois quadros sintéticos e texto descartável. O teste de
integração emite certificados temporários, inicia dois processos em loopback
e cobre consentimento, chat, revogação, pausa e desconexão. A enumeração só lista monitores.

## Laboratório com interface

Os comandos interativos abaixo são um procedimento de validação pendente.
Use um perfil de teste com diretório pessoal privado, fora do Git e sem
sincronização. As chaves de laboratório não têm senha. Verifique as ACLs
antes de gerar. Não use em produção. Execute uma vez em uma pasta nova.

```powershell
$lab = Join-Path $HOME 'pymtiger-lab'
python -m exemplos.remote.certificados $lab 127.0.0.1
python -m exemplos.remote.assistencia host --certs $lab --synthetic --editor
```

Em um segundo terminal no mesmo computador, com o mesmo usuário, execute

```powershell
$lab = Join-Path $HOME 'pymtiger-lab'
python -m exemplos.remote.assistencia viewer --certs $lab
```

Para dois Windows, copie o mesmo checkout para ambos. Escolha o IPv4 privado
real de A, por exemplo 192.168.1.20. Na máquina de provisionamento confiável,
gere um lote novo com o IP de A no certificado.

```powershell
$lab = Join-Path $HOME 'pymtiger-lan'
python -m exemplos.remote.certificados $lab 192.168.1.20
```

Por meio seguro entregue a A apenas ca.pem, host.pem, host.key e viewer.pem.
Entregue a B apenas ca.pem, viewer.pem e viewer.key. Use uma pasta privada
pymtiger-lan no perfil de cada um. Remova cópias extras das chaves.
A chave da CA é descartada pelo emissor. Em caso de falha descarte a pasta
incompleta inteira após conferir o conteúdo. As credenciais de par duram um dia.
Compare por voz o SHA-256 de viewer.pem exibido em A e B com o do emissor.
O servidor autentica o certificado do cliente e confere a impressão digital.
B verifica a CA e o IP de A. Nunca ignore erro de certificado.

Em A, confira a posição do monitor, retire dados pessoais, notificações e
outras janelas da tela de teste. Todo o monitor selecionado pode ficar visível.
O índice começa em zero. A porta TCP padrão é 48630. Use apenas uma LAN
de laboratório autorizada. Sem rede disponível mantenha o modo local.

```powershell
$lab = Join-Path $HOME 'pymtiger-lan'
python -m exemplos.remote.assistencia monitors
python -m exemplos.remote.assistencia host --certs $lab --monitor 0 --editor --lan 192.168.1.20
```

Em B, execute

```powershell
$lab = Join-Path $HOME 'pymtiger-lan'
python -m exemplos.remote.assistencia viewer --certs $lab --lan 192.168.1.20
```

1. A informa o convite por canal privado. B digita no diálogo. O convite dura
   120 segundos, só vale para aquele certificado e é consumido uma vez. Uma
   conexão inválida encerra a execução do anfitrião. Reinicie com novo convite.
2. A confere o par e a fonte. Recusar ou esperar 60 segundos encerra a sessão.
   Compartilhar permite visualizar e enviar chat com Enter (até 1024 caracteres).
3. Sem --editor ou --control não há entrada. Com --editor só o bloco
   descartável recebe texto. Para testar o Windows, substitua --editor por
   --control junto de --monitor. A decide em até 30 segundos. Essa permissão
   permite interagir com aplicativos reais. Use apenas com um par confiável
   em ambiente de teste acompanhado. Com v3 nos dois PCs, teste arrastar,
   selecionar, clicar duas vezes, botões central e laterais, rolagem vertical
   e horizontal, atalhos e teclas de função. O teclado exige que a janela
   clicada continue em primeiro plano. O Windows pode reservar atalhos locais.
   A verificação do foco não isola o desktop e pode ocorrer troca de janela
   entre a verificação e o evento. Evite usar o mouse ao mesmo tempo.
4. A usa Negar / revogar durante a digitação. Confira se a imagem continua
   e o texto para de mudar. Pausar deve apagar a imagem em B ao chegar o
   próximo estado. Retomar exige nova autorização para digitar. Esc ou Encerrar
   fecha o canal. Repita interrompendo a rede, bloqueando A e mudando a resolução.
   A perda do monitor exige nova seleção. Em falha de rede a detecção depende
   do timeout. Um quadro já entregue não pode ser retirado do computador B.
5. Para diagnosticar falhas confira a hora, o IP do certificado, a CA, a validade,
   a porta, a seleção e a disponibilidade da área interativa. Em caso de
   SSLCertVerificationError gere novo lote com o IP correto. Ao terminar,
   exclua em cada computador somente as pastas de laboratório conferidas.
   Não há certificados no armazenamento global para desinstalar.

## Contratos

- RemoteSession(source, backend=None) concentra as decisões locais. request,
  approve, request_control, decide_control, revoke, pause, resume e close
  separam pedido de autorização. O identificador de geração muda nas transições.
  O backend é definido pelo Supervisionado e liberado na saída do controle.
- FrameSource.capture retorna Frame(width, height, rgb), RGB8 de cima para
  baixo, passo 3 × largura. Synthetic e remote.windows.Monitor são fontes.
  Unavailable sinaliza captura indisponível. MemorySink só guarda o quadro
  mais recente. Frame.drawing converte para o framebuffer de Drawing.
- RemoteHost(session, fingerprint, ca, cert, key) e RemoteViewer(ca, cert, key)
  aceitam ip, port e lan. run() no servidor e run(token) no cliente bloqueiam.
  Use uma thread por ponta e close para cancelar. O exemplo atualiza a tela
  pelo ciclo nativo de atualização da PyMTiger. submit() solicita controle,
  submit(text) envia texto e discard_input descarta entradas locais pendentes.
  InputBackend implementa insert e release. State identifica a fase.
- O protocolo MT1 usa TLS mútuo, sequência por sentido, cabeçalho binário,
  JSON de até 8192 bytes e RGB sem perdas. O ALPN `pymtiger-remote/2`
  adiciona controle de desktop e tempo de ciclo. A versão `pymtiger-blocks/1`
  continua disponível. Sem negociação de blocos, envia quadro completo em zlib.
  Máximo de 4096 por dimensão e 9 milhões de pixels. Não interpreta
  comandos de shell. O histórico guarda as últimas 100 mensagens em memória,
  incluindo envios locais ainda sem confirmação. Não há garantia de entrega
  ao pausar ou desconectar. Crie novos objetos para reconectar.

### Desempenho do vídeo

O Windows reduz a captura proporcionalmente para caber em 1920 × 1080 antes
da compactação. A Supervisão ajusta a escala à janela. FPS indica quadros
recebidos, inclusive repetições. Mb/s inclui cabeçalhos MT1 e exclui TLS e TCP.
O ciclo mede do início da codificação até a resposta do visualizador, incluindo
transporte e decodificação. Não mede o tempo até o desenho na tela.

`RemoteHost` aceita `fps=20` por padrão (inteiro de 1 a 60). É um teto.
Para reduzir captura e CPU em máquinas mais lentas, use `fps=10`.
Continua havendo uma resposta por envio, sem fila de vídeo.

Com a extensão negociada, cada ponta retém o último quadro. Pausa, mudança
de autorização ou de dimensões invalidam a referência. Imagens repetidas
usam um marcador e cores uniformes usam um marcador mais três bytes.
Se até metade dos blocos de 4096 bytes mudar, apenas os blocos alterados
seguem em zlib junto com uma máscara. Nos demais casos o quadro segue
inteiro. A partir de 256 KiB, se 16 amostras distribuídas não encolherem
em conjunto, o envio usa RGB direto dentro do TLS. A amostragem pode
superestimar o tráfego necessário em imagens mistas.

Execute `python -m exemplos.remote.medir_codec` para comparar 20 atualizações
após o quadro inicial, com verificação de igualdade. Em Python 3.13.15,
1280 × 720, obtivemos as médias abaixo. Os bytes excluem cabeçalho, JSON
e TLS. Os tempos incluem codificação, reconstrução e comparação local.

| Cenário sintético | Bytes zlib | Bytes adaptativo | ms zlib | ms adaptativo |
|---|---:|---:|---:|---:|
| Fundo aleatório estático | 2.765.651 | 1 | 130,60 | 0,02 |
| Alteração de 16 × 16 sobre esse fundo | 2.765.374 | 61.862 | 164,61 | 7,03 |
| Ruído integral | 2.765.651 | 2.764.801 | 149,96 | 3,48 |
| Cor uniforme variável | 12.080 | 4 | 12,80 | 3,43 |

Em `python -S -m exemplos.remote.medir`, a versão 3.5.4 conta cinco imagens
por ciclo na entrada de MemorySink e divide quatro intervalos pelo tempo
entre a primeira e a última entrega. Mensagens de controle também avançam a
sequência do canal, o que invalidava a comparação de FPS das versões anteriores.

No Windows com Python 3.13.15 e fonte sintética de 1280 × 720, 20 ciclos TLS
locais levaram 6,81 s, com média de 15,99 FPS, p95 de 62,4 ms da aprovação
ao primeiro quadro e nenhuma thread adicional ao final. Uma sessão separada
com `cycle(path, fingerprint, samples=101)` registrou 16,05 FPS.
Esses valores não medem captura física, desenho ou desempenho na LAN.

## Relatório de execução local

Base 1164151, Windows 11 build 26300, Python 3.13.15, OpenSSL do Python
3.0.21 e emissor OpenSSL 3.5.4 do Git. O checkout já tinha mudanças em Android,
workflow, interface, app, documentação, portal, exemplos e exclusões em
AppTestPyMtiger. Não foram incorporadas a um commit. O portal não respondeu.
O índice de API local, o backend e o manifesto orientaram a integração.

| Etapa | Estado | Evidência ou limite |
| --- | --- | --- |
| 1. Referência | validada em ambiente real | unittest inicial 1301, 52 ignorados. Sem falha |
| 2. Contratos | validada em simulação | exemplos/remote/local.py, MemorySink e Pad |
| 3. Consentimento | validada em simulação | recusa, expiração, pausa concorrente, nova geração e revogação |
| 4. Transporte | validada em ambiente real | dois processos Windows em loopback, certificado com nome errado recusado, chat Unicode e perda de canal |
| 5. Monitor e interface | validação parcial | captura real 1920 × 1080 e testes de cor com pixels sintéticos. Sem prova em LAN |
| 6. Editor | validada em simulação | texto recebido pelo Pad após autorização. Verificar ABNT2, foco e bloqueio em dois Windows |
| 6. Mouse e teclado | validação parcial | autorização, revogação e eventos por TLS com destino simulado. Falta teste entre dois Windows |
| 7. Medição | validada em simulação | 20 ciclos TLS com fonte sintética por rodada |
| 8. Chat | validada em ambiente real | texto simples em loopback |
| 8. Arquivos, Internet, Android, Linux | parcial | transferência no Windows, sem relay ou adaptadores adicionais |
| 9. Pacote | validada em ambiente real | wheel e sdist locais, sem dependências obrigatórias novas, instalação isolada e exercício da ação Avançar da Oficina |
| Marco de dois computadores | bloqueada | segundo Windows e operador local indisponíveis |

Comandos usados na raiz, com interpretador do projeto e executor isolado para
testes. A suíte completa passou com 1310 testes, 52 ignorados. Depois do ajuste
de cadência os nove testes específicos passaram novamente.

```powershell
python -m unittest discover -s tests -q
python -m exemplos.remote.medir
python -S -c "import backend; from pathlib import Path; d=Path('build/remote-lab'); d.mkdir(exist_ok=True); print(backend.build_wheel(d),backend.build_sdist(d))"
python -m venv --without-pip build/remote-lab/clean
python -m pip --python build/remote-lab/clean/Scripts/python.exe install --no-index --no-deps (Get-ChildItem build/remote-lab/*.whl).FullName
build/remote-lab/clean/Scripts/python.exe -I -c "import pymtiger.remote as r; print(r.__file__)"
python -m exemplos.interface.exemplo_janela
```

O último comando abre a Oficina manualmente. A verificação automática carregou
o exemplo com runpy e chamou advance, sem abrir a janela.

Medição com exemplos/remote/medir.py, dois papéis em threads, TCP local,
1280 × 720 de cor uniforme variável, cinco quadros por ciclo. A média das
taxas entre o primeiro e o quinto recebimentos passou de 9,27 a 10,73 FPS
após descontar o processamento da espera, agrupar mensagens pequenas e
ajustar o período para 85 ms. Última rodada de 9,20 s, 0,98 s de CPU pelo
process_time, pico de alocações Python pelo tracemalloc de 10,74 MiB e zero
threads adicionais no fim. P95 inclusivo de 69,8 ms da aprovação até o
primeiro quadro recebido, medido com relógio monotônico. Não mede RTT nem
FPS desenhado. Faltam dez minutos por cenário com movimento real, tráfego,
descartes, tempo por etapa, identificadores GDI, RSS e latência visível.

O painel e as sessões usam controles de pymtiger.ui e janelas de
pymtiger.native_ui. No Windows, uma extensão de Surface apresenta os quadros
em memória com StretchDIBits. Outros backends usam uma prévia de resolução
reduzida. A detecção
de bloqueio é por consulta periódica do desktop e estado WTS, sujeita a
transições muito breves. Restrinja o uso a testes acompanhados.

## Referências

[ssl](https://docs.python.org/3.13/library/ssl.html),
[secrets](https://docs.python.org/3.13/library/secrets.html),
[EnumDisplayMonitors](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-enumdisplaymonitors),
[CreateDIBSection](https://learn.microsoft.com/en-us/windows/win32/api/wingdi/nf-wingdi-createdibsection)
e [WTS](https://learn.microsoft.com/en-us/windows/win32/api/wtsapi32/nf-wtsapi32-wtsquerysessioninformationw).
