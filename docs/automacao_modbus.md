# Automação e telemetria industrial

[Todos os guias](index.md) · Execute os exemplos na raiz do repositório.

## Automação industrial com tanque simulado

Execute `python -m exemplos.automacao.exemplo_automacao` e mantenha a página aberta. A cada
atualização, o simulador calcula o novo nível conforme o consumo e o estado
da bomba B01. O `FillController` liga a bomba em 30% e a desliga em 80%.
Entre esses limites ela mantém o estado anterior.

Para testar o bloqueio, desligue **Sensor** por três segundos. A bomba para
quando a leitura expira. Religue o sensor, aguarde uma leitura e clique em
**Rearmar**. Para testar o alarme, ative **Simular nível alto** e depois
desative a opção. O rearme fica disponível quando o nível cai abaixo de 87%.
Se o nível ainda estiver acima de 30%, a bomba aguarda a próxima partida.

Para usar Modbus TCP local, execute `python -m exemplos.automacao.exemplo_automacao --modbus`.
O simulador abre uma porta dinâmica em `127.0.0.1`. O cliente lê o nível
percentual do LT01 na unidade 1, função 04, endereço 0. Desligue **Sensor**
e aguarde a próxima atualização. A conexão cai e a B01 para nesse ciclo.
Religue **Sensor** para reconectar. Mesmo a 30% ou menos, a bomba só volta
a ligar após uma leitura válida sem alarme e um clique em **Rearmar**.

Ative **ID de transação incorreto** para o LT01 responder com o ID anterior.
A B01 para na primeira resposta rejeitada. Desative a opção e aguarde
**Rearme disponível**. Com o nível a 30% ou menos, clique em **Rearmar**
para religar a bomba.

O exemplo só simula a saída e não escreve em equipamentos. O ciclo depende
das consultas do navegador.

Para gravar o nível do LT01 em SQLite, use o primeiro comando e mantenha
o painel aberto durante a simulação. Encerre com Ctrl+C e execute o segundo
comando para exportar o histórico completo em ordem cronológica.

```sh
python -m exemplos.automacao.exemplo_automacao --modbus --historico coleta.sqlite3
python -m exemplos.automacao.exemplo_automacao --historico coleta.sqlite3 --exportar lt01.csv
```

O CSV registra horário Unix em segundos, origem, nível em porcentagem e
qualidade. Uma falha de leitura produz valor vazio e qualidade `bad`.
O exportador abre o banco somente para leitura e exige um nome novo para o CSV.
Se o SQLite falhar ou o horário se repetir para o LT01, o painel contabiliza
a gravação perdida e a simulação continua sem reenvio. Em caso de repetição,
o banco mantém a primeira leitura.

## Aquisição serial e Modbus

Execute `python -c "import pymtiger as p; print(p.serial_ports())"` para
listar portas candidatas sem abri-las. Confira a identificação no sistema
e o mapa de endereços do instrumento antes de conectar.

Windows e Linux usam o driver serial do sistema para USB CDC e FTDI
com porta virtual (COM ou /dev/ttyUSB*, /dev/ttyACM*).
Para RS-232 use uma interface elétrica compatível. Para RS-485 sem eco
local, a direção automática é o padrão. Em portas virtuais ou nativas,
use `rs485_rts=True` para transmitir com RTS ativo ou `False` para
polaridade inversa. Os atrasos `delay_before_tx` e `delay_before_rx`
são em segundos. O segundo começa após o driver esvaziar a saída.
A drenagem do driver pode ultrapassar o timeout. Confira a temporização
no equipamento. Essas opções funcionam em SerialPort e ModbusClient.rtu.

Para acesso direto FTDI, instale o driver nativo D2XX (ftd2xx.dll ou libftd2xx.so).
Use `SerialPort("d2xx://FT123456")` ou `ModbusClient.rtu("d2xx://FT123456")`
com o número de série real. D2XX não oferece RTS manual nesta API.

Para USB genérico, disponibilize libusb-1.0.dll ou libusb-1.0.so.0 ao sistema
e use um driver compatível. A interface deve estar disponível na configuração
ativa. Confira VID, PID e endpoints bulk (padrão) ou `transfer="interrupt"`
no manual. Use `serial=` se houver dispositivos iguais. Exemplo de leitura
com identificadores ilustrativos:

```python
from pymtiger import USBDevice

with USBDevice(0x1234, 0x5678, interface=0, ep_in=0x81, ep_out=0x02) as usb:
    print(usb.read(64))
```

`read` retorna até o tamanho solicitado. `write` envia bytes e sinaliza
escrita parcial. `exchange(dados, tamanho)` combina as operações sob o
mesmo bloqueio. O timeout vale por transferência. Não há interpretação HID.

```python
from pymtiger import ModbusClient

with ModbusClient.rtu("COM7", baudrate=19200, parity="E", stopbits=1,
                      timeout=0.5, unit=1) as device:
    print(device.read_registers(0, 2))  # holding, função 03
    print(device.read_bits(0, 8, inputs=True))  # entradas discretas, 02
    print(device.sample("temperatura", 4, inputs=True, scale=0.1))  # 04
```

