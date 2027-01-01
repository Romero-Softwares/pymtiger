# API 3.6.1

Guias da versão · [DesktopScope, ScopeTrigger e scope_html](inspecao-sinais.md) · [Personalização com pymtiger.ui](pymtiger.ui.md) · [Quadros de teste com pymtiger.remote](pymtiger.remote.md)

### Personalização de formulários no desktop e na web

Execute `python -m exemplos.interface.exemplo_personalizacao` ou acrescente `web`.

```python
from pymtiger.ui import Appearance, Field, Link

estilo = Appearance(x=8, y=4, width=320, height=52, padding=12, radius=10,
                    font_size=18, color="#162338", background="#F1F5F9",
                    hint_color="#475569", selection="#1559BF", selection_text="#FFFFFF")
preco = Field("preco", "Preço", placeholder="0,00", prefix="R$", suffix="/ kg",
              appearance=estilo)
ajuda = Link("Ajuda", lambda estado, valores: "Informe o preço por quilo.")
```

Reutilize `Appearance` em campos, textos, botões e links. As medidas são em pixels.
`x` e `y` deslocam o controle dentro da célula a partir do canto superior esquerdo.
A largura se ajusta ao espaço disponível. A altura exclui o rótulo. Use
`show_label=False` para ocultá-lo. Em campos de texto, `padding` controla o recuo
horizontal. `align` aceita `left`, `center` ou `right`. O tamanho da fonte deve caber
na altura disponível. Controles especializados, como calendários, têm geometria própria.

Em `Field` de texto e `TextArea`, o prefixo, o sufixo e o placeholder são visuais.
A cópia e os callbacks recebem apenas o conteúdo digitado. `Link` executa uma função
como `Button` e ignora a obrigatoriedade dos campos por padrão. Use `validate=True`
para exigir preenchimento. No desktop, registre eventos com
`session.on(preco, "change", callback)` na função de configuração de `App`. O callback recebe
a sessão, o controle e o valor. Para desenho livre, use `VectorView` com uma
função que recebe o desenho, x, y, largura e altura.

Em desenvolvimento • [Assistência remota consentida (`pymtiger.remote`)](remote.md).

Para converter tabelas CSV de `LivePlot` e cenas do Studio 3D para a
versão 2 dos esquemas e voltar aos formatos 1.x, consulte o
[guia de migração](migracao-2.0.md).

Assinaturas públicas e descrições disponíveis no código. Veja também o [guia de uso](v1.md).

## Cadastros e transações no desktop e na web

`SQLiteStore(path)` de `pymtiger.business` cria a pasta do banco, se
necessário. Defina o esquema na aplicação. A mesma `Page` funciona em
`app.run("desktop")` e `app.run("web")`.

```python
from pymtiger.business import SQLiteStore
from pymtiger.ui import App, Field

banco = SQLiteStore("saidas/agenda.sqlite3")
with banco.transaction() as db:
    db.execute("""CREATE TABLE IF NOT EXISTS contatos (
        id INTEGER PRIMARY KEY AUTOINCREMENT, nome TEXT NOT NULL,
        canal TEXT NOT NULL, version INTEGER NOT NULL DEFAULT 1)""")

contatos = banco.record_page(
    "Contatos", "contatos",
    Field("nome", "Nome", required=True),
    Field("canal", "Canal", ("Telefone", "E-mail"), default="Telefone", required=True),
)
app = App("Agenda", contatos)
```

- `record_page(title, table, *fields, page_size=20, allow_delete=False)` gera
  uma página com inclusão, pesquisa literal, edição e tabela por ID decrescente.
  Cada `Field` simples de texto ou opções usa como chave o nome da coluna.
  Declare uma tabela por cadastro. A página prefixa as chaves do formulário
  com o nome da tabela para separar os cadastros na sessão.
- Reserve `id INTEGER PRIMARY KEY AUTOINCREMENT` e
  `version INTEGER NOT NULL DEFAULT 1`. Em qualquer outra rotina que altere os
  campos do cadastro, incremente `version` na mesma operação. Uma edição
  desatualizada mantém os valores digitados e pede para reabrir o registro.
  Com `allow_delete=True`, a confirmação também verifica a versão. Essa opção
  usa um diálogo com callback e exige sessões em memória no servidor web.
- `transaction()` abre uma conexão curta, ativa as chaves estrangeiras e
  executa `BEGIN IMMEDIATE`. Use a conexão recebida em todas as etapas da
  operação e deixe o bloco confirmar ou desfazer as alterações. Erros do
  SQLite viram `ValueError` com a exceção original em `__cause__`.
- `rows(query, params=())` devolve uma nova `SQLiteRows` para a tabela.
  Use parâmetros para os valores e nomes de tabelas e colunas definidos
  pelo programa. O cadastro gerado permite acesso à tabela inteira. Para
  restringir registros por usuário, implemente as consultas e ações com
  os filtros de autorização da aplicação.

O [exemplo de gestão](../exemplos/interface/exemplo_gestao.py) combina
dois cadastros com páginas específicas para produção, estoque e pedidos.
O pedido só é gravado se houver saldo suficiente. A baixa, a inclusão
do pedido e a mudança de etapa comercial compartilham uma transação.
O estorno devolve as unidades uma única vez e preserva a etapa comercial.

## Ações por linha e consultas SQLite

`DataTable` aceita uma ação opcional por linha. O exemplo usa uma tabela
existente de chamados. O botão abre o assunto no formulário da sessão.

```python
from pymtiger.sqlite_rows import SQLiteRows
from pymtiger.ui import Action, App, DataTable, Field, Page

def linhas(estado):
    return SQLiteRows("saidas/chamados.sqlite3",
                      "SELECT id, assunto FROM chamados WHERE status = ? ORDER BY id",
                      ("Aberto",))

def abrir(estado, campos, linha):
    estado["id"], estado["assunto"] = linha

tabela = DataTable(("ID", "Assunto"), linhas, page_size=20,
                   row_action=Action("Abrir", abrir, validate=False))
app = App("Atendimento", Page("Abertos", table=tabela,
          fields=(Field("assunto", "Assunto", remember=True),)))
```

O callback recebe o estado de trabalho, os valores do formulário e uma
cópia da linha em tupla. `validate=False` permite abrir um registro com
campos obrigatórios vazios. As regras de tipo e opções dos campos continuam
ativas. Ao aceitar a ação, a sessão reinicia o formulário e a paginação.
Use `remember=True` para preencher os campos a partir do estado.

A fonte deve permitir nova leitura. No clique, a biblioteca consulta o
índice e compara os valores textuais com os exibidos. Se a linha sumiu
ou mudou, o callback é descartado. Inclua ID e versão para distinguir
registros parecidos. Restrinja a consulta aos registros permitidos para
o usuário e valide a versão também na gravação. Veja o
[exemplo completo](../exemplos/interface/exemplo_chamados.py).

`SQLiteRows(path, query, params=())` abre o arquivo em modo de leitura.
Escreva o SELECT no código com ordenação estável e use `?` para valores.
Crie uma instância a cada chamada de `rows`. O primeiro `len` consulta e
guarda o total na instância. `rows_in_range(start, stop)` usa LIMIT e OFFSET
com fim exclusivo. As consultas usam conexões curtas e podem observar
gravações diferentes. A página web pede uma linha extra para verificar
se existe outra página. O desktop solicita a faixa visível.

## Exportar o mesmo quadro em PNG, SVG e PDF

Capture o desenho uma vez após o lote desejado. Para incluir o lote seguinte,
chame `drawing()` novamente. O quadro também pode vir de `Heatmap`,
`Histogram`, `Scene3D` ou de um `Dashboard` com esses gráficos.

```python
from pathlib import Path
from pymtiger import DARK, LivePlot
from pymtiger.plot_export import render_pdf, render_png
from pymtiger.svg import render

canal = LivePlot("Tensão", "V", 0, 10, capacity=8)
canal.extend([2, 4, None, 6, 5])
canal.view.probe(3)
quadro = canal.drawing()
Path("tensao.png").write_bytes(render_png(quadro))
Path("tensao.svg").write_text(render(quadro, DARK.font), encoding="utf-8")
Path("tensao.pdf").write_bytes(render_pdf(quadro))
```

PNG e PDF usam a fonte de pixels local e aceitam quadros de até 4 milhões
de pixels. O PDF contém uma página com a mesma imagem RGB do PNG.
Para ampliar em formato vetorial, use SVG. Efeitos visuais e fragmentos
SVG externos sem suporte em PNG/PDF geram `ValueError`.

## Histograma da seleção

Consulte `a.selection_bounds(common_with=[b, c])` para saber quais índices
os três canais ainda retêm na seleção. O resultado inclui o início e exclui
o fim. Lacunas preservam seus índices. Sem sobreposição, o retorno é
`None`. Use `a.selection_bounds()` para consultar apenas o canal A.

Use `LivePlot.selection_histogram(bins=10)` para obter as frequências da
seleção em 1 a 80 classes iguais na escala do sinal. Lacunas e valores fora
da escala ficam de fora. Um valor no limite entre classes entra na classe
superior e o máximo da escala entra na última.

Use `a.selection_histogram_csv(2, common_with=[b])` para obter o texto
com as colunas `low,high,count`. Sem índices em comum, o CSV mantém as
duas classes com frequência zero. A seleção `a.view.select(0, 4)` inclui
os índices de 0 a 3.

Para gravar diretamente em um arquivo de texto aberto com `newline=""`,
use `a.write_selection_histogram_csv(arquivo, 2, common_with=[b])`.
Ao acrescentar outra seleção, passe `header=False` para omitir o cabeçalho.
Cada chamada escreve uma linha por classe e mantém o arquivo aberto.

## Histograma por índice original da sessão

Use `replay_histogram(lotes, inicio, fim, bins=10)` para contar as amostras
retidas do início até antes do fim, com as mesmas classes do histograma
da seleção. A consulta preserva a vista e o cursor. Neste exemplo, o salto
entre 11 e 40 não cria amostras e a célula vazia em 11 não entra na contagem.

```python
>>> from io import StringIO
>>> from pymtiger import LivePlot
>>> canal = LivePlot("Tensão", "V", 0, 10, capacity=4)
>>> dados = StringIO("index,value\n10,0\n11,\n40,5\n41,10\n")
>>> lotes = list(canal.replay_csv(dados, allow_gaps=True))
>>> canal.replay_histogram(lotes, 10, 41, bins=2)
(1, 1)
>>> canal.replay_histogram_csv(lotes, 10, 42, bins=2).splitlines()
['low,high,count', '0,5.0,1', '5.0,10,2']

```

Para gravar em um fluxo de texto, use
`canal.write_replay_histogram_csv(arquivo, lotes, 10, 42, bins=2, header=False)`
se o arquivo já tiver cabeçalho. Os três métodos aceitam `common_with=[b]`
para exigir que o canal B da mesma vista ainda retenha os índices e
`visible_only=True` para restringir a consulta à seleção local. Cada chamada
percorre os lotes uma vez. Sem amostras na escala, todas as classes ficam
com frequência zero.

## Consultar o histórico comum

Use `a.probe_retained(111, lotes, common_with=[b])` para mover o cursor
compartilhado até o índice original 111. A chamada devolve o índice local,
que pode ser zero. Se algum canal já descartou a amostra, devolve `None`
e mantém o cursor anterior. Uma célula vazia ainda ocupa uma posição.
Uma consulta bem-sucedida notifica os ouvintes de `a.view.connect` depois
de atualizar o cursor. A consulta a um índice descartado fica sem
notificação. A cada consulta, inclua em `common_with` os demais canais
que precisam conservar a amostra, inclusive após escritas em um só canal.
Consulte `a.view.cursor_readings([a, b])` para identificar o canal com
lacuna (`gap`). Sem `common_with`, só a retenção de `a` limita a busca.

Se a sessão recebeu os índices 50 a 52 e depois 80 e 81, um canal com
capacidade quatro conserva 51, 52, 80 e 81. Com esses quatro índices em
todos os canais, o cursor passa da posição local 2 para 3 ao consultar
52 e depois 80. Consultar 79 mantém a posição e a janela de zoom.
Para comparar o CSV com as medições de A, guarde os lotes em uma lista
e use os mesmos limites nas duas consultas. O limite final é exclusivo.

```python
LivePlot.write_replay_table({"A": a, "B": b, "C": c}, saida, lotes, 50, 82)
medidas = a.replay_stats(lotes, 50, 82, common_with=[b, c], include_indices=True)
por_canal = LivePlot.replay_table_stats({"A": a, "B": b, "C": c}, lotes, 50, 82,
                                        include_indices=True)
assert por_canal["A"] == medidas
```

Nos métodos `write_replay_csv`, `replay_stats`, `write_replay_table` e
`replay_table_stats` de `LivePlot`, use
`visible_only=True` para limitar o histórico comum à seleção local após
zoom e pan. O intervalo original continua valendo, com fim exclusivo.
Sem seleção explícita ou com a opção padrão (`False`), a vista não
restringe os lotes. Se a interseção for vazia, o CSV padrão contém
apenas o cabeçalho e cada canal tem contagem zero.

Com capacidades diferentes, o CSV da tabela inclui apenas índices ainda
retidos por todos os canais. Uma lacuna dentro desse intervalo preserva
a linha. Por exemplo, se o zoom isolar `12,4.0,` na tabela `index,A,B`,
as contagens serão 1 para A e 0 para B. Um pan de uma amostra até
`13,6.0,5.0` leva ambas as contagens a 1.

Os canais devem compartilhar a vista. Cada coluna ignora suas próprias
lacunas. Uma coluna sem valores retorna contagem zero e demais campos
iguais a `None`. A chamada consome o iterador de lotes uma vez. Guarde os
lotes em uma lista para reutilizá-los entre chamadas como no exemplo.

Se A estiver vazio em 81, o CSV mantém a linha e a média de A usa
apenas os três valores presentes em 51, 52 e 80.

Para recarregar esse CSV em canais novos com vista compartilhada,
volte ao início do arquivo com `saida.seek(0)` e guarde os novos lotes
com `novos = list(LivePlot.replay_table(canais, saida, allow_gaps=True))`.
Os índices originais 51, 52, 80 e 81 passam a ocupar as posições locais
0 a 3. O recorte [53, 81) contém só a linha 80. Use `novos` nas consultas
e exportações dos canais recarregados.

