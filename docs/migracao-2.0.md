# Plano local de compatibilidade e migração para 2.0

O pacote continua na linha 1.x. A conversão optativa permite levar tabelas
CSV de `LivePlot` e cenas JSON do Studio 3D aos esquemas experimentais
`pymtiger.table` e `pymtiger.project` versão 2 e voltar aos formatos 1.x.
O número do esquema é independente da versão instalada do pacote.
A atualização da biblioteca não converte arquivos.

## Compatibilidade durante a linha 1.x

- Trate os nomes em `pymtiger.__all__` e as assinaturas documentadas em
  `docs/api.md` como a API pública de 1.x.
- Preserve essas chamadas enquanto novas funcionalidades 1.x forem adicionadas.
- Exponha opções novas de forma optativa e mantenha dependências científicas
  como NumPy opcionais.
- Não serialize callbacks, sessões, janelas, handles de sistema operacional
  ou recursos de GPU como configuração do projeto.

## Fronteiras da arquitetura

Na leitura 1.x, `LivePlot.read_table` fazia a análise do CSV e a seleção
de canais. Agora há três responsabilidades separadas.

| Camada | Responsabilidade | Dependências |
| --- | --- | --- |
| `pymtiger.table_data` | Ler CSV por linha, validar canais e amostras e definir o modelo imutável `TableDocument` | Biblioteca padrão |
| `pymtiger.project_data` | Manter uma cópia validada da cena e listar suas referências diretas em `ProjectDocument` | `level.Item`, `level.ordered` e biblioteca padrão |
| `pymtiger.migration` | Converter os formatos, conferir recursos locais e criar o arquivo de destino | Modelos, `level.asset` e biblioteca padrão |
| `pymtiger.plot` | Selecionar e reordenar colunas, reproduzir lotes e exibir os dados | Leitor incremental de `table_data` e componentes gráficos |

O leitor valida a linha inteira antes da seleção de colunas. Uma leitura
normal pelo gráfico continua incremental. A migração materializa a tabela
inteira em memória para validá-la antes de escrever. Para capturas grandes,
reserve espaço para a tabela e sua representação em JSON.

O modelo declarativo da interface e dos dados deve permanecer utilizável sem
abrir janela. Renderizadores Web, Win32 e Wayland transformam esse modelo em
saídas e eventos da plataforma. Conectores de aquisição continuam separados do
desenho e passam amostras pelas APIs de fluxo já existentes.

A camada de migração deve converter dados de projeto antes de chamar
renderizadores, conectores ou hardware. Isso permite validar a conversão sem
permissão de janela ou equipamento.

## Contrato de migração

1. A versão do esquema deve aparecer explicitamente nos arquivos persistidos.
2. Uma migração deve ler o documento antigo e produzir um novo objeto sem
   modificar a entrada nem o arquivo de origem.
3. Rejeite versões desconhecidas, dados truncados e valores inválidos antes de
   abrir o destino para gravação.
4. Preserve índices de amostras, lacunas e valores numéricos IEEE 754 que o
   formato de origem representa.
5. Grave o resultado apenas depois que a conversão e a validação terminarem.

## Da tabela 1.x ao esquema 2

Use um CSV UTF-8 com cabeçalho `index` seguido de nomes de canais distintos
e não vazios, como o produzido por `LivePlot.table_csv`. O BOM inicial é
opcional. O JSON exige exatamente os quatro campos do exemplo.

```json
{"schema":"pymtiger.table","version":2,"channels":["A","B"],"rows":[[42,[1.5,null]],[45,[-0.0,2.0]]]}
```

Cada linha contém o índice inteiro não negativo e um valor por canal, na
ordem do cabeçalho. Índices crescem estritamente. O salto de 42 para 45
preserva a ausência das linhas 43 e 44. Já `null` indica uma célula vazia
na linha existente. As amostras usam ponto flutuante binário de 64 bits
finito. Ao ler o JSON em outro ambiente, use inteiros exatos nos índices,
inclusive acima de 2⁵³. Para reproduzir os saltos em 1.x, use `allow_gaps=True`.

```pycon
>>> from io import StringIO
>>> from pymtiger import LivePlot
>>> from pymtiger.migration import import_csv, dumps_table, loads_table, export_csv
>>> doc = import_csv(StringIO("index,A,B\n42,1.5,\n45,-0.0,2\n"))
>>> restored = loads_table(dumps_table(doc))
>>> csv = StringIO(export_csv(restored), newline="")
>>> list(LivePlot.read_table(csv, restored.channels, allow_gaps=True))
[(42, (1.5, None)), (45, (-0.0, 2.0))]

```

## Converter um arquivo, conferir e reverter