Os endereços começam em zero. Cada registrador é um inteiro sem sinal de
16 bits. Leia até 125 registradores ou 2000 bits por chamada.
`read_bits(0)` lê uma bobina (01). As funções `write_coil(0, True)` (05)
e `write_register(2, 42)` (06) exigem `allow_write=True` na conexão.
Confira a função de cada saída antes de habilitar a escrita. Em caso de
timeout de escrita, verifique o estado no equipamento antes de repetir.
Erros de transporte e quadros inválidos encerram a conexão. Exceções do
equipamento geram `ModbusError` com o atributo `code`.

Para protocolos próprios, `SerialPort("COM7", baudrate=9600, timeout=1)`
usa 8N1 por padrão e aceita `with`. Use `write(bytes)`, `read_exact(n)`
ou `exchange(bytes, n)` para enviar e receber uma resposta de tamanho fixo.
O padrão RTU é 9600 8E1. Use uma conexão por barramento.

Para aquisição TCP contínua, ajuste o IP de exemplo. O cliente TCP usa
porta 502 por padrão, sem autenticação ou criptografia. Use em rede confiável.

```python
import asyncio
from pymtiger import DataStream, ModbusClient, poll_modbus

async def main():
    stream = DataStream().start()
    def connect():
        return ModbusClient.tcp("192.0.2.10", unit=1, timeout=1)

    def samples():
        return poll_modbus(connect, "pressao", 0, interval=0.2, scale=0.01)

    task = asyncio.create_task(stream.acquire(samples, retries=3))
    try:
        while not task.done():
            await asyncio.sleep(0.1)
            for sample in stream.tick():
                print(sample.timestamp, sample.source, sample.value)
        await task
    finally:
        stream.stop()
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)

asyncio.run(main())
```

A consulta acontece fora da thread do loop. O intervalo é contado após
cada leitura. Para RTU, troque a fábrica de conexão por `ModbusClient.rtu`
com os parâmetros do instrumento. Consulte as [especificações Modbus](https://www.modbus.org/modbus-specifications)
para os formatos de mensagens.

## Painéis e telemetria

![Estação de bombeamento com instrumentos sobre painéis em gradiente](https://raw.githubusercontent.com/Romero-Softwares/pymtiger/v3.1.1/docs/galeria/preview.png)

No Windows, execute `python -c "from tools.galeria_pc import exemplos; exemplos()"`
na raiz do repositório para recriar o painel em PNG e SVG e as três imagens 3D.
O gerador usa os dados simulados de `app.py` e os acabamentos de `exemplos/graficos/exemplo_acabamento.py`.

Execute `python -m exemplos.automacao.exemplo_motor` e selecione **Alarme** ou **Perder sinal** para observar as mudanças no medidor e no gráfico.

### Componentes e telemetria

```python
from time import time
from pymtiger import Dashboard, Equipment, Inbox, Sample, Telemetry, Tank, Trend

level = Telemetry("Reservatório", "%", 0, 100, warning=75, alarm=90, ttl=5, hysteresis=3)
queue = Inbox(level, capacity=128)
board = Dashboard("Água")
pump = Equipment("B01", "pump")
board.group("Entrada", pump, Tank(level), Trend(level))
board.selector("Bomba", pump.modes, lambda mode: setattr(pump, "mode", mode))
board.button("Reconhecer", level.acknowledge)
queue.put(Sample(time(), 92, "simulador"))
queue.drain()
board.run(queue.drain)
```

- Cada grupo começa em nova linha. Use `pump`, `valve`, `motor` ou `pipe`. O seletor percorre opções no navegador e nas janelas nativas. Registre as ações antes de abrir a janela.
- Use uma fila por sinal. Produtores chamam `put`. A interface chama `drain` periodicamente mesmo sem dados. A fila descarta a chegada mais antiga quando cheia e contabiliza em `dropped`. Sem fila, chame `expire()` em cada ciclo. O navegador só executa o ciclo durante consultas.

### Exportar um painel em SVG

Salve o código em `motor.py` e execute `python motor.py` para gerar `motor.svg` na pasta atual.

```python
from pymtiger import DARK, Dashboard, Gauge, Signal, Trend

rpm = Signal("Motor M01", "rpm", 0, 3000, warning=2400, alarm=2800)
for valor in (1200, 1500, 1800, None, 2200, 2650):
    rpm.push(valor)

painel = Dashboard("Linha 01", Gauge(rpm, icon="motor"), Trend(rpm),
                   theme=DARK.customize(accent="#00E5FF"))
painel.save("motor.svg")
```

Cada chamada a `painel.svg()` lê o estado atual. Use `None` para abrir uma lacuna no histórico. Os limites superiores incluem o valor indicado. A escala visual é limitada, mas a leitura fora da escala continua identificada.

### Ações em Python

Continue o exemplo para simular uma mudança de velocidade.

```python
painel.button("Simular alarme", lambda: rpm.push(2900))
painel.button("Restaurar", lambda: rpm.push(1500))
painel.run()
```
