import csv
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from struct import unpack
from unittest.mock import patch
from xml.etree import ElementTree

from exemplos.automacao.exemplo_automacao import criar_painel, exportar_historico, simular_modbus
from pymtiger import FillController, ModbusClient, ModbusError, Sample, Telemetry


class FillControllerTests(unittest.TestCase):
    def setUp(self):
        self.now = 100
        self.level = Telemetry("Nível", "%", 0, 100, ttl=3, alarm=90,
                               warning=75, hysteresis=3, clock=lambda: self.now)
        self.pump = FillController(self.level, start=30, stop=80)

    def read(self, value, quality="good"):
        self.now += 1
        return self.pump.update(Sample(self.now, value, "LT01", quality))

    def test_limits(self):
        for start, stop in [(-1, 70), (40, 40), (50, 40), (30, 90), (30, 101)]:
            with self.subTest(start=start, stop=stop), self.assertRaises(ValueError):
                FillController(self.level, start=start, stop=stop)

    def test_hysteresis_and_out_of_order_sample(self):
        for value, running in [(45, False), (30, True), (31, True), (79, True),
                               (80, False), (79, False), (31, False), (29, True)]:
            self.assertEqual(self.read(value), running)
        self.assertTrue(self.pump.update(Sample(self.now - 1, 96)))
        self.assertIsNone(self.pump.fault)

    def test_invalid_reading_latches_until_reset(self):
        for value, quality, reason in [(None, "good", "Sem dados"),
                                       (20, "bad", "Sem dados"),
                                       (20, "uncertain", "Sem dados"),
                                       (-1, "good", "Fora da escala"),
                                       (101, "good", "Fora da escala")]:
            with self.subTest(value=value, quality=quality):
                self.assertTrue(self.read(20))
                self.assertFalse(self.read(value, quality))
                self.assertEqual(self.pump.fault, reason)
                self.assertFalse(self.pump.reset())
                self.assertFalse(self.read(20))
                self.assertTrue(self.pump.reset())
                self.assertTrue(self.pump.running)
                self.assertIsNone(self.pump.fault)

    def test_alarm_acknowledgement_does_not_reset(self):
        self.assertTrue(self.read(25))
        self.assertFalse(self.read(90))
        self.assertTrue(self.level.acknowledge())
        self.assertFalse(self.pump.reset())
        self.assertFalse(self.read(87))
        self.assertFalse(self.pump.reset())
        self.assertFalse(self.read(None))
        self.assertEqual(self.pump.fault, "Alarme")
        self.assertFalse(self.read(50))
        self.assertTrue(self.pump.reset())
        self.assertFalse(self.pump.running)
        self.assertTrue(self.read(30))

    def test_expiration_even_when_next_sample_arrives(self):
        self.assertTrue(self.read(15))
        self.now += 2
        self.assertTrue(self.pump.update())
        self.assertFalse(self.read(16))
        self.assertEqual(self.pump.fault, "Sem dados")
        self.assertTrue(self.pump.reset())
        self.now += self.level.ttl
        self.assertFalse(self.pump.reset())
        self.assertFalse(self.pump.running)
        self.assertIsNone(self.level.value)

    def test_simulated_cycle_and_panel_controls(self):
        board, tick = criar_painel(clock=lambda: self.now)

        def advance(seconds):
            for _ in range(seconds):
                self.now += 1
                tick()

        self.assertIn("Bomba ligada", board.status)
        advance(5)
        self.assertIn("Bomba desligada", board.status)
        advance(10)
        self.assertIn("Bomba ligada", board.status)
        board.actions["Sensor"]()
        advance(3)
        self.assertIn("Bloqueio · Sem dados", board.status)
        self.assertIn("Falha", list(ElementTree.fromstring(board.svg()).itertext()))
        board.actions["Sensor"]()
        advance(1)
        self.assertIn("Rearme disponível", board.status)
        board.actions["Rearmar"]()
        self.assertNotIn("Bloqueio", board.status)
        board.actions["Simular nível alto"]()
        advance(1)
        self.assertIn("Bloqueio · Alarme", board.status)
        board.actions["Rearmar"]()
        self.assertIn("Bloqueio · Alarme", board.status)
        board.actions["Simular nível alto"]()
        advance(2)
        board.actions["Rearmar"]()
        self.assertNotIn("Bloqueio", board.status)
        self.assertIn("Bomba desligada", board.status)


