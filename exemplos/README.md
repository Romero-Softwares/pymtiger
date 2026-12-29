# Exemplos da PyMTiger

Execute os comandos na raiz do repositório, com o ambiente do projeto ativo.
O parâmetro `-m` permite carregar a biblioteca local e os módulos compartilhados.

| Categoria | Exemplo para começar |
| --- | --- |
| [Interface](interface/) | `python -m exemplos.interface.exemplo_janela` |
| [Personalização de campos e links](../docs/pymtiger.ui.md) | `python -m exemplos.interface.exemplo_personalizacao` ou acrescente `web` |
| [Assistência local experimental](../docs/pymtiger.remote.md) | `python -m exemplos.remote.assistencia` |
| [Gestão integrada de clientes, produção, estoque e pedidos](interface/exemplo_gestao.py) | `python -m exemplos.interface.exemplo_gestao` ou acrescente `--web` |
| [Cadastro SQLite no desktop e na web](interface/exemplo_chamados.py) | `python -m exemplos.interface.exemplo_chamados` ou acrescente `--web` |
| [Gráficos](graficos/) | `python -m exemplos.graficos.exemplo_bordas` |
| [Dados e sinais](dados/) | `python -m exemplos.dados.exemplo_analytics --svg` |
| [Automação](automacao/) | `python -m exemplos.automacao.exemplo_motor` |
| [Cenas e jogos](cenas/) | `python -m exemplos.cenas.exemplo_sinuca` |

O exemplo de coleta grava em `dados/coleta.sqlite3`. A galeria de bordas
e as prévias do painel ficam em `docs/galeria/`. Use `saidas/` para
capturas e arquivos locais que devem ficar fora do Git.
