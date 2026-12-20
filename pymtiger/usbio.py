"""Transferências USB bulk ou interrupt via libusb-1.0."""
import ctypes as c
import os
from contextlib import AbstractContextManager
from math import ceil
from threading import RLock


def _library():
    api = c.WinDLL("libusb-1.0.dll") if os.name == "nt" else c.CDLL("libusb-1.0.so.0")
    api.libusb_get_device_list.restype = c.c_ssize_t
    for name in ("libusb_exit", "libusb_free_device_list", "libusb_close"):
        getattr(api, name).restype = None
    return api


def _check(status):
    if status == -7:
        raise TimeoutError("Tempo de transferência USB esgotado")
    if status < 0:
        raise OSError(f"libusb: erro {status}")
    return status


class USBDevice(AbstractContextManager):
    """Usa endpoints da configuração ativa. Timeout em segundos por transferência."""

    def __init__(self, vid, pid, *, ep_in, ep_out, interface=0, serial=None,
                 timeout=1, transfer="bulk"):
        for value, low, high in ((vid, 1, 65535), (pid, 0, 65535), (interface, 0, 255),
                                 (ep_in, 129, 143), (ep_out, 1, 15)):
            if type(value) is not int or not low <= value <= high:
                raise ValueError("Identificador USB inválido")
        if not 0 < timeout <= 3600 or transfer not in ("bulk", "interrupt"):
            raise ValueError("Configuração USB inválida")
        self._lock = RLock()
        self._interface = interface
        self._timeout = ceil(timeout * 1000)
        self._in, self._out = ep_in, ep_out
        self._api = api = _library()
        self._transfer = getattr(api, f"libusb_{transfer}_transfer")
        self._ctx = c.c_void_p()
        self._device = None
        _check(api.libusb_init(c.byref(self._ctx)))
        try:
            self._select(vid, pid, serial)
            _check(api.libusb_claim_interface(self._device, interface))
        except BaseException:
            if self._device is not None:
                api.libusb_close(self._device)
            api.libusb_exit(self._ctx)
            raise

    def _select(self, vid, pid, serial):
        api = self._api
        devices = c.POINTER(c.c_void_p)()
        count = _check(api.libusb_get_device_list(self._ctx, c.byref(devices)))
        try:
            for index in range(count):
                device = c.c_void_p(devices[index])
                # Descritor USB de 18 bytes, campos de 16 bits na ordem do host.
                fields = (c.c_uint16 * 9)()
                _check(api.libusb_get_device_descriptor(device, fields))
                if fields[4:6] != [vid, pid]:
                    continue
                handle = c.c_void_p()
                _check(api.libusb_open(device, c.byref(handle)))
                try:
                    if serial is not None:
                        key = bytes(fields)[16]
                        if not key:
                            continue
                        buf = c.create_string_buffer(256)
                        _check(api.libusb_get_string_descriptor_ascii(handle, key, buf, len(buf)))
                        if buf.value.decode("ascii") != serial:
                            continue
                    if self._device is not None:
                        raise ValueError("Seleção USB ambígua, informe o número de série")
                    self._device = handle
                finally:
                    if self._device is not handle:
                        api.libusb_close(handle)
            if self._device is None:
                raise FileNotFoundError("Dispositivo USB ausente")
        finally:
            api.libusb_free_device_list(devices, 1)

    def _send_receive(self, endpoint, data):
        with self._lock:
            if self._device is None:
                raise ValueError("Dispositivo USB fechado")
            count = c.c_int()
            buf = (c.c_ubyte * len(data)).from_buffer(data)
            _check(self._transfer(self._device, endpoint, buf, len(data),
                                  c.byref(count), self._timeout))
            return count.value

    @staticmethod
    def _size(size):
        if type(size) is not int or not 0 < size <= 0x7fffffff:
            raise ValueError("Tamanho USB inválido")
        return size

    def read(self, size):
        data = bytearray(self._size(size))
        count = self._send_receive(self._in, data)
        return bytes(data[:count])

    def write(self, data):
        payload = bytearray(memoryview(data))
        self._size(len(payload))
        count = self._send_receive(self._out, payload)
        if count != len(payload):
            raise OSError(f"Escrita USB incompleta ({count}/{len(payload)})")
        return count

    def exchange(self, data, size):
        self._size(size)
        with self._lock:
            self.write(data)
            return self.read(size)

    def close(self):
        with self._lock:
            if self._device is not None:
                device, self._device = self._device, None
                try:
                    _check(self._api.libusb_release_interface(device, self._interface))
                finally:
                    self._api.libusb_close(device)
                    self._api.libusb_exit(self._ctx)

    def __exit__(self, *args):
        self.close()
