"""Enchimento simulado de um reservatório, sem conexão com equipamentos."""
from contextlib import contextmanager, nullcontext
import csv
from pathlib import Path
from sqlite3 import Error as SQLiteError
from socketserver import StreamRequestHandler, ThreadingTCPServer
from struct import pack, unpack
from threading import Thread
from time import sleep, time

from pymtiger import (Dashboard, Equipment, FillController, ModbusClient,
                      ModbusError, Sample, SampleArchive, Tank, Telemetry, Trend)


class _LT01(StreamRequestHandler):
    """Apenas leitura de um registro de entrada com o nível em %."""

    def handle(self):
        while True:
            pedido = self.rfile.read(12)
            (nivel, atraso, excecao, transacao_incorreta, unidade_incorreta,
             funcao_incorreta) = self.server.amostra
            if len(pedido) != 12 or nivel is None:
                return  # Sensor desligado interrompe a sessão sem responder.
            tx, protocolo, tamanho, unidade, funcao, endereco, quantidade = unpack(
                ">HHHBBHH", pedido)
            if (protocolo, tamanho, unidade, funcao, endereco, quantidade) != (0, 6, 1, 4, 0, 1):
                return
            if atraso:
                sleep(atraso)
            if transacao_incorreta:
                tx = (tx - 1) & 0xFFFF  # ID anterior no campo de 16 bits.
            if unidade_incorreta:
                unidade = 2  # O pedido foi dirigido ao LT01, unidade 1.
            if excecao:
                # Falha interna do dispositivo ao ler o registro de entrada.
                resposta = pack(">HHHBBB", tx, 0, 3, unidade, funcao | 0x80, 0x04)
            else:
                if funcao_incorreta:
                    funcao = 3  # Registro de retenção em resposta à leitura de entrada.
                resposta = pack(">HHHBBBH", tx, 0, 5, unidade, funcao, 2, nivel)
            try:
                self.wfile.write(resposta)
            except ConnectionError:
                return  # O cliente pode ter encerrado a sessão por timeout.
            if atraso or transacao_incorreta or unidade_incorreta or (funcao_incorreta and not excecao):
                return


@contextmanager
def simular_modbus(*, timeout=1):
    """Simula o LT01 com atraso, exceção, ID ou função incorreta."""
    with ThreadingTCPServer(("127.0.0.1", 0), _LT01) as servidor:
        servidor.daemon_threads = True
        servidor.amostra = (None, 0, False, False, False, False)
        cliente = None

        def ler_nivel(volume, *, atrasar=False, excecao=False,
                      transacao_incorreta=False, unidade_incorreta=False,
                      funcao_incorreta=False):
            nonlocal cliente
            servidor.amostra = (volume, 2 * timeout if atrasar else 0, excecao,
                                transacao_incorreta, unidade_incorreta, funcao_incorreta)
            try:
                if cliente is None:
                    if volume is None:
                        return None
                    cliente = ModbusClient.tcp(*servidor.server_address, timeout=timeout)
                nivel, = cliente.read_registers(0, inputs=True)
                return nivel
            except ModbusError:
                return None  # Resposta de exceção válida, sem nível e com a sessão ativa.
            except OSError:
                if cliente is not None:
                    cliente.close()
                    cliente = None
                # Registre a perda antes de tentar outra sessão no próximo ciclo.
                return None

        thread = Thread(target=servidor.serve_forever, kwargs={"poll_interval": 0.05})
        thread.start()
        try:
            yield ler_nivel
        finally:
            if cliente is not None:
                cliente.close()
            servidor.shutdown()
            thread.join()


def exportar_historico(historico, destino):
    """Exporta o LT01 em ordem cronológica sem substituir arquivos existentes."""
    if not Path(historico).is_file():
        raise FileNotFoundError(historico)
    destino = Path(destino)
    with SampleArchive(historico, read_only=True) as banco:
        arquivo = destino.open("x", newline="", encoding="utf-8")
        try:
            with arquivo:
                tabela = csv.writer(arquivo)
                tabela.writerow(("timestamp", "source", "value", "quality"))
                for leitura in banco.read("LT01"):
                    tabela.writerow((leitura.timestamp, leitura.source, leitura.value, leitura.quality))
        except BaseException:
            destino.unlink(missing_ok=True)
            raise


