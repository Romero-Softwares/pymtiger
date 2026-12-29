# Puxar para atualizar no Android

O adaptador Android de `pymtiger.ui` reconhece o gesto na área principal da página.
Use a página devolvida por `pull_to_refresh` ao criar o aplicativo.

```python
from time import strftime
from pymtiger.ui import App, Column, Label, Page

def carregar():
    return {"hora": strftime("%H:%M:%S")}

tela = Page("Painel", layout=Column(Label(lambda s: s["hora"])))
tela = tela.pull_to_refresh(on_refresh=carregar, color="#00A86B",
                            threshold=72, animation_ms=160)
app = App("Leituras", tela, initial={"hora": "Puxe para atualizar"})
```

Também é possível passar `refresh=PullToRefresh(carregar)` ao criar uma
`Page`. Importe ambos de `pymtiger.ui`. A distância usa dp e a duração em
milissegundos controla a entrada do indicador circular.

Comece no topo, arraste para baixo e solte. Enquanto houver uma carga em
andamento, a sessão ignora novas solicitações. A função síncrona roda em
uma thread de trabalho, sem argumentos. Evite acessar controles nessa função
e defina um tempo limite para operações de rede. Retorne um dicionário com
as chaves a atualizar no estado ou `None`. Se a função lançar uma exceção,
a página preserva os dados e exibe uma mensagem para tentar novamente.

## Demonstração

Na raiz do repositório, com o ambiente Android do projeto ativo, execute

```sh
gradle -p exemplos/mobile/android -PappModule=exemplos.mobile.atualizar -PtigerId=org.pymtiger.refreshdemo assembleDebug
python tools/testar_atualizacao_android.py exemplos/mobile/android/build/app/outputs/apk/debug/PyMTigerMobile-debug.apk org.pymtiger.refreshdemo
```

O teste usa o emulador indicado por `ANDROID_SERIAL`, instala a demonstração,
rola a lista, retorna ao topo e verifica a hora após o gesto.

## SDK alvo

O projeto usa AGP 8.5.2, Gradle 8.7, compileSdk 34 e targetSdk 34.
O [guia do Android 17](https://developer.android.com/about/versions/17/setup-sdk)
orienta atualizar o plugin antes de configurar a API 37. A migração deve
validar primeiro o conjunto Gradle, AGP e compileSdk, mantendo o alvo atual.
Depois, com o alvo 37, repetir os testes de navegação, recuos de tela,
câmera e ponte nativa em páginas de 16 KiB. A matriz do CI testa o APK
com o alvo atual em diferentes versões do sistema.
