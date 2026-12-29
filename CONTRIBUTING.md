# Como contribuir

Descreva o comportamento esperado, inclua um exemplo reproduzível e acrescente um teste para a mudança. Para alterações de interface, indique o sistema operacional e o modo usado (desktop ou web). Use dados simulados nas capturas.

Na raiz do repositório, execute `python -m unittest discover -s tests`. Para conferir a distribuição, use `python -S backend.py`.

## Licença das contribuições

O projeto usa a [Apache License 2.0](LICENSE). Consulte a seção 5 antes de enviar uma contribuição. Envie apenas material que você tenha autorização para compartilhar. O projeto não exige CLA separado nem solicita cessão de direitos autorais. Qualquer proposta futura de licenciamento duplo ou de CLA deverá passar por revisão jurídica e ser apresentada aos colaboradores para avaliação.

## Preparação de uma release

Mova as notas de **Em desenvolvimento** para uma seção `## vX.Y.Z` no CHANGELOG.md, com a versão do pyproject.toml. Use links absolutos nas notas. Inclua uma demonstração quando a mudança for visual.

Ao enviar a nova tag, o workflow de rascunho confere a versão e extrai as notas. Revise o rascunho, as demonstrações e os resultados da CI antes de publicar no GitHub. A publicação de uma versão estável no GitHub inicia o envio ao PyPI após a aprovação dos testes e da distribuição.

## Documentar um módulo novo

Crie um guia em `docs/` com o nome completo do módulo e a extensão `.md`, como [pymtiger.ui](docs/pymtiger.ui.md). Ao gerar o portal, o catálogo associa o arquivo ao módulo pelo nome e inclui seu texto na busca.

Abra com a tarefa que o leitor pode realizar. Inclua um exemplo Python independente, o resultado que ele pode conferir, os comandos de demonstração na raiz do repositório e os requisitos e limites por plataforma. Execute o exemplo antes de publicar.

O portal exibe títulos de nível 1 e 2, parágrafos simples e blocos de código delimitados por três crases. Separe os parágrafos e títulos com linhas em branco. Adicione o guia ao [índice](docs/index.md) e a demonstração ao [catálogo de exemplos](exemplos/README.md).

## Qualidade e compatibilidade

- A matriz de CI cobre Windows e Linux com Python 3.10 e 3.13. O suporte a Wayland direto depende dos protocolos disponíveis no compositor. A matriz não garante compatibilidade com todos os drivers, monitores ou leitores de tela. macOS não faz parte da matriz.
- O teste de cobertura usa coverage apenas em desenvolvimento. O limite de 85% vale para core, drawing, analytics, dashboard, widgets, telemetry, repaint e svg em conjunto. O relatório geral inclui também os demais módulos.
- Use `python -m tools.carga_telemetria --segundos 3600 --instrumentos 12 --json carga.json`. Compare p95 e p99 de lotes, custo médio de SVG e crescimento em bytes com a mesma máquina e configuração. O crescimento mede alocações Python entre o fim do aquecimento (até 60 segundos) e o fim da carga. Não mede a memória total do processo. Os limites opcionais são `--max-p95` em ms e `--max-crescimento` em bytes. A execução manual na CI usa 8 MiB como limite inicial de crescimento e guarda o JSON.
- Para consultar assinaturas e documentação local, execute `python -m pydoc pymtiger.analytics`, `python -m pydoc pymtiger.widgets` ou `python -m pydoc pymtiger`.
- Antes de remover uma API pública, o projeto documenta a alternativa e emite `DeprecationWarning` por pelo menos uma versão intermediária. Correções urgentes de segurança podem antecipar mudanças, com justificativa nas notas de versão.
