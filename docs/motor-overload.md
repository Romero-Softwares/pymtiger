# How to measure a 500 ms motor overload in Python

Tested with PyMTiger 3.6.1. Compare synchronized plots using the load events. In the short example the current is already 8 A at index 2. Counting samples above 10 A would give only 250 ms. The trigger finds A at index 1. The known release event gives B at index 3, so (3 − 1) / 4 Hz = 0.5 s.

Use PyMTiger to plot current, voltage and shaft speed on one time axis. Put cursor A at load application and B at release. In this simulated run the difference is 500 ms. The 10 A rising edge locates the start. Current settles below that threshold while the load is still applied.

[Português](inspecao-sinais.md) · [API](api.md) · [More tasks](tasks.md)

## Installed package

Use Python 3.10+ and run `python -m pip install pymtiger==3.6.1`. Save as `motor.py` in a writable directory and run `python motor.py`. This four-point illustration uses 4 Hz.

```python
from pathlib import Path
from pymtiger import LivePlot, ScopeTrigger, Tooltip, scope_html

amps = LivePlot("I", "A", 0, 14)
volts = LivePlot("U", "V", 0, 25)
rpm = LivePlot("Speed", "rpm", 0, 2000)
trigger = ScopeTrigger(10, before=1, after=2)
amps.extend([3, 12, 8, 3])
volts.extend([24, 21, 22, 24])
rpm.extend([1800, 1700, None, 1600])
bounds = trigger.poll(amps)
assert bounds == (0, 4) and trigger.index == 1
release = 3
print((release - trigger.index) * 1000 / 4, "ms")
page = scope_html(amps, volts, rpm, rate=4, bounds=bounds,
                  markers=[(1, "Load"), (release, "Release")],
                  tooltip=Tooltip("Motor", padding=12))
Path("motor.html").write_text(page, encoding="utf-8")
```

Expected output is `500.0 ms`. Copy motor.html to another computer and open it offline with JavaScript enabled. The missing speed at index 2 is a gap. Zero would mean a stopped shaft.

## Full simulation from source

Download [v3.6.1](https://github.com/Romero-Softwares/pymtiger/archive/refs/tags/v3.6.1.zip) and extract it. From its root run `python -m exemplos.graficos.exemplo_motor --html` for saidas/motor.html without a display. For the [desktop example](https://github.com/Romero-Softwares/pymtiger/blob/v3.6.1/exemplos/graficos/exemplo_motor.py) run `python -m exemplos.graficos.exemplo_motor` in a Windows desktop session or Linux with a graphical display (X11 or XWayland). A missing exemplos module usually means the working directory is wrong.

At 1 kHz each trace has 4,001 points from 0 through 4 s. Select **Carga**, press A, select **Alívio**, press B. At sample 1,500 check 12 A × 21 V = 252 W. The markers at 1.5 and 2.0 s span 500 ms. Zoom in on **Falha E-01**. Only speed is missing at indices 2,700–2,799 inclusive.

Press Home before exporting the entire CSV. Expect 100 empty speed cells. Use **Salvar vista** to transfer zoom and cursors. On the second PC reload the same capture and choose **Abrir vista** with that JSON. JSON alone contains no signal samples.
