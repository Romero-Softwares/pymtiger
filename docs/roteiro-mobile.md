# PyMTiger Mobile

## Estado das integrações

O suporte Android da versão 3.2.0 cobre os fluxos validados abaixo. A API móvel compartilhada ainda pode mudar.

| Integração | Estado | Evidência e pendências |
|---|---|---|
| Layout e multitoque | Experimental | Critérios locais atendidos. A API móvel ainda pode mudar. |
| Android com Python | Estável nos fluxos validados | Pinça, rotação, recriação e cancelamento de toque no emulador API 34 x86_64. Funcionamento em ARM64 confirmado pelo usuário. |
| APK e AAB | Validado com chave de teste | A Galeria compilou em release. Apksigner e jarsigner verificaram as assinaturas. A chave de produção não foi usada. |
| Tiger Campo | Validado no emulador API 34 x86_64 | Monitor Python, gravação em SQLite, filtro e exportação CSV. |
| Câmera | Prévia confirmada em celular | Falta validar o novo leitor de códigos no aparelho e registrar os casos de permissão negada e revogada. |
| iOS e IPA | **Em desenvolvimento** | Testes com ferramentas Apple simuladas. Faltam compilação no macOS com Xcode, exportação assinada e instalação em aparelho. |
| API comum entre plataformas | Planejada | Falta validar o mesmo exemplo em todas as plataformas. |

## Validação Android

Use um emulador de testes Android 14 x86_64 com ADB no PATH. O script instala
os dois exemplos e a instrumentação, reinicia a demonstração e grava uma
ficha de teste no Tiger Campo. Troque o serial pelo indicado por `adb devices`.

```powershell
gradle -p exemplos/mobile/android assembleDebug assembleDebugAndroidTest
gradle -p exemplos/mobile/android assembleDebug assembleDebugAndroidTest -Pcampo
python tools/validar_android.py --serial emulator-5560
```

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
Os testes no Windows cobrem o pacote Python isolado e os formulários.
Faltam a compilação nativa, o teste no simulador, a exportação assinada
e a instalação em aparelho para concluir o marco 3.6.0.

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

Em 26/12/2026, no emulador Android x86_64, o cadastro persistiu após a
atualização do APK. Ao editar o registro em [paisagem](android-chamados-paisagem.png),
a mudança de status foi preservada ao voltar para [retrato](android-chamados-retrato.png)
antes de salvar. O APK de depuração inclui também ARM64. Falta o teste físico.
Com o cache do Gradle preenchido, use `--offline`. Nesse modo, a CLI usa o
AAPT2 local dos Build Tools 34.0.0 quando presente, via opção experimental
do Android Gradle Plugin.

## Sequência e critérios de aceite

| Meta | Entrega | Evidência para avançar |
| --- | --- | --- |
| 3.2.0 | Layout e multitoque | Mesma tela em retrato e paisagem, duas densidades, áreas seguras, pinça e cancelamento. Conferir geometria em testes e interação em prévia local. |
| 3.3.0 | Android com Python incorporado | Executar a tela offline em emulador e aparelho, receber toques reais, girar, suspender e retomar sem perder estado. Registrar versões e arquitetura usadas. |
| 3.4.0 | CLI para APK e AAB | Gerar APK de teste, instalar e abrir. Validar AAB de release e assinatura com chaves externas ao repositório. Diagnosticar SDK ou credenciais ausentes. |
| 3.5.0 | Hardware opcional | Exercitar câmera em aparelho com permissão concedida, negada e revogada. Preservar importação sem hardware. |
| 3.6.0 | iOS e IPA em desenvolvimento | Repetir o fluxo em iOS e validar exportação assinada em macOS com Xcode e instalação em dispositivo habilitado. |
| 4.0.0 | API comum | Rodar o mesmo exemplo em desktop, web, Android e iOS. Documentar diferenças e testar migração de aplicações 3.x. |

Manter um marco ativo. Registrar teste, resultado e próxima ação antes de
avançar. Adiar sensores adicionais, lojas e sincronização até o aceite
do fluxo básico. Uma simulação local não comprova suporte nativo.

## 3.2.0 — critérios locais atendidos

