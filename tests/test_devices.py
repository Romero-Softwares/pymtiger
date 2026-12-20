import asyncio
from concurrent.futures import ThreadPoolExecutor
import os
import socket
import unittest
from unittest.mock import Mock, patch

from pymtiger import DataStream, ModbusClient, ModbusError, SerialPort, poll_modbus
from pymtiger.modbus import _crc


class Wire:
    def __init__(self, response):
        self.response = bytearray(response)
        self.sent = bytearray()
        self.closed = False

    def transfer(self, view, writing, timeout):
        if writing:
            self.sent.append(view[0])
        elif self.response:
            view[0] = self.response.pop(0)
        else:
            return 0
        return 1

    def close(self):
        self.closed = True


class Devices(unittest.TestCase):
    def rtu(self, hexdata, *, crc=True, **options):
        data = bytes.fromhex(hexdata)
        self.wire = Wire(data + _crc(data) if crc else data)
        backend = "_Windows" if os.name == "nt" else "_Posix"
        with patch("pymtiger.serialio." + backend, return_value=self.wire):
            client = ModbusClient.rtu("COM9", **options)
        self.addCleanup(client.close)
        return client

    def test_rtu(self):
        client = self.rtu("010304002affff")
        self.assertEqual(client.read_registers(0, 2), (42, 65535))
        self.assertEqual(self.wire.sent.hex(), "010300000002c40b")
        self.assertEqual(self.rtu("0101020501").read_bits(0, 9),
                         (True, False, True, False, False, False, False, False, True))
        self.assertEqual(self.rtu("01020101").read_bits(1, inputs=True), (True,))

    def test_bad_frames(self):
        for frame in ("010302ffff0000", "0103"):
            with self.assertRaises(OSError):
                self.rtu(frame, crc=False).read_registers(0)
            self.assertTrue(self.wire.closed)
        with self.assertRaises(ModbusError) as error:
            self.rtu("018302").read_registers(0)
        self.assertEqual(error.exception.code, 2)
        for frame in ("0203020000", "0103010000", "0104020000"):
            with self.assertRaises(OSError):
                self.rtu(frame).read_registers(0)

    def test_writes(self):
        client = self.rtu("")
        with self.assertRaises(PermissionError):
            client.write_register(0, 42)
        with self.assertRaises(ValueError):
            client.read_registers(65535, 2)
        self.assertFalse(self.wire.sent)
        self.rtu("01060002002a", allow_write=True).write_register(2, 42)
        self.rtu("01050002ff00", allow_write=True).write_coil(2, True)
        with self.assertRaises(OSError):
            self.rtu("01060002002b", allow_write=True).write_register(2, 42)

    def test_tcp(self):
        for tx in ("0001", "0002"):
            with socket.socket() as server:
                server.bind(("127.0.0.1", 0))
                server.listen()
                with ModbusClient.tcp(*server.getsockname()) as client, server.accept()[0] as peer:
                    peer.settimeout(1)
                    with ThreadPoolExecutor(1) as pool, peer.makefile("rb") as reader:
                        result = pool.submit(client.read_registers, 7, inputs=True)
                        self.assertEqual(reader.read(12).hex(), "000100000006010400070001")
                        peer.sendall(bytes.fromhex(tx + "00000005010402002a"))
                        if tx == "0001":
                            self.assertEqual(result.result(), (42,))
                        else:
                            with self.assertRaisesRegex(OSError, "TCP"):
                                result.result()

    @unittest.skipUnless(os.name == "nt", "Requer Win32")
    def test_windows(self):
        import ctypes

        def read(handle, buffer, size, count, overlap):
            buffer.raw = b"OK"
            count._obj.value = size
            return 1

        with patch("ctypes.WinDLL") as dll:
            api = dll.return_value
            api.CreateFileW.return_value = 123
            api.ReadFile.side_effect = read
            with SerialPort("COM12", parity="E", stopbits=2) as port:
                self.assertEqual(port.read_exact(2), b"OK")
                dcb = api.SetCommState.call_args.args[1]
                self.assertEqual(ctypes.sizeof(dcb), 28)
                self.assertEqual(dcb.raw[18:21], bytes([8, 2, 2]))
            api.CloseHandle.assert_called_once()

    def test_stream(self):
        stream = DataStream().start()
        client = self.rtu("010402002a")
        connect = Mock(side_effect=[TimeoutError(), client])

        async def run():
            async def once():
                source = poll_modbus(connect, "A", 0, inputs=True, scale=0.1)
                try:
                    yield await anext(source)
                finally:
                    await source.aclose()
            await stream.acquire(once, retries=1, delay=0)

        asyncio.run(run())
        sample, = stream.drain()
        self.assertEqual((sample.source, sample.value), ("A", 4.2))
        self.assertTrue(self.wire.closed)
        self.assertEqual(connect.call_count, 2)

    @unittest.skipUnless(os.name == "posix", "Requer pseudoterminal")
    def test_pty(self):
        import pty
        master, slave = pty.openpty()
        self.addCleanup(os.close, master)
        self.addCleanup(os.close, slave)
        with SerialPort(os.ttyname(slave), timeout=0.2) as port:
            os.write(master, b"OK")
            self.assertEqual(port.exchange(b"GO", 2), b"OK")
            self.assertEqual(os.read(master, 2), b"GO")
            with self.assertRaises(TimeoutError):
                port.read_exact(1)
