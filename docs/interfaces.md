# Interfaces desktop e web

[Todos os guias](index.md) · Execute os exemplos na raiz do repositório.

[Personalizar um campo de preço, a seleção de texto e um link de ajuda](pymtiger.ui.md)

## Tela cheia e desenho personalizado no Windows

Em uma subclasse de `pymtiger.native_ui.Window`, chame `self.fullscreen()`
com a janela Win32 aberta para alternar a tela cheia no monitor atual.
Esc restaura a posição, o tamanho, as bordas e o estado de sobreposição.
Se sobrescrever `key`, encaminhe Esc para `super().key(name, shift)`.

Os controles continuam disponíveis em tela cheia por padrão. Para substituir
a página inteira por um desenho, use `clear_frame()` em cada atualização.
Esse método também remove as áreas de clique e cancela foco e arrastes.
Limpar apenas `frame.commands` deixa os controles invisíveis ativos.

```python
def refresh(self, *, reuse=False):
    super().refresh(reuse=reuse)
    if self.full:
        self.clear_frame()
        self.frame.rect(0, 0, self.width, self.height, "#101820")
        self.frame.text(16, 24, "Esc para voltar", "#ffffff", 14)
```

## Versão 3.1.1

Instale com `python -m pip install pymtiger==3.1.1`. Crie um painel com
`python -m pymtiger new oficina`. Entre na pasta e execute `python app.py`.
Abra `editor.html` para compor o painel, salve `painel.json` ao lado do app e reinicie.
O segundo modelo está em `python -m pymtiger new cena --template 3d`.

Consulte o [guia de migração e integrações](https://github.com/Romero-Softwares/pymtiger/blob/v3.1.1/docs/v1.md)
e a [referência de API](https://github.com/Romero-Softwares/pymtiger/blob/v3.1.1/docs/api.md)
para coleta, alertas, relatórios, análise, extensões e renderização física opcional.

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

![Janela da Oficina com 60% da carga simulada](https://raw.githubusercontent.com/Romero-Softwares/pymtiger/v3.1.1/docs/janela.png)

O [exemplo completo](https://github.com/Romero-Softwares/pymtiger/blob/v3.1.1/exemplos/interface/exemplo_janela.py) usa os componentes de `pymtiger.ui`.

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

Execute `python -m exemplos.interface.exemplo_fontes` para explorar títulos com profundidade e
`python -m exemplos.interface.exemplo_janela` para experimentar barras personalizadas e indicadores de progresso.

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
Se o Windows estiver com as animações desativadas, a troca será imediata.
Para animar apenas esta janela, execute `python -m exemplos.interface.exemplo_slides --animate`
ou use `slides.show_pc(force_motion=True)`. A opção `reduced_motion=True`
da apresentação continua tendo prioridade.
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