Guarde o CSV original. Escolha nomes novos para os dois destinos.

```python
from pathlib import Path
from pymtiger.migration import export_csv, loads_table, migrate_table

doc = migrate_table("captura.csv", "captura.v2.json")
verificado = loads_table(Path("captura.v2.json").read_text(encoding="utf-8"))
assert verificado == doc
with open("captura.restaurada.csv", "x", encoding="utf-8", newline="") as destino:
    destino.write(export_csv(verificado))
```

Se o destino existir, a criação exclusiva falha com `FileExistsError`.
Versão desconhecida, chaves repetidas, JSON incompleto, aspas não fechadas,
linhas de largura incorreta ou valores não finitos geram `ValueError`.
Um CSV encerrado entre linhas completas não informa se faltava outro lote.
Confira o último índice com a origem da captura. Se a escrita for interrompida,
descarte a cópia incompleta e continue com o original. A volta ao CSV conserva
os dados, mas pode mudar a notação decimal, o BOM e as quebras de linha.

## Da cena do Studio 1.x ao projeto 2

O JSON 1.x de `pymtiger.level.save` é uma lista de itens. O projeto 2
contém uma cena, em metros com Z para cima. Exige exatamente três campos.

```json
{"schema":"pymtiger.project","version":2,"scene":[]}
```

O campo `version` é um inteiro. Cada item de `scene` tem os campos abaixo.
Na importação 1.x, apenas `name` é obrigatório e os demais recebem os padrões
de `level.Item`. No projeto 2 todos são obrigatórios.

| Campos | Regra |
| --- | --- |
| `name`, `parent` | Nome único e não vazio. O pai é o nome de outro item ou `""` na raiz. Pais precedem filhos após a conversão. Ciclos e pais ausentes são inválidos. |
| `kind` | `box`, `sphere` e `player` ficam na raiz. Também há `group`, `npc`, `light` e `music`. |
| `position`, `rotation`, `size` | Três números finitos por vetor na ordem original. As dimensões são positivas. |
| `mass`, `friction`, `bounce`, `color` | Física com números finitos não negativos e cor em `#RRGGBB`. |
| `model`, `texture`, `sound`, `clip` | Caminhos relativos dos três arquivos e nomes de animação. Texto vazio indica ausência. |

### Conferir a estrutura em memória

`import_scene` e `loads_project` validam texto JSON sem abrir os recursos.
`ProjectDocument.items` entrega cópias para edição em `level.SceneDocument`.
O histórico de desfazer pertence ao editor. A lista `resources` é derivada
das referências diretas, sem repetições.

```pycon
>>> from pymtiger.migration import import_scene, dumps_project, loads_project, export_scene
>>> cena = '[{"name":"Guia","kind":"npc","parent":"Salão","model":"guia.glb","clip":"Andar"},{"name":"Salão","kind":"group"}]'
>>> projeto = loads_project(dumps_project(import_scene(cena)))
>>> [(item.name, item.parent) for item in projeto.items]
[('Salão', ''), ('Guia', 'Salão')]
>>> projeto.resources
('guia.glb',)
>>> import_scene(export_scene(projeto)) == projeto
True

```

### Migrar arquivos e voltar ao Studio 1.x

Guarde a cena original e seus recursos juntos. Use nomes novos na mesma
pasta para manter a base dos caminhos relativos. O Studio 1.x abre a
lista restaurada. A comparação abaixo verifica todos os campos dos itens.

```python
from pymtiger.level import read
from pymtiger.migration import migrate_scene, restore_scene

projeto = migrate_scene("cena.json", "projeto.v2.json")
restaurado = restore_scene("projeto.v2.json", "cena.restaurada.json")
assert restaurado == projeto
assert read("cena.restaurada.json") == read("cena.json")
```

Nos dois sentidos, a conversão de arquivos confere os recursos antes de
criar o destino. Referências diretas não admitem caminhos absolutos, URLs
ou segmentos `..`. Em arquivos `.gltf`, as URIs externas de `buffers` e
`images` são decodificadas em relação à pasta do modelo e devem permanecer
dentro da pasta da cena. Dados `data:` ficam no modelo. Os arquivos externos
permanecem no lugar. A verificação cobre referências e existência, sem
decodificar áudio, texturas, animações ou conteúdo binário de GLB.

Versões desconhecidas, campos extras ou repetidos, hierarquia inválida e
recursos ausentes geram `ValueError`. Um destino existente gera
`FileExistsError`. A volta preserva os valores e vínculos, podendo mudar
a ordem dos itens, preencher padrões e alterar a formatação do JSON.
Layouts, arquivos SQLite e CSV de telemetria com carimbo de tempo continuam
nos formatos atuais.
