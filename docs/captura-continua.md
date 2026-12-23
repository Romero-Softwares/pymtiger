# Captura contínua em CSV

Use um diretório novo por captura e mantenha os canais na mesma ordem.
Grave entre atualizações, sem modificar os canais durante a escrita.
O segundo índice retornado por `write_table` é o início da próxima gravação.
O intervalo inclui o primeiro índice e exclui o segundo.

```pycon
>>> from pathlib import Path
>>> from tempfile import TemporaryDirectory
>>> from pymtiger import LivePlot, StartUnavailableError
>>> pasta = TemporaryDirectory()
>>> canais = {n: LivePlot(n, "V", 0, 9, capacity=4) for n in "AB"}
>>> def gravar(numero, inicio=None):
...     arquivo = Path(pasta.name) / f"parte-{numero}.csv"
...     novo = inicio is None
...     with arquivo.open("x" if novo else "a", encoding="utf-8", newline="") as fluxo:
...         return LivePlot.write_table(canais, fluxo, header=novo,
...             start=0 if novo else inicio, require_start=not novo)
>>> def inserir(valores):
...     canais["A"].extend(valores)
...     canais["B"].extend([None if i == 5 else 9 - i for i in valores])
>>> inserir(range(2))
>>> _, cursor = gravar(1)
>>> inserir(range(2, 8))
>>> try:
...     _, cursor = gravar(1, cursor)
... except StartUnavailableError as erro:
...     print(erro)
...     primeiro, cursor = gravar(2)
Início 2 indisponível, intervalo começa em 4
>>> primeiro, cursor
(4, 8)
>>> inserir([8, 9])
>>> _, cursor = gravar(2, cursor)
>>> _, cursor
(8, 10)
>>> import csv
>>> def conferir(numero):
...     with (Path(pasta.name) / f"parte-{numero}.csv").open(encoding="utf-8", newline="") as fluxo:
...         linhas = csv.reader(fluxo)
...         return next(linhas), [int(linha[0]) for linha in linhas]
>>> conferir(1)
(['index', 'A', 'B'], [0, 1])
>>> conferir(2)
(['index', 'A', 'B'], [4, 5, 6, 7, 8, 9])
>>> canais["A"].extend([0, 1, 2, None, 4, 5])
>>> canais["B"].extend([9, 8, 7, 6, 5, 4])
>>> try:
...     gravar(2, cursor)
... except StartUnavailableError:
...     print(gravar(3))
(12, 16)
>>> from contextlib import closing
>>> def abrir_partes(partes):
...     for numero in partes:
...         arquivo = Path(pasta.name) / f'parte-{numero}.csv'
...         with arquivo.open(encoding='utf-8', newline='') as fluxo:
...             yield numero, fluxo
>>> def validar(partes, **limites):
...     with closing(abrir_partes(partes)) as fluxos:
...         return LivePlot.validate_table_parts(fluxos, 'AB', **limites)
>>> partes = (1, 2, 3)
>>> validar(partes)
[(2, 4), (10, 12)]
>>> validar((2,), expected_start=0, expected_stop=16)
[(0, 4), (10, 16)]
>>> validar((), expected_start=0, expected_stop=16)
[(0, 16)]
>>> validar((1, 2, 2))
Traceback (most recent call last):
...
ValueError: Parte 2 fora de ordem ou sobreposta
>>> b = LivePlot("B", "V", 0, 9, capacity=16)
>>> destino = {"B": b, "A": LivePlot("A", "V", 0, 9, capacity=16, view=b.view)}
>>> def reproduzir(destino, inicio=0, fim=None):
...     with closing(abrir_partes(partes)) as fluxos:
...         return list(LivePlot.replay_table_parts(destino, fluxos, batch_size=4,
...                                                 start=inicio, stop=fim))
>>> lotes = reproduzir(destino)
>>> lotes
[(0, 0, 2), (4, 2, 4), (8, 6, 2), (12, 8, 4)]
>>> b.view.probe_original(5, lotes)
3
>>> b.view.cursor_readings(destino.values())
(('gap', None), ('value', 5.0))
>>> b.view.probe_original(10, lotes) is None
True
>>> b.view.cursor
3
>>> from io import StringIO
>>> dados = list(LivePlot.read_table(StringIO(LivePlot.table_csv(destino)), "BA"))
>>> [par for indice, par in dados]
[(9.0, 0.0), (8.0, 1.0), (5.0, 4.0), (None, 5.0), (3.0, 6.0), (2.0, 7.0), (1.0, 8.0), (0.0, 9.0), (7.0, 2.0), (6.0, None), (5.0, 4.0), (4.0, 5.0)]

```