Passe lotes de uma única sessão. A busca consome o iterador e valida a
ordem e a sobreposição dos lotes retidos antes de mover o cursor.
Lotes retidos sobrepostos ou fora de ordem e canais de vistas diferentes
geram `ValueError`. Guarde os lotes em uma lista para repetir consultas.

## Consultar sessões com índices repetidos

Para recortes descontínuos, use `LivePlot.read_csv(fluxo, allow_gaps=True)`
ou `canal.replay_csv(fluxo, allow_gaps=True)`. Cada salto inicia um novo
lote na reprodução. Os índices ausentes não ocupam posições locais.
Uma linha com valor vazio ocupa uma posição com `None`. Por padrão,
ambos exigem índices consecutivos.

### Pan e zoom entre partes com perdas

Com `allow_gaps=True`, o pan avança por amostras locais. Se a captura
salta de 101 para 110, essas linhas ficam lado a lado. Para centralizar o
zoom, use a posição devolvida por `probe_original`. Se ela for `None`,
a captura não contém a linha solicitada nos lotes consultados.

```pycon
>>> from io import StringIO
>>> from pymtiger import LivePlot
>>> sinal = LivePlot("A", "V", 0, 10)
>>> partes = [("a", StringIO("index,A\n100,1\n101,2\n")),
...           ("b", StringIO("index,A\n110,7\n111,9\n"))]
>>> lotes = list(LivePlot.replay_table_parts({"A": sinal}, partes, allow_gaps=True))
>>> sinal.view.select(0, 2)
>>> sinal.view.pan(1)
>>> centro = sinal.view.probe_original(110, lotes)
>>> if centro is not None:
...     sinal.view.zoom(2, center=centro)
>>> sinal.view.bounds, sinal.sample(centro)
((2, 3), 7.0)

```

### Reproduzir um recorte com as colunas em outra ordem

Ao exportar, a ordem do dicionário define a ordem das colunas. O limite
superior é exclusivo. Ao reabrir o recorte em gráficos novos, a primeira
linha ocupa a posição local 0 e mantém o índice original no CSV.

```pycon
>>> from io import StringIO
>>> from pymtiger import LivePlot
>>> a = LivePlot("A", "V", 0, 10)
>>> b = LivePlot("B", "V", 0, 10, view=a.view)
>>> dados = StringIO("index,A,B\n112,4,5\n113,5,2\n114,3,1\n")
>>> lotes = list(LivePlot.replay_table({"A": a, "B": b}, dados))
>>> recorte = StringIO()
>>> _ = LivePlot.write_replay_table({"B": b, "A": a}, recorte, lotes, 113, 115)
>>> recorte.getvalue().splitlines()
['index,B,A', '113,2.0,5.0', '114,1.0,3.0']
>>> novo = LivePlot("B", "V", 0, 10)
>>> canais = {"B": novo, "A": LivePlot("A", "V", 0, 10, view=novo.view)}
>>> partes = list(LivePlot.replay_table(canais, StringIO(recorte.getvalue())))
>>> pos = novo.view.probe_original(114, partes)
>>> pos, novo.sample(pos), canais["A"].sample(pos)
(1, 1.0, 3.0)

```

Uma célula vazia indica uma lacuna. O zero participa da média. Ao ampliar
o recorte para exibir uma amostra por vez, desloque a vista para a esquerda
e observe em qual canal há uma leitura.

```pycon
>>> eixo = LivePlot("B", "V", 0, 10, capacity=2)
>>> par = {"B": eixo, "A": LivePlot("A", "V", 0, 10, capacity=4, view=eixo.view)}
>>> trecho = StringIO("index,B,A\n113,,0\n114,0,\n")
>>> blocos = list(LivePlot.replay_table(par, trecho))
>>> _ = eixo.view.select(0, 2)
>>> _ = eixo.view.zoom(2, center=eixo.view.probe_original(114, blocos))
>>> def medias_visiveis():
...     resumo = LivePlot.replay_table_stats(par, blocos, 113, 115, visible_only=True)
...     return resumo["B"]["mean"], resumo["A"]["mean"]
>>> medias_visiveis()
(0.0, None)
>>> _ = eixo.view.pan(-1)
>>> medias_visiveis()
(None, 0.0)

```

B guarda duas amostras e A guarda quatro. Ao receber mais duas leituras,
B descarta todo o recorte. O resumo conjunto usa apenas os índices que
ambos conservam. Consulte A separadamente para recuperar o zero de #113.

```pycon
>>> for canal in par.values():
...     _ = canal.extend([9, 8])
>>> conjunto = LivePlot.replay_table_stats(par, blocos, 113, 115)
>>> conjunto["B"]["count"], conjunto["A"]["count"]
(0, 0)
>>> par["A"].replay_stats(blocos, 113, 115)["mean"]
0.0

```

Guarde os lotes de cada sessão em uma lista separada, na ordem de leitura.
`probe_original` usa a primeira correspondência e move o cursor para o índice
local. Aqui, as duas capturas começam em 80 e ocupam posições diferentes.

```pycon
>>> from io import StringIO
>>> from pymtiger import LivePlot
>>> canal = LivePlot("Tensão", "V", 0, 10, capacity=4)
>>> primeira = list(canal.replay_csv(StringIO("index,value\n80,1\n81,2\n"), 1))
>>> segunda = list(canal.replay_csv(StringIO("index,value\n80,7\n81,8\n"), 1))
>>> canal.view.probe_original(80, primeira)
0
>>> canal.sample(canal.view.cursor)
1.0
>>> canal.view.probe_original(80, segunda)
2
>>> canal.sample(canal.view.cursor)
7.0

```

Use os mesmos lotes para posicionar e exportar o cursor. O pan desloca a
janela sem trocar a captura selecionada. Para ler o índice 80 da primeira
captura, posicione o cursor novamente com os lotes dela.

```pycon
>>> canais = {"V": canal}
>>> canal.view.select(2, 4)
>>> canal.view.zoom(2, center=canal.view.cursor)
>>> canal.view.pan(-2)
>>> canal.view.cursor_csv(canais, batches=segunda).splitlines()[1]
'80,V,value,7.0'
>>> canal.view.probe_original(80, primeira)
0
>>> canal.view.cursor_csv(canais, batches=primeira).splitlines()[1]
'80,V,value,1.0'

```

Para consultar durante a reprodução, acrescente cada lote à lista conforme
ele chegar. Passar o gerador diretamente à consulta pode consumir novos lotes.

Os lotes preservam as posições mesmo quando o buffer circular sobrescreve
uma amostra. Use `cursor_readings` para verificar se o valor ainda existe.

```pycon
>>> _ = canal.push(9)
>>> canal.view.probe_original(80, primeira)
0
>>> canal.view.cursor_readings([canal])
(('expired', None),)
>>> canal.view.probe_original(80, segunda)
2
>>> canal.view.cursor_readings([canal])
(('value', 7.0),)

```

Para medir entre 80 e 81, escolha os lotes da captura desejada. Na primeira,
o índice 80 expirou e a diferença fica vazia. Na segunda, a tensão subiu 1 V.

```pycon
>>> medir = canal.view.measurement_csv
>>> medir(canais, 80, 81, batches=primeira).splitlines()[1]
'V,80,expired,,81,value,2.0,'
>>> medir(canais, 80, 81, batches=segunda).splitlines()[1]
'V,80,value,7.0,81,value,8.0,1.0'

```

### CSV comum e individual após a retomada

A guarda duas amostras e B guarda quatro. Ao retomar em #50, A descarta
#40 e #41. Reduzir o zoom revela essas linhas no CSV de B. O CSV comum
começa em #50, onde A mediu zero e B ficou sem leitura. O salto entre
#41 e #50 não cria linhas intermediárias.

```pycon
>>> from io import StringIO
>>> from pymtiger import LivePlot
>>> a = LivePlot("A", "V", 0, 10, capacity=2)
>>> b = LivePlot("B", "V", 0, 10, capacity=4, view=a.view)
>>> canais = {"A": a, "B": b}
>>> def trecho(inicio, fim):
...     partes = [("p1", StringIO("index,A,B\n40,1,3\n41,2,4\n")),
...               ("p2", StringIO("index,A,B\n50,0,\n51,5,6\n"))]
...     return list(LivePlot.replay_table_parts(
...         canais, partes, start=inicio, stop=fim, allow_gaps=True, check_history=True))
>>> lotes = trecho(40, 42) + trecho(50, 52)
>>> def exportar(selecao):
...     destino = StringIO()
...     LivePlot.write_replay_table(selecao, destino, lotes, 40, 52, visible_only=True)
...     return destino.getvalue().splitlines()
>>> _ = a.view.select(0, 2)
>>> _ = a.view.pan(2)
>>> exportar({"B": b})
['index,B', '50,', '51,6.0']
>>> _ = a.view.zoom(0.5, center=4)
>>> exportar({"B": b})
['index,B', '40,3.0', '41,4.0', '50,', '51,6.0']
>>> exportar(canais)
['index,A,B', '50,0.0,', '51,5.0,6.0']

```

### Retenção desigual durante o pan

Ao receber mais uma amostra, B descarta o índice 113. A ainda mede 5 V
nesse ponto. A tabela conjunta usa apenas índices retidos por ambos.
Avance uma posição para incluir o índice 114, onde B tem uma lacuna.

```pycon
>>> from io import StringIO
>>> from pymtiger import LivePlot
>>> a = LivePlot("A", "V", 0, 10, capacity=4)
>>> b = LivePlot("B", "V", 0, 10, capacity=2, view=a.view)
>>> dupla = {"A": a, "B": b}
>>> dados = StringIO("index,A,B\n113,5,4\n114,7,\n")
>>> lotes = list(LivePlot.replay_table(dupla, dados))
>>> _ = b.push(10)
>>> _ = a.view.select(0, 1)
>>> a.replay_stats(lotes, 113, 115, visible_only=True)["mean"]
5.0
>>> def tabela_visivel():
...     destino = StringIO()
...     LivePlot.write_replay_table(dupla, destino, lotes, 113, 115, visible_only=True)
...     return destino.getvalue().splitlines()
>>> tabela_visivel()
['index,A,B']
>>> _ = a.view.pan(1)
>>> tabela_visivel()
['index,A,B', '114,7.0,']

```

Ao reduzir o zoom, A volta a mostrar 5 e 7 V. A média individual usa
as duas amostras. A tabela comum começa em #114, pois B já descartou
#113. A lacuna de B em #114 deixa B sem média e preserva os 7 V de A.

```pycon
>>> _ = a.view.zoom(0.5, center=2)
>>> a.replay_stats(lotes, 113, 115, visible_only=True)["mean"]
6.0
>>> comum = LivePlot.replay_table_stats(dupla, lotes, 113, 115, visible_only=True)
>>> comum["A"]["mean"], comum["B"]["mean"]
(7.0, None)

```

Quando B recebe 8 V, também descarta #114. A tabela comum fica só
com o cabeçalho. Para consultar #113 em A, use o mapa que A ainda
retém. A busca por #114 nos dois canais devolve `None` e mantém
o cursor na posição local 0 de A.

```pycon
>>> _ = b.push(8)
>>> tabela_visivel()
['index,A,B']
>>> a.view.probe_original(113, a.retained_batches(lotes))
0
>>> a.probe_retained(114, lotes, common_with=[b]) is None
True
>>> a.view.cursor, a.view.bounds
(0, (0, 2))

```

Para retomar a reprodução em canais com capacidades diferentes, mantenha
o mesmo total de inserções em ambos. Aqui A recebe as duas leituras que
faltavam e os dois canais avançam juntos até a captura expirar. Guarde
os lotes da nova captura mesmo quando ela repetir os índices originais.

```pycon
>>> for valor in (10, 8, 6, 10):
...     _ = a.push(valor)
>>> for valor in (6, 10):
...     _ = b.push(valor)
>>> novos = list(LivePlot.replay_table(dupla, StringIO("index,A,B\n113,9,0\n114,3,6\n"), batch_size=1))
>>> a.probe_retained(114, novos, common_with=[b])
7
>>> a.probe_retained(114, lotes) is None
True
>>> _ = a.view.pan(6)
>>> _ = a.view.zoom(2, center=6)
>>> def recorte_atual():
...     saida = StringIO()
...     LivePlot.write_replay_table(dupla, saida, novos, 113, 115, visible_only=True)
...     return saida.getvalue().splitlines()
>>> recorte_atual()
['index,A,B', '113,9.0,0.0']
>>> _ = a.view.pan(1)
>>> recorte_atual()
['index,A,B', '114,3.0,6.0']
>>> a.view.cursor
7

```

## pymtiger

- `DesktopScope(*plots, rate, title='Inspeção de sinais', initial=None, bounds=None, details=None, markers=())` — Janela de inspeção de sinais sincronizados com cursores e exportação.
- `ScopeTrigger(level, *, before, after, edge='rising', hysteresis=0)` — Disparo único. Consulte após cada lote e rearme com reset().
- `scope_html(*plots, rate=None, tooltip=None, markers=(), bounds=None, details=None)` — Gera a página autônoma de inspeção de sinais.
- `Tooltip(text: str, background: str = '#242429', color: str = '#ffffff', border: str | None = None, font_size: int = 14, padding: int = 10, radius: int = 8, max_width: int = 300) -> None` — Dica traduzível. Medidas em pixels, cores em #RRGGBB.
- `StartUnavailableError(requested, available)` deriva de `ValueError`. Com
  `require_start=True`, indica que o índice solicitado precede o primeiro
  disponível. Consulte o [guia de captura contínua](captura-continua.md).
  Se a aplicação tolera perda, registre o intervalo perdido
  `[erro.requested, erro.available)` e tente novamente com
  `start=erro.available` e `require_start=True`. Use esse índice local
  mesmo com `index_offset` ou `zero_based`. Limite as tentativas, pois
  novas amostras podem deslocar o início outra vez. Por exemplo, se o
  início avançar de 1 para 3 e depois para 5, retome em 5. Com
  `index_offset=20`, a primeira linha terá índice 25.

  Com limite exclusivo fixo, use `inicio = erro.retry_start(stop)`.
  Se o resultado for `None`, encerre a tentativa e registre a perda
  somente até `stop`. Caso contrário, mantenha o mesmo `stop` ao exportar
  de novo. Se a primeira amostra disponível for 5, o intervalo [1, 5)
  expirou por completo e [1, 6) ainda permite recuperar a amostra 5.