Primeira verificação em Windows com Python 3.13.15 no executor isolado da IDE.
Os quatro testes de `test_mobile.py` passaram. O exemplo gerou quadros lógicos
de 360 × 800 e 800 × 360 com zoom acumulado de 1,5× e 2,25×.

- [x] Converter tamanho físico e coordenadas pela mesma densidade e reaproveitar
  `Screen` e `AdaptiveRow`. O limite considera a largura interna do conteúdo.
- [x] Rastrear contatos por identificador e calcular escala incremental de pinça.
- [x] Aplicar recuos de área segura ao desenho e aos toques,
  incluindo testes de rotação com recuos assimétricos.
- [x] Conectar eventos de uma prévia interativa ao módulo, verificar dois
  contatos, interrupção e rotação. Registrar capturas e executar a suíte completa.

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

Em 26/12/2026, os oito testes mobile passaram. A suíte completa registrou
1.151 testes, 48 ignorados e nenhuma falha. Eventos simulados na janela Tk
produziram zoom de 1,5× em [retrato](mobile-retrato.png) e mantiveram esse
valor após cancelar e girar para [paisagem](mobile-paisagem.png).
As imagens mostram apenas a área segura.

## 3.3.0 — emulador validado, aceite físico adiado

O [projeto Android](../exemplos/mobile/android) incorpora Python 3.13 com
[Chaquopy 16.1.0](https://chaquo.com/chaquopy/doc/current/versions.html).
A Activity entrega os eventos ao MobileScreen em pixels locais da View.
O painel desenha retângulos, textos e círculos no Canvas. O exemplo usa
a área de conteúdo que o Android reserva dentro das barras do sistema.
O APK inclui x86_64 e arm64-v8a, sem permissão de internet.

Para reproduzir, use JDK 21, Gradle 8.7 no PATH e ANDROID_HOME com SDK 34.
O projeto usa Android Gradle Plugin 8.5.2 e API mínima 24. O primeiro build
precisa baixar dependências. Na raiz, com um único destino no ADB, execute

```powershell
gradle -p exemplos/mobile/android assembleDebug
adb install -r exemplos/mobile/android/build/outputs/apk/debug/PyMTigerMobile-debug.apk
adb shell am start -n org.pymtiger.demo/.MainActivity
```

Em 26/12/2026, a recompilação com `--offline` e a instalação passaram no
AVD Merotec_720p_API34, Android 14 x86_64, 720 × 1280, 320 dpi.
O [toque via ADB](android-toque.png) registrou um contato. A volta da tela
inicial mostrou [paisagem](android-paisagem.png) sem contatos. A rotação
para [retrato](android-retrato.png) preservou o processo. Corrigimos a
seleção de setColor(int) e o limite de largura para empilhar cartões.
Os 11 testes de `test_mobile*.py` passaram, incluindo pinça simulada,
recriação, cancelamento e janelas pequenas.

### Teste instrumentado de pinça e rotação

Em 26/12/2026, o teste PinchCheck passou no AVD API 34 x86_64, inclusive
em modo avião, com Wi-Fi desligado e sem rede padrão. A primeira tentativa
ficou sem foco por um alerta da interface do sistema. Manter o destino
desbloqueado e sem diálogos sobre a tela durante o teste.

O APK de teste envia MotionEvents sintéticos à View com IDs 7 e 2.
O teste verifica dois contatos, zoom de 1,5×, retirada de um dedo,
recriação da Activity por rotação com o outro dedo ativo, zoom preservado
e zero contatos após a rotação. Também verifica ACTION_CANCEL.
Os 11 testes mobile e os três de distribuição passaram no executor isolado.

Para reproduzir com um único destino de teste, use os comandos abaixo
na raiz. A instrumentação reinicia a tarefa do aplicativo de demonstração.

```powershell
gradle -p exemplos/mobile/android assembleDebug assembleDebugAndroidTest
adb install -r exemplos/mobile/android/build/outputs/apk/debug/PyMTigerMobile-debug.apk
adb install -r exemplos/mobile/android/build/outputs/apk/androidTest/debug/PyMTigerMobile-debug-androidTest.apk
$resultado = adb shell am instrument -w org.pymtiger.demo.test/org.pymtiger.demo.PinchCheck
if ($LASTEXITCODE -ne 0 -or $resultado -notcontains 'PASS') { throw "Falha no teste Android $resultado" }
```

### Roteiro de teste físico de gestos

Em aparelho físico ARM64 com rede desligada, ampliar com
dois dedos, registrar o zoom, girar, suspender e retomar. Conferir que o
zoom se mantém e que os contatos são cancelados. Registrar modelo e API.
O APK é de depuração.

## 3.4.0 — empacotamento em andamento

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

Em 26/12/2026, a CLI gerou os dois formatos debug e os 15 testes mobile
passaram, assim como os três testes de distribuição. O apksigner confirmou
a assinatura v2 do APK. O AAB debug estava sem assinatura. O APK foi
instalado no AVD API 34 x86_64 após o boot completo. O comando am start -W
excedeu o tempo de espera, mas a consulta posterior mostrou MainActivity
em primeiro plano e processo ativo. Falta confirmar a renderização dessa
compilação. Na versão 3.2.0, a Galeria passou pelo Gradle 8.7 com JDK 21
e chave de depuração externa ao projeto nas variantes de release APK e AAB.
O certificado de teste é autoassinado. Não distribua esses binários.
Ainda faltam a assinatura de produção e o aceite físico de 3.3.0.

O usuário confirmou o funcionamento da versão anterior no BlueStacks.

## 3.5.0 — prévia opcional da câmera e Tiger Campo

O exemplo usa Camera2 e dá preferência à câmera traseira. A prévia
não salva fotos nem transmite imagens. O painel continua disponível sem
câmera. A função `pymtiger.mobile.camera.camera_action` decide a ação
com base na disponibilidade e na permissão atual, sem importar o Android.
A Activity libera a sessão ao perder o primeiro plano e verifica novamente
a permissão antes de abrir o dispositivo.

No painel Android, toque em **Abrir câmera** e centralize um código inteiro,
com margem livre. O ZXing processa localmente QR Code, EAN-13, EAN-8,
UPC-A, Code 128 e Code 39. O resultado aparece no topo. Toque em
**Ler outro** para retomar. O leitor não abre links automaticamente.
O teste de instrumentação PinchCheck usa imagens sintéticas em duas
orientações e um quadro vazio. Para verificar a câmera física, leia um
QR com texto conhecido e um EAN-13 impresso, compare os valores e repita
com o aparelho girado.

Para a revalidação em ARM64, registre modelo e versão do Android e confira os
seguintes casos com o APK debug atualizado.

1. Abra o painel. O pedido deve aparecer apenas ao tocar em **Permitir câmera**.
2. Negue e teste a pinça. Se o sistema bloquear novos pedidos, use o botão
   de configurações e conceda acesso nas permissões do aplicativo.
3. Com acesso concedido, abra a prévia, gire, suspenda e retome. Confira
   a imagem em movimento. Feche e confira se o indicador da câmera se apaga.
4. Revogue a permissão nos ajustes e reabra o app. A prévia deve exigir
   nova autorização. O sistema pode encerrar o processo durante a revogação.
5. Sem câmera, confira se o botão fica indisponível e o painel aceita toques.

Os 18 testes mobile passaram e os APKs debug e de instrumentação
compilaram offline. No AVD API 34, a instalação passou e a hierarquia
da MainActivity mostrou **Permitir câmera**. O Android registrou ANR
em com.android.systemui e bloqueou a interação nesse emulador.

Em 26/12/2026, o usuário confirmou instalação e funcionamento do
[Tiger Campo 1.0](../exemplos/mobile/android/CAMPO.md) universal em celular
físico. Aceite funcional registrado. Modelo, ABI, versão do Android e
resultados individuais de negação e revogação de permissão não foram informados.

### Distribuição Android

O APK debug universal de 34.094.146 bytes foi preservado. A compilação
offline apenas para arm64-v8a gerou 19.701.609 bytes (redução de 42,2%).
Ambos passaram na verificação v2 com o mesmo certificado de depuração.
O APK reduzido ainda requer teste em aparelho compatível. A assinatura
de produção depende das credenciais externas. A redução mede o arquivo
de instalação, sem inferir ganho de desempenho em execução.