Para recortar o intervalo [3, 11), use os mesmos limites originais em cada
arquivo. Os dois limites caem em trechos perdidos. Apenas a segunda parte
contribui com amostras, dos índices 4 a 9.

```pycon
>>> destino = {n: LivePlot(n, "V", 0, 9, capacity=16) for n in "AB"}
>>> reproduzir(destino, 3, 11)
[(4, 0, 4), (8, 4, 2)]

```

Um arquivo sem amostras mantém o último índice conhecido. Para testar isso,
intercale um cabeçalho vazio e tente retomar no índice 9, já gravado.

```pycon
>>> def simular(numero, linhas):
...     with (Path(pasta.name) / f"parte-{numero}.csv").open("x", encoding="utf-8", newline="") as fluxo:
...         csv.writer(fluxo).writerows([("index", "A", "B"), *linhas])
>>> simular(4, [])
>>> validar((1, 2, 4, 3))
[(2, 4), (10, 12)]
>>> simular(5, [(9, 9, 0), (10, 0, 9)])
>>> validar((1, 2, 4, 5))
Traceback (most recent call last):
...
ValueError: Parte 5 fora de ordem ou sobreposta
>>> pasta.cleanup()

```

Valide os arquivos fechados e mantenha-os inalterados até terminar a reprodução.
Essa primeira leitura detecta partes repetidas antes de alterar o destino.
Use `expected_start` (inclusivo) e `expected_stop` (exclusivo) para detectar
perdas nas pontas. Cada limite omitido acompanha os dados disponíveis.
Sem amostras, só é possível calcular a perda com ambos os limites.
Amostras fora do intervalo geram erro.
Os pares de índices perdidos excluem o limite superior.

O anel sobrescreveu as amostras 2 e 3. A primeira parte permanece intacta.
A segunda começa em 4 com cabeçalho próprio. Registre essa lacuna e reproduza
as partes em ordem. A segunda rotação perde os índices 10 e 11.
Cada lote informa o início original, o início local e a quantidade de linhas.
Passe a lista de lotes em ordem a `probe_original`. O índice 5 existe nos
dois canais, mas B não tem valor. O índice 10 foi perdido e a consulta
mantém o cursor na posição local 3. A posição zero também é válida.
Uma célula vazia preserva a linha e representa uma leitura ausente naquele canal.
Aqui a pasta temporária é apagada ao final do teste.
Para conservar os dados, use um diretório permanente e guarde o número da
parte e o cursor após fechar cada arquivo com sucesso.

## Retomada com fim fixo

Ao exportar uma faixa histórica, mantenha o fim exclusivo e registre a
parte descartada pelo buffer. O exemplo permite duas tentativas no total.
Se a segunda também falhar, a exceção avisa o chamador.

```pycon
>>> from pymtiger import LivePlot, StartUnavailableError
>>> def recuperar(curva, inicio, fim):
...     perdas = []
...     for tentativa in range(2):
...         try:
...             return curva.csv(start=inicio, stop=fim, require_start=True), perdas
...         except StartUnavailableError as erro:
...             perdas.append((inicio, min(fim, erro.available)))
...             inicio = erro.retry_start(fim)
...             if inicio is None:
...                 return None, perdas
...             if tentativa == 1:
...                 raise
>>> curva = LivePlot("A", "V", 0, 10, capacity=4)
>>> _ = curva.extend(range(9))
>>> recuperar(curva, 1, 4)
(None, [(1, 4)])
>>> dados, perdas = recuperar(curva, 1, 6)
>>> dados.splitlines(), perdas
(['index,value', '5,5.0'], [(1, 5)])

```

## Retomada de tabela com índice deslocado

O canal B só conserva dados a partir de 3. Use índices locais para a
retomada e aplique o deslocamento de 100 apenas na saída. A linha 104
preserva a leitura de A, mesmo sem leitura de B.

