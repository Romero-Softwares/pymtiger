"""Ponte Android. Cada chamada tem sua própria tabela de referências Java."""
import base64
import importlib
import itertools
import json
import traceback


class View:
    def __init__(self, bridge, index):
        object.__setattr__(self, "_bridge", bridge)
        object.__setattr__(self, "_index", index)

    def _request(self, op, name, *args):
        bridge = self._bridge
        data = json.dumps([self._index, op, name, args], default=bridge.encode)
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

    def encode(self, value):
        if isinstance(value, View):
            return {"java": value._index}
        if isinstance(value, (bytes, bytearray, memoryview)):
            return {"bytes": base64.b64encode(value).decode("ascii")}
        key = next(self.ids)
        self.objects[key] = value
        return {"py": key}

    def decode(self, item):
        if "java" in item:
            return View(self, item["java"])
        if "py" in item:
            return self.objects[item["py"]]
        return item

    def dispatch(self, data):
        try:
            key, op, name, args = json.loads(data, object_hook=self.decode)
            if op == "import":
                value = importlib.import_module(name)
            elif op == "release":
                self.objects.pop(key, None)
                value = None
            else:
                value = getattr(self.objects[key], name)
                if op == "call":
                    value = value(*args)
            return json.dumps({"value": value}, default=self.encode, allow_nan=False)
        except Exception:
            return json.dumps({"error": traceback.format_exc()})


def connect(invoke):
    """Cria uma sessão com transporte de mensagens fornecido pelo hospedeiro."""
    return Bridge(invoke).dispatch
