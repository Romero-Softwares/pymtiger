# Tarefas com PyMTiger / PyMTiger tasks

Python 3.10+, PyMTiger 3.6.1 · [API](api.md) · [Índice](index.md) · [English](english.md)

Use `python -m pip install pymtiger==3.6.1`. Salve cada bloco como demo.py e rode `python demo.py`. Run each block separately in a writable directory. Modbus needs the [source tree](https://github.com/Romero-Softwares/pymtiger/tree/v3.6.1), as do the full demos linked below.

## Como exportar gráficos interativos para HTML offline / How to export interactive Python plots to standalone HTML

Use `scope_html` para gravar os dois canais no mesmo arquivo. Passe `None` quando faltar uma leitura. The file contains both signals and the viewer. JavaScript must be enabled, even offline. [Código / Source](../pymtiger/scope.py)

[Motor em português](inspecao-sinais.md) · [English walkthrough](motor-overload.md) · [Demo](../exemplos/graficos/exemplo_motor.py)

Abra traces.html com JavaScript ativo. A segunda leitura de B está ausente. Open traces.html offline in a browser. Compare the gap in B with the zero in A.

```python
from pathlib import Path
from pymtiger import LivePlot, scope_html

a = LivePlot("A", "V", -1, 5)
b = LivePlot("B", "V", -1, 5)
a.extend([1, 0, 2])
b.extend([1, None, 2])
Path("traces.html").write_text(scope_html(a, b, rate=10), encoding="utf8")
```

## Android

[Perfil](perfil-android.md) · [Build](roteiro-mobile.md) · [Demo](../exemplos/mobile/temas.py)

O pip instala o pacote Python. Com Python 3.11+ e o perfil TOML, configure PYMTIGER_ANDROID_HOST para a pasta exemplos/mobile/android do checkout. Instale JDK 21, Gradle 8.7, SDK com plataforma e Build Tools do perfil e NDK. Execute na pasta do app.

Pip provides the Python library. Building also requires the Android host from the checkout and the development tools above. Run the diagnostic from the project directory, fix missing tools, then build an installable APK or an AAB for distribution. A successful import alone cannot verify signing or device compatibility.

```sh
python -m pymtiger doctor android
python -m pymtiger build apk
python -m pymtiger build aab
```

## Formulário / Shared form

[Interfaces](interfaces.md) · [Demo](../exemplos/interface/exemplo_gestao.py)

O callback retorna Ada nos dois modos. Troque web por desktop para abrir uma janela no Windows ou Linux. The callback returns Ada in both modes. For interactive use uncomment the last line and open localhost:8000. Linux X11 windows need X11, Cairo and librsvg.

```python
from pymtiger.ui import App, Page, Field, Action

def show(state, fields):
    return fields["name"]

app = App("Demo", Page("Home", fields=(Field("name", "Name"),),
                       actions=(Action("Show", show),)))
assert show({}, {"name": "Ada"}) == "Ada"
# app.run("web")
```

## Como simular alarmes Modbus sem um CLP físico / How to test Modbus alarms in Python without a physical PLC

Use o simulador Modbus TCP do repositório em localhost. Uma leitura de 95 supera o limite de 90. A exceção devolve `None`. Se as duas verificações passarem, o programa termina sem imprimir nada. Both assertions should pass silently. This checks the threshold and error handling only. It cannot validate wiring or PLC timing.

[Alarmes](automacao_modbus.md) · [Demo](../exemplos/automacao/exemplo_automacao.py)

Na raiz do repositório, simule nível alto e uma exceção do sensor. Run from the checkout root with loopback enabled. The first reading trips a high alarm. The exception yields no reading. No physical PLC is involved.

```python
from exemplos.automacao.exemplo_automacao import simular_modbus

with simular_modbus() as read:
    assert read(95) > 90
    assert read(95, excecao=True) is None
```

## Estoque / Inventory

[SQLite](erp_sqlite.md) · [Demo](../exemplos/interface/exemplo_gestao.py)

Grave três unidades e retire uma. Requires Python SQLite support and a writable directory. Two units remain in this temporary database.

```python
from tempfile import TemporaryDirectory
from pathlib import Path
from pymtiger.business import SQLiteStore

with TemporaryDirectory() as folder:
    store = SQLiteStore(Path(folder) / "stock.db")
    with store.transaction() as db:
        db.execute("CREATE TABLE stock (sku TEXT PRIMARY KEY, qty INTEGER)")
        db.execute("INSERT INTO stock VALUES ('M', 3)")
        db.execute("UPDATE stock SET qty=qty-1 WHERE sku='M' AND qty>0")
        assert db.execute("SELECT qty FROM stock").fetchone()[0] == 2
```

## Telemetria / Live gaps

[Captura](captura-continua.md) · [Dados](dados.md) · [Demo](../exemplos/dados/exemplo_coleta.py)

Insira None a cada perda para manter a posição. Push one value per tick, including missing readings. A bounded buffer discards old samples on every platform.

```python
from pymtiger import LivePlot

signal = LivePlot("I", "A", 0, 10, capacity=8)
for value in [2, None, 0]:
    signal.push(value)
assert signal.sample(1) is None and signal.sample(2) == 0
```

## Cena 3D / CPU rendering

[3D](motor_3d.md) · [Benchmark](../tools/benchmark_scene_cpu.py)

Meça um quadro local em segundos. Compare várias execuções na mesma resolução. This CPU timing includes startup. It gives no GPU or cross-machine guarantee.

```python
from time import perf_counter
from pymtiger import Mesh, Scene3D

scene = Scene3D()
scene.add(Mesh.torus(segments=16, sides=8))
start = perf_counter()
frame = scene.render_pc(width=128, height=128, driver="cpu")
assert frame is not None
print(perf_counter() - start)
```

## Assistência consentida / Consented remote support

[Remote](remote.md) · [Demo](../exemplos/remote/local.py)

Antes do aceite não há quadro. A simulação dispensa tela e rede. Consulte o guia para o teste separado em localhost com certificados. Dois PCs físicos e desempenho de rede continuam pendentes.

The synthetic session withholds frames until approval. The separate loopback procedure uses certificates. Hardware capture, input permissions and latency on two real PCs require independent checks.

```python
from pymtiger.remote import RemoteSession, Synthetic

session = RemoteSession(Synthetic(), None)
session.request("demo")
assert session.snapshot() is None
session.approve()
assert session.snapshot() is not None
```