```pycon
>>> from pymtiger import LivePlot, StartUnavailableError
>>> a = LivePlot("A", "V", 0, 10, capacity=8)
>>> b = LivePlot("B", "V", 0, 10, capacity=4)
>>> _ = a.extend(range(7))
>>> _ = b.extend([0, 1, 2, 3, None, 5, 6])
>>> def tabela(inicio, fim):
...     return LivePlot.table_csv({"A": a, "B": b}, start=inicio, stop=fim,
...                               require_start=True, index_offset=100)
>>> try:
...     dados = tabela(1, 6)
... except StartUnavailableError as erro:
...     inicio = erro.retry_start(6)
...     if inicio is None:
...         raise
...     dados = tabela(inicio, 6)
>>> dados.splitlines()
['index,A,B', '103,3.0,3.0', '104,4.0,', '105,5.0,5.0']

```

Ao reimportar, compartilhe a vista entre os canais. O zoom e o deslocamento
usam posições locais. Para consultar e reexportar os índices originais,
guarde os lotes devolvidos por `replay_table`. A linha 104 ocupa a posição 1.

```pycon
>>> from io import StringIO
>>> x = LivePlot("A", "V", 0, 10)
>>> y = LivePlot("B", "V", 0, 10, capacity=4, view=x.view)
>>> canais = {"A": x, "B": y}
>>> lotes = list(LivePlot.replay_table(canais, StringIO(dados), 1))
>>> _ = x.view.select(0, 6)
>>> _ = x.view.zoom(2)
>>> _ = x.view.pan(-2)
>>> x.probe_retained(104, lotes, common_with=[y])
1
>>> x.view.cursor_readings([x, y])
(('value', 4.0), ('gap', None))
>>> saida = StringIO()
>>> _ = LivePlot.write_replay_table(canais, saida, lotes, 103, 106)
>>> saida.getvalue() == dados
True

```

Com capacidade para quatro amostras, B descarta a linha 103 ao receber
mais duas leituras. A ainda conserva essa linha. A tabela conjunta começa
em 104 porque a lacuna de B ocupa uma posição válida.

```pycon
>>> def linhas_retidas():
...     destino = StringIO()
...     LivePlot.write_replay_table(canais, destino, lotes, 103, 106)
...     return destino.getvalue().splitlines()
>>> _ = y.extend([6, 7])
>>> x.probe_retained(103, lotes)
0
>>> linhas_retidas()
['index,A,B', '104,4.0,', '105,5.0,5.0']

```

O intervalo comum inclui 104 e 105. Cada canal calcula a média com
seus próprios valores válidos. Em B, só a leitura de 105 entra na conta.

```pycon
>>> def medidas(canal, outro):
...     dados = canal.replay_stats(lotes, 103, 106, common_with=[outro],
...                                include_indices=True)
...     return dados["count"], dados["mean"], dados["min_index"]
>>> medidas(x, y)
(2, 4.5, 104)
>>> medidas(y, x)
(1, 5.0, 105)

```

Ao reimportar as duas linhas em um único lote, compare as medições com
as do intervalo comum. A primeira linha ocupa a posição local zero, mas
o mínimo de A continua no índice original 104.

```pycon
>>> arquivo = StringIO()
>>> _ = LivePlot.write_replay_table(canais, arquivo, lotes, 103, 106)
>>> _ = arquivo.seek(0)
>>> a = LivePlot("A", "V", 0, 10)
>>> b = LivePlot("B", "V", 0, 10, view=a.view)
>>> copia = {"A": a, "B": b}
>>> novos = list(LivePlot.replay_table(copia, arquivo, 2))
>>> for nome, outro in (("A", y), ("B", x)):
...     antes = canais[nome].replay_stats(lotes, 103, 106, common_with=[outro],
...                                       include_indices=True)
...     depois = copia[nome].replay_stats(novos, 103, 106, include_indices=True)
...     assert antes == depois
>>> copia["A"].replay_stats(novos, 103, 106, include_indices=True)["min_index"]
104

```

Como os canais compartilham a vista, você pode ampliar por B e deslocar
por A. O cursor acompanha a amostra 105 durante o deslocamento. Ao voltar
para 104, a posição local zero continua válida mesmo com a lacuna em B.