- `AdaptiveRow(*children, breakpoint=640, weights=None, stacked_weights=None, gap=16)` — Empilha os filhos quando a largura lógica fica abaixo do limite.
    - `paint(self, frame, theme, x, y, w, h, keys)`
- `AnalyzedTelemetry(name, unit, low, high, *, window=8, sigma=3, **options)` — Estatísticas cumulativas e média móvel reiniciada após lacunas.
    - `accept(self, sample)`
    - `acknowledge(self)`
    - `expire(self)`
    - `push(self, value)`
    - `ratio(self, value)`
    - `state`
    - `value`
- `Bloom(threshold: float = 0.7, blur: int = 6, intensity: float = 1) -> None` — Espalha a luz das camadas anteriores acima do limiar de luminância.
- `BloomFilter(capacity: int, false_positive_rate: float = 0.01)` — Filtro particionado para chaves str, bytes ou int, distintas por tipo.
    - `add(self, key: str | bytes | int) -> bool` — Retorna True se a chave era certamente nova, False se talvez repetida.
    - `clear(self)` — Esquece todas as chaves sem mudar o dimensionamento.
    - `estimated_false_positive_rate` — Probabilidade estimada de uma chave ausente passar na consulta.
    - `size_bytes` — Bytes do vetor de bits, sem o custo dos objetos Python.
    - `update(self, keys: Iterable[str | bytes | int]) -> None` — Insere um fluxo de chaves sem materializar o lote.
- `Border(style: str = 'solid', color: str = '#38bdf8', width: float | tuple = 1, radius: float | tuple = 0, glow: float = 0, opacity: float = 1, colors: tuple = (), speed: float = 1, hover: 'Border | None' = None, focus: 'Border | None' = None, pressed: 'Border | None' = None, disabled: 'Border | None' = None) -> None` — Configuração da borda de um componente.
    - `corners`
    - `css(self, selector)` — Regras de um controle, incluindo as variantes de estado.
    - `draw(self, frame, x, y, w, h, *, phase=None)`
    - `palette`
    - `resolve(self, *, disabled=False, pressed=False, focus=False, hover=False)`
- `Button(label, callback=None, **kwargs)` — Action(label: str, callback: Callable, validate: bool = True, icon: str | None = None, effects: object = None, *, enabled: Union[bool, Callable] = True, cursor: str = 'auto', tooltip: str = '', shortcut: str | None = None, reversible: bool = False, style: pymtiger.ui.ButtonStyle | None = None, border: pymtiger.borders.Border | None = None)
- `Card(title, value, detail='', *, effects=None, image=None, border=None)` — Cartão para agrupar conteúdo visual.
    - `paint(self, frame, t, x, y, w, h, keys)`
- `Column(*children, weights=None, gap=16)` — Organiza componentes em uma coluna.
    - `paint(self, frame, theme, x, y, w, h, keys)`
- `Command(operation: str, args: tuple) -> None` — Descreve um comando da interface.
- `DARK` — Tema escuro predefinido.
- `Dashboard(title, *widgets, columns=3, theme=Theme(background='#10151e', panel='#1b2330', line='#334155', text='#f1f5fc', muted='#afbed2', accent='#51dfc3', secondary='#81acff', warning='#ffc568', danger='#ff8293', font='Segoe UI'), effects=None, border=None)` — Painel de indicadores.
    - `button(self, caption, callback, *, effects=None, border=None)`
    - `drawing(self)`
    - `group(self, title, *widgets)`
    - `html(self, token, refresh=False)`
    - `run(self, tick=None, *, backend='browser', port=0, open_browser=True)`
    - `save(self, path)`
    - `selector(self, caption, options, on_change=None, *, initial=None)`
    - `server(self, tick=None, *, port=0)`
    - `svg(self)`
    - `toggle(self, caption, on_change=None, *, checked=False)`
- `DataStream(capacity=100000, *, overflow='drop_oldest', refresh_rate=60, max_per_frame=2048, clock=<built-in function monotonic>)` — Fila FIFO limitada. O consumidor chama drain ou tick na própria thread.
    - `acquire(self, connect, *, retries=3, delay=0.25)` — Consome uma fábrica de iteradores assíncronos de lotes e reconecta em OSError.
    - `drain(self)` — Retira até max_per_frame itens sem esperar pelo próximo quadro.
    - `pause(self)`
    - `push(self, value)`
    - `push_many(self, values)` — Retorna quantas entradas foram admitidas, inclusive as expulsas depois.
    - `resume(self)`
    - `start(self)`
    - `stats(self)`
    - `stop(self)` — Fecha a entrada e permite esvaziar a fila restante.
    - `tick(self)` — Retira um quadro se o intervalo de atualização já passou.
- `Drawing(width, height, *, pixel_font=False)` — Superfície de desenho.
    - `add(self, operation, *args)`
    - `append(self, fragment)` — Compatibilidade com extensões SVG da versão 0.2.
    - `background_layer(self)` — Camada desenhada antes do conteúdo, em ordem de inserção.
    - `bezier(self, points, color, thickness=1, dashed=False)`
    - `border(self, x, y, width, height, border, *, phase=None)`
    - `circle(self, x, y, radius, fill)`
    - `effect(self, x, y, width, height, effects, radius=0, **style)`
    - `ellipse(self, x, y, rx, ry, fill)`
    - `extend(self, fragments)`
    - `flattened(self, dx=0, dy=0, commands=None)` — Traduz grupos para coordenadas da janela nativa.
    - `gradient(self, x, y, width, height, start, end, *, horizontal=False, steps=64, opacity=1, end_opacity=None)` — Gradiente linear em faixas inteiras, vertical por padrão.
    - `gradient_panel(self, x, y, width, height, top, bottom, radius=15, *, border='#40617e', shadow='#000410', highlight='#547692')`
    - `group(self, x, y, drawing)`
    - `icon(self, x, y, name, color, size=20, *, border=None)` — Desenha um símbolo a partir do canto superior esquerdo.
    - `image(self, x, y, width, height, picture)`
    - `line(self, points, color, thickness=1, dashed=False)`
    - `overlay(self, x, y, width, height, fill, opacity, radius=0)` — Sobrepõe uma cor às camadas anteriores com opacidade de 0 a 1.
    - `polygon(self, points, fill, stroke=None, thickness=1)`
    - `rect(self, x, y, width, height, fill, radius=0, stroke=None, thickness=1)`
    - `replay(self, target)` — Envia as operações em ordem para uma superfície de desenho.
    - `segment(self, x1, y1, x2, y2, color, thickness=1, dashed=False)`
    - `shadow(self, x, y, width, height, fill='#000000', opacity=0.18, radius=0, blur=2)` — Sombra gaussiana com desvio padrão em pixels lógicos.
    - `shimmer_strip(self, x, y, width, height, radius, effect)`
    - `show_pc(self, title='PyMTiger')` — Exibe o desenho em janela local, sem exportar arquivos.
    - `text(self, x, y, value, color, size=14, anchor='start', weight=600)`
- `Equipment(name, kind, mode='Desconhecido')` — Representa um equipamento do painel industrial.
    - `drawing(self, theme=Theme(background='#10151e', panel='#1b2330', line='#334155', text='#f1f5fc', muted='#afbed2', accent='#51dfc3', secondary='#81acff', warning='#ffc568', danger='#ff8293', font='Segoe UI'), *, key=0)`
    - `mode`
- `FillController(level, *, start, stop)` — Simula o enchimento com um sinal `Telemetry`. Use limites na escala do sinal, com `start < stop` e parada abaixo do alarme, se houver.
    - `update(self, sample=None)` — Recebe cada `Sample` em ordem. Chame sem amostra para verificar a expiração. Devolve `running`.
    - `running` — Liga em ou abaixo de `start`, desliga em ou acima de `stop` e mantém o estado entre os limites.
    - `fault` — Primeira causa do bloqueio ou `None`. Alarme, leitura fora da escala ou ausência de dados desligam a bomba simulada.
    - `reset(self)` — Retorna `True` se removeu o bloqueio com leitura válida em estado normal ou de atenção. Reavalia a partida imediatamente.
- `Gauge(signal, *, icon='pulse', effects=None)` — Instrumento extensível. draw recebe a lista de desenho do quadro.
    - `curve(self, parts, color, top, bottom, left=20)`
    - `draw(self, parts, theme, color, reading, key)`
    - `drawing(self, theme=Theme(background='#10151e', panel='#1b2330', line='#334155', text='#f1f5fc', muted='#afbed2', accent='#51dfc3', secondary='#81acff', warning='#ffc568', danger='#ff8293', font='Segoe UI'), *, key=0)`
    - `svg(self, theme=Theme(background='#10151e', panel='#1b2330', line='#334155', text='#f1f5fc', muted='#afbed2', accent='#51dfc3', secondary='#81acff', warning='#ffc568', danger='#ff8293', font='Segoe UI'), *, key=0)`
- `Glass(color: str = '#ffffff', opacity: float = 0.15, blur: int = 6) -> None` — Desfoca as camadas anteriores antes de aplicar a tonalidade.
- `Gloss(color: str = '#ffffff', opacity: float = 0.35) -> None` — Tint(color: str = '#ffffff', opacity: float = 0.35)
    - `stops(self)`
- `Glow(color: str = '#32ddff', opacity: float = 0.65, blur: int = 10) -> None` — Efeito de brilho externo.
- `Gradient(colors: tuple, angle: float = 90, radial: bool = False, opacity: float = 1) -> None` — Configuração de gradiente de cores.
    - `stops(self)`
- `Grid(*children, columns=2, gap=16)` — Grade uniforme, preenchida por linha, com a última linha alinhada à esquerda.
    - `paint(self, frame, theme, x, y, w, h, keys)`
- `Histogram(signal, *, bins=10, icon='pulse', effects=None)` — Distribuição das leituras dentro da escala do sinal.
    - `curve(self, parts, color, top, bottom, left=20)`
    - `draw(self, parts, theme, color, reading, key)`
    - `drawing(self, theme=Theme(background='#10151e', panel='#1b2330', line='#334155', text='#f1f5fc', muted='#afbed2', accent='#51dfc3', secondary='#81acff', warning='#ffc568', danger='#ff8293', font='Segoe UI'), *, key=0)`
    - `svg(self, theme=Theme(background='#10151e', panel='#1b2330', line='#334155', text='#f1f5fc', muted='#afbed2', accent='#51dfc3', secondary='#81acff', warning='#ffc568', danger='#ff8293', font='Segoe UI'), *, key=0)`
- `Heatmap(signal, rows, columns, *, low_color='#1c71d8', high_color='#ff8994', icon='pulse', effects=None)` — Matriz rolante com cores proporcionais à escala e células vazias para lacunas. Aceita `Signal` ou `LivePlot`; com `LivePlot`, usa as amostras retidas mais recentes, inclusive após a volta do anel.
    - `matrix(self)` — Retorna as amostras mais recentes em ordem de linha, com padding vazio.
    - `mesh(self, height_scale=1.0)` — Cria malha de superfície 3D e mantém faces abertas ao redor de lacunas.
    - `csv(self, *, header=True)` — Exporta linhas retangulares e representa lacunas por células vazias.
    - `write_csv(self, stream, *, header=True)` — Escreve a matriz em fluxo de texto.
    - `draw(self, parts, theme, color, reading, key)`
- `ICONS` — Catálogo de ícones.
- `ICON_GROUPS` — Agrupamentos de ícones.
- `ICON_NAMES` — Nomes de ícones disponíveis.
- `Icon(*paths, border=None)` — Símbolo local formado por polilinhas em uma grade de 24 unidades.
- `Icon3D(name, *, border=None)` — Versão preenchida e em relevo de um símbolo do catálogo.
- `Inbox(signal, capacity=128)` — Fila limitada para um sinal. Em sobrecarga descarta a chegada mais antiga.
    - `drain(self)`
    - `put(self, sample)`
    - `stats(self)` — Captura os contadores sem interromper o processamento do lote.
- `InboxStats(pending: int, in_flight: int, accepted: int, rejected: int, dropped: int, peak_pending: int) -> None` — Estatísticas da fila de entrada.
- `InnerShadow(color: str = '#000000', opacity: float = 0.55, blur: int = 6) -> None` — Efeito de sombra interna.
- `Instrument(signal, *, icon='pulse', effects=None)` — Instrumento extensível. draw recebe a lista de desenho do quadro.
    - `curve(self, parts, color, top, bottom, left=20)`
    - `draw(self, parts, theme, color, reading, key)`
    - `drawing(self, theme=Theme(background='#10151e', panel='#1b2330', line='#334155', text='#f1f5fc', muted='#afbed2', accent='#51dfc3', secondary='#81acff', warning='#ffc568', danger='#ff8293', font='Segoe UI'), *, key=0)`
    - `svg(self, theme=Theme(background='#10151e', panel='#1b2330', line='#334155', text='#f1f5fc', muted='#afbed2', accent='#51dfc3', secondary='#81acff', warning='#ffc568', danger='#ff8293', font='Segoe UI'), *, key=0)`
