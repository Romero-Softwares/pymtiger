# PyMTiger Mobile

## Android com SDK

O wheel e o pacote de fontes da biblioteca não incluem o JDK, Gradle,
fontes Java, código C ou binários da ponte. Para compilar, use o JDK 21,
Gradle 8.7, SDK e NDK instalados no computador. O APK continua contendo
CPython e a ponte compilada do projeto Android.

Para usar a biblioteca instalada em outro projeto, abra o PowerShell na
raiz do repositório completo e configure a sessão com
`$env:PYMTIGER_ANDROID_HOST = (Resolve-Path exemplos/mobile/android).Path`.
Na pasta do aplicativo, execute `python -m pymtiger build apk --app leitura`
se o arquivo de entrada for `leitura.py`. Use uma cópia confiável do projeto
Android da mesma revisão da biblioteca. O Gradle executa nessa pasta e
grava a saída em `build/app` dentro dela. Sem a variável, o comando procura
`exemplos/mobile/android` na pasta atual.

Para gerar o APK, use `python -m pymtiger build apk --app exemplos.mobile.leitura`
com o SDK, NDK e Gradle configurados. O Gradle empacota `tiger_bridge.py`
como fonte Python. A função `connect` recebe o transporte e cria uma sessão
para despachar chamadas e gerenciar referências sem importar `_tiger`.
O transporte do APK continua em C/JNI e Java. O SDK não inicia arquivos
Python diretamente.

## Aplicativo portátil opcional em Python puro

Na raiz do projeto, gere e execute o exemplo com Python 3.10 ou superior.

```sh
python -m pymtiger build pyz --app exemplos.mobile.leitura
python build/portable/exemplos.mobile.leitura.pyz
```

O arquivo inclui a PyMTiger, seus ícones e o módulo indicado. Pode ser copiado
sozinho. Abra no navegador do mesmo dispositivo o endereço exibido no terminal.
O servidor escuta apenas em 127.0.0.1, usa uma porta livre e gera um endereço
privado a cada execução. Mantenha o processo ativo e encerre com Ctrl+C.
O exemplo guarda a lista na sessão. Para persistência, defina
`create_app(data_dir)` em vez de `app` e grave os dados nesse diretório.
Use `--data pasta` ao executar o arquivo para escolher o destino.

Para criar outro aplicativo, use um módulo único com `app` ou
`create_app(data_dir)` que devolva um App com suporte a WSGI. Coloque chamadas
de execução direta sob `if __name__ == "__main__":`. Módulos auxiliares,
arquivos do usuário e pacotes externos não são coletados. O código-fonte
fica legível dentro do arquivo. Mantenha credenciais fora dele.