```pycon
>>> _ = a.view.select(0, 4)
>>> _ = b.view.zoom(2)
>>> a.view.bounds
(1, 3)
>>> b.probe_retained(105, novos, common_with=[a])
1
>>> _ = a.view.pan(-1)
>>> b.view.bounds
(0, 2)
>>> a.view.cursor_readings([a, b])
(('value', 5.0), ('value', 5.0))
>>> a.probe_retained(104, novos, common_with=[b])
0
>>> b.view.cursor_readings([a, b])
(('value', 4.0), ('gap', None))

```

Quando B descarta também 104 e 105, a exportação do mesmo intervalo
contém apenas o cabeçalho. As novas leituras ficam fora dos lotes originais.

```pycon
>>> _ = y.extend([8, 9])
>>> linhas_retidas()
['index,A,B']
>>> medidas(x, y), medidas(y, x)
((0, None, None), (0, None, None))
>>> x.replay_stats(lotes, 103, 106)["count"]
3

```

## Cursor fora da vista e amostra expirada

O zoom e o deslocamento horizontal mudam a faixa visível. Se o marcador
sair da tela, consulte `cursor_readings` para saber se o canal ainda guarda
a amostra. Aqui os dois canais guardam o índice 2, mesmo fora da vista.

```pycon
>>> from pymtiger.plot import LivePlot
>>> curto = LivePlot("A", "V", 0, 10, capacity=8)
>>> vista = curto.view
>>> longo = LivePlot("B", "V", 0, 10, capacity=16, view=vista)
>>> canais = (curto, longo)
>>> for canal in canais:
...     _ = canal.extend(range(8))
>>> _ = vista.select(0, 8)
>>> _ = vista.probe(2)
>>> _ = vista.zoom(2)
>>> _ = vista.pan(1)
>>> [">#2<" in canal.svg() for canal in canais]
[False, False]
>>> vista.cursor_readings(canais)
(('value', 2.0), ('value', 2.0))

```

Após três novas leituras, o canal curto descarta os índices 0 a 2.
Ao voltar à faixa anterior, o marcador reaparece apenas no canal longo.
O estado `expired` indica que voltar a ampliar a vista não recupera o dado.

```pycon
>>> for canal in canais:
...     _ = canal.extend([8, 9, 10])
>>> _ = vista.pan(-1)
>>> vista.cursor, vista.cursor_readings(canais)
(2, (('expired', None), ('value', 2.0)))
>>> [">#2<" in canal.svg() for canal in canais]
[False, True]

```

Para registrar o que cada canal ainda conserva, passe a `cursor_csv` um
dicionário de nomes e gráficos que compartilham a vista. As linhas seguem
a ordem do dicionário. Quando o valor está vazio, consulte `state` para
distinguir uma lacuna (`gap`) de uma amostra descartada (`expired`),
um índice indisponível (`unavailable`) ou um cursor sem posição (`unset`).

```pycon
>>> registro = vista.cursor_csv({"curto": canais[0], "longo": canais[1]})
>>> print(registro.replace("\r\n", "\n"), end="")
index,channel,state,value
2,curto,expired,
2,longo,value,2.0

```

Para medir a variação entre duas amostras sem mover o cursor, informe os
dois índices absolutos. O campo `delta` contém o valor final menos o inicial.
Se faltar qualquer uma das leituras, o campo fica vazio. Aqui apenas o
canal longo ainda tem a leitura inicial.

```pycon
>>> medidas = vista.measurement_csv({"curto": curto, "longo": longo}, 2, 6)
>>> print(medidas.replace("\r\n", "\n"), end="")
channel,start,start_state,start_value,end,end_state,end_value,delta
curto,2,expired,,6,value,6.0,
longo,2,value,2.0,6,value,6.0,4.0
>>> vista.cursor
2

```

### Medição nos índices da captura

Guarde os lotes de `replay_table` para reutilizar o mapeamento. Aqui o índice
103 ocupa a posição local 2. Com `batches`, os dois índices da medição e os
rótulos de saída seguem a captura. O delta é o valor final menos o inicial.
Um índice fora dos lotes recebe `unavailable`.

```pycon
>>> sensor = LivePlot("A", "V", 0, 10)
>>> _ = sensor.extend([9, 8])
>>> sinais = {"A": sensor}
>>> fonte = StringIO("index,A\n103,2\n104,7\n")
>>> blocos = list(LivePlot.replay_table(sinais, fonte, 1))
>>> medir = sensor.view.measurement_csv
>>> medir(sinais, 104, 103, batches=blocos).splitlines()[1]
'A,104,value,7.0,103,value,2.0,-5.0'
>>> medir(sinais, 102, 103, batches=blocos).splitlines()[1]
'A,102,unavailable,,103,value,2.0,'

```