class ModbusFillTests(unittest.TestCase):
    def setUp(self):
        self.now = 100

    def advance(self, tick, seconds=1):
        for _ in range(seconds):
            self.now += 1
            tick()

    def test_modbus_history_preserves_gap_and_recovery_after_reopen(self):
        with TemporaryDirectory() as folder:
            db = Path(folder) / "lt01.db"
            output = Path(folder) / "lt01.csv"
            with simular_modbus() as read:
                board, tick = criar_painel(clock=lambda: self.now, ler_modbus=read, historico=db)
                board.actions["Sensor"]()
                self.advance(tick, 2)
                board.actions["Sensor"]()
                self.advance(tick)
                self.assertIn("Rearme disponível", board.status)
                board.actions["Rearmar"]()
                self.assertIn("Bomba ligada", board.status)
            exportar_historico(db, output)
            with output.open(encoding="utf-8", newline="") as stream:
                self.assertEqual(list(csv.reader(stream)), [
                    ["timestamp", "source", "value", "quality"],
                    ["100.0", "LT01", "30.0", "good"],
                    ["101.0", "LT01", "", "bad"],
                    ["102.0", "LT01", "", "bad"],
                    ["103.0", "LT01", "30.0", "good"],
                ])
            with self.assertRaises(FileExistsError):
                exportar_historico(db, output)

    def test_export_rejects_unrelated_database_without_modifying_it(self):
        with TemporaryDirectory() as folder:
            db = Path(folder) / "outro #1.db"
            output = db.with_suffix(".csv")
            with closing(sqlite3.connect(db)) as conn:
                conn.execute("CREATE TABLE outro (id INTEGER)")
            original = db.read_bytes()
            with self.assertRaises(sqlite3.OperationalError):
                exportar_historico(db, output)
            self.assertEqual(db.read_bytes(), original)
            self.assertFalse(output.exists())

    def test_duplicate_time_counts_lost_reading(self):
        with TemporaryDirectory() as folder:
            db = Path(folder) / "lt01.db"
            board, tick = criar_painel(clock=lambda: self.now, historico=db)
            tick()
            self.assertIn("Falhas de gravação no histórico · 1", board.status)

    def test_storage_failure_keeps_modbus_interlock_and_reports_loss(self):
        with TemporaryDirectory() as folder, simular_modbus() as read:
            board, tick = criar_painel(clock=lambda: self.now, ler_modbus=read, historico=folder)
            board.actions["Sensor"]()
            self.advance(tick)
            self.assertIn("Bomba desligada", board.status)
            self.assertIn("Falhas de gravação no histórico · 2", board.status)

    def test_tcp_wrong_transaction_requires_fresh_reading_and_manual_restart(self):
        headers = []

        def observe_reply(fmt, data):
            fields = unpack(fmt, data)
            if fmt == ">HHH":
                headers.append(fields)
            return fields

        with patch("pymtiger.modbus.unpack", observe_reply):
            self.check_invalid_reply("ID de transação incorreto")
        # Pedidos 1, 2 na primeira conexão e 1 em cada reconexão.
        self.assertEqual(headers, [(1, 0, 5), (1, 0, 5), (0, 0, 5), (1, 0, 5)])

    def test_tcp_wrong_unit_requires_fresh_reading_and_manual_restart(self):
        tcp = ModbusClient._tcp
        replies = []

        def observe_reply(client, request):
            reply = tcp(client, request)
            replies.append((request[0], *unpack(">BBBH", reply)))
            return reply

        with patch.object(ModbusClient, "_tcp", observe_reply):
            self.check_invalid_reply("ID de unidade incorreto")
        # Unidade solicitada, unidade recebida, função, bytes e nível.
        self.assertEqual(replies, [(1, 1, 4, 2, 30), (1, 2, 4, 2, 40),
                                   (1, 2, 4, 2, 35), (1, 1, 4, 2, 30)])

    def test_tcp_wrong_function_requires_fresh_reading_and_manual_restart(self):
        tcp = ModbusClient._tcp
        replies = []

        def observe_reply(client, request):
            reply = tcp(client, request)
            replies.append((request[1], *unpack(">BBBH", reply)))
            return reply

        with patch.object(ModbusClient, "_tcp", observe_reply):
            self.check_invalid_reply("Função 03 em vez de 04")
        self.assertEqual(replies, [(4, 1, 4, 2, 30), (4, 1, 3, 2, 40),
                                   (4, 1, 3, 2, 35), (4, 1, 4, 2, 30)])

    def check_invalid_reply(self, action):
        with patch.object(ModbusClient, "tcp", wraps=ModbusClient.tcp) as connect, \
                simular_modbus() as read:
            board, tick = criar_painel(clock=lambda: self.now, ler_modbus=read)
            level = board.widgets[0].signal
            self.assertIn("Bomba ligada", board.status)
            board.actions[action]()
            for cycle in (101, 102):
                self.advance(tick)
                self.assertEqual(level.latest, Sample(cycle, None, "LT01", "bad"))
                self.assertIn("Bomba desligada", board.status)
                self.assertIn("Bloqueio · Sem dados", board.status)
                self.assertNotIn("Rearme disponível", board.status)
                board.actions["Rearmar"]()
                self.assertIn("Bloqueio · Sem dados", board.status)
                self.assertIn("Bomba desligada", board.status)

            board.actions[action]()
            board.actions["Rearmar"]()  # Desativar a falha não fornece uma leitura.
            self.assertIn("Bloqueio · Sem dados", board.status)
            self.advance(tick)
            self.assertEqual(connect.call_count, 3)
            self.assertEqual(level.latest, Sample(103, 30, "LT01"))
            self.assertIn("Bomba desligada", board.status)
            self.assertIn("Bloqueio · Sem dados", board.status)
            self.assertIn("Rearme disponível", board.status)
            board.actions["Rearmar"]()
            self.assertNotIn("Bloqueio", board.status)
            self.assertIn("Bomba ligada", board.status)

    def test_tcp_device_exception_requires_fresh_reading_and_manual_restart(self):
        read_registers = ModbusClient.read_registers
        exceptions = []

        def observe_read(client, *args, **kwargs):
            try:
                return read_registers(client, *args, **kwargs)
            except ModbusError as error:
                exceptions.append((self.now, error.code))
                raise

        with patch.object(ModbusClient, "tcp", wraps=ModbusClient.tcp) as connect, \
                patch.object(ModbusClient, "read_registers", observe_read), \
                simular_modbus() as read:
            board, tick = criar_painel(clock=lambda: self.now, ler_modbus=read)
            level = board.widgets[0].signal
            self.assertIn("Bomba ligada", board.status)
            board.actions["Exceção Modbus"]()
            for cycle in (101, 102):
                self.advance(tick)
                self.assertEqual(level.latest, Sample(cycle, None, "LT01", "bad"))
                self.assertIn("Bomba desligada", board.status)
                self.assertIn("Bloqueio · Sem dados", board.status)
                self.assertNotIn("Rearme disponível", board.status)
                board.actions["Rearmar"]()
                self.assertIn("Bloqueio · Sem dados", board.status)
            self.assertEqual(exceptions, [(101, 0x04), (102, 0x04)])

            board.actions["Exceção Modbus"]()
            board.actions["Rearmar"]()  # Ainda não houve nova leitura.
            self.assertIn("Bloqueio · Sem dados", board.status)
            self.advance(tick)
            self.assertEqual(connect.call_count, 1)
            self.assertEqual(level.latest, Sample(103, 30, "LT01"))
            self.assertIn("Bomba desligada", board.status)
            self.assertIn("Rearme disponível", board.status)
            board.actions["Rearmar"]()
            self.assertNotIn("Bloqueio", board.status)
            self.assertIn("Bomba ligada", board.status)

    def test_tcp_late_reply_requires_fresh_reading_and_manual_restart(self):
        read_registers = ModbusClient.read_registers
        timeouts = []

        def observe_read(client, *args, **kwargs):
            try:
                return read_registers(client, *args, **kwargs)
            except TimeoutError:
                timeouts.append(self.now)
                raise

        with patch.object(ModbusClient, "read_registers", observe_read), \
                simular_modbus(timeout=0.2) as read:
            board, tick = criar_painel(clock=lambda: self.now, ler_modbus=read)
            level = board.widgets[0].signal
            self.assertIn("Bomba ligada", board.status)
            board.actions["Atrasar resposta"]()
            for cycle in (101, 102):
                self.advance(tick)
                self.assertEqual(level.latest, Sample(cycle, None, "LT01", "bad"))
                self.assertIn("Bomba desligada", board.status)
                self.assertIn("Bloqueio · Sem dados", board.status)
                self.assertNotIn("Rearme disponível", board.status)
                board.actions["Rearmar"]()
                self.assertIn("Bloqueio · Sem dados", board.status)
            self.assertEqual(timeouts, [101, 102])

            board.actions["Atrasar resposta"]()
            self.advance(tick)
            # As respostas atrasadas de 40% e 35% não valem para a nova sessão.
            self.assertEqual(level.latest, Sample(103, 30, "LT01"))
            self.assertIn("Bomba desligada", board.status)
            self.assertIn("Bloqueio · Sem dados", board.status)
            self.assertIn("Rearme disponível", board.status)
            board.actions["Rearmar"]()
            self.assertNotIn("Bloqueio", board.status)
            self.assertIn("Bomba ligada", board.status)

    def test_tcp_disconnect_and_manual_restart(self):
        with patch.object(ModbusClient, "tcp", wraps=ModbusClient.tcp) as connect, \
                simular_modbus() as read:
            board, tick = criar_painel(clock=lambda: self.now, ler_modbus=read)
            level = board.widgets[0].signal
            self.assertEqual(level.latest, Sample(100, 30, "LT01"))
            self.assertIn("Bomba ligada", board.status)
            board.actions["Sensor"]()
            self.advance(tick)  # Perda antes de vencer o TTL de três segundos.
            self.assertEqual(level.latest, Sample(101, None, "LT01", "bad"))
            self.assertIn("Bomba desligada", board.status)
            self.assertIn("Bloqueio · Sem dados", board.status)
            board.actions["Rearmar"]()
            self.assertIn("Bloqueio · Sem dados", board.status)
            self.advance(tick)
            self.assertEqual(connect.call_count, 1)

            board.actions["Sensor"]()
            self.advance(tick)
            self.assertEqual(connect.call_count, 2)
            self.assertEqual(level.latest, Sample(103, 30, "LT01"))
            self.assertIn("Bomba desligada", board.status)
            self.assertIn("Rearme disponível", board.status)
            self.assertIn("Falha", list(ElementTree.fromstring(board.svg()).itertext()))
            self.advance(tick)
            self.assertEqual(level.value, 25)
            self.assertIn("Bomba desligada", board.status)
            board.actions["Rearmar"]()
            self.assertNotIn("Bloqueio", board.status)
            self.assertIn("Bomba ligada", board.status)
            self.advance(tick, 7)
            self.assertEqual(level.value, 80)
            self.assertIn("Bomba desligada", board.status)
            self.assertEqual(connect.call_count, 2)

    def test_tcp_reconnect_with_alarm_blocks_reset(self):
        with simular_modbus() as read:
            board, tick = criar_painel(clock=lambda: self.now, ler_modbus=read)
            board.actions["Sensor"]()
            self.advance(tick)
            board.actions["Simular nível alto"]()
            board.actions["Sensor"]()
            self.advance(tick)
            board.actions["Rearmar"]()
            self.assertIn("Nível · Alarme", board.status)
            self.assertIn("Bloqueio · Sem dados", board.status)
            self.assertNotIn("Rearme disponível", board.status)
            board.actions["Simular nível alto"]()
            self.advance(tick, 2)
            self.assertIn("Rearme disponível", board.status)
            board.actions["Rearmar"]()
            self.assertNotIn("Bloqueio", board.status)
            self.assertIn("Bomba desligada", board.status)