def criar_painel(clock=time, *, ler_modbus=None, historico=None):
    nivel = Telemetry("Reservatório", "%", 0, 100, warning=75, alarm=90,
                      hysteresis=3, ttl=3, clock=clock)
    controle = FillController(nivel, start=30, stop=80)
    bomba = Equipment("B01", "pump")
    painel = Dashboard("Enchimento simulado · Liga em 30% e desliga em 80%",
                       Tank(nivel), bomba, Trend(nivel))
    if ler_modbus is not None:
        painel.title += " · Modbus TCP local"
    sensor = painel.toggle("Sensor", checked=True)
    excesso = painel.toggle("Simular nível alto")
    if ler_modbus is not None:
        falhas = {
            "atrasar": painel.toggle("Atrasar resposta"),
            "excecao": painel.toggle("Exceção Modbus"),
            "transacao_incorreta": painel.toggle("ID de transação incorreto"),
            "unidade_incorreta": painel.toggle("ID de unidade incorreto"),
            "funcao_incorreta": painel.toggle("Função 03 em vez de 04"),
        }
    volume = 30
    falhas_gravacao = 0

    def exibir():
        estado = "ligada" if controle.running else "desligada"
        bomba.name = f"B01 · {estado}"
        bomba.mode = "Falha" if controle.fault else "Automático"
        painel.status = f"Nível · {nivel.state}   |   Bomba {estado}"
        if controle.fault:
            painel.status += f"   |   Bloqueio · {controle.fault}"
            if nivel.state in ("Normal", "Atenção"):
                painel.status += " · Rearme disponível"
        if falhas_gravacao:
            painel.status += f"   |   Falhas de gravação no histórico · {falhas_gravacao}"

    def rearmar():
        controle.reset()
        exibir()

    def tick():
        nonlocal volume, falhas_gravacao
        if excesso.checked:
            volume = 95
        if ler_modbus is None:
            leitura = Sample(clock(), volume, "LT01") if sensor.checked else None
        else:
            ativas = {nome: True for nome, opcao in falhas.items() if opcao.checked}
            valor = ler_modbus(volume, **ativas) if sensor.checked else ler_modbus(None)
            leitura = Sample(clock(), valor, "LT01", "bad" if valor is None else "good")
        controle.update(leitura)
        if historico is not None:
            # Cada requisição HTTP pode executar em uma thread diferente.
            try:
                with SampleArchive(historico) as banco:
                    amostra = leitura if leitura is not None else Sample(clock(), None, "LT01", "bad")
                    if not banco.append([amostra]):
                        falhas_gravacao += 1
            except SQLiteError:
                falhas_gravacao += 1
        exibir()
        # Balanço por ciclo do simulador, com consumo permanente.
        volume = max(0, min(100, volume + (10 if controle.running else -5)))

    painel.button("Rearmar", rearmar)
    tick()
    return painel, tick


if __name__ == "__main__":
    from argparse import ArgumentParser

    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--modbus", action="store_true", help="Simular LT01 por Modbus TCP local")
    parser.add_argument("--historico", type=Path, help="Banco SQLite das leituras do LT01")
    parser.add_argument("--exportar", type=Path, help="Exportar o histórico para um CSV novo e sair")
    args = parser.parse_args()
    if args.exportar:
        if not args.historico or args.modbus:
            parser.error("Use --exportar com --historico e sem --modbus")
        try:
            exportar_historico(args.historico, args.exportar)
        except (OSError, SQLiteError, ValueError, csv.Error) as erro:
            parser.error(str(erro))
        parser.exit()
    fonte = simular_modbus() if args.modbus else nullcontext()
    with fonte as ler:
        painel, tick = criar_painel(ler_modbus=ler, historico=args.historico)
        painel.run(tick)
