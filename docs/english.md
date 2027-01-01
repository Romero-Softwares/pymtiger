# PyMTiger for Android mobile apps, desktop GUIs and local web dashboards in Python

Tested with PyMTiger 3.6.1. [Measure a 500 ms motor overload](motor-overload.md) or [export standalone HTML plots and test Modbus alarms without a PLC](tasks.md). HTML export works with the installed package. The simulator requires the source tree.

[Português](index.md) · [API reference](api.md) · [Performance measurements](benchmarks.md)

Use the same Python page and callbacks in a Windows or Linux window and a local browser. For a monitoring application, collect samples in batches and reduce the data to a chart's display width.

![A sale in the browser, a desktop inventory update and a signal chart](galeria/fluxos.gif)

## Run your first app

Use Python 3.10 or later. The base package has no third-party Python dependencies.

```sh
python -m pip install pymtiger
```

Save this as `hello.py` and run `python hello.py`.

```python
from pymtiger.ui import Action, App, Field, Page


def greet(state, fields):
    return f"Hello, {fields['name']}!"


app = App("Welcome", Page("Home",
    fields=(Field("name", "Name", required=True),),
    actions=(Action("Greet", greet),),
))

if __name__ == "__main__":
    app.run("web")
```

Open http://127.0.0.1:8000/, enter `Ada` and click **Greet**. You should see **Hello, Ada!** Stop the server with Ctrl+C. To try the desktop version, change the last line to `app.run("desktop")` and run the file again. Linux desktops using X11 need the X11, Cairo and librsvg system libraries.

## Inspect a signal without opening a window

Run this snippet in a Python shell. A short spike can disappear if you only keep every other sample. `envelope` keeps the extremes of each block in acquisition order.

```python
from pymtiger import LivePlot

plot = LivePlot("Probe", "V", -10, 10, capacity=1024)
plot.extend([0.0, 9.0, 0.0, -2.0, 1.0, 2.0, 3.0, 4.0])
points = list(plot.envelope(2))
print(points)
```

Look for both `9.0` and `-2.0` in the first block. For a continuous feed, see the [streaming guide](dados.md).

## Try the source demos

Download the [source archive](https://github.com/Romero-Softwares/pymtiger/archive/refs/heads/main.zip) and run these commands from the extracted project root. The wheel contains the library. The demos and their detailed Portuguese guides live in the repository.

| Demo | Command | What to try |
| --- | --- | --- |
| [SQLite inventory](erp_sqlite.md) | `python -m exemplos.interface.exemplo_gestao` | Run the same command with `--web` in a second terminal. After a browser sale, click **Atualizar** on the desktop to refresh stock. |
| [Simulated Modbus tank](automacao_modbus.md) | `python -m exemplos.automacao.exemplo_automacao --modbus` | Switch **Sensor** off for three seconds and watch the pump stop. Restore the sensor and click **Rearmar** after a valid reading. |
| [Signal viewer](dados.md) | `python -m exemplos.dados.exemplo_sinais` | Zoom in and compare input and output on a shared time axis. |
| [3D material studio](motor_3d.md) | `python -m exemplos.graficos.exemplo_optica` | Inspect glass and metal on a reflective floor. |

![Glass and metal in the material studio](pc/estudio.png)