Ao usar `replay_table_parts`, guarde cada lote produzido em uma lista.
Se a leitura falhar após o lote `(100, 0, 2)`, corrija o arquivo e retome
com os mesmos gráficos e `start=102`. Use `allow_gaps=True` se o próximo
índice for 110. Acrescente os novos lotes à lista com `blocos.extend(retomada)`.
Assim, `medir(sinais, 101, 111, batches=blocos)` consulta os dois trechos.
Os índices de 102 a 109 continuam indisponíveis. Se o gráfico já descartou
a amostra 101, a medição indica `expired` e deixa o delta vazio.

### Medir apenas alguns canais

Com `subset=True`, cada arquivo pode trazer as colunas em outra ordem.
Escolha os canais pelo nome e compartilhe a vista para medir os mesmos
índices. Guarde os lotes se quiser inverter a medição sem reler os arquivos.

```pycon
>>> c = LivePlot("C", "V", 0, 10)
>>> canais = {"C": c, "A": LivePlot("A", "V", 0, 10, view=c.view)}
>>> partes = [("p1", StringIO("index,A,B,C\n6,1,9,8\n")),
...           ("p2", StringIO("index,C,A,B\n12,3,4,7\n"))]
>>> lotes = list(LivePlot.replay_table_parts(canais, partes, subset=True))
>>> medir = c.view.measurement_csv
>>> medir(canais, 6, 12, batches=lotes).splitlines()[1:]
['C,6,value,8.0,12,value,3.0,-5.0', 'A,6,value,1.0,12,value,4.0,3.0']
>>> medir(canais, 12, 6, batches=lotes).splitlines()[1:]
['C,12,value,3.0,6,value,8.0,5.0', 'A,12,value,4.0,6,value,1.0,-3.0']

```

### Lacuna ou descarte no mesmo índice?

O canal A guarda duas amostras e B guarda quatro. Ao chegar o valor 5,
A já descartou o índice 3 (`expired`). B ainda guarda a lacuna (`gap`)
registrada nesse índice. Consulte o estado de cada canal antes de interpretar
um campo vazio. Em ambos os casos falta um valor para calcular a diferença.

```pycon
>>> from pymtiger import LivePlot
>>> a = LivePlot("A", "V", 0, 10, capacity=2)
>>> b = LivePlot("B", "V", 0, 10, capacity=4, view=a.view)
>>> canais = {"A": a, "B": b}
>>> for canal in canais.values():
...     _ = canal.extend([0, 1, 2, None, 4, 5])
>>> a.view.cursor = 3
>>> a.view.cursor_csv(canais).splitlines()[1:]
['3,A,expired,', '3,B,gap,']
>>> a.view.measurement_csv(canais, 3, 4).splitlines()[1:]
['A,3,expired,,4,value,4.0,', 'B,3,gap,,4,value,4.0,']

```

Para calcular a diferença em Python, use `measurement_readings`. Cada canal
retorna as leituras inicial e final e a diferença entre elas. Se faltar uma
leitura, a diferença será `None`. O cursor permanece no índice escolhido.

```pycon
>>> medir = a.view.measurement_readings
>>> medir(canais, 3, 4)["B"]
(('gap', None), ('value', 4.0), None)
>>> medir(canais, 5, 4)["A"]
(('value', 5.0), ('value', 4.0), -1.0)
>>> a.view.cursor
3

```

Ao medir entre arquivos, guarde os lotes para consultar os índices originais
mais de uma vez. O índice 109 está ausente dos arquivos (`unavailable`).
A linha 110 existe, mas o campo de tensão está vazio (`gap`).

```pycon
>>> sinal = LivePlot("A", "V", 0, 10)
>>> canais = {"A": sinal}
>>> partes = [("p1", StringIO("index,A\n100,2\n101,5\n")),
...           ("p2", StringIO("index,A\n110,\n111,9\n"))]
>>> lotes = list(LivePlot.replay_table_parts(canais, partes))
>>> medir = sinal.view.measurement_readings
>>> medir(canais, 109, 110, batches=lotes)["A"]
(('unavailable', None), ('gap', None), None)
>>> medir(canais, 101, 111, batches=lotes)["A"]
(('value', 5.0), ('value', 9.0), 4.0)

```

