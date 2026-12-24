# Retomada local do PyMTiger

Configure a tarefa do Windows `PyMTiger-Roteiro` com o programa
`.venv\Scripts\pythonw.exe`, argumentos `-X utf8 -m tools.roteiro_local`
e a raiz do projeto como diretório inicial. Use caminhos completos no
agendador. Atualize também tarefas existentes. Para selecionar o executável
do Codex manualmente, defina `CODEX_EXE` com o caminho de `codex.exe`.
A tarefa pode rodar de hora em hora enquanto o usuário estiver conectado. Ela usa o Codex
do aplicativo instalado pelo Windows, com a autenticação do próprio usuário.
O computador precisa estar ligado e ter conexão. A tarefa aceita início
atrasado e ignora disparos durante uma execução. O limite de duração
da tarefa está desativado (PT0S). O disparo horário serve para recuperar
uma execução encerrada.

## Validar e concluir o ciclo 1.7 a 3.0

Na raiz do projeto, execute a auditoria isolada pelo PowerShell.

```powershell
& ..\..\Merotec_IDE\venv\Scripts\python.exe ..\..\Merotec_IDE\modules\project_test_runner.py --workspace . --timeout 120 -- .\.venv\Scripts\python.exe -m tools.validar_roteiro
```

O comando cria `.test-env/roteiro/aceites.json` se necessário e grava a
contagem, os motivos dos testes ignorados e o resultado da auditoria em
`.test-env/roteiro/validacao.json`. Código 1 indica bloqueio ou erro.
Em cada item aprovado, defina `aprovado` como `true` e preencha `registro`
com uma linha sobre o resultado observado ou a referência do ensaio.
Essa linha será copiada para o roteiro. Omita dados confidenciais.

- **Wayland** — use `python3 -m tools.validar_wayland` em sessão com AT-SPI
  e wl-clipboard. O recorte substitui a área de transferência. Confira
  Ctrl+A, Ctrl+X, Tab, Ctrl+V e Shift+Tab até a confirmação final.
- **Narrador** — confira o foco e ouça os anúncios ao avançar até a última
  página, voltar e alternar entre português e inglês.
- **Bancada virtual da B01** — registre o resultado dos testes de malha
  fechada, sequências de eventos e expiração em `tests/test_b01_virtual.py`.
  O aceite da biblioteca abrange a saída lógica, o bloqueio por falha
  e o rearme manual com leitura válida.

Acrescente `--concluir` ao final do comando para repetir a suíte e marcar
as caixas juntas. O validador exige pelo menos 550 aprovações, nenhuma
falha, aprovação dos três cenários da B01 e registros correspondentes aos
critérios das questões abertas. O teste não aciona equipamentos. A fonte do
estado atual é o Markdown. A fila e a pausa do agendador ficam preservadas.

## Uma passagem pelo roteiro

O módulo `tools.roteiro_local` mantém a trava `run.lock` e chama `tools/roteiro_ciclo.py`
com o Python da `.venv`. No primeiro disparo, o executor registra em
`.test-env/roteiro/ciclo.json` as caixas abertas da seção “Execução
contínua 1.7 a 3.0”, na ordem do arquivo. Cada questão tem uma chave
estável, como `<!-- roteiro:1.7-wayland -->`. Preserve a chave ao editar
o texto ou marcar a caixa. A opção `adiar`, usada em
`<!-- roteiro:1.7-zoom-cpu adiar -->`, exclui a questão da passagem e
mantém sua caixa aberta. A fila de 22/12 começa por Linux e Wayland.

Cada chamada recebe uma questão e dura até 15 minutos. O executor salva
o número da tentativa antes da chamada. Uma interrupção, uma nova anotação
ou o reinício do computador preservam a contagem. Há até três tentativas
por questão, incluindo erros e chamadas interrompidas.

- Uma caixa marcada como concluída libera a próxima questão.
- A resposta final com `BLOQUEADA` na última linha também libera a próxima
  questão e preserva a caixa aberta.
- Uma caixa ainda aberta após a terceira tentativa fica como `esgotada`.
  Uma chave removida fica como `ausente`. Ambas ficam fora das próximas
  chamadas deste ciclo.
- Em caso de erro do CLI, a espera antes da segunda e da terceira chamada
  é de 30 e 60 segundos. Se o CLI indicar falta de cota, a execução termina
  e o próximo disparo horário retoma a fila salva.

O estado do trabalho fica em `ROTEIRO.md` e nas alterações locais.
Em `.test-env/roteiro/`, `acesso.txt` registra a questão e a tentativa,
os arquivos de extensão log guardam a execução e os arquivos txt com
data e hora guardam a resposta final. Consulte o horário de cada registro.
Os logs podem conter trechos do projeto e devem permanecer locais.

Para consultar, suspender ou reativar a tarefa no PowerShell, use
respectivamente os comandos abaixo. Desabilitar impede novos disparos.
Para encerrar o ciclo ativo ao fim da rodada, crie um arquivo vazio
`.test-env/roteiro/pausa`. Para retomar, remova o arquivo e inicie a tarefa.

```powershell
Get-ScheduledTaskInfo -TaskName PyMTiger-Roteiro
Disable-ScheduledTask -TaskName PyMTiger-Roteiro
Enable-ScheduledTask -TaskName PyMTiger-Roteiro
```

Ao terminar a fila, o executor grava o resultado em `pausa` e no log
final. Remover apenas `pausa` preserva as contagens e o fim do ciclo.
Para iniciar outra passagem deliberadamente, com o executor parado,
arquive `ciclo.json`, revise as marcações `adiar` e retome pelo terminal.
O registro da tarefa pertence a este computador.

## Acompanhar no terminal da IDE

Para reconectar o terminal a uma execução existente, use na raiz do projeto

```text
python -m tools.roteiro_terminal --somente-monitor
```

O monitor mostra as últimas 40 linhas e acompanha novas linhas e rodadas
a cada meio segundo. Ele preserva o marcador `pausa` e, se o executor
estiver parado, aguarda novos logs. Ctrl+C fecha apenas o monitor.
Para uma consulta única, use `--uma-vez` no lugar de `--somente-monitor`.

Sem essas opções, o comando remove o marcador `pausa` e inicia
`tools.roteiro_local` em segundo plano se não houver um executor ativo.