- `LayoutDesigner(layout: pymtiger.ui.Grid, _undo: tuple = (), _redo: tuple = ()) -> None` — Reordena componentes por caminho de grades e cria prévias em memória. As edições preservam os contêineres `Row` e `Column` e suas restrições no editor de propriedades.
    - `dock(self, source, target, *, side="right")` — Acopla um painel ou componente ao lado de outro. Os dois caminhos são tuplas de índices a partir da raiz antes da edição. Os lados `left` e `right` criam uma linha responsiva, `top` e `bottom` criam uma coluna. O grupo ocupa a posição e o peso do destino. A origem sai da posição anterior junto com seu peso. Grades que ficaram vazias são retiradas. Uma chamada a `undo()` restaura o layout anterior.
    - `move(self, source, destination, *, path=())` — Retorna uma grade com os pesos movidos junto aos componentes; se a posição não mudar, retorna a mesma instância.
    - `replace(self, index, component, *, path=())` — Substitui um componente e valida a grade resultante; se o componente for igual ao atual, retorna a mesma instância sem limpar o histórico de `redo`.
    - `undo(self)` e `redo(self)` — Retornam um designer imutável com a alteração anterior restaurada ou reaplicada; se não houver histórico, retornam a mesma instância.
    - `can_undo` e `can_redo` — Indicam se há uma operação disponível em cada direção.
    - `geometry(self, width, values=None)` — Mede o layout na largura lógica escolhida. Passe os valores da sessão para incluir os campos das abas ativas.
    - `editor(self, width, values=None, *, side=None, theme=Theme(), title="Designer")` — Cria uma vista interativa em memória. Use `vista = designer.editor(500, side="left")` e `designer = vista.run()` para abrir a janela nativa e recuperar o resultado ao fechá-la. Cada arraste começa com a borda de `side` ou, sem `side`, com a reordenação de irmãos. Enquanto segura o botão do mouse, use ←, →, ↑ ou ↓ para escolher a borda do destino. A faixa muda mesmo com o ponteiro parado. Backspace volta à reordenação entre irmãos. A vista usa uma cópia dos valores das abas. Soltar sobre um destino válido registra uma edição em `vista.designer`. Esc, saída do ponteiro e redimensionamento cancelam o arraste sem perder `redo`.
    - `drag_preview(self, width, start, end, values=None, *, side=None, theme=Theme())` — Devolve um `Drawing` esquemático durante o arraste, sem executar rótulos dinâmicos nem alterar o histórico. No tema padrão de `pymtiger.ui`, a origem fica azul e apenas um destino válido fica verde. Com `side`, uma faixa indica a borda de acoplamento. Durante o movimento, use por exemplo `quadro = designer.drag_preview(500, inicio, ponteiro, side="left")`. Ao soltar, use `designer = designer.drag(500, inicio, ponteiro, side="left")`. Para cancelar, descarte o quadro.
    - `drag(self, width, start, end, values=None, *, side=None)` — Reordena dois irmãos pelo arraste entre pontos `(x, y)` na mesma grade, com origem no canto superior esquerdo da prévia medida. Por exemplo, `novo = designer.drag(700, (10, 10), (410, 10))`. Para acoplar ao lado de outro componente, inclusive em uma grade diferente, informe um lado de `dock`, como `side="right"`. Destinos vazios, conteúdo interno de abas e o próprio componente preservam o histórico.
    - `page(self, title)` — Cria uma página declarativa para os renderizadores existentes.
    - `preview(self, title='Prévia')` — Cria uma prévia SVG nativa sem abrir janela.
    - `html(self, title='Prévia', token='designer')` — Cria a prévia Web em memória.
- `LayoutGeometry(width, height, boxes)` — Medidas dos componentes para uma largura lógica de prévia.
    - `hit_test(self, x, y)` — Devolve o componente ou `None` no espaço vazio. A borda direita e a inferior ficam fora da caixa.
- `LIGHT` — Tema claro predefinido.
- `Light3D(position: tuple = (-3, 5, 4), color: str = '#ffffff', intensity: float = 90) -> None` — Luz de uma cena tridimensional.
- `LiquidGlass(color: str = '#ffffff', opacity: float = 0.15, blur: int = 1, strength: float = 12) -> None` — Configuração visual de vidro líquido.
- `LivePlot(name, unit, low, high, *, capacity=65536, view=None, auto_y=False)` — Buffer circular com blocos binários completos. Use push para alimentar.
    - `crossing(self, level, *, after=None, rising=True)` — Índice após cruzar o nível entre vizinhos válidos da vista.
    - `curve(self, parts, color, top, bottom, left=20)`
    - `draw(self, parts, theme, color, reading, key)`
    - `drawing(self, theme=Theme(background='#10151e', panel='#1b2330', line='#334155', text='#f1f5fc', muted='#afbed2', accent='#51dfc3', secondary='#81acff', warning='#ffc568', danger='#ff8293', font='Segoe UI'), *, key=0)`
    - `envelope(self, pixels=280, *, preserve_runs=False)` — Extremos em ordem de aquisição. `None` interrompe a polilinha. Com `preserve_runs=True`, cada trecho contínuo mantém seus extremos nos blocos com lacunas.
    - `extend(self, values, *, missing=None)` — Indexa lotes de doubles contíguos em blocos, inclusive após a volta do anel. Para séries numéricas anuláveis, use `plot.extend(serie, missing=pandas.NA)`. A sentinela é reconhecida por identidade e ocupa uma posição vazia, assim como `None` e leituras não finitas. A ordem é a de iteração, sem usar os rótulos do índice do Pandas.
    - `extrema(self)` — Retorna (mínimo, máximo) da vista ou None se não há valores.
    - `extrema_points(self)` — Primeiro mínimo e máximo visíveis como pares (índice, valor).
    - `focus_samples(self, width, center=None)` — Centraliza faixa e cursor nos dados retidos, com uma só notificação.
    - `interval(self)`
    - `push(self, value)`
    - `sample(self, index)`
    - `spectral_peak(self, rate, *, window='hann', interpolate=False, rfft=None)` — Pico não DC, com estimativa opcional para tons isolados em janela Hann.
    - `spectrogram(self, rate, *, size=256, hop=None, window='hann', detrend=True, rfft=None)` — Gera (índice inicial absoluto, amplitudes ou None) por janela completa. As janelas com lacunas dispensam a FFT.
    - `spectrum(self, rate, *, window='rectangular', detrend=False, rfft=None)` — FFT unilateral com remoção opcional da média antes da janela. Os três métodos espectrais usam a FFT interna por padrão. Para usar uma implementação externa, passe `rfft=numpy.fft.rfft` ou `rfft=scipy.fft.rfft` após importar a biblioteca no aplicativo. A função recebe a lista de N valores já preparados e devolve N/2 + 1 coeficientes sem normalização, de DC até Nyquist. O PyMTiger calcula as amplitudes.
    - `statistics(self)` — Medições das amostras visíveis originais, ignorando lacunas.
    - `svg(self, theme=Theme(background='#10151e', panel='#1b2330', line='#334155', text='#f1f5fc', muted='#afbed2', accent='#51dfc3', secondary='#81acff', warning='#ffc568', danger='#ff8293', font='Segoe UI'), *, key=0)`
- `Material3D(gloss: float = 0.7, reflectivity: float = 0.25, shininess: float = 32, sky: str = '#c3e6ff', ground: str = '#162338', metallic: float = 0, roughness: float = 0.35, transmission: float = 0, ior: float = 1.5) -> None` — Propriedades de material para renderização 3D.
    - `shade(self, color, a, b, c)`
- `Mesh(vertices: tuple, faces: tuple, sphere_radius: float | None = None) -> None` — Malha tridimensional definida por vértices e faces.
    - `box(width=1, height=1, depth=1)`
    - `cylinder(radius=0.5, height=1, segments=24)`
    - `extrude(outline, depth=1)` — Extruda um polígono estritamente convexo em XY, centrado em Z.
    - `lathe(profile, segments=24)` — Gira pares (raio, altura) de baixo para cima, fechando as bases.
    - `sector(inner=0.55, outer=1, height=0.25, *, start=0, sweep=90, segments=36)` — Setor anular em XZ, de +X para +Z, com ângulos em graus.
    - `sphere(radius=0.5, segments=24, rings=12)`
    - `torus(radius=1, tube=0.2, segments=36, sides=12, *, sweep=360)` — Anel ou arco fechado nas pontas, de +X para +Z, em graus.
- `Metal(colors: tuple = ('#54677a', '#edf6ff', '#8a9eae', '#405368', '#bfcddb'), angle: float = 78, radial: bool = False, opacity: float = 1) -> None` — Efeito visual metálico.
    - `stops(self)`
- `Metric(signal, *, icon='pulse', effects=None)` — Instrumento extensível. draw recebe a lista de desenho do quadro.
    - `curve(self, parts, color, top, bottom, left=20)`
    - `draw(self, parts, theme, color, reading, key)`
    - `drawing(self, theme=Theme(background='#10151e', panel='#1b2330', line='#334155', text='#f1f5fc', muted='#afbed2', accent='#51dfc3', secondary='#81acff', warning='#ffc568', danger='#ff8293', font='Segoe UI'), *, key=0)`
    - `svg(self, theme=Theme(background='#10151e', panel='#1b2330', line='#334155', text='#f1f5fc', muted='#afbed2', accent='#51dfc3', secondary='#81acff', warning='#ffc568', danger='#ff8293', font='Segoe UI'), *, key=0)`
- `ModbusClient(transport, unit, allow_write=False)` — Uma conexão por cliente. Use rtu() ou tcp(). Escritas exigem opt-in.
    - `close(self)`
    - `read_bits(self, address, count=1, *, inputs=False)`
    - `read_registers(self, address, count=1, *, inputs=False)`
    - `rtu(port, *, unit=1, allow_write=False, **serial_options)`
    - `sample(self, source, address, *, scale=1.0, inputs=False)`
    - `tcp(host, port=502, *, unit=1, timeout=1.0, allow_write=False)`
    - `write_coil(self, address, enabled)`
    - `write_register(self, address, value)`
- `ModbusError(code)` — Exceção informada pelo equipamento.
- `MovingAverage(window)` — Média das últimas N amostras, incluindo janelas incompletas.
    - `add(self, value)` — Atualiza a janela e retorna a média atual.
- `Panel(child, *, border=None, padding=12, effects=None)` — Contêiner visual do painel.
    - `paint(self, frame, t, x, y, w, h, keys)`
- `PropertyEditor(target)` — Editor portável de propriedades expostas por componentes imutáveis.
- `PropertySpec(name, label, kind, value, choices=(), editable=True)` — Descritor de uma propriedade editável.
- `Picture(source, *, fit='contain', resolution=192, border=None)` — PNG ou PPM P3 de arquivo ou bytes. Decodifica apenas na criação.
    - `draw(self, frame, x, y, w, h)`
    - `drawing(self, theme=None, *, key=0)`
    - `paint(self, frame, theme, x, y, w, h, keys)`
- `PlotRange()` — Intervalo absoluto [start, stop) compartilhável entre gráficos.
    - `connect(self, callback)`
    - `follow(self)`
    - `pan(self, delta)`
    - `probe(self, index)`
    - `select(self, start, stop)`
    - `zoom(self, factor, center=None)`
      Com um intervalo selecionado, use escala positiva e centro opcional
      em índices absolutos. Ambos aceitam números finitos como `int`,
      `float`, `Decimal` e `Fraction`. Texto e booleanos geram `ValueError`.
      Sem centro explícito, o zoom usa o ponto médio da seleção atual.
      Para deslocá-la, `pan(delta)` exige um `int` de amostras, inclusive
      negativo. O deslocamento preserva a largura.
      Para índices acima de `2**53`, passe o centro como inteiro ou omita-o.
      O cálculo preserva a precisão até arredondar o início e a largura.
- `PointerGloss(color: str = '#ffffff', opacity: float = 0.35, center: tuple = (0.5, 0.5)) -> None` — Brilho associado à posição do ponteiro.
    - `stops(self)`
- `Progress(label, value, *, color=None, effects=None, border=None)` — Barra de progresso com fração fixa ou calculada a cada desenho.
    - `paint(self, frame, t, x, y, w, h, keys)`
- `Reflection(opacity: float = 0.45) -> None` — Espelha a área imediatamente acima do destino.
- `Row(*children, weights=None, gap=16)` — Organiza componentes em uma linha.
    - `paint(self, frame, theme, x, y, w, h, keys)`
- `RunningStats()` — Estatísticas populacionais pelo algoritmo de Welford, em espaço constante.
    - `add(self, value)` — Incorpora uma amostra finita.
    - `is_outlier(self, value, sigma=3)` — Compara com o histórico anterior sem incorporar o valor.
    - `stddev`
    - `update(self, values)` — Consome um iterável em uma passagem.
    - `variance`
- `Sample(timestamp: float, value: float | None, source: str = '', quality: str = 'good') -> None` — Amostra de telemetria.
- `SampleArchive(path, *, read_only=False)` — Arquivo SQLite. Use uma instância por thread e feche com `with`. Com `read_only=True`, abre um arquivo existente para leitura, sem criar o banco ou a tabela. O SQLite rejeita tentativas de gravação.
    - `append(self, samples)` — Grava um lote atômico e retorna quantas chaves novas foram inseridas.
    - `close(self)`
    - `collect(self, samples, inboxes)` — Grava um lote finito e envia apenas leituras novas às filas por origem.
    - `read(self, source, *, start=None, end=None)` — Produz amostras em ordem crescente no intervalo [start, end).
    - `read_aligned(self, sources, *, start=None, end=None)` — Percorre os horários de uma ou mais origens distintas em [start, end). Cada par contém o horário e um dicionário na ordem solicitada. Apenas horários exatamente iguais compartilham a linha.
    - `sources(self)` — Lista as origens em ordem alfabética.

    Se a fila de `collect` perder leituras por sobrecarga, consulte o arquivo em uma série separada para preservar o estado do alarme ao vivo.

    ```python
    history = LivePlot("Histórico", "V", 0, 10, capacity=8192)
    rows = archive.read("a", start=2, end=13)
    history.extend(s.value if s.quality == "good" else None for s in rows)
    ```

    Cada registro ocupa uma posição na ordem de horário. A expiração do sinal em tempo real não se aplica à consulta histórica. O gráfico retém até 8192 posições neste exemplo. Consulte `Sample.timestamp` para medir intervalos irregulares.

    Para comparar dois sinais com coletas irregulares, reserve uma posição por horário observado. Uma origem ausente recebe `None`. Uma leitura gravada preserva o objeto `Sample`, inclusive quando o valor é nulo ou a qualidade é ruim. O exemplo representa esses casos como lacunas no gráfico.

    ```pycon
    >>> from pymtiger import LivePlot, Sample, SampleArchive
    >>> a = LivePlot("Entrada", "V", 0, 10)
    >>> canais = {"a": a, "b": LivePlot("Saída", "V", 0, 10, view=a.view)}
    >>> with SampleArchive(":memory:") as arquivo:
    ...     _ = arquivo.append([Sample(1, 0, "a"), Sample(2, 9, "b"),
    ...                         Sample(4, 7, "a"), Sample(4, 8, "b", "bad")])
    ...     for hora, linha in arquivo.read_aligned(canais):
    ...         for nome, amostra in linha.items():
    ...             valor = amostra.value if amostra and amostra.quality == "good" else None
    ...             _ = canais[nome].push(valor)
    >>> LivePlot.table_csv(canais).splitlines()
    ['index,a,b', '0,0.0,', '1,,9.0', '2,7.0,']

    ```

    Os índices 0, 1 e 2 correspondem aos horários 1, 2 e 4. Guarde os horários em separado se precisar medir a duração entre eventos. Ao interromper uma consulta antes do fim, chame `close()` no gerador antes de fechar o arquivo.