### Exportar a seleção após zoom e deslocamento

Na captura acima, amplie a primeira metade e avance uma posição local.
A janela [1, 3) inclui o fim do primeiro arquivo e o início do segundo.
Os limites de exportação [100, 112) usam os índices originais.

```pycon
>>> sinal.view.select(0, 4)
>>> sinal.view.zoom(2, center=0)
>>> sinal.view.pan(1)
>>> recorte = StringIO()
>>> _ = LivePlot.write_replay_table(canais, recorte, lotes, 100, 112, visible_only=True)
>>> recorte.getvalue().splitlines()
['index,A', '101,5.0', '110,']

```

Rebobine o CSV e aceite saltos entre índices com `allow_gaps=True`.
A reprodução ocupa duas posições locais. O índice 109 continua ausente
e a amostra 110 continua sem valor.

```pycon
>>> recorte.seek(0)
0
>>> copia = LivePlot("A", "V", 0, 10)
>>> destino = {"A": copia}
>>> novos = list(LivePlot.replay_table(destino, recorte, allow_gaps=True))
>>> novos
[(101, 0, 1), (110, 1, 1)]
>>> copia.view.measurement_readings(destino, 109, 110, batches=novos)["A"]
(('unavailable', None), ('gap', None), None)

```

Compare a janela original com toda a cópia. A linha vazia permanece
no CSV e somente o valor 5 entra na média.

```pycon
>>> antes = sinal.replay_stats(lotes, 100, 112, visible_only=True, include_indices=True)
>>> depois = copia.replay_stats(novos, 100, 112, include_indices=True)
>>> antes == depois
True
>>> depois["count"], depois["mean"], depois["max_index"]
(1, 5.0, 101)

```

### Reposicionar o cursor na cópia

Use o índice original com os lotes da cópia. Uma linha vazia aceita
o cursor. Buscar um índice ausente preserva a posição anterior.

```pycon
>>> copia.probe_retained(110, novos)
1
>>> copia.probe_retained(109, novos) is None
True
>>> copia.view.cursor
1
>>> copia.probe_retained(101, novos)
0
>>> copia.view.cursor
0

```

Ao reimportar arquivos com colunas em ordens diferentes, use os nomes dos
canais e passe os lotes da nova leitura ao cursor. O zoom e o deslocamento
atuam sobre posições locais. Já em `write_replay_table`, o intervalo usa
índices do arquivo e exclui o limite superior. Para incluir as amostras
6 e 12, passe 6 e 13. Com `visible_only=True`, a exportação inclui apenas
as amostras desse intervalo que também estão na janela visível.

A tabela conjunta exige que todos os canais selecionados ainda retenham
cada índice. Se A conserva 70 e 71 e B também conserva 60 e 61, deslocar
a janela para mostrar apenas 60 e 61 produz só o cabeçalho no CSV conjunto.
Exporte apenas B para recuperar essas duas linhas. Use `a.view.follow()`
para voltar a acompanhar os dados recentes. Com o intervalo de arquivo
[40, 72), a tabela conjunta volta a incluir 70 e 71.

Ao reimportar essa tabela em canais vazios, guarde os novos lotes com
`lotes = list(LivePlot.replay_table(canais, arquivo))`. Se A e B compartilham
a vista, use `a.probe_retained(71, lotes, common_with=[b])` para selecionar
a segunda linha de dados. A posição local passa de 7 para 1. O índice 61
ficou fora da tabela conjunta e não pode ser recuperado na cópia de B.

Para recuperar 61, exporte B separadamente após `follow()`. Se o CSV contém
60, 61, 70 e 71, permita o salto de índice ao ler o arquivo em um canal vazio
com capacidade para pelo menos quatro amostras.

