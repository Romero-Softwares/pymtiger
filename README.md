# PyMTiger — Aplicativos mobile para Android, desktop e web local em Python

[Sobrecarga do motor](https://github.com/Romero-Softwares/pymtiger/blob/main/docs/inspecao-sinais.md) · [Motor overload](https://github.com/Romero-Softwares/pymtiger/blob/main/docs/motor-overload.md) · [Tarefas / Tasks](https://github.com/Romero-Softwares/pymtiger/blob/main/docs/tasks.md)

Consulte o [perfil Android em pyproject.toml](https://github.com/Romero-Softwares/pymtiger/blob/v3.6.1/docs/perfil-android.md) para configurar a identidade, a versão e os SDKs do aplicativo.

**Build Android mobile apps, desktop GUIs and local web apps in Python.**

**[Documentação oficial](https://merotec.online/pymtiger/)** · [English quickstart](https://github.com/Romero-Softwares/pymtiger/blob/main/docs/english.md) · [Benchmarks](https://github.com/Romero-Softwares/pymtiger/blob/main/docs/benchmarks.md)

<img src="https://raw.githubusercontent.com/Romero-Softwares/pymtiger/v3.6.1/pymtiger/assets/pymtiger.png" width="96" alt="Tigre da PyMTiger">

Use **Python 3.10+** para criar interfaces para Android, Windows, Linux e navegadores locais. O pacote base usa apenas a biblioteca padrão.

- **Aplicativos Android** — crie telas adaptáveis ao toque, implemente gestos de pinça e gere pacotes APK e AAB. Consulte o [guia de desenvolvimento mobile](https://github.com/Romero-Softwares/pymtiger/blob/v3.6.1/docs/roteiro-mobile.md) para configurar o SDK Android e o Gradle.
- **Aplicações desktop e web** — reutilize páginas, formulários e regras de negócio em sistemas de gestão com SQLite.
- **Automação e telemetria industrial** — acompanhe sinais em tempo real, conecte instrumentos por serial ou Modbus e teste alarmes com um simulador.

![Simulação de uma venda na web, atualização do saldo no desktop e gráfico de sinal](https://raw.githubusercontent.com/Romero-Softwares/pymtiger/main/docs/galeria/fluxos.gif)

## Assistência remota no Windows

Na raiz do código-fonte, execute `python assistencia_remota.py`. O [guia do Remote](https://github.com/Romero-Softwares/pymtiger/blob/v3.6.1/docs/remote.md) explica o pareamento local. Para consultar os três últimos PCs conectados e configurar permissões, veja [Remote por conta](https://github.com/Romero-Softwares/pymtiger/blob/v3.6.1/docs/remote-contas.md).

## Instalação e primeiro aplicativo

```sh
python -m pip install pymtiger==3.6.1
```

Salve o código abaixo em `ola.py` e execute `python ola.py`.

```python
from pymtiger.ui import Action, App, Field, Page

def saudar(estado, campos):
    return f"Olá, {campos['nome']}!"

app = App("Boas-vindas", Page("Início",
    fields=(Field("nome", "Nome", required=True),),
    actions=(Action("Saudar", saudar),),
))

if __name__ == "__main__":
    app.run("web")
```

Abra http://127.0.0.1:8000/, digite seu nome e clique em **Saudar**.
Encerre com Ctrl+C. Use `app.run("desktop")` para abrir uma janela local.
No Linux com X11, instale as bibliotecas do sistema X11, Cairo e librsvg.

## Inspeção de sinais

Execute `python -S -m exemplos.graficos.exemplo_motor` na raiz do projeto
para comparar corrente, tensão e rotação na janela nativa da PyMTiger.
O [guia de inspeção](https://github.com/Romero-Softwares/pymtiger/blob/v3.6.1/docs/inspecao-sinais.md)
explica como medir intervalos e exportar a captura.

## Dicas personalizadas

No desktop e na web, use `tooltip="Salvar"` para uma dica simples ou passe uma
instância de `Tooltip`. No exemplo anterior, substitua a ação por esta opção.

```python
from pymtiger import Tooltip

dica = Tooltip("Mostra a saudação\nUsa o nome digitado",
               background="#17324d", color="#ffffff", border="#64c8ff",
               font_size=15, padding=10, radius=8, max_width=280)
acao = Action("Saudar", saudar, tooltip=dica)
```

Use `actions=(acao,)` na página. As medidas são em pixels e as cores seguem
`#RRGGBB`. Passe o mouse sobre o botão ou use Tab para focá-lo. Esc fecha a
dica. Para traduzir, cadastre o texto completo no catálogo da sessão.

## Três demonstrações

Baixe e extraia o [código-fonte](https://github.com/Romero-Softwares/pymtiger/releases/tag/v3.6.1). Os exemplos ficam no repositório. Execute os comandos na raiz da pasta extraída.

### 1. Venda na web, estoque no desktop

Em terminais separados, abra as duas interfaces. Siga o [roteiro de venda](https://github.com/Romero-Softwares/pymtiger/blob/main/docs/erp_sqlite.md) para produzir cinco unidades, vender duas e conferir o saldo de três ao clicar em **Atualizar** no desktop.

```sh
python -m exemplos.interface.exemplo_gestao
python -m exemplos.interface.exemplo_gestao --web
```

### 2. Tanque com sensor Modbus simulado

```sh
python -m exemplos.automacao.exemplo_automacao --modbus
```

Desative **Sensor** e observe a bomba parar. Religue o sensor, aguarde uma leitura válida e clique em **Rearmar**. Consulte o [guia de automação](https://github.com/Romero-Softwares/pymtiger/blob/main/docs/automacao_modbus.md) para experimentar outros alarmes.

### 3. Dois sinais, uma escala de tempo

```sh
python -m exemplos.dados.exemplo_sinais
```

Compare entrada e saída com zoom e cursores sincronizados. Explore o [guia de gráficos e dados](https://github.com/Romero-Softwares/pymtiger/blob/main/docs/dados.md) para armazenar e analisar as amostras.

## Cenas 3D

![Estúdio de materiais com vidro e metal sobre piso refletivo](https://raw.githubusercontent.com/Romero-Softwares/pymtiger/v3.6.1/docs/pc/estudio.png)

| Sala ao entardecer | Maré · Ouro e cristal |
| --- | --- |
| ![Sala ao entardecer](https://raw.githubusercontent.com/Romero-Softwares/pymtiger/v3.6.1/docs/3d/sala.png) | ![Joia de ouro e cristal](https://raw.githubusercontent.com/Romero-Softwares/pymtiger/v3.6.1/docs/3d/joia.png) |

Na raiz do repositório, execute `python -m exemplos.graficos.exemplo_optica` para abrir o **Estúdio de materiais**. Veja a [galeria 3D e os comandos de cada cena](https://github.com/Romero-Softwares/pymtiger/blob/main/docs/motor_3d.md).

## Documentação

[Guias por assunto](https://github.com/Romero-Softwares/pymtiger/blob/main/docs/index.md) · [Cenas 3D](https://github.com/Romero-Softwares/pymtiger/blob/main/docs/motor_3d.md) · [Histórico](https://github.com/Romero-Softwares/pymtiger/blob/main/CHANGELOG.md) · [Contribuições](https://github.com/Romero-Softwares/pymtiger/blob/main/CONTRIBUTING.md) · [PyPI](https://pypi.org/project/pymtiger/)

Veja os [exemplos por categoria](https://github.com/Romero-Softwares/pymtiger/blob/v3.6.1/exemplos/README.md)
e a [referência da API](https://github.com/Romero-Softwares/pymtiger/blob/v3.6.1/docs/api.md).

Para gerar os pacotes a partir do código-fonte, execute `python -S backend.py`
na raiz do projeto e instale o wheel com
`python -m pip install dist/pymtiger-3.6.1-py3-none-any.whl`.

Copyright (c) 2026 MTD Softwares. A PyMTiger é distribuída sob a
[Apache License 2.0](https://github.com/Romero-Softwares/pymtiger/blob/v3.6.1/LICENSE) (`Apache-2.0`).