- `Scene3D(title='', *, yaw=-30, pitch=25, wireframe=False, distance=None, transparent=False, lights=None)` — Cena de malhas tridimensionais com controles de câmera.
    - `add(self, mesh, *, position=(0, 0, 0), color='#51dfc3', rotation=(0, 0, 0), wire_color=None, scale=(1, 1, 1), material=None)`
    - `drawing(self, theme=Theme(background='#10151e', panel='#1b2330', line='#334155', text='#f1f5fc', muted='#afbed2', accent='#51dfc3', secondary='#81acff', warning='#ffc568', danger='#ff8293', font='Segoe UI'), key=0)`
    - `html(self, *, width=800, height=500, bounces=4, shadows=True, animate=False)` — Página WebGL 2 autônoma com iluminação por pixel.
    - `paint(self, frame, t, x, y, w, h, keys)`
    - `render_pc(self, *, width=320, height=200, bounces=4, shadows=True, phase=0.0, driver='auto', camera=None)` — RGBA de baixo para cima. Camera de first_person usa o plano XZ e olhos em Y=0.5.
    - `show_pc(self, *, width=800, height=500, bounces=4, shadows=True, animate=False, driver='auto')` — Abre uma janela interativa com driver auto, opengl ou cpu.
- `Screen(title, content, *, width=1000, height=560, theme=Theme(background='#10151e', panel='#1b2330', line='#334155', text='#f1f5fc', muted='#afbed2', accent='#51dfc3', secondary='#81acff', warning='#ffc568', danger='#ff8293', font='Segoe UI'), effects=None, border=None)` — Uma árvore de componentes ou um dicionário de páginas.
    - `button(self, caption, callback, *, effects=None, border=None)`
    - `drawing(self)`
    - `group(self, title, *widgets)`
    - `html(self, token, refresh=False)`
    - `run(self, tick=None, *, backend='browser', port=0, open_browser=True)`
    - `save(self, path)`
    - `selector(self, caption, options, on_change=None, *, initial=None)`
    - `server(self, tick=None, *, port=0)`
    - `svg(self)`
    - `toggle(self, caption, on_change=None, *, checked=False)`
- `Selector(options, on_change=None, *, initial=None)` — Controle de seleção.
    - `select(self, value)`
    - `value`
- `SerialPort(port, baudrate=9600, *, parity='N', stopbits=1, timeout=1.0, rs485_rts=None, delay_before_tx=0, delay_before_rx=0)` — 8 bits, sem controle de fluxo. Timeout em segundos por operação.
    - `close(self)`
    - `exchange(self, data, size)`
    - `read_exact(self, size)`
    - `write(self, data)`
- `Shimmer(color: str = '#ffffff', opacity: float = 0.35, phase: float = 0.5, angle: float = 15, period: float | None = None) -> None` — Efeito visual de brilho animado.
    - `stops(self)`
- `Signal(name, unit, low, high, *, warning=None, alarm=None, capacity=120)` — Série de amostras equidistantes. None representa perda de leitura.
    - `push(self, value)`
    - `ratio(self, value)`
    - `state`
    - `value`
- `Slides(width, height, *, duration=0.55, interval=4, vertical=False, background='#10182a', reduced_motion=False, clock=<built-in function monotonic>)` — Sequência de telas para apresentação.
    - `add(self, content, *layers)` — Cada camada adicional é um par (conteúdo, deslocamento máximo em px).
    - `drawing(self, pointer=None, *, reduce_motion=False)`
    - `go(self, index, *, direction=None)`
    - `html(self, title='PyMTiger')`
    - `replace(self, index, content, *layers)`
    - `show_pc(self, title='PyMTiger', *, force_motion=False)`
    - `step(self, delta=1)`
    - `svg(self)`
    - `toggle(self)`
- `Sparkline(signal, *, icon='pulse', effects=None)` — Curva compacta com a última leitura e lacunas de aquisição.
    - `curve(self, parts, color, top, bottom, left=20)`
    - `draw(self, parts, theme, color, reading, key)`
    - `drawing(self, theme=Theme(background='#10151e', panel='#1b2330', line='#334155', text='#f1f5fc', muted='#afbed2', accent='#51dfc3', secondary='#81acff', warning='#ffc568', danger='#ff8293', font='Segoe UI'), *, key=0)`
    - `svg(self, theme=Theme(background='#10151e', panel='#1b2330', line='#334155', text='#f1f5fc', muted='#afbed2', accent='#51dfc3', secondary='#81acff', warning='#ffc568', danger='#ff8293', font='Segoe UI'), *, key=0)`
- `StreamStats(state: str, pending: int, received: int, delivered: int, dropped: int, peak_pending: int, samples_per_second: float, last_latency_ms: float, retries: int) -> None` — Estatísticas do fluxo de dados.
- `Table(headers, rows, *, border=None)` — Tabela de apresentação de dados.
    - `paint(self, frame, t, x, y, w, h, keys)`
- `Tank(signal, *, icon='pulse', effects=None)` — Instrumento extensível. draw recebe a lista de desenho do quadro.
    - `curve(self, parts, color, top, bottom, left=20)`
    - `draw(self, parts, theme, color, reading, key)`
    - `drawing(self, theme=Theme(background='#10151e', panel='#1b2330', line='#334155', text='#f1f5fc', muted='#afbed2', accent='#51dfc3', secondary='#81acff', warning='#ffc568', danger='#ff8293', font='Segoe UI'), *, key=0)`
    - `svg(self, theme=Theme(background='#10151e', panel='#1b2330', line='#334155', text='#f1f5fc', muted='#afbed2', accent='#51dfc3', secondary='#81acff', warning='#ffc568', danger='#ff8293', font='Segoe UI'), *, key=0)`
- `Telemetry(name, unit, low, high, *, ttl=5, hysteresis=0, clock=<built-in function time>, plot=None, **options)` — Um fluxo ordenado por sinal. Chame `expire()` no ciclo de atualização. Com `plot=meu_live_plot`, também em `AnalyzedTelemetry`, cada leitura aceita gera uma posição no gráfico. Leituras ausentes, vencidas ou com qualidade diferente de `good` geram lacunas. A expiração de um valor válido gera uma lacuna uma única vez. Leituras rejeitadas por ordem ou horário futuro não são inseridas. Os índices do gráfico seguem os eventos do sinal, sem interpolar tempo ou repor descartes da fila. Use `SampleArchive` para consultar horários e qualidades originais.
    - `accept(self, sample)`
    - `acknowledge(self)`
    - `expire(self)`
    - `push(self, value)`
    - `ratio(self, value)`
    - `state`
    - `value`
- `Theme(background: str = '#10151e', panel: str = '#1b2330', line: str = '#334155', text: str = '#f1f5fc', muted: str = '#afbed2', accent: str = '#51dfc3', secondary: str = '#81acff', warning: str = '#ffc568', danger: str = '#ff8293', font: str = 'Segoe UI') -> None` — Conjunto de parâmetros visuais da interface.
    - `customize(self, **options)`
- `Toggle(on_change=None, *, checked=False)` — Controle de alternância.
    - `checked`
    - `set_checked(self, value)`
    - `state_text`
- `Transition(timestamp: float, before: str, after: str, acknowledged: bool, sample: pymtiger.telemetry.Sample) -> None` — Configuração de transição visual.
- `Trend(signal, *, icon='pulse', effects=None)` — Instrumento extensível. draw recebe a lista de desenho do quadro.
    - `curve(self, parts, color, top, bottom, left=20)`
    - `draw(self, parts, theme, color, reading, key)`
    - `drawing(self, theme=Theme(background='#10151e', panel='#1b2330', line='#334155', text='#f1f5fc', muted='#afbed2', accent='#51dfc3', secondary='#81acff', warning='#ffc568', danger='#ff8293', font='Segoe UI'), *, key=0)`
    - `svg(self, theme=Theme(background='#10151e', panel='#1b2330', line='#334155', text='#f1f5fc', muted='#afbed2', accent='#51dfc3', secondary='#81acff', warning='#ffc568', danger='#ff8293', font='Segoe UI'), *, key=0)`
- `USBDevice(vid, pid, *, ep_in, ep_out, interface=0, serial=None, timeout=1, transfer='bulk')` — Usa endpoints da configuração ativa. Timeout em segundos por transferência.
    - `close(self)`
    - `exchange(self, data, size)`
    - `read(self, size)`
    - `write(self, data)`
- `VIOLET` — Tema violeta predefinido.
- `gradient(start, end, steps)` — Cria um gradiente de cores.
- `poll_modbus(connect, source, address, *, interval=1.0, scale=1.0, inputs=False)` — Fábrica de conexão por sessão para DataStream.acquire.
- `read_samples(stream, *, delimiter=',', decimal='.')` — Lê CSV sob demanda, com BOM opcional e sem separadores de milhar.
- `serial_ports()` — Lista portas candidatas sem abrir os dispositivos.
- `write_samples(stream, samples, *, delimiter=',', decimal='.')` — Grava Sample em CSV. Para planilhas brasileiras use delimiter=";" e decimal=",".

## pymtiger.ui

### Editor de propriedades portável

`PropertyEditor` descreve e atualiza campos de dataclasses de componentes
que foram explicitamente marcados para edição. `properties()` retorna
`PropertySpec` com nome, rótulo, tipo, valor, opções e disponibilidade de
edição. `form_fields()` cria campos normais de interface, utilizáveis pelos
renderizadores nativo e Web; `update_from(values)` aplica o envio e devolve
uma nova instância. Os validadores do componente continuam ativos.
Propriedades sem metadados de edição e callbacks não podem ser alterados.

```python
from pymtiger import PropertyEditor
from pymtiger.ui import Field

campo = Field("nome", "Nome")
editado = PropertyEditor(campo).update(label="Identificação", cursor="text")
```

- `PropertyEditor(target)` — exige uma instância de dataclass.
    - `properties(self)` — lista somente propriedades expostas pelo componente.
    - `form_fields(self, prefix='property')` — cria campos para os renderizadores existentes.
    - `update(self, **changes)` — valida tipos, opções e regras do componente.
    - `update_from(self, values, prefix='property')` — converte e aplica valores do formulário.
- `PropertySpec(name, label, kind, value, choices=(), editable=True)`

- `Action(label: str, callback: Callable, validate: bool = True, icon: str | None = None, effects: object = None, *, appearance: pymtiger.ui.Appearance = Appearance(x=0, y=0, width=None, height=None, padding=None, radius=None, font_size=None, color=None, background=None, label_color=None, hint_color=None, selection=None, selection_text=None, align=None), enabled: Union[bool, Callable] = True, cursor: str = 'auto', tooltip: str | pymtiger.ui.Tooltip = '', depth: int = 0, shortcut: str | None = None, reversible: bool = False, style: pymtiger.ui.ButtonStyle | None = None, border: pymtiger.borders.Border | None = None) -> None` — Ação associada a um callback de formulário.
- `App(title, *pages, initial=None, theme=Theme(background='#f6f5f4', ink='#242429', muted='#565660', accent='#1c71d8', line='#d6d5da', surface='#ffffff', highlight='#dceaff', hover='#edf5ff', disabled='#e3e2e6', success='#137249', error='#b52032', field_radius=9, field_elevation=1, card_radius=16, card_elevation=3), setup=None, hover_ms=120, hover_curve='ease-out', sidebar=False, custom_titlebar=True, icon='pymtiger', storage=None, pixel_font=False, page_ms=160, effects=None, titlebar=None, statusbar=None, bottom_nav=False)` — Aplicativo de páginas compartilhado entre desktop e web local.
    - `open_window(self)` — Inicia uma sessão desktop independente.
    - `run(self, target='desktop', *, port=8000)`
    - `save(self, state)`
    - `session(self, *, user_state=None, user=None)`
    - `wsgi(self, *, max_sessions=256, idle_timeout=3600, require_user=False, user_db=None, accounts=None, rotate_after=900, session_db=None)`
- `Bar(*sections, fill=None, ink=None, line=None, depth=True)` — Barra da interface.
    - `relief(self, theme)`
    - `texts(self, state)`
- `Button(label, callback=None, **kwargs)` — Action(label: str, callback: Callable, validate: bool = True, icon: str | None = None, effects: object = None, *, enabled: Union[bool, Callable] = True, cursor: str = 'auto', tooltip: str = '', shortcut: str | None = None, reversible: bool = False, style: pymtiger.ui.ButtonStyle | None = None, border: pymtiger.borders.Border | None = None)
- `ButtonStyle(fill: str, hover: str, pressed: str, ink: str = '#ffffff') -> None` — Configuração visual de botão.
- `Calendar(key, label, **kwargs)` — Field(key: str, label: str, options: tuple[str, ...] = (), required: bool = False, checkbox: bool = False, default: str | bool = '', remember: bool = False, *, enabled: Union[bool, Callable] = True, cursor: str = 'auto', tooltip: str = '', border: pymtiger.borders.Border | None = None)
    - `validate(self, value)`
- `ColorPicker(key, label, options=('#1c71d8', '#26a269', '#e5a50a', '#c01c28', '#813d9c', '#241f31'), **kwargs)` — Field(key: str, label: str, options: tuple[str, ...] = (), required: bool = False, checkbox: bool = False, default: str | bool = '', remember: bool = False, *, enabled: Union[bool, Callable] = True, cursor: str = 'auto', tooltip: str = '', border: pymtiger.borders.Border | None = None)
    - `validate(self, value)`
- `Column(*items, gap=12)` — Grid(children: tuple, columns: int = 2, gap: int = 12, min_width: int = 160, *, enabled: Union[bool, Callable] = True, cursor: str = 'auto', tooltip: str = '', weights: tuple = ())
    - `arrange(self, x, y, width, boxes, values=None)`
    - `leaves(self)`
