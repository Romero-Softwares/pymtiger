# Correções do reteste 3.5.4

Fonte local: `docs/PyMTiger-3.5.4-reteste.txt`. O arquivo 3.5.3 disponível
é o relatório inicial. O reteste registra 16 erros no Python 3.12.16 e
uma exceção intermitente durante a medição no 3.13.5.

1. Preservar a preferência pelo provedor de ssl e pela biblioteca carregada.
   No Linux com símbolos ocultos, tentar a mesma ABI em diretórios do
   sistema. Testar emissão real sem depender de pré-carga e falha explícita
   quando o provedor não está disponível.
2. Encerrar a medição entre trocas completas. Propagar erros das threads
   antes de exibir métricas. Preservar a validação do cabeçalho e o cálculo
   por quadros recebidos. A causa do evento isolado permanece incerta.
3. Executar `python -S -m unittest discover -s tests -p "test_remote*.py"`
   e `python -S -m exemplos.remote.medir` em Windows e Linux.
   Conferir o wheel local sem dependências e registrar os limites da reprodução.

## Resultados locais

| Ambiente | Passaram | Ignorados | Ciclos TLS | FPS médio | P95 até o primeiro quadro |
| --- | ---: | ---: | ---: | ---: | ---: |
| Windows, Python 3.13.15 | 92 | 17 | 20 | 16,13 | 57,5 ms |
| Ubuntu 24.04 no WSL, Python 3.12.3 | 75 | 34 | 20 | 19,25 | 54,5 ms |

Nenhuma falha na suíte Remote e nenhuma thread residual nas duas medições
com quadros sintéticos locais. No Ubuntu, o teste de regressão simulou
símbolos ocultos e falha de RTLD_NOLOAD. A abertura pelo caminho absoluto,
a emissão e a sessão TLS foram reais. A compilação 3.12.16 do relatório
não foi reproduzida. O erro intermitente de cabeçalho não apareceu nas
medições. Um teste injetou ValueError na thread do host e confirmou que
a medição propaga o erro.

O wheel de teste manteve a versão local 3.5.4. O ZIP passou na verificação
de integridade, os 119 módulos conferiram com os fontes e os metadados
não declararam dependências externas. Nenhuma publicação foi realizada.
