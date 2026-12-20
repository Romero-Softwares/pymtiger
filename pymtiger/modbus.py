"""Cliente síncrono Modbus RTU/TCP com aquisição assíncrona de telemetria."""
from contextlib import AbstractContextManager
import socket
from struct import pack, unpack
from threading import RLock
from time import monotonic, sleep, time

from .serialio import SerialPort, _remaining
from .telemetry import Sample


def _crc(data):
    crc = 0xffff
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ (0xa001 if crc & 1 else 0)
    return pack("<H", crc)


def _check(value, minimum, maximum):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f"Esperado inteiro de {minimum} a {maximum}")


class ModbusError(Exception):
    """Exceção informada pelo equipamento."""
    def __init__(self, code):
        self.code = code
        super().__init__(f"Exceção Modbus {code}")


class ModbusClient(AbstractContextManager):
    """Uma conexão por cliente. Use rtu() ou tcp(). Escritas exigem opt-in."""
    @classmethod
    def rtu(cls, port, *, unit=1, allow_write=False, **serial_options):
        _check(unit, 1, 247)
        serial_options.setdefault("parity", "E")
        return cls(SerialPort(port, **serial_options), unit, allow_write)

    @classmethod
    def tcp(cls, host, port=502, *, unit=1, timeout=1.0, allow_write=False):
        _check(unit, 1, 255)
        if not 0 < timeout <= 3600:
            raise ValueError("Timeout inválido")
        return cls(socket.create_connection((host, port), timeout), unit, allow_write)

    def __init__(self, transport, unit, allow_write=False):
        self._io = transport
        self._unit = unit
        self._writable = allow_write is True
        self._transaction = 0
        self._lock = RLock()

    def close(self):
        with self._lock:
            if self._io is not None:
                self._io.close()
                self._io = None

    def __exit__(self, *args):
        self.close()

    def _tcp(self, request):
        sock = self._io
        timeout = sock.gettimeout()
        deadline = monotonic() + timeout

        def receive(size):
            result = bytearray()
            while len(result) < size:
                sock.settimeout(_remaining(deadline))
                part = sock.recv(size - len(result))
                if not part:
                    raise ConnectionError("Resposta TCP interrompida")
                result.extend(part)
            return bytes(result)

        self._transaction = (self._transaction + 1) & 65535
        sock.sendall(pack(">HHH", self._transaction, 0, len(request)) + request)
        tx, protocol, length = unpack(">HHH", receive(6))
        if tx != self._transaction or protocol or not 3 <= length <= 254:
            raise OSError("Cabeçalho Modbus TCP inválido")
        reply = receive(length)
        sock.settimeout(timeout)
        return reply

    def _rtu(self, request, expected):
        port = self._io
        with port._lock:
            sleep(port.gap)
            port.write(request + _crc(request))
            deadline = monotonic() + port.timeout
            header = port._transfer(bytearray(2), False, deadline)
            size = 3 if header[1] & 128 else expected
            frame = header + port._transfer(bytearray(size), False, deadline)
            if _crc(frame[:-2]) != frame[-2:]:
                raise OSError("CRC Modbus inválido")
            return frame[:-2]

    def _request(self, function, address, value, size):
        _check(address, 0, 65535)
        _check(value, 0, 65535)
        writing = function in (5, 6)
        if writing and not self._writable:
            raise PermissionError("Escrita desabilitada")
        request = pack(">BBHH", self._unit, function, address, value)
        with self._lock:
            if self._io is None:
                raise ValueError("Conexão encerrada")
            try:
                if isinstance(self._io, SerialPort):
                    reply = self._rtu(request, 6 if writing else size + 3)
                else:
                    reply = self._tcp(request)
                if len(reply) == 3 and reply[:2] == bytes([self._unit, function | 128]):
                    raise ModbusError(reply[2])
                if writing:
                    if reply != request:
                        raise OSError("Confirmação de escrita inválida")
                    return
                if len(reply) != size + 3 or reply[:3] != request[:2] + bytes([size]):
                    raise OSError("Resposta Modbus incompatível")
                return reply[3:]
            except OSError:
                self.close()
                raise

    def read_registers(self, address, count=1, *, inputs=False):
        _check(address, 0, 65535)
        _check(count, 1, min(125, 65536 - address))
        data = self._request(4 if inputs else 3, address, count, count * 2)
        return unpack(f">{count}H", data)

    def read_bits(self, address, count=1, *, inputs=False):
        _check(address, 0, 65535)
        _check(count, 1, min(2000, 65536 - address))
        data = self._request(2 if inputs else 1, address, count, (count + 7) // 8)
        return tuple(bool(data[i // 8] & (1 << (i % 8))) for i in range(count))

    def write_register(self, address, value):
        self._request(6, address, value, 0)

    def write_coil(self, address, enabled):
        if type(enabled) is not bool:
            raise ValueError("Estado deve ser booleano")
        self._request(5, address, 0xff00 if enabled else 0, 0)

    def sample(self, source, address, *, scale=1.0, inputs=False):
        value, = self.read_registers(address, inputs=inputs)
        return Sample(time(), value * scale, source)


async def poll_modbus(connect, source, address, *, interval=1.0, scale=1.0, inputs=False):
    """Fábrica de conexão por sessão para DataStream.acquire."""
    import asyncio
    if not 0 < interval < float("inf"):
        raise ValueError("Intervalo inválido")
    client = await asyncio.to_thread(connect)
    try:
        while True:
            sample = await asyncio.to_thread(client.sample, source, address,
                                             scale=scale, inputs=inputs)
            yield [sample]
            await asyncio.sleep(interval)
    finally:
        await asyncio.to_thread(client.close)