- `ContextMenu(*actions)` — Menu de ações contextuais.
- `Control(*, appearance: pymtiger.ui.Appearance = Appearance(x=0, y=0, width=None, height=None, padding=None, radius=None, font_size=None, color=None, background=None, label_color=None, hint_color=None, selection=None, selection_text=None, align=None), enabled: Union[bool, Callable] = True, cursor: str = 'auto', tooltip: str | pymtiger.ui.Tooltip = '') -> None` — Widget(*, enabled: Union[bool, Callable] = True, cursor: str = 'auto', tooltip: str = '')
- `DARK` — Tema escuro predefinido.
- `DataTable(columns: tuple[str, ...], rows: Callable, page_size: int = 100, *, row_action: pymtiger.ui.Action | None = None, paginate_desktop: bool = False) -> None` — Tabela de dados da página.
    - `read_range(rows, start, stop)` — Itera sobre as linhas de `start` até antes de `stop`, com índices a partir de zero. Para fontes com tamanho conhecido, usa `rows_in_range` ou o acesso por índice quando disponível.
    - Na web, a tabela usa o título traduzido da página como nome acessível. A faixa visível descreve a tabela e os botões de paginação. Para traduzi-la com `Session.set_language`, use as chaves `Linhas {first} a {last} de {total}`, `Linhas {first} a {last}` e `Nenhuma linha nesta página`. Preserve os marcadores entre chaves.
    - A faixa conta apenas os dados a partir de 1. Os atributos `aria-rowindex` e `aria-rowcount` incluem também o cabeçalho na linha 1. Para fontes sem `len`, a contagem fica em `-1` enquanto houver outra página. O renderizador consulta uma linha adicional para detectar a próxima página.
- `DatePicker(key, label, **kwargs)` — Field(key: str, label: str, options: tuple[str, ...] = (), required: bool = False, checkbox: bool = False, default: str | bool = '', remember: bool = False, *, enabled: Union[bool, Callable] = True, cursor: str = 'auto', tooltip: str = '', border: pymtiger.borders.Border | None = None)
    - `validate(self, value)`
- `Dialog(title: str, message: str, buttons: tuple[str, ...] = ('Cancelar', 'Confirmar'), on_confirm: Optional[Callable] = None, icon: str = 'question', *, border: pymtiger.borders.Border | None = None) -> None` — Caixa de diálogo da aplicação.
    - `color(self, theme)`
- `DisplayText(text: Union[str, Callable], *, appearance: pymtiger.ui.Appearance = Appearance(x=0, y=0, width=None, height=None, padding=None, radius=None, font_size=None, color=None, background=None, label_color=None, hint_color=None, selection=None, selection_text=None, align=None), enabled: Union[bool, Callable] = True, cursor: str = 'auto', tooltip: str | pymtiger.ui.Tooltip = '', style: str = 'poster', family: str | None = None, size: int = 42, depth: int = 0, color: str | None = None, side: str | None = None, align: str = 'center') -> None` — Título ou slogan com extrusão opcional em pixels.
    - `font`
    - `height`
    - `layers(self, theme)`
- `Field(key: str, label: str, options: tuple[str, ...] = (), required: bool = False, checkbox: bool = False, default: str | bool = '', remember: bool = False, *, appearance: pymtiger.ui.Appearance = Appearance(x=0, y=0, width=None, height=None, padding=None, radius=None, font_size=None, color=None, background=None, label_color=None, hint_color=None, selection=None, selection_text=None, align=None), enabled: Union[bool, Callable] = True, cursor: str = 'auto', tooltip: str | pymtiger.ui.Tooltip = '', placeholder: str = '', prefix: str = '', suffix: str = '', show_label: bool = True, border: pymtiger.borders.Border | None = None) -> None` — Campo de entrada do formulário.
    - `height`
    - `validate(self, value)`
- `FilePicker(key, label, directory, *, recursive=False, **kwargs)` — Lista somente arquivos regulares da pasta definida pela aplicação.
    - `entries(self, folder)` — Recortes do catálogo inicial, sem abrir caminhos fornecidos pelo usuário.
    - `height`
    - `validate(self, value)`
- `Grid(children: tuple, columns: int = 2, gap: int = 12, min_width: int = 160, *, appearance: pymtiger.ui.Appearance = Appearance(x=0, y=0, width=None, height=None, padding=None, radius=None, font_size=None, color=None, background=None, label_color=None, hint_color=None, selection=None, selection_text=None, align=None), enabled: Union[bool, Callable] = True, cursor: str = 'auto', tooltip: str | pymtiger.ui.Tooltip = '', weights: tuple = ()) -> None` — Distribui elementos em uma grade.
    - `arrange(self, x, y, width, boxes, values=None)`
    - `leaves(self)`
- `ImageView(key, label, path, *, border=None, **kwargs)` — Miniatura RGB em formato PPM P3 ou PNG.
    - `draw(self, drawing, x, y, w, h)`
    - `pixels`
    - `validate(self, value)`
- `LIGHT` — Tema claro predefinido.
- `Label(text: Union[str, Callable], *, appearance: pymtiger.ui.Appearance = Appearance(x=0, y=0, width=None, height=None, padding=None, radius=None, font_size=None, color=None, background=None, label_color=None, hint_color=None, selection=None, selection_text=None, align=None), enabled: Union[bool, Callable] = True, cursor: str = 'auto', tooltip: str | pymtiger.ui.Tooltip = '') -> None` — Rótulo de texto.
- `MenuBar(**groups)` — Barra de menus.
- `MessageBox(title, message, kind='info', *, border=None)` — Dialog(title: str, message: str, buttons: tuple[str, ...] = ('Cancelar', 'Confirmar'), on_confirm: Optional[Callable] = None, icon: str = 'question', *, border: pymtiger.borders.Border | None = None)
    - `color(self, theme)`
- `Page(title: str, fields: tuple[pymtiger.ui.Field, ...] = (), actions: tuple[pymtiger.ui.Action, ...] = (), table: pymtiger.ui.DataTable | None = None, summary: Optional[Callable] = None, layout: pymtiger.ui.Grid | None = None, icon: str | None = None, menus: tuple = (), context: tuple[pymtiger.ui.Action, ...] = (), *, appearance: pymtiger.ui.Appearance = Appearance(x=0, y=0, width=None, height=None, padding=None, radius=None, font_size=None, color=None, background=None, label_color=None, hint_color=None, selection=None, selection_text=None, align=None), enabled: Union[bool, Callable] = True, cursor: str = 'auto', tooltip: str | pymtiger.ui.Tooltip = '', refresh: pymtiger.ui.PullToRefresh | None = None) -> None` — Página com campos e ações da aplicação.
- `ProgressBar(key, label, **kwargs)` — Slider(key: str, label: str, options: tuple[str, ...] = (), required: bool = False, checkbox: bool = False, default: str | bool = '', remember: bool = False, minimum: int = 0, maximum: int = 100, step: int = 1, *, enabled: Union[bool, Callable] = True, cursor: str = 'auto', tooltip: str = '', border: pymtiger.borders.Border | None = None)
    - `height`
    - `percent(self, value)`
    - `validate(self, value)`
- `ProgressRing(key: str, label: str, options: tuple[str, ...] = (), required: bool = False, checkbox: bool = False, default: str | bool = '', remember: bool = False, minimum: int = 0, maximum: int = 100, step: int = 1, *, appearance: pymtiger.ui.Appearance = Appearance(x=0, y=0, width=None, height=None, padding=None, radius=None, font_size=None, color=None, background=None, label_color=None, hint_color=None, selection=None, selection_text=None, align=None), cursor: str = 'auto', tooltip: str | pymtiger.ui.Tooltip = '', placeholder: str = '', prefix: str = '', suffix: str = '', show_label: bool = True, border: pymtiger.borders.Border | None = None, size: int = 96, thickness: int = 8, gradient: tuple[str, str] | None = None, show_percent: bool = True, indeterminate: bool = False) -> None` — Indicador circular somente leitura, com rotação no modo indeterminado.
    - `draw(self, drawing, cx, cy, diameter, theme, value, phase=0)`
    - `height`
    - `percent(self, value)`
    - `validate(self, value)`
- `RadioButton(key, label, options, **kwargs)` — Field(key: str, label: str, options: tuple[str, ...] = (), required: bool = False, checkbox: bool = False, default: str | bool = '', remember: bool = False, *, enabled: Union[bool, Callable] = True, cursor: str = 'auto', tooltip: str = '', border: pymtiger.borders.Border | None = None)
    - `height`
    - `validate(self, value)`
- `Row(*items, gap=12, min_width=160, weights=())` — Grid(children: tuple, columns: int = 2, gap: int = 12, min_width: int = 160, *, enabled: Union[bool, Callable] = True, cursor: str = 'auto', tooltip: str = '', weights: tuple = ())
    - `arrange(self, x, y, width, boxes, values=None)`
    - `leaves(self)`
- `Session(app)` — Estado de uma sessão da interface.
    - `commands(self, query='')` — Busca a legenda exibida na sessão e retorna os identificadores e objetos de ação originais.
    - `cursor_for(self, control)`
    - `emit(self, widget, event, value=None)`
    - `is_enabled(self, control)`
    - `language` — Idioma da sessão, inicialmente `pt-BR`.
    - `notify(self, toast)`
    - `on(self, widget, event, callback)`
    - `page`
    - `reorder(self, *indices)` — Em páginas sem grade, passe todos os índices inteiros das ações uma vez, na ordem desejada. Por exemplo, `session.reorder(2, 0, 1)` coloca a terceira ação na frente e conserva os identificadores `a2`, `a0` e `a1`. Uma ordem inválida gera `ValueError` e mantém a anterior. Cada página tem sua própria ordem na sessão.
    - `reset(self)`
    - `restore_action(self, redo=False)`
    - `set_cursor(self, control, cursor)`
    - `set_enabled(self, control, enabled)` — Use None para restaurar a regra declarada no controle.
    - `set_language(self, language, translations=None)` — Troca o idioma e copia o mapa de textos da sessão. Use, por exemplo, `session.set_language("en-US", {"Salvar": "Save", "Comandos": "Commands"})` em `App(setup=...)`. A paleta, os botões de ação, as dicas e os nomes acessíveis usam o catálogo. Chame `session.set_language("pt-BR")` para remover as traduções. Atualize a janela com `window.refresh()` se a troca ocorrer fora de um evento.
    - `submit(self, command, data)`
    - `toolbar`
    - `translate(self, text)` — Procura o texto exato no catálogo e mantém o original quando não há tradução. Títulos de páginas, rótulos estáticos, campos, cabeçalhos e paginação da tabela também usam o catálogo. Os valores dos campos, opções, linhas de dados e resultados de funções permanecem como fornecidos pela aplicação.

Em `exemplos/interface/exemplo_idiomas.py`, Ctrl+J alterna o idioma na sessão atual. Para
usar sessões Web com SQLite, guarde a escolha em `session.state` e
reaplique o catálogo em `setup` ao reconstruir a sessão. O exemplo também
escuta `submit` para atualizar a janela imediatamente. Execute com
`python -m exemplos.interface.exemplo_idiomas` no desktop ou acrescente `--web` para a Web.
Use **Aplicar** com a estação vazia para ver a validação. Com o campo
preenchido, confira o nome no diálogo antes de confirmar ou cancelar.
Ctrl+J preserva o rascunho no campo. A tabela só muda após a confirmação.
O catálogo também cobre os títulos e botões de `Dialog` e `MessageBox`,
inclusive com o diálogo aberto. O corpo da mensagem é exibido literalmente
para preservar entradas do usuário e erros de callbacks. Para um aviso fixo,
use `Dialog("Revisar", session.translate("Deseja continuar?"))`.

Na submissão, a sessão traduz `Preencha {label}.`, `Opção inválida em {label}.`,
`Valor inválido em {label}.` e `Data inválida`. Inclua no catálogo a frase e o
rótulo separadamente, por exemplo `{"Nome": "Name", "Preencha {label}.":
"{label} is required."}`. Apenas `{label}` é substituído. Erros de validadores
personalizados e callbacks mantêm o texto da aplicação.

Na janela nativa, traduza `Minimizar`, `Maximizar`, `Restaurar` e `Fechar`
para os nomes acessíveis da barra de título. O calendário usa a inicial de
cada nome traduzido de `Segunda-feira` a `Domingo`, em ordem de segunda
a domingo. A chave `calendário` aparece no anúncio da data selecionada.
O valor permanece no formato ISO `AAAA-MM-DD`. Na Web, o navegador
controla a apresentação de `input type="date"`.

Na busca nativa (Ctrl+F ou Ctrl+H), traduza `Buscar`, `Trocar por`,
`Anterior`, `Próxima`, `Trocar`, `Todas` e `Fechar`. As mensagens usam
`Posição {n}`, `Substituições realizadas: {n}`, `Informe o texto da busca`,
`Ocorrência substituída` e `Nenhuma ocorrência`. A tradução pode reposicionar
`{n}`. A troca de idioma mantém o texto digitado e a seleção. Também é
possível traduzir `Enter busca ou troca · Shift+Enter volta · Esc fecha`,
`Falha ao copiar para a área de transferência` e
`Falha ao ler a área de transferência`.

Com a busca aberta, Tab e Shift+Tab percorrem dois campos e cinco botões.
A árvore de acessibilidade mostra esses controles e indica qual tem o foco.
Traduza também `campo de texto` e `Botão` para os anúncios. Os nomes
acessíveis não incluem os termos digitados. Esc fecha a busca e devolve
o foco ao documento. Abrir um diálogo também fecha a busca. Ao sair
do último diálogo, o foco volta ao campo original se ele ainda estiver
visível e habilitado na mesma página. A consulta permanece fechada.

No Win32, Ctrl+X mantém a seleção se o sistema recusar a cópia ou se o
texto contiver um caractere NUL, que encerraria a leitura antes do fim.
No Wayland direto, veja as regras da [área de transferência](v1.md).

- `Slider(key: str, label: str, options: tuple[str, ...] = (), required: bool = False, checkbox: bool = False, default: str | bool = '', remember: bool = False, minimum: int = 0, maximum: int = 100, step: int = 1, *, appearance: pymtiger.ui.Appearance = Appearance(x=0, y=0, width=None, height=None, padding=None, radius=None, font_size=None, color=None, background=None, label_color=None, hint_color=None, selection=None, selection_text=None, align=None), enabled: Union[bool, Callable] = True, cursor: str = 'auto', tooltip: str | pymtiger.ui.Tooltip = '', placeholder: str = '', prefix: str = '', suffix: str = '', show_label: bool = True, border: pymtiger.borders.Border | None = None) -> None` — Controle deslizante de valor.
    - `height`
    - `validate(self, value)`
