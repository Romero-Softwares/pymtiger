# Coleta, análise e gráficos em tempo real

[Todos os guias](index.md) · Execute os exemplos na raiz do repositório.

## Do CSV brasileiro ao gráfico

O exemplo usa o cabeçalho `timestamp;value;source;quality` e horários Unix
em segundos. Uma linha inválida reverte a importação do lote inteiro.

```python
from io import StringIO
from pymtiger import LivePlot, SampleArchive, read_samples

csv = StringIO("timestamp;value;source;quality\n"
               "1;2,5;A;good\n2;;A;bad\n3;4,5;A;good\n")
plot = LivePlot("Tensão", "V", 0, 5, capacity=65536)
with SampleArchive(":memory:") as archive:
    archive.append(read_samples(csv, delimiter=";", decimal=","))
    for block in archive.read_value_blocks("A", start=1, end=4):
        plot.extend(block)
assert list(plot.envelope(3)) == [(0, 2.5), None, (2, 4.5)]
```

As consultas seguem a ordem de horário e incluem o início e excluem o fim.
`read_values` entrega um valor por vez, com `None` para leituras vazias.
`read_value_blocks` entrega vetores de até 4.096 números por padrão
(`block_size`) e representa esses vazios com NaN. O gráfico conserva as
últimas amostras até sua capacidade e usa o índice no eixo horizontal.
Nenhum dos dois métodos filtra por qualidade ou cria pontos para horários
ausentes. Use `read` quando precisar dos horários ou da qualidade de cada leitura.

Execute `python -m tools.benchmark_archive_plot` para comparar os três
caminhos com 100 mil amostras no SQLite em memória. O teste mede a mediana
de cinco execuções e, em outra execução, o pico de alocações Python com
`tracemalloc`. A criação do banco fica fora da medição.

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

Veja [medições e capturas](https://github.com/Romero-Softwares/pymtiger/blob/v3.1.1/docs/bancada.md) e o [exemplo completo](https://github.com/Romero-Softwares/pymtiger/blob/v3.1.1/AppTestPyMtiger/bancada.py).
Para instalar a cópia deste repositório, execute o comando abaixo na raiz.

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

### CSV para planilhas brasileiras

Use o mesmo formato na leitura e na escrita. A vírgula decimal afeta apenas
o horário e o valor. A origem pode conter pontuação, aspas e quebras de linha.
O leitor aceita UTF-8 com ou sem BOM. Evite separadores de milhar.

```python
from io import StringIO
from pymtiger import Sample, read_samples, write_samples

arquivo = StringIO(newline="")
formato = dict(delimiter=";", decimal=",")
leituras = [Sample(1.5, 23.75, "Motor; A"), Sample(2, None, "Motor; A", "bad")]
write_samples(arquivo, leituras, **formato)
arquivo.seek(0)
assert list(read_samples(arquivo, **formato)) == leituras
```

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