```pycon
>>> from io import StringIO
>>> from pymtiger.plot import LivePlot
>>> arquivo_b = StringIO("index,B\n60,8\n61,10\n70,8\n71,10\n")
>>> copia_b = LivePlot("B", "V", 0, 10)
>>> lotes_b = list(LivePlot.replay_table({"B": copia_b}, arquivo_b, allow_gaps=True))
>>> copia_b.probe_retained(61, lotes_b)
1
>>> _ = copia_b.view.select(0, 4)
>>> _ = copia_b.view.zoom(2, center=4)
>>> _ = copia_b.view.pan(-1)
>>> def resumo_b():
...     dados = copia_b.replay_stats(lotes_b, 60, 72, visible_only=True, include_indices=True)
...     return dados["count"], dados["min_index"], dados["max_index"]
>>> resumo_b()
(2, 70, 61)
>>> _ = copia_b.view.follow()
>>> resumo_b()
(4, 60, 61)

```

Com o tamanho de lote padrão, o mapa é `[(60, 0, 2), (70, 2, 2)]`.
Para medir apenas a janela atual, use
`copia_b.replay_stats(lotes_b, 60, 72, visible_only=True, include_indices=True)`.
Com #61 e #70 visíveis, a média considera duas amostras. O intervalo
`[62, 70)` tem contagem zero e média `None`. Após `follow()`, a consulta
original considera as quatro amostras. Em caso de empate, os índices
do mínimo e do máximo apontam para a primeira ocorrência de cada valor.

As posições locais 1 e 2 são vizinhas. Ao deslocar a janela para essas
duas posições, o CSV visível conserva os índices 61 e 70. A leitura
não cria amostras intermediárias.

Por padrão, `cursor_csv` grava a posição local. Passe os lotes da cópia
para gravar o índice original em todos os canais da mesma vista.
Se o cursor estiver definido e nenhum lote cobrir a posição, a chamada
gera `ValueError`. Use os lotes já reproduzidos para evitar avançar a captura.

```pycon
>>> copia.view.cursor_csv(destino, batches=novos).splitlines()
['index,channel,state,value', '101,A,value,5.0']

```

Deslocar a vista mantém o cursor na amostra escolhida. Se a chegada de
outro arquivo fizer o canal descartar essa amostra, o CSV conserva o
índice original e deixa o valor em branco.

```pycon
>>> from io import StringIO
>>> curto = LivePlot("A", "V", 0, 10, capacity=2)
>>> longo = LivePlot("B", "V", 0, 10, capacity=4, view=curto.view)
>>> canais = {"A": curto, "B": longo}
>>> partes = [("inicio", StringIO("index,A,B\n6,1,8\n7,2,9\n")), ("fim", StringIO("index,B,A\n12,3,4\n"))]
>>> leitura = iter(LivePlot.replay_table_parts(canais, partes))
>>> lotes = [next(leitura)]
>>> _ = curto.probe_retained(6, lotes)
>>> _ = curto.view.select(0, 1)
>>> _ = curto.view.pan(1)
>>> curto.view.cursor_csv(canais, batches=lotes).splitlines()[1]
'6,A,value,1.0'
>>> lotes.extend(leitura)
>>> curto.view.cursor_csv(canais, batches=lotes).splitlines()[1]
'6,A,expired,'

```

Para medir no sentido inverso, informe primeiro o índice 12 e depois o 6.
O canal B ainda guarda as duas amostras e calcula 8 − 3 = 5 V. Em A,
o índice 6 expirou e o delta fica vazio. A medição mantém o cursor em 6.

```pycon
>>> antes = curto.view.cursor_csv(canais, batches=lotes)
>>> curto.view.measurement_csv(canais, 12, 6, batches=lotes).splitlines()[1:]
['A,12,value,4.0,6,expired,,', 'B,12,value,3.0,6,value,8.0,5.0']
>>> curto.view.cursor_csv(canais, batches=lotes) == antes
True

```
### Células vazias e saltos de índice

Em `replay_table_stats`, `count` conta leituras válidas. Com
`include_missing=True`, `missing` conta as células vazias nas linhas
retidas em comum dentro do intervalo solicitado. Com `visible_only=True`,
a vista também limita essas linhas. Os índices 62 a 69 não geram linhas
e não aumentam nenhum contador. Por padrão, a chave `missing` é omitida.

```pycon
>>> from io import StringIO
>>> from pymtiger.plot import LivePlot
>>> a = LivePlot("A", "V", 0, 10)
>>> canais = {"A": a, "B": LivePlot("B", "V", 0, 10, view=a.view)}
>>> csv = StringIO("index,A,B\n61,,4\n70,6,8\n")
>>> lotes = list(LivePlot.replay_table(canais, csv, allow_gaps=True))
>>> resumo = LivePlot.replay_table_stats(canais, lotes, 61, 71, include_missing=True)
>>> [(nome, s["count"], s["missing"], s["mean"]) for nome, s in resumo.items()]
[('A', 1, 1, 6.0), ('B', 2, 0, 6.0)]

```