- `Switch(key, label, **kwargs)` — Field(key: str, label: str, options: tuple[str, ...] = (), required: bool = False, checkbox: bool = False, default: str | bool = '', remember: bool = False, *, enabled: Union[bool, Callable] = True, cursor: str = 'auto', tooltip: str = '', border: pymtiger.borders.Border | None = None)
    - `height`
    - `validate(self, value)`
- `Tabs(key, label, options, *, content=None, **kwargs)` — Field(key: str, label: str, options: tuple[str, ...] = (), required: bool = False, checkbox: bool = False, default: str | bool = '', remember: bool = False, *, enabled: Union[bool, Callable] = True, cursor: str = 'auto', tooltip: str = '', border: pymtiger.borders.Border | None = None)
    - `height`
    - `validate(self, value)`
- `TextArea(key: str, label: str, options: tuple[str, ...] = (), required: bool = False, checkbox: bool = False, default: str | bool = '', remember: bool = False, *, appearance: pymtiger.ui.Appearance = Appearance(x=0, y=0, width=None, height=None, padding=None, radius=None, font_size=None, color=None, background=None, label_color=None, hint_color=None, selection=None, selection_text=None, align=None), enabled: Union[bool, Callable] = True, cursor: str = 'auto', tooltip: str | pymtiger.ui.Tooltip = '', placeholder: str = '', prefix: str = '', suffix: str = '', show_label: bool = True, border: pymtiger.borders.Border | None = None) -> None` — Field(key: str, label: str, options: tuple[str, ...] = (), required: bool = False, checkbox: bool = False, default: str | bool = '', remember: bool = False, *, enabled: Union[bool, Callable] = True, cursor: str = 'auto', tooltip: str = '', border: pymtiger.borders.Border | None = None)
    - `validate(self, value)`
- `Theme(background: str = '#f6f5f4', ink: str = '#242429', muted: str = '#565660', accent: str = '#1c71d8', line: str = '#d6d5da', surface: str = '#ffffff', highlight: str = '#dceaff', hover: str = '#edf5ff', disabled: str = '#e3e2e6', success: str = '#137249', error: str = '#b52032', *, field_radius: int = 9, field_elevation: int = 1, card_radius: int = 16, card_elevation: int = 3) -> None` — Conjunto de parâmetros visuais da interface.
- `Toast(message: str, seconds: int = 3) -> None` — Mensagem temporária da interface.
- `TreeView(key, label, paths, **kwargs)` — Caminhos hierárquicos separados por /.
    - `height`
    - `validate(self, value)`
    - `visible(self, collapsed)`
- `VectorView(key, label, painter, *, border=None, **kwargs)` — Desenho próprio com origem e dimensões do conteúdo.
    - `draw(self, drawing, x, y, w, h)`
    - `pixels`
    - `validate(self, value)`
- `Widget(*, appearance: pymtiger.ui.Appearance = Appearance(x=0, y=0, width=None, height=None, padding=None, radius=None, font_size=None, color=None, background=None, label_color=None, hint_color=None, selection=None, selection_text=None, align=None), enabled: Union[bool, Callable] = True, cursor: str = 'auto', tooltip: str | pymtiger.ui.Tooltip = '') -> None` — Componente da interface.

## pymtiger.connectors

- `decode(payload)` — Decodifica JSON com os campos de Sample.
- `email(subject, text, recipient)` — Envia por SMTP com TLS implícito e credenciais no ambiente.
- `modbus(client, source, address, *, device_id=1, scale=1.0)` — Lê um registrador holding de 16 bits sem sinal via PyModbus.
- `mqtt(client, topic, inbox, *, qos=1)` — Registra filtro Paho e assina novamente em cada conexão. Use cliente dedicado.
- `opcua(client, source, node)` — Lê um nó escalar pelo cliente asyncua.
- `rest(url, sample=None, *, headers=None, timeout=10)` — GET de uma amostra ou POST de Sample com retorno JSON opcional.
- `telegram(text)` — Envia aviso para o chat configurado sem registrar o token.
- `websocket(connection, inbox)` — Consome quadros JSON até o fechamento do WebSocket.

## pymtiger.insights

- `array(samples, numpy)` — Matriz N × 2 de horários e valores válidos em ordem temporal.
- `correlate(left, right)` — Pearson em horários coincidentes com qualidade boa.
- `dataframe(samples, pandas)` — DataFrame com as quatro colunas de Sample.
- `filter_signal(values, alpha=0.25, *, highpass=False)` — Filtro IIR de primeira ordem. Retorna a banda baixa ou residual.
- `forecast(samples, timestamp)` — Extrapolação linear por horário Unix.
- `report(samples, *, workbook=None, canvas=None)` — Preenche um Workbook openpyxl e/ou Canvas ReportLab e finaliza o PDF.
- `schedule(archive, export, stop, *, seconds=3600)` — Chama export(início, fim, amostras) por janela fechada à esquerda.
- `summary(samples)` — Uma linha por origem, incluindo contagens de perdas.

## pymtiger.studio

- `Studio()` — Catálogo local de instrumentos e layouts salvos em JSON.
    - `dashboard(self, path, signals)`
    - `disable(self, name)`
    - `editor(self, path, signals)`
    - `enable(self, name)`
    - `plugins(self)`
    - `register(self, name, factory)`
- `TigerError` — Erro de execução de uma operação supervisionada.
- `configure(level='INFO', filename=None)` — Configura apenas o logger pymtiger.
- `run(action, *args, **kwargs)` — Registra e encadeia uma falha sem capturar interrupções.

### Histogramas no mesmo intervalo

Use a mesma escala e o mesmo número de classes para comparar canais.
`common_with` restringe os índices aos que todos ainda retêm na vista
compartilhada. Cada canal ignora suas próprias lacunas. Por isso, os totais
podem diferir mesmo quando os intervalos coincidem.

Use `a.probe_selection_start(common_with=[b])` para marcar o primeiro índice
visível em ambos. No exemplo abaixo, retorna 2 mesmo com a lacuna em B.
Sem interseção, retorna `None` e mantém o cursor. Canais com vistas
diferentes geram `ValueError` antes de mover o cursor.

```python
>>> from pymtiger.plot import LivePlot
>>> a = LivePlot("A", "V", 0, 10, capacity=8)
>>> b = LivePlot("B", "V", 0, 10, capacity=4, view=a.view)
>>> _ = a.extend([1, 2, 3, 4, 5, 6])
>>> _ = b.extend([1, 2, None, 4, 5, 6])
>>> a.selection_histogram(2, common_with=[b])
(2, 2)
>>> b.selection_histogram(2, common_with=[a])
(1, 2)
>>> rows = b.selection_histogram_csv(2, common_with=[a]).splitlines()
>>> rows[0]
'low,high,count'
>>> [int(row.split(",")[-1]) for row in rows[1:]]  # A lacuna não entra na contagem.
[1, 2]
>>> a.selection_stats(common_with=[b])
{'count': 4, 'min': 3.0, 'max': 6.0, 'mean': 4.5}
>>> b.selection_stats(common_with=[a], include_indices=True)["min_index"]
3
>>> b.selection_csv(common_with=[a]).splitlines()
['index,value', '2,', '3,4.0', '4,5.0', '5,6.0']
>>> from io import StringIO
>>> destino = StringIO()
>>> b.write_selection_csv(destino, common_with=[a], header=False)
>>> destino.getvalue().splitlines()
['2,', '3,4.0', '4,5.0', '5,6.0']
>>> tabela = StringIO()
>>> a.view.select(1, 5)
>>> LivePlot.write_table({"A": a, "B": b}, tabela, shared_view=True)
(2, 5)
>>> tabela.getvalue().splitlines()
['index,A,B', '2,3.0,', '3,4.0,4.0', '4,5.0,5.0']

```

Em `write_csv`, `write_table`, `write_replay_csv`, `write_replay_table` e
`write_table_gaps`, o destino deve aceitar texto. Se `write(texto)` retorna
`None`, o exportador presume que o destino aceitou todo o texto. Use essa
convenção apenas se o destino lançar uma exceção em caso de falha.
Se a contagem retornada diferir de `len(texto)`, a exportação para com
`OSError`. Descarte a saída parcial antes de tentar novamente.

Para exportar a seleção em fluxo, use `write_table` com um arquivo aberto
com `newline=""`. A tabela inclui apenas índices disponíveis em todas as
colunas escolhidas. Com `shared_view=True`, tanto `write_table` quanto
`table_csv` exigem que essas colunas usem a mesma vista. Uma divergência
gera `ValueError` antes do cabeçalho. Por padrão, vistas distintas são aceitas.

Para gravar uma sessão em um destino separado por canal sem materializar
uma string CSV completa, use `LivePlot.write_session([(plot, stream), ...])`.
Abra cada fluxo de texto com `newline=""`. O método escreve os registros
conforme lê as amostras e devolve o intervalo local `[start, stop)`. Com
`header=True`, cada canal recebe o cabeçalho `index,value`, inclusive quando
o intervalo está vazio. Para continuar no mesmo fluxo, passe o `stop`
anterior como `start` e use `header=False`; `require_start=True` valida que
o índice solicitado ainda está retido antes de escrever.

Em `selection_stats`, `common_with` limita o intervalo aos índices retidos
por todos os canais da mesma vista. Cada canal ignora suas próprias lacunas.
No exemplo, A conserva o valor 3 no índice 2, onde B tem uma lacuna.
Os índices dos extremos são absolutos e indicam a primeira ocorrência.

`selection_csv` devolve o CSV do canal na seleção visível. Os canais em
`common_with` precisam compartilhar a vista e apenas delimitam o intervalo.
As lacunas geram campos vazios. Sem índices comuns, sobra só o cabeçalho.
Para séries extensas, use `write_selection_csv` com um arquivo de texto
aberto com `newline=""`. Use `header=False` para omitir o cabeçalho.

### Origem do CSV após descarte e recorte

Em `table_csv` e `session_csv`, some `index_offset` ao índice local.
Se o índice local 0 correspondia ao externo 6 e os canais ainda têm
em comum o intervalo local [3, 7), use `index_offset=6`. O CSV começa
em 9, mesmo que os campos de todos os canais estejam vazios nessa linha.

Em `csv`, `session_csv` e `table_csv`, use `require_start=True` para
receber `StartUnavailableError` se a janela de algum canal selecionado
começar depois de `start`. A verificação usa índices locais antes de
aplicar `index_offset` ou `zero_based`. Por padrão, o recorte se ajusta
ao intervalo comum disponível.

Ao importar apenas [10, 13) desse CSV com `replay_table` em gráficos
vazios, a linha 10 passa a ocupar a posição local 0. Para manter os
índices externos na próxima exportação, use `index_offset=10`.
Se o recorte começar antes da primeira linha disponível, use o primeiro
índice externo retornado pelo iterador de reprodução.

### Reprodução sobre histórico existente

Para consultar apenas as linhas ainda no anel, guarde os lotes retornados
pela reprodução e use `canal.view.probe_original(indice, canal.retained_batches(lotes))`.
O recorte preserva as lacunas e os índices externos de cada trecho.
Um índice descartado deixa o cursor no lugar. Recalcule o recorte após
cada atualização e use lotes já materializados do mesmo canal.

Se dois canais compartilham a mesma reprodução e o mesmo cursor,
use `b.retained_batches(a.retained_batches(lotes))` para consultar
o histórico comum. Uma linha com leitura vazia continua acessível.

`a.replay_stats(lotes, 10, 22, common_with=[b], include_indices=True)`
mede o canal A nos índices originais de 10 a 21 ainda retidos por ambos.
Use lotes ordenados, sem sobreposição, da mesma reprodução sincronizada
e canais com a mesma vista. Lotes retidos sobrepostos ou fora de ordem
nos índices locais ou originais geram `ValueError`.
Omita `common_with` para medir apenas A.
O zoom e o cursor permanecem intactos. Perdas e leituras vazias de A
ficam fora de `count` e da média. Em empates, `min_index` e `max_index`
indicam a primeira ocorrência. Sem valores, a contagem é zero e as
demais medidas são `None`. Os índices são opcionais.

Para reler índices descontínuos, use `LivePlot.replay_table(canais, entrada,
allow_gaps=True)`. Cada salto inicia outro lote. Índices repetidos ou
decrescentes continuam inválidos. Por padrão a leitura exige continuidade.

Em arquivos divididos, passe `allow_gaps=True` tanto a
`validate_table_parts` quanto a `replay_table_parts`. Para obter uma perda
por vez, use `LivePlot.iter_table_gaps` com os mesmos argumentos da validação.

`LivePlot.write_table_gaps(destino, partes, nomes, **opções)` recebe as mesmas
opções e grava CSV em fluxo de texto aberto com `newline=""`. Cada linha
contém `start,stop,count`, com fim exclusivo. O retorno soma as amostras
perdidas. Em caso de erro, descarte a saída parcial.
Se write informar menos caracteres que o solicitado, a exportação
lança OSError e interrompe a leitura. Destinos que retornam None
continuam aceitos, sem verificação da quantidade escrita.
Cada par inclui o início e exclui o fim. Consuma o iterador até o fim para
detectar erros nas partes seguintes. A validação com `validate_table_parts` lista
as perdas internas e entre arquivos em intervalos [início, fim). Reabra
os fluxos após validar. A reprodução inicia um lote a cada salto e a
cada troca de arquivo, mesmo quando os índices são consecutivos.

`LivePlot.write_replay_table({"A": a, "B": b}, saida, lotes, 10, 22)`
grava a coluna `index` e os canais na ordem informada. Use canais da mesma
vista alimentados pelos mesmos lotes já consumidos de replay. Só entram
índices originais em [10, 22) ainda retidos por todos. Lacunas ficam vazias.
Para continuar, reutilize a lista de lotes e passe `header=False` com as
mesmas colunas. Vistas distintas e sobreposição de lotes retidos geram
`ValueError` antes da escrita.

Na reprodução esparsa, índices ausentes não geram linhas na reexportação.
Leia a coluna `index` diretamente com `int` para distinguir índices
consecutivos acima de `2**53`. O cursor usa a posição local do lote.

