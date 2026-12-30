"""Perfil local do Remote protegido pelo usuário do Windows."""
import ctypes as c
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile


class _Blob(c.Structure):
    _fields_ = [("size", c.c_uint32), ("data", c.c_void_p)]


def _transform(data, protect):
    buf = c.create_string_buffer(data)
    source = _Blob(len(data), c.addressof(buf))
    result = _Blob()
    api = c.WinDLL("crypt32", use_last_error=True)
    call = api.CryptProtectData if protect else api.CryptUnprotectData
    call.argtypes = [c.POINTER(_Blob), c.c_void_p, c.c_void_p, c.c_void_p,
                     c.c_void_p, c.c_uint32, c.POINTER(_Blob)]
    if not call(c.byref(source), None, None, None, None, 1, c.byref(result)):
        raise c.WinError(c.get_last_error())
    try:
        return c.string_at(result.data, result.size)
    finally:
        c.windll.kernel32.LocalFree(c.c_void_p(result.data))


class RemoteProfile:
    def __init__(self, directory=None):
        if directory is None:
            directory = Path(os.environ["LOCALAPPDATA"]) / "PyMTiger" / "Remote"
        self.path = Path(directory) / "account.dpapi"

    def read(self):
        try:
            data = self.path.read_bytes()
        except FileNotFoundError:
            return None
        return json.loads(_transform(data, False))

    def save(self, login, settings, recent=(), *, offering=False):
        data = json.dumps(dict(login=login, settings=settings, recent=list(recent),
                               offering=bool(offering and settings.get("allow")
                                             and settings.get("direct")))).encode()
        encrypted = _transform(data, True)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=self.path.parent, delete=False) as tmp:
            tmp.write(encrypted)
        try:
            os.replace(tmp.name, self.path)
        finally:
            Path(tmp.name).unlink(missing_ok=True)

    def clear(self):
        self.path.unlink(missing_ok=True)
