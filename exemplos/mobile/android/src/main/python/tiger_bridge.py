"""Ponte Android. Cada chamada tem sua própria tabela de referências Java."""
import base64
import importlib
import itertools
import json
import threading
import traceback


class View:
    def __init__(self, bridge, index):
        object.__setattr__(self, "_bridge", bridge)
        object.__setattr__(self, "_index", index)
        object.__setattr__(self, "_scope", bridge.local.scope)

    def _checked_index(self):
        if self._scope is not getattr(self._bridge.local, "scope", None):
            raise RuntimeError("Referência Java expirada")
        return self._index

    def _request(self, op, name, *args):
        bridge = self._bridge
        data = json.dumps([self._checked_index(), op, name, args], default=bridge.encode)
        reply = json.loads(bridge.invoke(data), object_hook=bridge.decode)
        if "error" in reply:
            raise RuntimeError(reply["error"])
        return reply.get("value")

    def __getattr__(self, name):
        if name in {"SUB", "WHITE", "body"}:
            return self._request("get", name)
        return lambda *args: self._request("call", name, *args)

    def __setattr__(self, name, value):
        self._request("set", name, value)


class Bridge:
    def __init__(self, invoke):
        self.invoke = invoke
        self.objects = {}
        self.ids = itertools.count(1)
        self.local = threading.local()

    def encode(self, value, pending=None):
        if isinstance(value, View):
            return {"java": value._checked_index()}
        if isinstance(value, (bytes, bytearray, memoryview)):
            return {"bytes": base64.b64encode(value).decode("ascii")}
        if pending is None:
            raise TypeError("Objeto Python sem conversão para Java")
        key = next(self.ids)
        pending[key] = value
        return {"py": key}

    def decode(self, item):
        if "java" in item:
            return View(self, item["java"])
        if "py" in item:
            return self.objects[item["py"]]
        return item

    def dispatch(self, data):
        previous = getattr(self.local, "scope", None)
        self.local.scope = object()
        try:
            key, op, name, args = json.loads(data, object_hook=self.decode)
            if op == "import":
                value = importlib.import_module(name)
            elif op == "references":
                value = len(self.objects)
            elif op == "release":
                self.objects.pop(key, None)
                value = None
            else:
                value = getattr(self.objects[key], name)
                if op == "call":
                    value = value(*args)
            pending = {}
            reply = json.dumps({"value": value}, default=lambda obj: self.encode(obj, pending),
                               allow_nan=False)
            self.objects.update(pending)
            return reply
        except Exception:
            return json.dumps({"error": traceback.format_exc()})
        finally:
            self.local.scope = previous


def connect(invoke):
    """Cria uma sessão com transporte de mensagens fornecido pelo hospedeiro."""
    global android_query, android_transfer

    def android_query(name):
        return android_transfer(name, [])

    def android_transfer(name, params):
        reply = json.loads(invoke(json.dumps([-1, "hardware", name, params])))
        if "error" in reply:
            raise RuntimeError(reply["error"])
        return json.loads(reply["value"])

    return Bridge(invoke).dispatch