No Android, este modo experimental exige um ambiente Python com biblioteca
padrão compatível, suporte a sockets locais e navegador. Funciona sem internet
para apps locais. O PYZ não instala um APK nem fornece acesso à ponte nativa
de câmera e sensores. A [documentação do CPython](https://docs.python.org/3/using/android.html)
explica por que um app Android autônomo precisa incorporar o interpretador.

## Projeto Android nativo

Crie interfaces sensíveis ao toque em Python e gere APK e AAB com o projeto Android. Para experimentar um aplicativo de coleta de dados com SQLite e exportação CSV, veja o [Tiger Campo](../exemplos/mobile/android/CAMPO.md).

## Validação Android

Use um emulador de testes Android 14 x86_64 com ADB no PATH. O script instala
os dois exemplos e a instrumentação, reinicia a demonstração e grava uma
ficha de teste no Tiger Campo. Troque o serial pelo indicado por `adb devices`.

```powershell
gradle -p exemplos/mobile/android assembleDebug assembleDebugAndroidTest
gradle -p exemplos/mobile/android assembleDebug assembleDebugAndroidTest -Pcampo
python tools/validar_android.py --serial emulator-5560
```

### Estabilidade da ponte JNI

Use as variantes com sufixo `.stability` para manter a ficha de teste e
as permissões separadas dos aplicativos normais. Execute na raiz do projeto.

```powershell
gradle -p exemplos/mobile/android -PtigerStability assembleDebug assembleDebugAndroidTest
gradle -p exemplos/mobile/android -PtigerStability -Pcampo assembleDebug assembleDebugAndroidTest
python tools/estabilidade_android.py --serial emulator-5560 --cameras 5
```

O executor instala os dois aplicativos e seus APKs de instrumentação.
Com `--cameras`, concede a permissão de câmera ao painel de teste e verifica
abertura, pausa, retomada e fechamento da sessão. A pausa e a retomada
são chamadas da instrumentação. Sem a opção, pula a câmera. Para comparar
aparelhos de teste, repita com cada serial mostrado por `adb devices`.

Cada aplicativo executa quatro threads, com 400 ciclos por lote, um lote
de aquecimento e, por padrão, cinco de medição. Os testes provocam erros Python e Java,
reutilizam o transporte após os erros e verificam referências expiradas.
O teste também exige que a tabela Python fique vazia ao fechar a atividade.

Para prolongar a execução no mesmo processo de cada aplicativo, use
`--batches` com 5 a 500 lotes de medição. Recompile os APKs de instrumentação
antes de usar a opção. O exemplo abaixo executa 24.800 ciclos no total,
incluindo os dois lotes de aquecimento.

```powershell
python tools/estabilidade_android.py --serial emulator-5560 --batches 30 --cameras 5
```

Os relatórios em `build/estabilidade/` registram fabricante, modelo, API,
ABI, duração em milissegundos, coletas, heap Java e memória nativa em bytes.
O executor sinaliza falta de coleta entre lotes e crescimento estritamente
contínuo acima de 1 MiB acumulado após o aquecimento. A partir de 15 lotes
de medição, também divide as amostras em cinco intervalos consecutivos
e aplica a mesma regra às medianas. Assim, pequenas quedas isoladas não
ocultam uma tendência de alta. Esses alertas são heurísticos.
A contagem mede objetos na tabela Python da ponte. Referências
globais da JVM, vazamentos lentos e uso prolongado requerem análise adicional.

O fluxo `.github/workflows/android.yml` usa cache Gradle vazio, compila
para ARM64 e x86-64 e agenda 15 lotes por aplicativo nas APIs 29 e 34 em x86-64.
O campo `device` de cada JSON inclui a versão do Android e o tamanho da página
em bytes (`page_size`). Para exigir uma configuração específica antes da
instalação, use, por exemplo, em um emulador da API 37 com páginas de 16 KiB:

```sh
python tools/estabilidade_android.py --serial emulator-5572 --expect-api 37 --expect-page-size 16384 --batches 15 --cameras 3
```

Na validação local do Android 17 (API 37, x86_64, páginas de 16 KiB),
o painel e o Tiger Campo passaram com 15 lotes de medição e um de
aquecimento por aplicativo. Os 12.800 ciclos da ponte terminaram sem
referências pendentes. O painel completou três ciclos de câmera emulada.

Para reproduzir a rodada, confira se o arquivo `.ini` do AVD aponta para
`target=android-37.0`. As ferramentas de linha de comando 19.0 geraram
`target=android-0` neste ambiente. A rodada aprovada usou a imagem
`google_apis_ps16k`, 4 GiB de RAM, partição de dados de 6 GiB e
`-gpu swiftshader_indirect -feature -Vulkan`. Antes de iniciar, aguarde
a estabilização do sistema e confira o foco com `adb -s emulator-5572 shell
dumpsys window`. Avisos de aplicativos do sistema sem resposta impediram
o painel de receber foco em uma tentativa anterior.

O resultado em emuladores cobre somente os ambientes executados.

## Ferramentas de desenvolvimento

Na raiz do projeto, com o ambiente Python ativo, execute apenas módulos
locais de confiança. Tanto a inspeção quanto a prévia executam o módulo
e chamam a fábrica quando não há um objeto `app`.

```console
python -m pymtiger inspect exemplos.mobile.galeria
python -m pymtiger preview exemplos.mobile.galeria --port 8000
python -m pymtiger doctor android
python -m pymtiger doctor android --release
python -m pymtiger build apk --config exemplos/mobile/galeria.json --offline
python -m pymtiger build aab --config exemplos/mobile/galeria.json --offline
python -m pymtiger doctor ios
```

A prévia atende em `127.0.0.1`. Com JavaScript ativo, a página verifica
o arquivo de entrada a cada segundo. Salvar uma alteração válida recarrega
a página. Cada navegador mantém a página ativa se o título continuar único
e habilitado. A prévia recupera valores alterados em memória compatíveis com
JSON e com o tipo inicial da nova versão. Chaves iniciais removidas são
descartadas. Com `storage`, prevalecem os dados do arquivo. Rascunhos não
enviados, histórico e diálogos se perdem. Reinicie o servidor para limpar
as sessões em memória.
Em caso de erro na importação, a última versão válida continua disponível.
Consulte o terminal e salve a correção. Para mudanças em dependências,
reinicie a prévia. Sem JavaScript, atualize a página manualmente.

Use **Inspecionar** e toque em um controle para destacar seus limites,
elemento HTML, nome ou comando e dimensões em pixels CSS. Use **Sair da
inspeção** para voltar a clicar normalmente. O recurso atua na prévia web.
Fábricas recebem uma pasta por módulo em `build/preview-data` ou em
`--data`. O inspetor lista páginas, tipos, chaves e tamanho de paginação
em JSON. Ainda não acompanha a árvore nativa em execução.

No macOS, `python -m pymtiger doctor ios` verifica se `xcodebuild -version`
identifica o Xcode ativo. Consulta o `xcrun` para conferir os diretórios
dos SDKs de aparelho e simulador. Cada consulta tem limite de dez segundos.
O comando retorna 1 se alguma verificação falhar. A ausência do SDK do
simulador afeta o diagnóstico completo, sem determinar se é possível
compilar para aparelho. O diagnóstico não valida certificados nem dispositivos.

### Exportação de IPA para iOS em desenvolvimento

No Mac, use um projeto Xcode de confiança com um aplicativo iOS já integrado,
esquema compartilhado, assinatura configurada e um ExportOptions.plist
para distribuição local compatível com o Xcode instalado. Consulte
`xcodebuild -help` para as opções de exportação. Exemplo com arquivos próprios:

```console
python -m pymtiger build ipa --project MeuApp.xcodeproj --scheme MeuApp --export-options ExportOptions.plist
```

Também é possível passar um diretório `.xcworkspace` em `--project`.
O comando usa Release para aparelho e segue o [fluxo de arquivamento e
exportação da Apple](https://developer.apple.com/library/archive/technotes/tn2339/_index.html).
Cada etapa tem limite de 30 minutos. O SDK do simulador é opcional.
O comando recusa upload e exige um único IPA. Verifica a integridade do ZIP,
o Info.plist, o executável e a presença de CodeResources antes de substituir
um arquivo de mesmo nome em `build/ios`. O arquivo intermediário xcarchive
é temporário. Essa conferência não autentica a assinatura.

### Hospedeiro iOS em desenvolvimento

O exemplo em `exemplos/mobile/ios` inicia o CPython dentro do aplicativo
e exibe a sessão em WKWebView, sem servidor HTTP. O módulo padrão é
`leitura.py`. Para usar outro arquivo Python independente da pasta
`exemplos/mobile`, ajuste `TIGER_MODULE` em `project.json` para o nome sem
extensão. Exponha `app` ou `create_app(data_dir)`. A fábrica recebe uma
pasta privada em Application Support. Os callbacks rodam na thread da
interface e devem ser curtos.

No Mac, instale Xcode, Python 3 e [XcodeGen](https://github.com/yonaskolb/XcodeGen).
Coloque o [Python.xcframework do CPython 3.14](https://docs.python.org/3.14/using/ios.html)
com suporte a aparelho e simulador e com `build/utils.sh` em
`exemplos/mobile/ios/Python.xcframework`. Use apenas fontes confiáveis,
pois a fase de instalação executa scripts sem sandbox do Xcode.

```console
cd exemplos/mobile/ios
xcodegen generate --spec project.json
open Tiger.xcodeproj
```

Selecione o esquema Tiger e um simulador iOS 15 ou superior. Execute,
salve um título com a opção de leitura marcada e confira a Estante.
Para aparelho, substitua o identificador de exemplo, configure a equipe
de assinatura e use o comando de IPA acima com Tiger.xcodeproj e Tiger.

### Identidade Android

O [perfil da galeria](../exemplos/mobile/galeria.json) define `app`,
`application_id` e `name`. Use um identificador exclusivo para cada produto.
Os campos opcionais `version_code` e `version_name` começam em 1 e 1.0.
`background` aceita uma cor #RRGGBB para o splash e o ícone adaptativo.
`icon` aponta para um PNG quadrado do projeto, relativo ao JSON, com até
4096 pixels de lado. O ícone também aparece na abertura. O build trabalha
sobre uma cópia temporária dos recursos. A ausência de personalização
preserva a marca padrão. Os perfis usam a mesma pasta de saída de
`--app`, portanto guarde o artefato antes de compilar outro perfil.
Use `--release` e as variáveis externas de assinatura para produção.

### Busca, estado e retorno

```python
from pymtiger.mobile.components import search_page
from pymtiger.ui import App

def buscar(estado, consulta):
    itens = ("Motor A", "Motor B", "Painel")
    return [(nome,) for nome in itens if consulta.casefold() in nome.casefold()]

app = App("Estoque", search_page("Itens", ("Nome",), buscar, page_size=10))
sessao = app.session()
cancelar = sessao.observe_state(lambda dados: print(dados.get("query")))
sessao.submit("a0", {"query": "motor"})
cancelar()
```

Use uma chave `key` distinta para cada busca na mesma sessão. A fonte pode
filtrar no banco. Observadores recebem uma cópia do estado após confirmação,
desfazer ou refazer. Alterações diretas no dicionário não disparam eventos.
`session.back()` percorre até 32 mudanças de página, ignora destinos
desabilitados e preserva diálogos abertos. O botão Voltar do Android usa
esse histórico nos apps gerados com `--app` ou `--config`.

O Android usa o ícone do PyMTiger e uma [tela de abertura](android-splash.png)
enquanto a primeira tela carrega. Para personalizar os builds padrão e `--app`,
substitua `exemplos/mobile/android/src/main/res/drawable-nodpi/tiger_logo.png`
por um PNG quadrado com o desenho centralizado e recompile o APK ou AAB.
A imagem é compartilhada pelos módulos. O Tiger Campo usa seu próprio ícone.

Base 3.1.6. Começar pelo Android, mantendo a instalação básica sem SDK
ou dependências móveis. A API em `pymtiger.mobile` é experimental.
As versões são metas de engenharia, sem compromisso de publicação.

## Prévia da API comum para aplicativos de uso geral

O exemplo [Minha biblioteca](../exemplos/mobile/leitura.py) usa a mesma instância
de `pymtiger.ui.App` como definição de telas para os três destinos. Cada sessão
mantém seus livros em memória. Fechar o processo descarta os dados.

Na raiz, com o ambiente ativo, use um dos comandos abaixo. Para Android,
configure o SDK, Java e Gradle conforme o guia de compilação deste roteiro.

```powershell
python -m exemplos.mobile.leitura desktop
python -m exemplos.mobile.leitura web
python -m pymtiger build apk --app exemplos.mobile.leitura
```

Para testar seu próprio app, crie um módulo Python na raiz, por exemplo
`livraria.py`, exporte `app = App(...)` e use `python -m pymtiger build apk --app livraria`.
Proteja a execução local com `if __name__ == "__main__":`.
O Gradle inclui o módulo indicado e o framework. Arquivos auxiliares do
aplicativo e dependências externas precisam de configuração adicional.
O APK fica em `exemplos/mobile/android/build/app/outputs/apk/debug/`.
A galeria usa o pacote `org.pymtiger.galeria`. As demais prévias com `--app`
usam `org.pymtiger.preview` e substituem a prévia anterior.

### Galeria de componentes

A [galeria](../exemplos/mobile/galeria.py) usa o mesmo módulo nos três destinos.
Execute na raiz dos fontes com o ambiente Python ativo.

```powershell
python -m exemplos.mobile.galeria desktop
python -m exemplos.mobile.galeria web
python -m pymtiger build apk --app exemplos.mobile.galeria
```

Em [Estudos](android-galeria-ready.png), toque nas laterais do slide ou deslize.
Edite o nome em **Ficha**, alterne para [Paleta](android-galeria-save.png)
e use **Salvar** ou **Arquivo**. Os valores ficam na sessão.
Em [Cena 3D](android-galeria-post.png), arraste o anel para girá-lo.
No teclado, as setas giram a câmera e Home restaura a vista inicial.
Em **Catálogo**, avance até o terceiro item e volte à primeira página.

```python
from pymtiger import Icon3D, Mesh, Scene3D
from pymtiger.effects import Gloss, Gradient
from pymtiger.ui import App, Button, Column, Page, SceneView

cena = Scene3D("Anel")
cena.add(Mesh.torus(tube=.32), rotation=(35, 8, 0))
app = App("Amostra",
          Page("Início", icon=Icon3D("home"), layout=Column(
              Button("Testar", lambda estado, dados: "Toque recebido",
                     icon=Icon3D("info"), depth=5,
                     effects=(Gradient(("#096c62", "#194b8e")), Gloss(opacity=.23))))),
          Page("Cena", icon=Icon3D("image"), layout=Column(
              SceneView("anel", "Anel 3D", cena, interactive=True))),
          bottom_nav=True, page_ms=160)
```

- Escolha `bottom_nav=True` para a barra inferior ou `sidebar=True` para o
  menu lateral. `MenuBar` agrupa ações e `ContextMenu` aparece em **Mais opções**
  no Android. `page_ms=0` desativa a transição entre páginas no Android e desktop.
- `Button(depth=...)` aceita inteiros de 0 a 8. Zero mantém o visual padrão.
  O Android anima a elevação e o deslocamento em dp. Desktop e web desenham
  o relevo em pixels. Combine com `ButtonStyle`, `Border`, `Glass` e `Gradient`.
- `Tabs` aceita campos por aba. `ImageView` exibe PNG e PPM P3.
  `SlidesView` recebe uma apresentação `Slides` com camadas de paralaxe.
  Em `DataTable`, use `page_size` e `paginate_desktop=True` para paginar também no desktop.
- `SceneView` usa uma projeção vetorial por padrão. Com `interactive=True`,
  cada janela desktop gira a projeção localmente. A web e o Android usam
  WebGL 2 a 360 × 250, sem sombras ou raios secundários, e mantêm o SVG
  estático quando o WebGL está indisponível. A WebView usa dados locais,
  sem acesso à rede ou a arquivos. A câmera pode voltar à posição inicial
  quando a página é recriada.

### Temas e validação de formulários

O exemplo [Preferências](../exemplos/mobile/temas.py) começa no
[tema escuro](android-tema-escuro.png). Preencha o nome, escolha Claro e
toque em Aplicar preferências. A [tela clara](android-tema-claro.png)
mantém os valores na sessão. O exemplo não grava preferências em disco.

```powershell
python -m exemplos.mobile.temas desktop
python -m exemplos.mobile.temas web
python -m pymtiger build apk --app exemplos.mobile.temas
```

Use os temas de `pymtiger.ui` com `App(theme=...)`. Para mudar apenas uma
sessão, atribua o tema a `sessao.theme` em um evento, como no exemplo.

```python
from dataclasses import replace
from pymtiger import Border
from pymtiger.ui import App, DARK, Field, Page

tema = replace(DARK, field_radius=12, field_elevation=2,
               card_radius=16, card_elevation=4)
borda = Border("rounded", "#8093ae", focus=Border("rounded", "#0eae94", 2))
app = App("Cadastro", Page("Perfil", fields=(Field("nome", "Nome", border=borda),)),
          theme=tema)
```

Os raios aceitam inteiros de 0 a 64 e as elevações de 0 a 24. Zero desliga
a sombra. O Android usa dp e elevação nativa nos campos, na página e nos
registros da tabela. A web usa CSS nos campos e seções. O desktop desenha
sombras nos campos e diálogos. O desfoque varia conforme a plataforma.

No Android, `Border` em campos e ações aceita cores, opacidade, quatro
raios e variantes de foco, toque, ponteiro e desabilitado. Os estilos
`solid`, `rounded`, `dashed`, `dotted` e `none` têm suporte direto.
Os demais usam traço sólido e larguras por lado usam o maior valor.
No Android, fundos e botões aceitam gradiente, brilho estático e transparência.
Os ângulos lineares são arredondados para múltiplos de 45°. Vidro usa uma
camada translúcida. Refração e animações de borda ainda não são reproduzidas.

Quando um campo falha na validação, `sessao.invalid_field` guarda sua
chave e o formulário [destaca o erro](android-tema-erro.png). A próxima
ação reavalia os campos. Erros gerais da ação não destacam um campo.

### Central de chamados com SQLite

A [Central de chamados](../exemplos/interface/exemplo_chamados.py) usa o
mesmo formulário, pesquisa, ordenação, edição e confirmação de exclusão
nos três destinos. Para executar ou gerar o APK na raiz dos fontes, use

```powershell
python -m exemplos.interface.exemplo_chamados
python -m exemplos.interface.exemplo_chamados --web
python -m pymtiger build apk --app exemplos.interface.exemplo_chamados
```

Para armazenamento local, o módulo pode exportar `create_app(data_dir)`
que recebe um `pathlib.Path` e devolve um `App`. Se houver também uma
instância `app`, ela tem prioridade. No Android, o adaptador cria uma pasta
por módulo dentro dos arquivos privados da prévia. Web e desktop usam
`saidas/chamados.sqlite3` neste exemplo. O banco do celular fica no
aparelho, sem sincronização. Desinstalar a prévia apaga seus dados locais.
As pastas por módulo pertencem ao mesmo pacote e compartilham permissões.

O Android usa controles nativos com rolagem. `Grid`, `Column` e `Row` ajustam
as colunas à largura disponível em dp, respeitando intervalos e pesos.
Além de textos, campos, botões, `TextArea`, `Switch` e diálogos, há suporte a
`Field(options=...)`, `RadioButton` e `DataTable` com paginação e ação por
registro. Cada linha aparece em um cartão. A sessão e os campos em edição
sobrevivem à rotação enquanto o processo permanece ativo.

Veja a tela de edição em [paisagem](android-chamados-paisagem.png) e em [retrato](android-chamados-retrato.png).

Com o cache do Gradle preenchido, use `--offline`. Nesse modo, a CLI usa o
AAPT2 local dos Build Tools 34.0.0 quando presente, via opção experimental
do Android Gradle Plugin.

## Gestos e área segura

Na raiz, com o ambiente do projeto ativo, execute
`python -m exemplos.mobile.exemplo_toques` para simular entradas e gerar
desenhos em memória. Rode `python -m unittest discover -s tests -p test_mobile.py`
para conferir o núcleo.

Com Tkinter disponível, rode `python -m exemplos.mobile.previa`. Clique com
o botão direito para fixar ou retirar um contato. Arraste com o esquerdo
para simular a pinça. Esc cancela os contatos e Girar troca o perfil.

`Insets(left, top, right, bottom)` recebe pixels físicos. Posicione o quadro
de `drawing()` na origem física (left, top) com a escala da densidade.
Passe coordenadas físicas da tela inteira a `touch()`. O início fora da
área gera `ValueError`. Ao sair durante o gesto, o contato continua com
`inside=False` até retornar ou terminar. Informe os recuos atualizados em
`resize()` ou use `Insets()` para zerar. Omitir preserva os valores físicos.

## Projeto Android

Para compilar a versão 3.4.0, use o [repositório na tag v3.4.0](https://github.com/Romero-Softwares/pymtiger/tree/v3.4.0).
O wheel e o pacote de fontes do PyPI dessa versão não incluem os arquivos
Java e C necessários para construir a ponte.

O [projeto Android](../exemplos/mobile/android) incorpora CPython 3.14.11
com a ponte JNI da PyMTiger (`bridge.c`, `TigerApp.java` e `tiger_bridge.py`).
Ela atende às chamadas usadas pelo painel, pelo Campo e por `android_ui`.
Os objetos Java recebidos pelo Python são válidos apenas durante a chamada.
A Activity entrega os eventos ao MobileScreen em pixels locais da View.
O painel desenha retângulos, textos e círculos no Canvas. O exemplo usa
a área de conteúdo que o Android reserva dentro das barras do sistema.
O APK inclui x86_64 e arm64-v8a, sem permissão de internet.

Para reproduzir, use JDK 21, Gradle 8.7 no PATH, Python 3.10+ no computador
e ANDROID_HOME com SDK 35 e NDK 28.2.13676358. O projeto usa Android Gradle
Plugin 8.5.2 e API mínima 24. Se necessário, use `-PtigerPython=python3`.
Na primeira compilação, `runtime.py` baixa os arquivos oficiais do CPython
para as arquiteturas selecionadas e verifica SHA-256 antes de usá-los.
Para compilar offline, mantenha o cache do Gradle e os arquivos
`python-3.14.11-{aarch64,x86_64}-linux-android.tar.gz` em `build/tiger` na
raiz do repositório e passe `--offline`. O APK funciona sem rede.
Na raiz, com um único destino no ADB, execute

```powershell
gradle -p exemplos/mobile/android assembleDebug
adb install -r exemplos/mobile/android/build/outputs/apk/debug/PyMTigerMobile-debug.apk
adb shell am start -n org.pymtiger.demo/.MainActivity
```

### Teste instrumentado de pinça e rotação

O APK de teste envia MotionEvents sintéticos à View com IDs 7 e 2.
O teste verifica dois contatos, zoom de 1,5×, retirada de um dedo,
recriação da Activity por rotação com o outro dedo ativo, zoom preservado
e zero contatos após a rotação. Também verifica ACTION_CANCEL.

Para reproduzir com um único destino de teste, use os comandos abaixo
na raiz. A instrumentação reinicia a tarefa do aplicativo de demonstração.

```powershell
gradle -p exemplos/mobile/android assembleDebug assembleDebugAndroidTest
adb install -r exemplos/mobile/android/build/outputs/apk/debug/PyMTigerMobile-debug.apk
adb install -r exemplos/mobile/android/build/outputs/apk/androidTest/debug/PyMTigerMobile-debug-androidTest.apk
$resultado = adb shell am instrument -w org.pymtiger.demo.test/org.pymtiger.demo.PinchCheck
if ($LASTEXITCODE -ne 0 -or $resultado -notcontains 'PASS') { throw "Falha no teste Android $resultado" }
```

## Empacotamento Android

A CLI usa o projeto de demonstração em exemplos/mobile/android. Execute
na raiz dos fontes com o ambiente Android descrito acima. Use JAVA_HOME
para selecionar o JDK 21. Acrescente `--offline` após preencher o cache.

```powershell
python -m pymtiger build apk
python -m pymtiger build aab
```

Os dois comandos usam debug e imprimem o caminho em
`exemplos/mobile/android/build/outputs`. A CLI confere o manifesto e a
integridade do ZIP. O APK serve para instalação local. O AAB de debug
serve para inspeção e não deve ser publicado.

Para release, configure PYMTIGER_KEYSTORE com o caminho do arquivo de
chaves fora do projeto. Forneça PYMTIGER_KEY_ALIAS, PYMTIGER_STORE_PASSWORD
e PYMTIGER_KEY_PASSWORD pelo ambiente do processo de build. Não inclua
segredos no repositório. Use `python -m pymtiger build aab --release`
ou `python -m pymtiger build apk --release`. A CLI exige as quatro
variáveis e verifica a assinatura do AAB com jarsigner.

## Câmera e leitura de códigos

O exemplo usa Camera2 e dá preferência à câmera traseira. A prévia
não salva fotos nem transmite imagens. O painel continua disponível sem
câmera. A função `pymtiger.mobile.camera.camera_action` decide a ação
com base na disponibilidade e na permissão atual, sem importar o Android.
A Activity libera a sessão ao perder o primeiro plano e verifica novamente
a permissão antes de abrir o dispositivo.

No painel Android, toque em **Abrir câmera** e centralize um código inteiro,
com margem livre. O leitor próprio usa o plano de luminância da câmera
para QR Code, EAN-13, EAN-8, UPC-A, Code 128 e Code 39. O resultado aparece no topo. Toque em
**Ler outro** para retomar. O leitor não abre links automaticamente.

Use iluminação uniforme e mantenha as barras horizontais ou verticais.
O QR Model 2 aceita versões 1 a 40, modos numérico, alfanumérico e bytes
UTF-8, com correção Reed–Solomon e uma segunda tentativa com contraste
local. O leitor compensa a perspectiva de QR Codes inclinados. O teste
`ScannerCheck` cobre um QR de versão 8 em uma imagem sintética com
perspectiva. Se a leitura falhar, aproxime a câmera da posição paralela
ao código e mantenha os quatro cantos visíveis.
O suporte aos caracteres de controle de Code 128 ainda é parcial.
EAN-13 com zero inicial é apresentado como UPC-A.

Para testar sem Android, na pasta `exemplos/mobile/android`, execute

```powershell
javac -d build/scan src/main/java/org/pymtiger/demo/CodeScanner.java src/main/java/org/pymtiger/demo/TigerQR.java src/androidTest/java/org/pymtiger/demo/ScannerCheck.java
java -cp build/scan org.pymtiger.demo.ScannerCheck
```

### Permissões da câmera

1. Abra o painel. O pedido deve aparecer apenas ao tocar em **Permitir câmera**.
2. Negue e teste a pinça. Se o sistema bloquear novos pedidos, use o botão
   de configurações e conceda acesso nas permissões do aplicativo.
3. Com acesso concedido, abra a prévia, gire, suspenda e retome. Confira
   a imagem em movimento. Feche e confira se o indicador da câmera se apaga.
4. Revogue a permissão nos ajustes e reabra o app. A prévia deve exigir
   nova autorização. O sistema pode encerrar o processo durante a revogação.
5. Sem câmera, confira se o botão fica indisponível e o painel aceita toques.

## Prioridades de validação e evolução

Antes de ampliar a ponte JNI, priorize estas verificações no Tiger Campo e no painel.

1. Automatizar a compilação do APK e dos testes instrumentados em um ambiente
   limpo, sem caches locais. Registrar as versões das ferramentas e as ABIs.
2. Repetir abertura e fechamento da câmera, rotação, suspensão e retomada.
   Exercitar chamadas concorrentes e exceções dos dois lados da ponte.
   Verificar se a próxima chamada funciona e se referências expiradas são rejeitadas.
3. Medir memória nativa, heap Java e referências JNI após o aquecimento e
   ao fim de cada lote de ciclos. Investigar crescimento persistente após
   liberar a câmera e deixar o aplicativo ocioso.
4. Repetir em aparelhos de fabricantes e versões do Android diferentes.
   Publicar modelo, versão, ABI, número de ciclos, falhas e tempos de leitura.
   Repetir a comparação ao atualizar o Android ou o CPython.

### Consulta de hardware no Android

O host registra os recursos declarados pelo Android ao iniciar o processo.
O aplicativo Python pode consultar uma cópia desses dados sem solicitar
permissões ou manter referências Java.

```python
from pymtiger.mobile.hardware import android_features

recursos = android_features()
if recursos is not None and recursos["ble"]:
    print("O aparelho declara suporte a Bluetooth LE")
```

Sem a ponte atualizada, a função retorna `None`. No Android, as chaves
booleanas são `bluetooth`, `ble`, `usb_host`, `gps`, `nfc`, `accelerometer`,
`gyroscope`, `compass`, `light`, `proximity` e `barometer`. A presença de
`usb_host` não confirma um periférico conectado. Os demais indicadores
também não verificam permissões, estado ativo ou disponibilidade de leituras.
O teste instrumentado PinchCheck compara os valores com o PackageManager.

### Leituras no Android

Use as consultas em callbacks do host Android. Sem a ponte compatível elas
retornam `None`. Exemplo para um temporizador da interface a cada 250 ms

```python
from pymtiger.mobile.hardware import android_sensor

def atualizar():
    amostra = android_sensor("accelerometer")
    if amostra and amostra["status"] == "ok":
        x, y, z = amostra["values"]
        print(x, y, z, amostra["unit"])
```

A primeira consulta inicia a coleta. Enquanto não houver amostra, o estado
é `pending`. Evite esperar em loop na interface. A leitura mais recente
pode se repetir. Compare `timestamp_ns` (tempo monotônico) e consulte
`accuracy` para obter o nível de precisão informado pelo Android.
Após cinco segundos sem consultas ao sensor, o host remove o listener.

| Sensor | Valores |
| --- | --- |
| `accelerometer` | X, Y, Z em m/s², incluindo gravidade |
| `gyroscope` | X, Y, Z em rad/s |
| `compass` | Campo magnético X, Y, Z em µT, sem cálculo de azimute |
| `light` | Iluminância em lx |
| `proximity` | Distância em cm, possivelmente binária |
| `barometer` | Pressão em hPa |

No mesmo módulo, `android_usb_devices()` lista em `devices` os periféricos
USB com `id`, `vendor_id`, `product_id` e `permission`. A função
`android_paired_devices()` lista os dispositivos Bluetooth pareados com
endereço, tipo Android e nome quando disponível. Requer BLUETOOTH_CONNECT
no Android 12 ou superior e BLUETOOTH nas versões anteriores.
`android_last_gps()` requer localização precisa e retorna `latitude`,
`longitude`, `time_ms` (Unix) e, quando disponível, `accuracy_m`.
Confira a idade da posição em cache antes de usá-la. Sem posição, retorna
`no_fix`. O app hospedeiro gerencia as permissões. Nenhuma dessas funções
abre diálogos. Trate também `unavailable`, `permission_denied` e `disabled`.

### Operações assíncronas de hardware

A ponte aceita uma operação por vez no processo. Inicie uma única vez e
guarde o `ticket` retornado com `pending`. Consulte-o em um temporizador
da interface, sem bloquear a thread principal.

```python
from pymtiger.mobile.hardware import android_gps_fix, android_result

pedido = android_gps_fix(timeout_ms=30000)

def consultar():
    global pedido
    if pedido and pedido["status"] == "pending":
        resposta = android_result(pedido["ticket"])
        if resposta and resposta["status"] != "pending":
            pedido = resposta
    return pedido
```

O GPS aguarda uma posição medida após a chamada e usa os mesmos campos de
`android_last_gps()`. Requer localização precisa em primeiro plano. O app
deve declarar e solicitar as permissões de localização aproximada e precisa.
O manifesto opcional de teste é ativado por `-PtigerStability -PtigerGpsTest`
no debug da demonstração. O parâmetro de instrumentação `-e gpsTest 1`
espera permissões concedidas e injeção de `adb emu geo fix -46.63 -23.55`
durante a leitura.

Outras operações do mesmo módulo usam o mesmo fluxo de consulta.

- `android_bluetooth(endereco, data=b"PING", read=64)` abre RFCOMM seguro
  com dispositivo pareado, envia os bytes e lê um único bloco de até 64
  bytes. O padrão é SPP. Para outro serviço, informe `service` como UUID.
- `android_ble(endereco, servico, caracteristica)` lê uma característica
  GATT por endereço conhecido e UUIDs completos. Com `data=b"\x01"`,
  escreve com confirmação, até 20 bytes. As duas APIs Bluetooth usam as
  permissões descritas acima para dispositivos pareados.
- `android_usb_bulk(id, 0, 0x81, read=64)` lê de um endpoint IN.
  `android_usb_bulk(id, 0, 0x02, data=b"PING")` escreve em OUT. Use o índice
  da interface e o endereço do endpoint indicados pelo periférico. O app
  precisa obter permissão para esse dispositivo via UsbManager. O limite
  por bloco é 16 KiB para USB e RFCOMM.

Cada conexão termina após a operação. Em sucesso, use `bytes.fromhex(resposta["hex"])`
e `resposta["written"]` para os dados recebidos e a contagem enviada.
O primeiro resultado final consome o ticket. Após 60 segundos sem retirada,
o resultado expira. Trate `busy`, `unknown`, `timeout`, `io_error`, `partial`,
`not_paired`, `not_found`, `invalid`, `unsupported` e os estados de permissão e
disponibilidade anteriores. Uma ponte antiga retorna `None`. O prazo
`timeout_ms` aceita de 1 a 60000 ms. Se ocorrer erro ou expirar o prazo após
uma escrita, confirme o estado do periférico antes de repetir a operação.

### Validação de hardware

O usuário relatou sucesso nos testes práticos do Tiger Campo e do
[Tiger Diagnóstico](../exemplos/mobile/android/DIAGNOSTICO.md). O Diagnóstico
chama a camada Java diretamente. Para verificar também a API Python, repita
a operação em um aplicativo que carregue a ponte JNI.

| Recurso | Evidência no emulador Android 14 | Confirmação em aparelho físico |
|---|---|---|
| Sensores | Leitura do acelerômetro em m/s² | Sensores individuais não informados |
| GPS | Posição simulada e tratamento de permissão negada | Fixação real não detalhada |
| Bluetooth clássico | Detecção e tratamento de permissão negada | Leitura e escrita RFCOMM não detalhadas |
| BLE | Detecção de suporte | Leitura e escrita GATT não detalhadas |
| USB OTG | USB Host ausente | Transferências Bulk IN e OUT não detalhadas |

Para registrar uma confirmação por operação, anote o modelo do celular,
a versão do Android, o app e sua versão, o modelo do periférico, o sentido
da transferência e o resultado esperado e observado. Omita endereços de
dispositivos, coordenadas e dados pessoais.

### Próximos passos

Permanecem
em avaliação conexões persistentes, notificações GATT, drivers seriais,
NFC, notificações do sistema e serviços em segundo plano.

Também estão em avaliação uma CLI unificada para criar projetos, listar
dispositivos, executar no Android e gerar APK, AAB e builds para Windows
e iOS, além de 3D acelerado no Android, expansão do suporte iOS e um
designer mobile. Ao substituir dependências, comparar desempenho, tamanho
do aplicativo, confiabilidade e custo de manutenção.
