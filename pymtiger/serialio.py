"""Serial binária para portas nativas e conversores USB com driver VCP."""
import os
import re
from contextlib import AbstractContextManager
from threading import RLock
from time import monotonic, sleep
from math import ceil


def serial_ports():
    """Lista portas candidatas sem abrir os dispositivos."""
    if os.name == "nt":
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DEVICEMAP\SERIALCOMM") as key:
                return sorted({winreg.EnumValue(key, i)[1]
                               for i in range(winreg.QueryInfoKey(key)[1])})
        except FileNotFoundError:
            return []
    from glob import glob
    return sorted({p for pattern in ("ttyUSB*", "ttyACM*", "ttyS*", "cu.*")
                   for p in glob("/dev/" + pattern)})


def _remaining(deadline):
    left = deadline - monotonic()
    if left <= 0:
        raise TimeoutError("Prazo de comunicação esgotado")
    return left


class SerialPort(AbstractContextManager):
    """8 bits, sem controle de fluxo. Timeout em segundos por operação."""
    def __init__(self, port, baudrate=9600, *, parity="N", stopbits=1, timeout=1.0,
                 rs485_rts=None, delay_before_tx=0, delay_before_rx=0):
        if (type(baudrate) is not int or not 0 < baudrate <= 0xffffffff
                or parity not in ("N", "E", "O") or stopbits not in (1, 2)
                or not 0 < timeout <= 3600 or type(stopbits) is not int
                or (rs485_rts is not None and type(rs485_rts) is not bool)
                or not 0 <= delay_before_tx < timeout or not 0 <= delay_before_rx < timeout
                or (rs485_rts is None and (delay_before_tx or delay_before_rx))):
            raise ValueError("Configuração serial inválida")
        self.timeout = timeout
        self.gap = 0.00175 if baudrate > 19200 else 3.5 * (9 + (parity != "N") + stopbits) / baudrate
        self._lock = RLock()
        backend = _Windows if os.name == "nt" else _Posix
        if isinstance(port, str) and port.startswith("d2xx://"):
            port = port[7:]
            if not port or "\x00" in port or rs485_rts is not None:
                raise ValueError("D2XX exige número de série e direção automática")
            backend = _D2XX
        self._tx = rs485_rts
        self._before_tx = delay_before_tx
        self._before_rx = delay_before_rx
        self._io = backend(port, baudrate, parity, stopbits)
        if self._tx is not None:
            try:
                self._io.rts(not self._tx)
            except BaseException:
                self.close()
                raise

    def _transfer(self, data, writing, deadline):
        if self._io is None:
            raise ValueError("Porta fechada")
        view = memoryview(data)
        while view:
            n = self._io.transfer(view, writing, _remaining(deadline))
            if not n:
                raise TimeoutError("Transferência serial incompleta")
            view = view[n:]
        return len(data) if writing else bytes(data)

    def read_exact(self, size):
        with self._lock:
            return self._transfer(bytearray(size), False, monotonic() + self.timeout)

    def write(self, data):
        with self._lock:
            payload = bytearray(memoryview(data))
            deadline = monotonic() + self.timeout
            if self._tx is None or self._io is None or not payload:
                return self._transfer(payload, True, deadline)
            try:
                self._io.rts(self._tx)
                if self._before_tx:
                    sleep(self._before_tx)
                count = self._transfer(payload, True, deadline)
                self._io.drain()
                if self._before_rx:
                    sleep(self._before_rx)
                return count
            finally:
                self._io.rts(not self._tx)

    def exchange(self, data, size):
        with self._lock:
            self.write(data)
            return self.read_exact(size)

    def close(self):
        with self._lock:
            if self._io is not None:
                self._io.close()
                self._io = None

    def __exit__(self, *args):
        self.close()