Para conferir o recorte exportado, reabra o CSV em canais novos. A seleção
usa posições locais e o arquivo conserva os índices originais. Mantenha
`allow_gaps=True` na leitura para aceitar o salto de 61 para 70.

```pycon
>>> a.view.select(0, 2)
>>> arquivo = StringIO()
>>> LivePlot.write_replay_table(canais, arquivo, lotes, 61, 71, visible_only=True)
>>> arquivo.getvalue().splitlines()
['index,A,B', '61,,4.0', '70,6.0,8.0']
>>> novo = LivePlot("A", "V", 0, 10)
>>> copia = {"A": novo, "B": LivePlot("B", "V", 0, 10, view=novo.view)}
>>> dados = StringIO(arquivo.getvalue())
>>> relidos = list(LivePlot.replay_table(copia, dados, allow_gaps=True))
>>> LivePlot.replay_table_stats(copia, relidos, 61, 71, include_missing=True) == resumo
True

```

### Cursor em linhas vazias e amostras expiradas

Uma célula vazia ainda ocupa uma posição (`gap`). Quando o buffer
descarta essa posição, o cursor indica `expired` apenas no canal que
a perdeu. Passe os lotes ao gerar o CSV para recuperar o índice original.

```pycon
>>> from io import StringIO
>>> from pymtiger.plot import LivePlot
>>> a = LivePlot("A", "V", 0, 10, capacity=2)
>>> b = LivePlot("B", "V", 0, 10, capacity=4, view=a.view)
>>> canais = {"A": a, "B": b}
>>> dados = StringIO("index,A,B\n61,3,4\n70,,\n71,8,\n")
>>> lotes = list(LivePlot.replay_table(canais, dados, allow_gaps=True))
>>> a.probe_retained(70, lotes, common_with=[b])
1
>>> a.view.cursor_csv(canais, batches=lotes).splitlines()[1:]
['70,A,gap,', '70,B,gap,']
>>> a.view.cursor = 0
>>> a.view.cursor_csv(canais, batches=lotes).splitlines()[1:]
['61,A,expired,', '61,B,value,4.0']

```

### Como identificar uma linha vazia no SVG

O SVG mostra a posição local do cursor. Para recuperar o índice do arquivo
mesmo quando a numeração pula de 61 para 70, guarde os lotes do replay e
passe-os a `cursor_csv`. Uma linha vazia ainda ocupa uma posição.

```pycon
>>> from io import StringIO
>>> from pymtiger import LivePlot
>>> canal = LivePlot("A", "V", 0, 10)
>>> canais = {"A": canal}
>>> dados = StringIO("index,A\n60,1\n61,3\n70,\n71,8\n")
>>> lotes = list(LivePlot.replay_table(canais, dados, allow_gaps=True))
>>> canal.view.select(0, 4)
>>> canal.view.zoom(2, center=2)
>>> canal.view.pan(1)
>>> canal.probe_retained(70, lotes)
2
>>> ">#2<" in canal.svg() and ">— V<" in canal.svg()
True
>>> canal.view.cursor_csv(canais, batches=lotes).splitlines()[1]
'70,A,gap,'

```

### Como voltar à escala anterior

O intervalo local [2, 4) inclui as posições 2 e 3. Para isolar a primeira
amostra e voltar, mantenha a borda esquerda fixa nas duas operações.

```pycon
>>> vista = canal.view
>>> vista.zoom(2, center=2)
>>> vista.bounds
(2, 3)
>>> vista.zoom(0.5, center=2)
>>> vista.bounds
(2, 4)

```

Para isolar a última amostra, aproxime em 3. Ao ampliar o intervalo,
fixe a borda direita exclusiva em 4 para recuperar a amostra anterior.

```pycon
>>> canal.probe_retained(71, lotes)
3
>>> vista.zoom(2, center=3)
>>> vista.bounds
(3, 4)
>>> vista.zoom(0.5, center=4)
>>> vista.bounds
(2, 4)

```