`a.write_replay_csv(saida, lotes, 10, 22, common_with=[b])` exporta
o mesmo intervalo para um fluxo de texto. Guarde os lotes em uma lista
se também for medir. O CSV preserva os índices originais, omite períodos
perdidos e deixa vazio o valor de A quando falta a leitura. Uma leitura
vazia de B ainda conta como índice retido. Use `header=False` para omitir
`index,value`. Antes de escrever, o método valida os lotes retidos e
guarda apenas as coordenadas dos lotes que intersectam o intervalo.

Para retomar após erro de leitura em `replay_table_parts`, guarde
o último lote recebido `(original, local, quantidade)`. Mantenha os
gráficos e reabra a parte corrigida desde o cabeçalho, seguida das
partes restantes. Passe `start=original + quantidade`. Se nenhum lote
foi recebido, reutilize o início solicitado. Se as linhas já aplicadas
mudaram, refaça a reprodução em gráficos vazios. Com `allow_gaps=True`,
após os índices 100 e 101, `start=102` pode retomar em 110 sem preencher
a lacuna. O índice local não serve como posição no arquivo.

Para dividir a reprodução de arquivos com índices 100, 101 e 110, use
`replay_table_parts` com `allow_gaps=True` e os mesmos gráficos nas duas
chamadas. Com `start=100, stop=105`, entram 100 e 101. Reabra os arquivos
e passe `start=105, stop=111` para acrescentar apenas 110. O limite
final é exclusivo. A lacuna não ocupa posições no gráfico.

Ao retomar, reúna os lotes das duas chamadas em ordem com `lotes.extend(...)`.
Se os canais A e B compartilham a vista e têm capacidades 8 e 4, gravar
100, 101, 102, 110 e 111 sobrescreve 100 apenas em B. Nesse caso,
`LivePlot.write_replay_table({"A": a, "B": b}, saida, lotes, 100, 112)`
exporta o histórico comum de 101, 102, 110 e 111. Células vazias continuam
na tabela. Para recuperar os dois blocos, volte ao início do fluxo com
`saida.seek(0)` e consuma `LivePlot.replay_table(novos, saida, allow_gaps=True)`,
onde `novos` associa os mesmos nomes a gráficos vazios.

Com `visible_only=True`, a exportação usa a vista compartilhada no momento
da escrita. Por exemplo, se A já descartou 80 e B ainda o conserva, o
histórico comum pode conter 81, 82, 90 e 91. Um zoom sobre as duas primeiras
amostras exporta 81 e 82. Após `a.view.pan(2)`, saem 90 e 91.
Use `a.view.follow()` para voltar ao histórico comum nesse exemplo.
Ao reimportar as quatro linhas com `allow_gaps=True`, os índices originais
permanecem mesmo se mudar o tamanho dos lotes. Para calcular estatísticas
conjuntas, crie o segundo gráfico com `view=primeiro.view`.

Com capacidade 4 nos dois gráficos reimportados, acrescente a linha 92
e depois as linhas 99 e 100. Restam 91, 92, 99 e 100. A vista usa a
posição na sequência recebida, contando também as amostras descartadas.
Assim, `primeiro.view.select(3, 7)` abrange essas quatro linhas.
Após `primeiro.view.zoom(2, center=3)`, a tabela visível contém 91 e 92.
Desloque com `primeiro.view.pan(2)` para ver 99 e 100. O salto entre
92 e 99 não cria linhas vazias. Em caso de empate, `include_indices=True`
identifica a primeira ocorrência de cada extremo no recorte consultado.

Para continuar a sessão, guarde os lotes gerados na leitura e acrescente
os do próximo CSV em ordem crescente. Neste exemplo, `continuacao` tem
o mesmo cabeçalho e traz os índices 112 e 113.

```python
saida.seek(0)
lotes_novos = list(LivePlot.replay_table(novos, saida, allow_gaps=True))
lotes_novos.extend(LivePlot.replay_table(novos, continuacao))
LivePlot.write_replay_table(novos, destino, lotes_novos, 100, 114)
```

Com capacidade 4 em ambos os gráficos, a exportação conserva 110 a 113.
Os índices 101 e 102 saíram do buffer mesmo que ainda constem nos lotes.

Se os lotes contêm 100 a 101 e 110 a 114, um canal com capacidade 4
conserva apenas 111 a 114. Ao exportar `[100, 114)`, a tabela omite
o primeiro lote inteiro, começa em 111 e termina em 113. Inverter a
ordem dos canais muda a ordem das colunas e preserva os mesmos índices.
Uma célula vazia ainda ocupa uma posição no histórico.

Use `check_history=True` em `replay_table`, `replay_table_parts` ou
`replay_session` para exigir contagens iguais antes de ler os fluxos.

Em `replay_table_parts`, cada parte fecha seu último lote mesmo que sobrem
vagas. Se a segunda parte falhar, guarde os lotes já entregues e reabra os
fluxos corrigidos. Use os mesmos gráficos e passe em `start` o primeiro
índice original ainda pendente. Se a primeira parte terminou em 41 e a
segunda começa em 50, use `start=50` e `allow_gaps=True`. Acrescente os
novos lotes aos anteriores para exportar as duas partes juntas.

Por padrão, `LivePlot.replay_session` exige índices consecutivos.
Com `allow_gaps=True`, todos os canais devem saltar para o mesmo índice.
Cada salto abre um lote sem inserir amostras. Por exemplo, os índices
5, 8 e 9 em gráficos vazios geram os lotes `(5, 0, 1)` e `(8, 1, 2)`
com o tamanho padrão. Um campo de valor vazio mantém a posição da amostra.

Em cada CSV de sessão, mantenha os índices consecutivos. Uma linha
`9,` representa uma leitura ausente e ocupa uma posição local. Para
retomar com `stop=9`, reabra os arquivos e use `start=9` no trecho
seguinte. A linha 9 entra apenas nesse segundo trecho.

Se um par de arquivos termina em 6 e o próximo começa em 12, processe
cada par em uma chamada separada. Os índices de 7 a 11 não ocupam
posições locais. Se a primeira leitura foi a de índice 6, a de índice
12 ficará na posição local 1.
Por padrão, a verificação ocorre ao aplicar cada lote, permitindo
reproduzir entradas vazias com contagens diferentes.

Mesmo com `check_history=True`, os canais são conferidos novamente depois
da leitura de cada lote. Se as contagens divergirem, o gerador termina com
`ValueError` e nenhum canal recebe o lote. Para retomar, alinhe as contagens,
reabra os arquivos desde o cabeçalho e crie outro gerador com `start` igual
ao primeiro índice de origem pendente. Se o último índice aplicado foi 6,
use `start=7`. O fluxo original já pode ter consumido as linhas rejeitadas.

As capacidades podem diferir. Cada lote informa o índice inicial no
arquivo, o índice inicial local e a quantidade de linhas.

Cada linha ocupa a próxima posição de cada canal, inclusive quando há
campos vazios. Os lotes informam os índices do arquivo. Por exemplo, se
ambos os canais já receberam três amostras, o índice 2 do arquivo entra
na posição 3 de cada canal.

```python
>>> from pymtiger import LivePlot
>>> from io import StringIO
>>> curto = LivePlot("A", "V", 0, 10, capacity=4)
>>> longo = LivePlot("B", "V", 0, 10, capacity=8, view=curto.view)
>>> for canal in (curto, longo):
...     canal.extend([7, 8, 9])
>>> canais = {"A": curto, "B": longo}
>>> arquivo = StringIO("index,A,B\n2,2,5\n3,,6\n4,4,\n")
>>> list(LivePlot.replay_table(canais, arquivo, 2))
[(2, 3, 2), (4, 5, 1)]

```

O canal curto conserva as posições 2 a 5 e o longo, 0 a 5. A exportação
com vista compartilhada inclui apenas as posições comuns à seleção e aos
dois históricos. A primeira linha ainda pertence ao histórico anterior.

```python
>>> curto.view.select(0, 6)
>>> LivePlot.table_csv(canais, shared_view=True).splitlines()
['index,A,B', '2,9.0,9.0', '3,2.0,5.0', '4,,6.0', '5,4.0,']

```

### Medição entre duas amostras

`view.measurement_csv(canais, inicio, fim)` calcula o valor final menos o
inicial por canal. Com `batches=`, use os índices originais do replay.
Se o estado de qualquer um dos dois extremos for diferente de `value`,
o campo `delta` fica vazio. Lacunas entre os extremos não impedem o
cálculo. Inverter a ordem dos índices inverte o sinal da diferença.
Quando a diferença ultrapassa a faixa de `float` e produziria infinito,
o CSV grava o inteiro exato. Leia o texto diretamente com `Decimal`
para preservar esses dígitos.

No replay em partes, `gap` indica uma lacuna na série, como um campo
vazio em uma linha importada. Um índice ausente dos lotes informados
aparece como `unavailable`. Se o lote inclui o índice, mas a amostra já
saiu do buffer do canal, o estado é `expired`.

Por exemplo, importe os índices 6 e 7 com colunas A e B. No arquivo
seguinte, inverta as colunas para B e A e importe as linhas `12,,4` e
`13,5,6`. Com capacidade 2 em A e 4 em B, a medição de 6 a 12 fica
sem delta nos dois canais. A perdeu a amostra 6 e B tem uma lacuna
em 12. O cursor em 13 mostra A = 6 e B = 5.

O cursor compartilhado usa o índice local da amostra. No exemplo acima,
com os canais inicialmente vazios, `view.cursor = 3` seleciona a quarta
linha importada. Mesmo após zoom e pan, `view.cursor_csv(canais)` mostra
3 e `view.cursor_csv(canais, batches=lotes)` mostra 13. Guarde os lotes
em uma lista para reutilizá-los nas medições. Os pares locais (1, 3) e
originais (7, 13) dão a mesma leitura com `view.measurement_readings`
quando se passa `batches=lotes` apenas na consulta pelos índices originais.

Ao receber novos dados, acrescente os lotes à lista para manter o mapeamento
do cursor. Por exemplo, se a posição local 5 corresponde à amostra 99,
`view.cursor_csv(canais, batches=lotes)` continua mostrando 99 mesmo
quando o buffer descarta essa amostra. O canal que a descartou informa
`expired` e deixa o valor em branco. `view.follow()` volta a acompanhar
os dados sem mover o cursor. Para consultar outra amostra, atribua a
posição local dela a `view.cursor`.

Cada gráfico
distribui os índices visíveis que ainda retém pela largura disponível.
Por exemplo, o índice 4 fica no centro da faixa de 3 a 5 e a dois terços
da faixa de 2 a 5. Com o pan para a faixa de 3 a 6, ambos o mostram a
um terço da largura. Se o índice 4 expirar em apenas um canal, o marcador
continua visível no outro enquanto estiver na faixa selecionada.

Após zoom e deslocamento, use `a.view.follow()` para voltar a acompanhar
os lotes recebidos. Com `visible_only=True`, a tabela inclui apenas índices
retidos em todos os canais. Ao acrescentar `14,7,8` na ordem A, B, a tabela
passa de 12–13 para 13–14. O CSV individual de B ainda inclui 12 com valor
vazio. Atualize também o limite exclusivo para 15 ao exportar o índice 14.

Se chegarem mais duas linhas, `15,3,9` e `16,1,` na ordem A, B, use 17
como limite exclusivo. A retém 15 e 16, enquanto B retém de 13 a 16.
Ao deslocar a vista para mostrar apenas 14, o CSV de B contém `14,8.0`
e a tabela compartilhada contém somente o cabeçalho. Em 16, a tabela
contém `16,1.0,` porque B ainda retém a amostra com valor ausente.

```python
>>> from csv import DictReader
>>> from decimal import Decimal
>>> from pymtiger.plot import LivePlot
>>> sinal = LivePlot("A", "V", -1, 1)
>>> _ = sinal.extend([-1e308, None, 1e308])
>>> def medir(fim):
...     texto = sinal.view.measurement_csv({"A": sinal}, 0, fim)
...     campo = next(DictReader(texto.splitlines()))["delta"]
...     return Decimal(campo) if campo else None
>>> medir(1) is None
True
>>> medir(2) == 2 * int(1e308)
True

```

## pymtiger.offline

- `load_mesh(path, trimesh)` — Importa geometria OBJ ou glTF 2 com transformações de cena aplicadas.
- `render(scene, mi, *, hdri=None, textures=None, radius=0.25, width=640, height=400, spp=32)` — Renderiza em RGB linear com luzes esféricas. Escolha a variante Mitsuba antes.
- `tween(start, end, fraction)` — Interpolação suave de vetores para posição, rotação, escala ou câmera.

## pymtiger.mobile.hardware

- `android_ble(address, service, characteristic, data=None, *, timeout_ms=10000) -> dict | None` — Lê uma característica GATT ou escreve até 20 bytes com confirmação.
- `android_bluetooth(address, read=0, *, data=b'', timeout_ms=10000, service='00001101-0000-1000-8000-00805f9b34fb') -> dict | None` — Envia bytes via RFCOMM e opcionalmente lê um bloco de até read bytes.
- `android_features() -> dict[str, bool] | None` — Retorna uma cópia das capacidades ou None sem uma ponte compatível.
- `android_gps_fix(timeout_ms=30000) -> dict | None` — Solicita uma nova posição GPS em primeiro plano.
- `android_last_gps() -> dict | None` — Consulta a última posição GPS conhecida, sem solicitar uma nova fixação.
- `android_paired_devices() -> dict | None` — Lista dispositivos Bluetooth pareados, incluindo BLE, sem iniciar busca.
- `android_result(ticket: str) -> dict | None` — Consulta uma operação. O primeiro resultado final consome o ticket.
- `android_sensor(name: str) -> dict | None` — Inicia ou consulta um sensor sem bloquear. Para após 5 s sem consultas.
- `android_usb_bulk(device_id, interface, endpoint, read=0, *, data=b'', timeout_ms=5000) -> dict | None` — Transfere um bloco USB bulk pelo índice de interface e endereço de endpoint.
- `android_usb_devices() -> dict | None` — Lista periféricos USB conectados e a permissão de acesso a cada um.

## pymtiger.business

- `SQLiteStore(path)` — Transações locais com SQLite.

## pymtiger.remote

- `RemoteSession(source: pymtiger.remote.session.FrameSource, backend: pymtiger.remote.session.InputBackend | None = None, *, clock=<built-in function monotonic>)` — Sessão de suporte sujeita à aprovação.
- `Synthetic(width=320, height=180)` — Fonte de quadros simulados.
