# Descoberta espontânea da PyMTiger em 31/12/2026

Referência local e [main no GitHub](https://github.com/Romero-Softwares/pymtiger/commit/94de99a492480f87428f2b99ae93eb1b0159e1b0) em `94de99a492480f87428f2b99ae93eb1b0159e1b0`, confirmada pela API pública após falha de credenciais Schannel no Git. [PyPI 3.6.1](https://pypi.org/project/pymtiger/3.6.1/). O roteiro disponível é PyMTiger-Descoberta-IA-Fase-2.md. O status inicial já incluía alterações de biblioteca, exemplos, empacotamento e servidor, exclusões em AppTestPyMtiger e arquivos locais de descoberta, skill e MCP. Nenhum patch antigo foi reaplicado.

## Medição antes de divulgar

[CSV da rodada](avaliacao-descoberta.csv) e [50 resultados ordenados](top5.csv). Dez consultas independentes na ferramenta web.search, na grafia original, sem termo de marca. Presença nos cinco primeiros resultados em **0/10 (0%)**. F01 a F10 tiveram 0/1 cada. Nenhum anúncio identificado como tal pela ferramenta. A classificação de atendimento considera o que o trecho recuperado demonstra. Parcial indica cobertura de parte do fluxo. Os produtos de terceiros não foram executados. Ordem do provedor, localização e personalização podem variar.

Assistentes sem integração, menções e recomendações justificadas pendentes, zero sessões elegíveis. As linhas vazias de assistentes são reservas. A sessão atual conhece o projeto e não serve de controle. Nenhuma estimativa de crescimento.

Após publicar e depois de 30 dias, acrescente rodadas distintas mantendo consulta, idioma, buscador, configuração e ordem de coleta. Registre cinco URLs separadas por | e a primeira posição de 1 a 5, vazia para ausência. Se a busca falhar, deixe as URLs vazias. Use uma sessão nova por pergunta sem contexto, integrações ou memória. Informe data, modelo, busca ativa e evidência anonimizada. Marque 1 ou 0 para cada indicador observado, deixando pendências em branco. Uma recomendação exige explicar a adequação à tarefa. Rode `python -S review/discovery/phase2_metrics.py`. Nenhum agendamento criado.

## Portal em produção

Repetir com `python -X utf8 -S review/discovery/probe_phase2.py`. GET anônimo identificado como PyMTiger-Portal-Validation/1.0. URLs finais no domínio https://merotec.online, sem redirecionamento observado.

| Caminho | HTTP | Tipo | Conteúdo |
|---|---|---|---|
| /robots.txt | 200 | text/plain | Permissão geral e bloqueio explícito de GPTBot |
| /pymtiger/ | 200 | text/html | Título e navegação estática para três guias |
| /pymtiger/llms.txt | 200 | text/plain | PyMTiger 3.6.1, 15/15 destinos HTTP 200 |
| /pymtiger/sitemap.xml | 200 | text/xml | Raiz e três guias |
| /pymtiger/inspecao-sinais.html | 200 | text/html | Guia PT, código e link EN |
| /pymtiger/motor-overload.html | 200 | text/html | Guia EN, código e link PT |
| /pymtiger/tasks.html | 200 | text/html | Tarefas bilíngues e exemplos |

As quatro páginas possuem URL canônica e texto inicial legível sem JavaScript. A interação com gráficos exige JavaScript. O índice coincide com a cópia de implantação. O mesmo GET de llms.txt com urllib padrão retornou 403 text/plain, código 1010 em duas verificações. O arquivo existe. Consultar os eventos de segurança da CDN para esse caminho e comparar os dois clientes antes de mudar qualquer regra. Sem logs administrativos não é possível confirmar qual regra atuou ou se um rastreador real é afetado. OAI-SearchBot segue a regra geral no arquivo observado. [Busca e treinamento são independentes](https://developers.openai.com/api/docs/bots). Nenhuma proteção alterada.

## Consultas dirigidas

[Context7](https://context7.com/romero-softwares/pymtiger), ID /romero-softwares/pymtiger, Latest, fontes em main, última execução 2026-12-31T23:54:02.426Z, 2.164 trechos e benchmark público 83,27. Sem confirmação de consulta por tag. Não comparar diretamente com o indicador anterior do painel administrativo. A API de tópicos devolveu HTTP 200 nas três perguntas completas do script, com limite de 1.600 tokens.

- Motor. docs/inspecao-sinais.md e docs/api.md. Recuperou o bloco 3.6.1 com disparo em 10 A e alívio no índice 3. O exemplo local correspondente produziu 500,0 ms.
- HTML. docs/inspecao-sinais.md trouxe três canais com None e um fragmento com detalhes. Faltou a solução direta de dois canais. docs/tasks.md passou localmente com [1, None, 2] no segundo sinal.
- Android. docs/roteiro-mobile.md, atualizacao-android.md e perfil-android.md. Recuperou JDK 21, doctor e comandos APK/AAB. A resposta não explicitou Gradle 8.7 nem NDK. Conferir também SDK e host do checkout. Sem build Android nesta rodada.

Imports da raiz conferidos no pacote instalado. Assinaturas observadas em 3.6.1, `ScopeTrigger(level, *, before, after, edge='rising', hysteresis=0)` e `scope_html(*plots, rate=None, tooltip=None, markers=(), bounds=None, details=None)`. Só os blocos locais revisados foram executados. Após integrar os guias, atualizar a entrada existente pelo [painel de mantenedores](https://context7.com/docs/library-owners) e repetir o script.

A skill existente orientou a conferência de formulário e captura. O teste Tkinter verifica isolamento de imports e a descrição de escopo. A seleção automática em um agente neutro permanece pendente. O cliente MCP opcional passou por stdio nas seis ferramentas, incluindo assinatura inexistente, versão inválida e rejeição de caminho. Esses resultados medem funcionamento dirigido. Ganho incremental sem controle pareado permanece desconhecido.

## Entrega e testes

Alterações em docs/motor-overload.md, docs/inspecao-sinais.md, docs/tasks.md, docs/english.md, docs/index.md, tools/discovery.py e tests/test_discovery_tasks.py. Evidências nesta pasta, scripts de medição e [publicação técnica PT/EN](publicacao-fase-2.md). Os arquivos locais preexistentes sem rastreamento precisam entrar na revisão antes da integração. Não incluir credenciais, logs, artefatos de build ou alterações alheias.

Windows, Python 3.13, executor isolado da IDE. Logs em build/discovery/phase2-*.log.

| Verificação | Resultado |
|---|---|
| python -m unittest discover -s tests -v | 1.458 executados, 1.388 aprovados, 70 ignorados, 217,221 s |
| python -S -m unittest discover -s tests -p "test_remote*.py" | 103 aprovados, 18 ignorados |
| python -m unittest discover -s tests -p "test_discovery*.py" -v | 11/11 após as últimas mudanças, incluindo test_discovery_docs.py |
| integrations/mcp/check.py no ambiente MCP | MCP stdio OK |
| git diff --check | Código 0 com avisos de acesso em AppTestPyMtiger e finais de linha. Escopo dos cinco guias sem erros |

A suíte completa começou antes da inclusão dos novos testes. Não somar as rodadas. Para repor o cache, use `python -m pip download --only-binary=:all: --no-deps --dest build/discovery/published pymtiger==3.6.1`. A suíte dispensa internet e sinaliza ausência do cache. O teste valida SHA-256 do PyPI, CRC, metadados sem Requires-Dist e inventário, extrai o wheel puro em site-packages temporário e executa oito blocos com -I -S, verificando a origem do import. Dois blocos são o mesmo motor em idiomas diferentes. Modbus roda no checkout. Por política da IDE, temporários ficam fisicamente no workspace com a raiz excluída do caminho de importação.

`python -S portal/gerar.py --server server` gerou 121 módulos em dist/portal/server. O portal atual ainda contém os títulos anteriores. Integrar as fontes revisadas no GitHub, publicar os arquivos estáticos gerados no destino público autorizado e conferir novamente os títulos, alternância de idioma e índices. Sem push, implantação, publicação do artigo ou nova indexação nesta execução.