class _Posix:
    def __init__(self, port, baud, parity, stops):
        import termios as t
        speed = getattr(t, f"B{baud}", None)
        if speed is None:
            raise ValueError("Baudrate indisponível")
        self.fd = os.open(port, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        try:
            attrs = t.tcgetattr(self.fd)
            flags = t.CS8 | t.CREAD | t.CLOCAL
            if parity != "N":
                flags |= t.PARENB | (t.PARODD if parity == "O" else 0)
            if stops == 2:
                flags |= t.CSTOPB
            attrs[:6] = [0, 0, flags, 0, speed, speed]
            attrs[6][t.VMIN] = 1
            attrs[6][t.VTIME] = 0
            t.tcsetattr(self.fd, t.TCSANOW, attrs)
        except BaseException:
            self.close()
            raise

    def transfer(self, view, writing, timeout):
        from select import select
        reads, writes = ([], [self.fd]) if writing else ([self.fd], [])
        r, w, _ = select(reads, writes, [], timeout)
        if w:
            return os.write(self.fd, view)
        if r:
            return os.readv(self.fd, [view])
        return 0

    def rts(self, enabled):
        import fcntl
        import termios as t
        from struct import pack
        fcntl.ioctl(self.fd, t.TIOCMBIS if enabled else t.TIOCMBIC, pack("I", t.TIOCM_RTS))

    def drain(self):
        import termios
        termios.tcdrain(self.fd)

    def close(self):
        os.close(self.fd)


class _Windows:
    def __init__(self, port, baud, parity, stops):
        import ctypes as c
        from ctypes.wintypes import DWORD, HANDLE, LPCWSTR, LPVOID
        if not re.fullmatch(r"COM[1-9][0-9]*", port, re.I):
            raise ValueError("Informe uma porta COM")
        kernel = c.WinDLL("kernel32", use_last_error=True)
        create = kernel.CreateFileW
        create.argtypes = [LPCWSTR, DWORD, DWORD, LPVOID, DWORD, DWORD, HANDLE]
        create.restype = HANDLE
        self.handle = HANDLE(create("\\\\.\\" + port, 0xc0000000, 0, None, 3, 0, None))
        if self.handle.value == HANDLE(-1).value:
            raise c.WinError(c.get_last_error())
        self.kernel = kernel
        try:
            # DCB Win32: comprimento, velocidade, flags, campos de fluxo e formato.
            import struct
            dcb = c.create_string_buffer(28)
            struct.pack_into("<I", dcb, 0, len(dcb))
            self._call(kernel.GetCommState, dcb)
            struct.pack_into("<II", dcb, 4, baud, 1 if parity == "N" else 3)
            struct.pack_into("BBB", dcb, 18, 8, "NOE".index(parity), 2 if stops == 2 else 0)
            self._call(kernel.SetCommState, dcb)
        except BaseException:
            self.close()
            raise

    def _call(self, fn, *args):
        import ctypes as c
        if not fn(self.handle, *args):
            raise c.WinError(c.get_last_error())

    def transfer(self, view, writing, timeout):
        import ctypes as c
        ms = ceil(timeout * 1000)
        self._call(self.kernel.SetCommTimeouts, (c.c_uint32 * 5)(0, 0, ms, 0, ms))
        count = c.c_uint32()
        buffer = (c.c_char * len(view)).from_buffer(view)
        fn = self.kernel.WriteFile if writing else self.kernel.ReadFile
        self._call(fn, buffer, len(view), c.byref(count), None)
        return count.value

    def rts(self, enabled):
        self._call(self.kernel.EscapeCommFunction, 3 if enabled else 4)

    def drain(self):
        self._call(self.kernel.FlushFileBuffers)

    def close(self):
        self._call(self.kernel.CloseHandle)


class _D2XX:
    def __init__(self, serial, baud, parity, stops):
        import ctypes as c
        self.api = c.WinDLL("ftd2xx.dll") if os.name == "nt" else c.CDLL("libftd2xx.so")
        self.handle = c.c_void_p()
        status = self.api.FT_OpenEx(serial.encode("ascii"), 1, c.byref(self.handle))
        if status:
            raise OSError(f"FT_OpenEx: {status}")
        try:
            self._call(self.api.FT_SetBaudRate, c.c_uint32(baud))
            self._call(self.api.FT_SetDataCharacteristics, 8, 2 * (stops - 1), "NOE".index(parity))
            self._call(self.api.FT_SetFlowControl, 0, 0, 0)
        except BaseException:
            self.close()
            raise

    def _call(self, fn, *args):
        status = fn(self.handle, *args)
        if status:
            raise OSError(f"D2XX: erro {status}")

    def transfer(self, view, writing, timeout):
        import ctypes as c
        ms = ceil(timeout * 1000)
        self._call(self.api.FT_SetTimeouts, ms, ms)
        buffer = (c.c_ubyte * len(view)).from_buffer(view)
        count = c.c_ulong()
        fn = self.api.FT_Write if writing else self.api.FT_Read
        self._call(fn, buffer, len(view), c.byref(count))
        return count.value

    def close(self):
        self._call(self.api.FT_Close)
