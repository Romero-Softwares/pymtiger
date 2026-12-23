# PyMTiger

**PyMTiger 3.1.0** reúne interfaces web e desktop, gráficos em tempo real,
cenas 3D e supervisão de processos. O pacote base usa a biblioteca padrão
do Python 3.10 ou superior.

```sh
python -m pip install pymtiger==3.1.0
```

Veja os [exemplos por categoria](https://github.com/Romero-Softwares/pymtiger/blob/v3.1.0/exemplos/README.md)
e a [referência da API](https://github.com/Romero-Softwares/pymtiger/blob/v3.1.0/docs/api.md).
Use DataStream com fontes seriais, Modbus, USB e FTDI. O LivePlot acelera
lotes grandes quando o NumPy já está carregado.

Para gerar os pacotes a partir do código-fonte, execute `python -S backend.py`
na raiz do projeto e instale o wheel com
`python -m pip install dist/pymtiger-3.1.0-py3-none-any.whl`.

### ERP, CRM e produção com a mesma aplicação Python

O exemplo **Gestão integrada** usa as mesmas páginas e regras de negócio no
desktop e na web. Execute a partir da raiz deste código-fonte, em terminais
separados para usar as duas interfaces ao mesmo tempo.

```sh
python -m exemplos.interface.exemplo_gestao
python -m exemplos.interface.exemplo_gestao --web
```

1. No desktop, cadastre um cliente em **Clientes** e anote o ID. Em
   **Produtos**, cadastre o código `P1` com o nome `Motor`.
2. Em **Produção**, registre o lote `L1` da máquina `Linha A` com 5 unidades
   de `P1`. Em **Estoque**, confira o saldo.
3. Em http://127.0.0.1:8000/, abra **Pedidos** e registre um pedido de
   2 unidades de `P1` para o ID anotado. A etapa comercial passa a
   **Cliente**. Clique em **Atualizar** no estoque do desktop para ver 3 unidades.
4. Na tabela de pedidos, clique em **Selecionar** e **Confirmar estorno**.
   O saldo volta a 5 e o pedido permanece no histórico.

O banco local `saidas/gestao.sqlite3` começa vazio e persiste entre execuções.
O exemplo usa lançamentos manuais de produção. Para criar outros cadastros,
consulte [`SQLiteStore.record_page` na referência da API](https://github.com/Romero-Softwares/pymtiger/blob/v3.1.0/docs/api.md).

### Central de chamados para desktop e web

Na raiz desta cópia do projeto, execute um dos comandos abaixo. Para testar
edição simultânea, execute os dois em terminais separados.

```sh
python -m exemplos.interface.exemplo_chamados
python -m exemplos.interface.exemplo_chamados --web
```

Abra http://127.0.0.1:8000/ para acessar a versão web. Os dois modos usam
o mesmo arquivo `saidas/chamados.sqlite3`. Cada janela ou navegador mantém
seu próprio filtro e formulário. Clique em **Editar** na tabela, altere o
status e salve. Use **Pesquisar** na outra janela para atualizar a lista.
Se as duas sessões editarem a mesma versão, a segunda gravação será recusada
e os campos continuarão disponíveis para conferência.

O exemplo usa `DataTable(row_action=...)` e `SQLiteRows`.
No desktop, use Tab para chegar aos botões da tabela, setas para
cima e para baixo para escolher uma linha e Enter para editar.

### Comandos e avisos

Execute `python -m exemplos.interface.exemplo_comandos` ou acrescente `--web`. Ctrl+K abre a
busca por ações da página. Use setas, Enter e Esc. No desktop, Tab alterna
entre comandos e avisos. Na Web, abra Avisos na paleta. O botão de comandos
também funciona quando o navegador intercepta o atalho.

- `Action(..., shortcut="Ctrl+j")` registra uma letra minúscula por página.
  As teclas de edição e Ctrl+K são reservadas.
- `session.reorder(1, 0)` reorganiza os botões de uma página sem Grid.
  Use `session.set_enabled(action, False)` para desativar uma ação.
- `Toast("Salvo", seconds=5)` aceita de 1 a 3600 segundos. A sessão guarda
  os 50 avisos mais recentes, disponíveis em `session.notifications`.
- Use `reversible=True` somente para alterações locais de estado sem efeitos
  externos. `session.restore_action()` desfaz e `session.restore_action(redo=True)`
  refaz, sem executar callbacks. A sessão guarda até 30 estados completos.
  Uma ação comum confirmada limpa a pilha. A edição de campos mantém seu próprio histórico.
- `app.wsgi(rotate_after=900)` renova o identificador e o token no primeiro GET
  após 15 minutos. Sessões continuam locais ao processo. Formulários antigos
  devem ser reabertos após a renovação.

Copyright (c) 2026 MTD Softwares. A partir da versão 1.4.0, a PyMTiger
é distribuída sob a [GNU General Public License, versão 3](https://github.com/Romero-Softwares/pymtiger/blob/v3.1.0/LICENSE)
(`GPL-3.0-only`). A versão 1.3.0 permanece sob a licença MIT.

<img src="https://raw.githubusercontent.com/Romero-Softwares/pymtiger/v3.1.0/pymtiger/assets/pymtiger.png" width="96" alt="Tigre da PyMTiger">

Crie interfaces para Windows, Linux e navegador local com controles desenhados
pela PyMTiger. A biblioteca também inclui gráficos vetoriais, cenas 3D e painéis
de telemetria. Use Python 3.10 ou superior.

Instale pelo [PyPI](https://pypi.org/project/pymtiger/) com
`python -m pip install --upgrade pymtiger`. O pacote base usa apenas a biblioteca padrão.
Para explorar gráficos de sinais, zoom e cursores sincronizados, baixe o
[código-fonte](https://github.com/Romero-Softwares/pymtiger/releases/tag/v3.1.0)
e execute `python -m exemplos.dados.exemplo_sinais`.

### Studio 3D

Em uma instalação do Python com suporte gráfico, execute `python -m pymtiger.studio3d`.
Para a prévia jogável e o jogo exportado, instale o complemento com
`python -m pip install panda3d-gltf==1.3.0`. O editor abre uma cena de
demonstração. Use **Aplicar** após editar e **Prévia 3D** para salvar e jogar.
O botão **WebGL** gera uma página estática dos volumes sem o complemento.
Consulte o [guia de cenas e distribuição](https://github.com/Romero-Softwares/pymtiger/blob/v3.1.0/docs/studio3d.md).

### Primeira pessoa — Estação Aurora

Execute `python -m exemplos.cenas.exemplo_primeira_pessoa` na raiz do projeto. Use WASD para
andar com aceleração e frenagem suaves. No Windows, a janela captura o mouse
ao receber foco e o libera ao perder foco. Mova o mouse sem clicar ou use as
setas para olhar ao redor. R reinicia a partida e Esc fecha o jogo.
Siga o minimapa até o portal dourado. O exemplo usa `GameWindow` e a câmera
de `pymtiger.first_person` para projetar um mapa 2D em perspectiva. As janelas
projetam faixas de sol e sombras no piso. Os reflexos são simulados com base
na profundidade das paredes visíveis. A iluminação é estática. Use `python -m exemplos.cenas.exemplo_primeira_pessoa --gl` para experimentar o cenário 3D em OpenGL.

### Sinuca

Na raiz do repositório, execute `python -m exemplos.cenas.exemplo_sinuca` no Windows ou Linux.
O exemplo usa `pymtiger.game.GameWindow` para janela, eventos e atualização
da física, e `pymtiger.drawing.Drawing` para desenhar cada quadro.
Encaçape as seis bolas coloridas com o menor número de tacadas. Arraste em
qualquer lugar da mesa no sentido oposto ao lançamento e solte. A distância
controla a força. A branca volta à mesa após uma falta. Use P para pausar e
R para reiniciar. Em `pymtiger.billiards`, use `Table.shoot(vx, vy)` em m/s
e `Table.advance(segundos)` a cada quadro. O modelo plano aproxima o atrito
e a perda de energia nas colisões, sem rotação ou efeito lateral.

![Vidro fosco, prata, luz vermelha e um anel 3D em laranja metálico](https://raw.githubusercontent.com/Romero-Softwares/pymtiger/v3.1.0/docs/pc/materiais.png)

Execute `python -m exemplos.graficos.exemplo_efeitos` para ver os efeitos em movimento.

## Aquisição serial e Modbus

Execute `python -c "import pymtiger as p; print(p.serial_ports())"` para
listar portas candidatas sem abri-las. Confira a identificação no sistema
e o mapa de endereços do instrumento antes de conectar.

Windows e Linux usam o driver serial do sistema para USB CDC e FTDI
com porta virtual (COM ou /dev/ttyUSB*, /dev/ttyACM*).
Para RS-232 use uma interface elétrica compatível. Para RS-485 sem eco
local, a direção automática é o padrão. Em portas virtuais ou nativas,
use `rs485_rts=True` para transmitir com RTS ativo ou `False` para
polaridade inversa. Os atrasos `delay_before_tx` e `delay_before_rx`
são em segundos. O segundo começa após o driver esvaziar a saída.
A drenagem do driver pode ultrapassar o timeout. Confira a temporização
no equipamento. Essas opções funcionam em SerialPort e ModbusClient.rtu.

Para acesso direto FTDI, instale o driver nativo D2XX (ftd2xx.dll ou libftd2xx.so).
Use `SerialPort("d2xx://FT123456")` ou `ModbusClient.rtu("d2xx://FT123456")`
com o número de série real. D2XX não oferece RTS manual nesta API.

Para USB genérico, disponibilize libusb-1.0.dll ou libusb-1.0.so.0 ao sistema
e use um driver compatível. A interface deve estar disponível na configuração
ativa. Confira VID, PID e endpoints bulk (padrão) ou `transfer="interrupt"`
no manual. Use `serial=` se houver dispositivos iguais. Exemplo de leitura
com identificadores ilustrativos:

```python
from pymtiger import USBDevice

with USBDevice(0x1234, 0x5678, interface=0, ep_in=0x81, ep_out=0x02) as usb:
    print(usb.read(64))
```

`read` retorna até o tamanho solicitado. `write` envia bytes e sinaliza
escrita parcial. `exchange(dados, tamanho)` combina as operações sob o
mesmo bloqueio. O timeout vale por transferência. Não há interpretação HID.

```python
from pymtiger import ModbusClient

with ModbusClient.rtu("COM7", baudrate=19200, parity="E", stopbits=1,
                      timeout=0.5, unit=1) as device:
    print(device.read_registers(0, 2))  # holding, função 03
    print(device.read_bits(0, 8, inputs=True))  # entradas discretas, 02
    print(device.sample("temperatura", 4, inputs=True, scale=0.1))  # 04
```

Os endereços começam em zero. Cada registrador é um inteiro sem sinal de
16 bits. Leia até 125 registradores ou 2000 bits por chamada.
`read_bits(0)` lê uma bobina (01). As funções `write_coil(0, True)` (05)
e `write_register(2, 42)` (06) exigem `allow_write=True` na conexão.
Confira a função de cada saída antes de habilitar a escrita. Em caso de
timeout de escrita, verifique o estado no equipamento antes de repetir.
Erros de transporte e quadros inválidos encerram a conexão. Exceções do
equipamento geram `ModbusError` com o atributo `code`.

Para protocolos próprios, `SerialPort("COM7", baudrate=9600, timeout=1)`
usa 8N1 por padrão e aceita `with`. Use `write(bytes)`, `read_exact(n)`
ou `exchange(bytes, n)` para enviar e receber uma resposta de tamanho fixo.
O padrão RTU é 9600 8E1. Use uma conexão por barramento.

Para aquisição TCP contínua, ajuste o IP de exemplo. O cliente TCP usa
porta 502 por padrão, sem autenticação ou criptografia. Use em rede confiável.

```python
import asyncio
from pymtiger import DataStream, ModbusClient, poll_modbus

async def main():
    stream = DataStream().start()
    def connect():
        return ModbusClient.tcp("192.0.2.10", unit=1, timeout=1)

    def samples():
        return poll_modbus(connect, "pressao", 0, interval=0.2, scale=0.01)

    task = asyncio.create_task(stream.acquire(samples, retries=3))
    try:
        while not task.done():
            await asyncio.sleep(0.1)
            for sample in stream.tick():
                print(sample.timestamp, sample.source, sample.value)
        await task
    finally:
        stream.stop()
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)

asyncio.run(main())
```

A consulta acontece fora da thread do loop. O intervalo é contado após
cada leitura. Para RTU, troque a fábrica de conexão por `ModbusClient.rtu`
com os parâmetros do instrumento. Consulte as [especificações Modbus](https://www.modbus.org/modbus-specifications)
para os formatos de mensagens.

## Fluxos em tempo real na versão 1.5.0

No projeto local, execute `python -m pip install .`. A aplicação controla
o agendamento dos quadros. O fluxo não cria uma thread de interface.

```python
from pymtiger import DataStream

stream = DataStream(capacity=100_000, overflow="drop_oldest",
                    refresh_rate=60, max_per_frame=2048).start()
stream.push(42.5)
stream.push_many([43.1, 44.2, 45.7])
print(stream.tick())  # No painel, use plot.extend(stream.tick()) a cada quadro.
stream.stop()
print(stream.stats())
```

`tick()` devolve uma lista vazia antes do próximo intervalo. `drain()`
ignora o intervalo e mantém o limite por chamada. `pause()` suspende a
entrega enquanto a aquisição continua. `resume()` libera a próxima leitura.
`stop()` é definitivo e permite esvaziar os dados restantes com `drain()`.
Em sobrecarga, `drop_oldest` remove as entradas mais antigas e
`drop_newest` descarta as novas. O limite é em itens. Para manter canais
sincronizados, envie uma tupla por instante com `push((tempo, x, y))`.

`stats()` informa as perdas, o pico da fila, a taxa média de entrada desde
o início e a espera em milissegundos do primeiro item da última entrega.
Para gravar objetos `Sample`, use `write_samples(arquivo, stream.drain())`.
Para reler, use `stream.push_many(read_samples(arquivo))` com um fluxo aberto.
Ao importar arquivos maiores que a capacidade, intercale leitura e consumo.

Use `await stream.acquire(conectar, retries=3, delay=0.25)` com uma função
que retorna um iterador assíncrono de lotes. Após um `OSError`, o fluxo
reabre a fonte. A fonte controla a posição de retomada para evitar duplicatas.
Cancele a tarefa para interromper uma espera de rede bloqueada.

## Versão 3.1.0

Instale com `python -m pip install pymtiger==3.1.0`. Crie um painel com
`python -m pymtiger new oficina`. Entre na pasta e execute `python app.py`.
Abra `editor.html` para compor o painel, salve `painel.json` ao lado do app e reinicie.
O segundo modelo está em `python -m pymtiger new cena --template 3d`.

Consulte o [guia de migração e integrações](https://github.com/Romero-Softwares/pymtiger/blob/v3.1.0/docs/v1.md)
e a [referência de API](https://github.com/Romero-Softwares/pymtiger/blob/v3.1.0/docs/api.md)
para coleta, alertas, relatórios, análise, extensões e renderização física opcional.

## Coleta e visualização

Execute `python -m exemplos.dados.exemplo_coleta` para acompanhar temperatura e umidade simuladas.
O processo grava em `dados/coleta.sqlite3` a cada segundo, mesmo sem navegador aberto.
Encerre com Ctrl+C. Para rever o histórico, use
`python -m exemplos.dados.exemplo_analytics --db dados/coleta.sqlite3 --source temperatura`.

Use `archive.collect(lote, filas)` na thread que abriu o `SampleArchive`.
Passe um lote finito em ordem de tempo e um dicionário de origem para `Inbox`.
Uma origem desconhecida gera `KeyError` e cancela o lote. O método retorna
o número de novas combinações de origem e horário e só enfileira essas leituras
após a gravação. Execute `drain()` em cada fila no ciclo do painel.
Se a fila lotar, o histórico conserva as leituras descartadas da prévia.

Explore as cenas com `python -m exemplos.graficos.exemplo_sala` e `python -m exemplos.graficos.exemplo_joia`.
A prévia adaptativa mantém sombras e o primeiro reflexo durante a interação.

Execute `python -m exemplos.interface.exemplo_fontes` para explorar títulos com profundidade e
`python -m exemplos.interface.exemplo_janela` para experimentar barras personalizadas e indicadores de progresso.

Veja [medições e capturas](https://github.com/Romero-Softwares/pymtiger/blob/v3.1.0/docs/bancada.md) e o [exemplo completo](https://github.com/Romero-Softwares/pymtiger/blob/v3.1.0/AppTestPyMtiger/bancada.py).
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

Para experimentar uma janela completa, execute `python -m exemplos.interface.exemplo_janela`
ou `python -m exemplos.interface.exemplo_janela web`. Clique em **Avançar** até completar as
cinco etapas e em **Reiniciar** para voltar a zero. Reduza a largura para
empilhar as colunas e a altura para testar a rolagem.

![Janela da Oficina com 60% da carga simulada](https://raw.githubusercontent.com/Romero-Softwares/pymtiger/v3.1.0/docs/janela.png)

O [exemplo completo](https://github.com/Romero-Softwares/pymtiger/blob/v3.1.0/exemplos/interface/exemplo_janela.py) usa os componentes de `pymtiger.ui`.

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
  de `pymtiger.ui` e use no lugar de `ProgressBar` em `exemplos/interface/exemplo_janela.py`.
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

Execute `python -m exemplos.interface.exemplo_fontes` no desktop ou `python -m exemplos.interface.exemplo_fontes web` na web.

## Slides, paralaxe e conteúdo dinâmico

No código-fonte local, execute `python -m exemplos.interface.exemplo_slides` para abrir a apresentação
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

Os scripts citados a seguir estão no [repositório de exemplos](https://github.com/Romero-Softwares/pymtiger/tree/v3.1.0/exemplos). Execute os comandos na raiz do projeto.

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

Execute `python -m exemplos.graficos.exemplo_efeitos` para incluir o anel 3D e seu reflexo.
Veja o [código do painel completo](https://github.com/Romero-Softwares/pymtiger/blob/v3.1.0/exemplos/graficos/exemplo_efeitos.py).
Continue com [vidro líquido](#vidro-líquido-e-brilho-interativo) e
[iluminação 3D](#cena-3d-interativa-no-pc-e-na-web).

## Bordas personalizadas

Execute `python -m exemplos.graficos.exemplo_bordas` para gerar a galeria `docs/galeria/bordas.svg`.
Veja os [135 ícones com os 15 estilos de borda](https://raw.githubusercontent.com/Romero-Softwares/pymtiger/v3.1.0/docs/icones-bordas.png).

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
Veja a [galeria 3D](https://raw.githubusercontent.com/Romero-Softwares/pymtiger/v3.1.0/docs/icones-3d.png) ou gere o SVG com
`python -m exemplos.graficos.exemplo_icones_3d`.

### Catálogo e imagens locais

Consulte a [galeria de ícones](https://github.com/Romero-Softwares/pymtiger/blob/v3.1.0/docs/icones.svg) ou use `ICON_GROUPS["business"]`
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

Execute `python -m exemplos.interface.exemplo_layout` para abrir o monitor de 100 mil estações
ou `python -m exemplos.interface.exemplo_layout web` para servir em http://127.0.0.1:8000/.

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
python -m exemplos.interface.exemplo_universal
python -m exemplos.interface.exemplo_universal --web --port 8000
```

O primeiro modo usa controles desenhados pela PyMTiger com `Drawing`.
No Windows a janela usa Win32 e GDI. No Linux requer X11, Cairo e librsvg
2.46 ou superior. Use Tab e Shift+Tab para navegar, setas para escolher
opções e Page Up ou Page Down para rolar. Use Shift+setas para selecionar
e Ctrl+A/C/X/V para selecionar tudo, copiar, recortar e colar. Campos simples
de uma linha também aceitam arraste. No X11, a entrada usa UTF-8 com XIM.
Sem XIM, há suporte a símbolos Unicode diretos e, com libxkbcommon, a
outros alfabetos. Instale `xclip` para trocar texto com outros aplicativos
no X11. Sem ele, a área de transferência é interna ao processo.
Em outros sistemas use a versão web. Feche a janela
antes de executar o segundo comando de demonstração no mesmo terminal.

### Mouse e estados dos controles

`Field`, `Action` e `Page` (aba) aceitam `cursor` e `enabled`.
Na agenda, o botão volta a ficar disponível quando há tarefas na fila.

```python
from exemplos.interface.exemplo_universal import app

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
uso local ou redes internas controladas. O login é opcional no WSGI com HTTPS.

Para servir o aplicativo em `/painel/`, configure o servidor WSGI para
enviar `SCRIPT_NAME=/painel` e `PATH_INFO=/`. Um GET em `/painel` com
`PATH_INFO` vazio redireciona para `/painel/` antes de criar a sessão.
Após um envio, a página volta a esse endereço. A paginação acrescenta
`#mt-range` para levar o foco ao intervalo de linhas exibido.

### Contas locais com a biblioteca padrão

Cadastre cada conta uma vez em um processo administrativo separado, com
permissões restritas sobre os arquivos SQLite e seus diretórios.

```python
from getpass import getpass
from pymtiger.accounts import Accounts

accounts = Accounts("contas.sqlite3")
accounts.set_password("ana", getpass("Senha de 15 a 1024 caracteres: "))
```

No processo WSGI use `application = app.wsgi(accounts=Accounts("contas.sqlite3"), user_db="dados.sqlite3")`.
Esse modo exige HTTPS indicado pelo servidor confiável em `wsgi.url_scheme`.
Use um processo para as sessões em memória. O estado salvo por usuário
permanece após reinício. A senha usa PBKDF2-HMAC-SHA256 com sal individual
e 600 mil iterações. Cinco falhas bloqueiam a conta por cinco minutos.
Limite também requisições no servidor frontal para controlar o custo de CPU.
Trocar a senha ou chamar `accounts.revoke("ana")` invalida as sessões na
próxima requisição. Sair encerra apenas a sessão atual.

### Gráficos sincronizados e edição

Execute `python -m exemplos.dados.exemplo_sinais` para explorar duas séries ou
`python -S -m exemplos.dados.exemplo_sinais --medir` para medir sem pacotes externos.
Para manter um endereço previsível na IDE, execute
`python -m exemplos.dados.exemplo_sinais --porta 51501 --sem-navegador` e abra
`http://127.0.0.1:51501/` enquanto o processo estiver ativo.
O botão **Pico FFT** usa `plot.spectral_peak(10000, interpolate=True)` na entrada simulada
a 10 kHz. Remove a média e aplica a janela Hann. A resolução é de
10000/N Hz para N amostras visíveis. Trechos curtos podem não resolver
a frequência do sinal. A API exige uma potência de dois sem lacunas.
A interpolação opcional usa três pontos da mesma FFT para estimar frequência
e amplitude de um tom isolado entre bins. Ela preserva o pico discreto junto
a DC e Nyquist e não aumenta a resolução entre tons próximos.

#### Inspeção offline

Execute `python -m exemplos.dados.exemplo_sinais --exportar sinais.html` e abra o arquivo no
navegador. Arraste sobre uma curva para ampliar todos os canais e clique para
ler a mesma amostra em cada canal. Desfazer e Refazer percorrem as vistas.

`from pymtiger.scope import scope_html` disponibiliza `scope_html(a, b)` para
dois ou mais sinais ou `scope_html(a)` para um canal. O HTML contém os dados
da interseção dos intervalos visíveis na escala fixa de cada canal. Pause a
aquisição durante a captura. O tamanho cresce com o número de amostras.
Durante o zoom, o WebGL reutiliza os vértices e localiza por busca binária
o primeiro trecho visível entre as lacunas. Sem contexto WebGL, o navegador
desenha via Canvas 2D, preservando os extremos por coluna e as lacunas.
Se o navegador restaurar o contexto, o painel tenta recriar os recursos
WebGL e redesenha o intervalo atual sem redefinir o cursor.
Execute `python -m exemplos.dados.exemplo_sinais --exportar sinais.html` e abra o arquivo local.
Arraste para selecionar um intervalo, use a roda para ampliar junto ao ponteiro
e as setas horizontais para deslocar a janela. Cada canal mostra a contagem
válida, mínimo, máximo, média e RMS, ignorando lacunas. **Exportar CSV** salva
apenas a janela visível com campos vazios nas lacunas. Com `scope_html(a, b, rate=10000)`,
a taxa comum em Hz habilita a coluna de tempo (índice dividido pela taxa)
e o intervalo de tempo entre a primeira e a última amostra.

```python
from pymtiger import LivePlot, PlotRange

view = PlotRange()
plot = LivePlot("Entrada", "V", -1, 1, capacity=65536, view=view)
plot.extend([0, 1, 0, -1] * 1024)
view.select(0, 4096)
freq, amplitude = max(plot.spectrum(1000), key=lambda item: item[1])
view.zoom(2)
view.pan(100)
view.probe(2148)
svg = plot.svg()
```

Ao mover o cursor com `view.probe()`, a LivePlot reutiliza os pontos de cada
trecho contínuo e sua representação em SVG. O texto das coordenadas só é
gerado na primeira exportação da curva. Uma mudança no intervalo visível
ou na escala vertical substitui o cache no próximo desenho. Lacunas continuam
separando os trechos, sem linhas entre amostras desconectadas.

Para obter quadros da curva e do cursor em memória, use OpenGL 3.3 com
WGL no Windows ou GLX no Linux. O painel nativo e o SVG continuam independentes
desse recurso. A sessão não desenha títulos, eixos ou legendas.

```python
from pymtiger.plot_gl import plot_session

def capturar(renderer):
    inicial = renderer.pixels(plot)
    plot.view.probe(plot.count - 1)
    return inicial, renderer.pixels(plot)

quadros = plot_session((1024, 384), capturar)
```

Use o renderizador apenas dentro da função de captura. Cada quadro contém
bytes RGBA (ou BGRA com `bgra=True`), começando pela linha inferior.
A largura define a resolução do envelope. Mover o cursor reutiliza o buffer
de vértices da sessão. Execute `python -m tools.benchmark_plot_gl` para medir
o tempo de atualização do cursor e leitura do quadro após aquecimento.

No Windows com OpenGL 3.3, execute `python -m exemplos.dados.exemplo_sinais --pc-gl` ou use
`board.run(backend="pc-gl")`. Cada LivePlot usa uma área de 320 × 136 pixels.
O painel mantém uma cópia BGRA por curva e desenha cursor, textos e controles
com GDI. Mover o cursor reutiliza essa cópia. Alterar dados visíveis, escala
ou tema exige nova leitura da GPU. Para usar apenas o desenho nativo,
selecione `backend="pc"`.

No PowerShell, defina `$env:PYMTIGER_UIA='1'` antes de iniciar o painel
para expor os controles e as mudanças de foco ao Windows UI Automation.
Use Tab e Shift+Tab para navegar e Enter para ativar o controle selecionado.
Os nomes incluem o estado das chaves e o valor dos seletores.

Execute `python -m tools.benchmark_plot_fps` para medir o movimento do cursor
e a leitura de quadros RGBA de 1024 × 384 com 1.048.576 amostras.
O teste usa a mediana de cinco lotes de 50 quadros após aquecimento.
A taxa mede a geração de imagens em memória, sem apresentação no monitor.

No Windows, `python -m tools.benchmark_panel_fps` abre o exemplo de sinais
com dois gráficos e controles, move o cursor compartilhado e repinta toda
a área cliente. Mantenha a janela visível e sem redimensionar até o fechamento
automático. Após 20 intervalos de aquecimento, são medidos 150 intervalos
entre pinturas, com FPS médio, mediana e percentil 95 do tempo por quadro.
O modo padrão usa `pc-gl` com curvas em cache e aguarda o GDI. Use `--cpu`
para medir `pc` e acrescente `--dwm` a qualquer modo para aguardar o compositor.
A taxa inclui a atualização do painel com dados estáticos. Ela não mede
aquisição contínua nem confirma quantos quadros o monitor físico exibiu.

Acrescente `--pan` para deslocar a janela de 8.192 amostras pelo histórico
de 65.536 posições, na ida e na volta, com o cursor no centro. A taxa conta
atualizações completas da janela.

Para medir o zoom sincronizado, use `python -m tools.benchmark_panel_fps --zoom`.
A janela percorre de 8.192 a 65.536 amostras e volta à escala inicial em 150 quadros.
Use `--dwm` para aguardar o compositor.

Para medir o painel CPU em memória no Windows, use
`python -m tools.benchmark_panel_memory --paced zoom --dpi 120`.
São seis séries de 150 quadros a 60 Hz. O relatório separa a geração
do quadro, a pintura e os atrasos ao acordar. O p95 de trabalho exclui
a espera. O intervalo entre quadros inclui a espera.
Acrescente `--bands` a `--paced zoom` ou `--paced pan` para incluir o
cálculo da faixa alterada e repintar só essa região depois do primeiro
quadro de cada série. Por padrão, `--paced` repinta o painel inteiro.

Com `--clips zoom` no lugar de `--paced zoom`, cada quadro já gerado é
pintado três vezes, alternando a ordem entre área inteira, metade esquerda
e metade direita. A medição inclui a cópia para um bitmap em memória.
Com `--profile zoom`, o painel usa a faixa automática de repintura. O
relatório mostra a mediana e o p95 por quadro da coleta do envelope,
do cálculo da faixa, da conversão dos vértices e de `GdipDrawLines`.
Esse perfil requer GDI+ e inclui o custo de coletar o envelope em tuplas.
Use `pan` no lugar de `zoom` em qualquer um dos modos para medir o
deslocamento. A apresentação na tela exige o teste em janela.

Nos gráficos vinculados, `plot.focus_samples(8192, center=32768)` centraliza
a faixa nos dados retidos pelo gráfico de referência e posiciona o cursor
no centro da faixa efetiva. Retorna o par `(início, fim_exclusivo)` e
notifica os observadores uma vez. Sem centro explícito, usa o centro atual.

Para acelerar a carga inicial e o fluxo contínuo, passe lotes de `array('d')`
do módulo padrão `array` a `plot.extend()`. Com capacidade a partir de 64,
o gráfico processa blocos alinhados mesmo ao dar a volta no buffer circular.
Lotes múltiplos de 64 aproveitam melhor esse caminho quando a contagem
inicial também é múltipla de 64. O gráfico copia os
dados, indexa blocos de 64 amostras e calcula os blocos menores sob demanda
no primeiro zoom ou na busca de cruzamentos. Valores não finitos viram
lacunas. Para novas leituras individuais, use `plot.push(valor)`.

Para lotes contíguos de `double` maiores que o histórico, `extend` pula
voltas que seriam sobrescritas e processa menos de duas capacidades do
anel. A contagem inclui todo o lote. Os índices de blocos de 2 a 32
amostras são alocados sob demanda, por exemplo ao ampliar a vista.

Ao mover o cursor, o gráfico reutiliza as coordenadas da última curva.
Isso também vale durante a aquisição se a janela selecionada continuar
inteira no histórico. Mudar o intervalo visível ou a escala vertical
recalcula a curva. O cursor e a leitura são atualizados a cada desenho.

Passe a mesma vista a outros gráficos para sincronizá-los. Use
`disconnect = view.connect(callback)` para receber a vista após mudanças
e `disconnect()` para desligar. `view.follow()` mostra o histórico disponível.
Use `plot.extrema()` para consultar o mínimo e o máximo visíveis pelo índice
de blocos. O resultado é `None` quando só há lacunas ou a vista está vazia.
Ative `plot.auto_y = True` para ajustar a escala vertical à vista sem mudar
os limites do sinal. No exemplo, o botão **Ajuste vertical** controla as duas séries.

**Pico da entrada** posiciona os dois cursores no primeiro máximo visível.
`plot.extrema_points()` retorna os pares (índice, valor) do mínimo e do máximo
ou `None` sem dados. **Subida por zero** avança até o próximo cruzamento e
volta ao primeiro ao chegar ao fim. Use `plot.crossing(0, after=view.cursor)`
ou passe `rising=False` para descidas. A busca retorna o índice da chegada
ao nível ou `None`, ignora pares com lacunas e pula blocos de um só lado do nível.

**Medir trecho** calcula o valor eficaz (RMS) e conta as lacunas nas duas séries.
`plot.statistics()` calcula sob demanda resumos de blocos completos a partir
de 256 amostras. A primeira leitura é linear. Leituras repetidas ou com zoom
reutilizam os blocos já calculados e processam as bordas menores diretamente.
O cache tem menos de duas entradas por 256 posições de capacidade e distingue
voltas do buffer pelo índice absoluto. Retorna `count`, `missing`, `minimum`, `maximum`,
`mean` e `rms` ou `None` sem dados válidos. Use
`plot.spectrum(1000, window="hann", detrend=True)` para remover a média e
aplicar a janela Hann periódica com compensação de amplitude. A FFT exige
um intervalo sem lacunas com tamanho potência de dois, a partir de dois pontos.
Para gerar um mapa de calor offline com leitura pelo cursor, execute
`python -m exemplos.dados.exemplo_sinais --espectrograma mapa.html`. A função
`pymtiger.scope.spectrogram_html(plot, 1000, size=256, hop=128)` retorna o HTML.
A escala de cor usa dB relativos a uma unidade do canal, de −120 a +60 dB,
com resolução aproximada de 0,71 dB. Cinza indica janelas com lacunas.

`plot.spectrogram(1000, size=256)` percorre a seleção em janelas completas
com 50% de sobreposição, Hann e remoção da média por padrão. Cada par contém
o índice absoluto inicial e as amplitudes lineares ou `None` para lacunas.
O bin `k` corresponde a `k * taxa / size` Hz. Consuma o iterador antes de
sobrescrever as amostras no buffer circular.

Use `plot.push(valor)` na mesma thread do desenho. A capacidade deve ser
potência de dois. O índice circular descarta amostras antigas, preserva
extremos e interrompe a linha nos blocos com lacunas. A FFT requer
amostras equidistantes sem lacunas e tamanho potência de dois.

Nos campos nativos, Ctrl+D seleciona uma palavra. Em TextArea, Ctrl+L
seleciona a linha e Ctrl+I/U aplica ou remove recuo. Na janela, use
`find_text(campo, termo)` e `replace_all(campo, termo, texto, multiline=True)`
para busca literal e substituição agrupada. Chame `refresh()` após a operação.

### Sessões e identidade externa

Configure os limites com `app.wsgi(max_sessions=256, idle_timeout=3600)`
(tempo em segundos). A opção `require_user=True` exige que um servidor ou
middleware confiável autentique cada requisição e defina `REMOTE_USER`.
Ela vincula a sessão à identidade recebida e recusa o arquivo compartilhado
`storage`. Não derive a identidade diretamente de cabeçalhos do cliente.
O cookie recebe `Secure` quando o WSGI informa HTTPS.

Para persistir o estado de cada conta entre reinícios, use
`app.wsgi(require_user=True, user_db="contas.sqlite3")` com um arquivo
dedicado à aplicação. O servidor deve fornecer um identificador estável e
exclusivo em `REMOTE_USER`. O SQLite guarda o estado JSON confirmado pelas
ações. Por padrão, o servidor mantém a sessão em memória.
Se outra sessão gravar antes, a versão antiga recebe HTTP 409 e deve reabrir
a página. Efeitos externos dos callbacks não fazem parte da transação.

Para compartilhar sessões entre processos WSGI da mesma aplicação na mesma
máquina, use `app.wsgi(session_db="sessoes.sqlite3")` em todos os processos.
Use um arquivo local exclusivo, protegido pelo sistema operacional. Ele contém
identificadores, tokens e dados de formulários e sobrevive a reinícios.
Mantenha a mesma versão da aplicação e os mesmos limites em todos os processos.
O limite de sessões passa a valer para o banco inteiro. O SQLite serializa
as requisições durante os callbacks e a renderização. Use callbacks curtos.

O modo compartilhado aceita estado JSON, páginas, campos, notificações e
diálogos sem `on_confirm` ou borda personalizada. O `setup` é reaplicado ao
restaurar a sessão e deve ser idempotente. Não use `storage` nesse modo.
É possível combinar `session_db` com `accounts` ou `require_user=True` e
`user_db` em arquivos separados. Cada banco tem sua própria transação.

## Telas e modelos 3D

### Controlador MIDI

![Controlador MIDI Pulse 16 modelado em 3D na PyMTiger](https://raw.githubusercontent.com/Romero-Softwares/pymtiger/v3.1.0/docs/3d/studio.png)

Execute `python -m exemplos.cenas.exemplo_studio` para girar o controlador, separar as peças e trocar a paleta.

### Coleção de xadrez

![Peão, torre e dama em 3D na vista de perfil](https://raw.githubusercontent.com/Romero-Softwares/pymtiger/v3.1.0/docs/3d/xadrez.png)

Execute `python -m exemplos.cenas.exemplo_xadrez` para comparar as peças de perfil, de cima ou em vista elevada. Ative **Malha** para ver as arestas de cada modelo.

### Órbita

![Três anéis em 3D mostram a ocupação dos volumes Projetos, Mídia e Backups](https://raw.githubusercontent.com/Romero-Softwares/pymtiger/v3.1.0/docs/3d/orbita.png)

Execute `python -m exemplos.cenas.exemplo_orbita` para comparar dois períodos simulados.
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

## Painéis e telemetria

![Estação de bombeamento com instrumentos sobre painéis em gradiente](https://raw.githubusercontent.com/Romero-Softwares/pymtiger/v3.1.0/docs/galeria/preview.png)

No Windows, execute `python -c "from tools.galeria_pc import exemplos; exemplos()"`
na raiz do repositório para recriar o painel em PNG e SVG e as três imagens 3D.
O gerador usa os dados simulados de `app.py` e os acabamentos de `exemplos/graficos/exemplo_acabamento.py`.

Execute `python -m exemplos.automacao.exemplo_motor` e selecione **Alarme** ou **Perder sinal** para observar as mudanças no medidor e no gráfico.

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

### Automação industrial com tanque simulado

Execute `python -m exemplos.automacao.exemplo_automacao` e mantenha a página aberta. A cada
atualização, o simulador calcula o novo nível conforme o consumo e o estado
da bomba B01. O `FillController` liga a bomba em 30% e a desliga em 80%.
Entre esses limites ela mantém o estado anterior.

Para testar o bloqueio, desligue **Sensor** por três segundos. A bomba para
quando a leitura expira. Religue o sensor, aguarde uma leitura e clique em
**Rearmar**. Para testar o alarme, ative **Simular nível alto** e depois
desative a opção. O rearme fica disponível quando o nível cai abaixo de 87%.
Se o nível ainda estiver acima de 30%, a bomba aguarda a próxima partida.

Para usar Modbus TCP local, execute `python -m exemplos.automacao.exemplo_automacao --modbus`.
O simulador abre uma porta dinâmica em `127.0.0.1`. O cliente lê o nível
percentual do LT01 na unidade 1, função 04, endereço 0. Desligue **Sensor**
e aguarde a próxima atualização. A conexão cai e a B01 para nesse ciclo.
Religue **Sensor** para reconectar. Mesmo a 30% ou menos, a bomba só volta
a ligar após uma leitura válida sem alarme e um clique em **Rearmar**.

Ative **ID de transação incorreto** para o LT01 responder com o ID anterior.
A B01 para na primeira resposta rejeitada. Desative a opção e aguarde
**Rearme disponível**. Com o nível a 30% ou menos, clique em **Rearmar**
para religar a bomba.

O exemplo só simula a saída e não escreve em equipamentos. O ciclo depende
das consultas do navegador.

Para gravar o nível do LT01 em SQLite, use o primeiro comando e mantenha
o painel aberto durante a simulação. Encerre com Ctrl+C e execute o segundo
comando para exportar o histórico completo em ordem cronológica.

```sh
python -m exemplos.automacao.exemplo_automacao --modbus --historico coleta.sqlite3
python -m exemplos.automacao.exemplo_automacao --historico coleta.sqlite3 --exportar lt01.csv
```

O CSV registra horário Unix em segundos, origem, nível em porcentagem e
qualidade. Uma falha de leitura produz valor vazio e qualidade `bad`.
O exportador abre o banco somente para leitura e exige um nome novo para o CSV.
Se o SQLite falhar ou o horário se repetir para o LT01, o painel contabiliza
a gravação perdida e a simulação continua sem reenvio. Em caso de repetição,
o banco mantém a primeira leitura.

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

![Linhas diagonais refratadas nas bordas de um painel translúcido sobre degradê do amarelo ao vermelho](https://raw.githubusercontent.com/Romero-Softwares/pymtiger/v3.1.0/docs/pc/vidro.png)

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

![Duas luzes iluminam uma esfera metálica e outra de vidro que refrata um bloco vermelho sobre piso refletivo](https://raw.githubusercontent.com/Romero-Softwares/pymtiger/v3.1.0/docs/pc/estudio.png)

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
- Consulte o [código do vidro e do estúdio](https://github.com/Romero-Softwares/pymtiger/blob/v3.1.0/exemplos/graficos/exemplo_optica.py).
- Para recriar as três capturas em `docs/pc` no Windows, execute `python -S -m tools.galeria_pc`.

## Análise incremental e gráficos

Execute `python -m exemplos.dados.exemplo_analytics` para abrir o painel ou
`python -m exemplos.dados.exemplo_analytics --svg` para salvar `analytics.svg`.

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
python -m exemplos.dados.exemplo_analytics --export temperatura.csv --svg
python -m exemplos.dados.exemplo_analytics --csv temperatura.csv --svg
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
python -m exemplos.dados.exemplo_analytics --db demo.db --demo --svg
python -m exemplos.dados.exemplo_analytics --db demo.db --source sensor-1 --start 10 --end 30 --export trecho.csv --svg
python -m exemplos.dados.exemplo_analytics --db copia.db --csv trecho.csv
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

- A matriz de CI cobre Windows e Linux com Python 3.10 e 3.13. O suporte a Wayland direto depende dos protocolos disponíveis no compositor. A matriz não garante compatibilidade com todos os drivers, monitores ou leitores de tela. macOS não faz parte da matriz.
- O teste de cobertura usa coverage apenas em desenvolvimento. O limite de 85% vale para core, drawing, analytics, dashboard, widgets, telemetry, repaint e svg em conjunto. O relatório geral inclui também os demais módulos.
- Use `python -m tools.carga_telemetria --segundos 3600 --instrumentos 12 --json carga.json`. Compare p95 e p99 de lotes, custo médio de SVG e crescimento em bytes com a mesma máquina e configuração. O crescimento mede alocações Python entre o fim do aquecimento (até 60 segundos) e o fim da carga. Não mede a memória total do processo. Os limites opcionais são `--max-p95` em ms e `--max-crescimento` em bytes. A execução manual na CI usa 8 MiB como limite inicial de crescimento e guarda o JSON.
- Para consultar assinaturas e documentação local, execute `python -m pydoc pymtiger.analytics`, `python -m pydoc pymtiger.widgets` ou `python -m pydoc pymtiger`.
- Antes de remover uma API pública, o projeto documenta a alternativa e emite `DeprecationWarning` por pelo menos uma versão intermediária. Correções urgentes de segurança podem antecipar mudanças, com justificativa nas notas de versão.
