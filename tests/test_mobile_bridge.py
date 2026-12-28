import json
import unittest

from exemplos.mobile.android.src.main.python.tiger_bridge import connect


class BridgeTest(unittest.TestCase):
    def test_session(self):
        dispatch = connect(None)
        ref = json.loads(dispatch('[0,"import","math",[]]'))["value"]["py"]
        request = json.dumps([ref, "call", "sqrt", [81]])
        self.assertEqual(json.loads(dispatch(request)), {"value": 9})
        self.assertIn("error", json.loads(connect(None)(request)))
        dispatch(json.dumps([ref, "release", "", []]))
        self.assertIn("error", json.loads(dispatch(request)))

    def test_view(self):
        calls = []

        def invoke(data):
            calls.append(json.loads(data))
            return '{"value":"ação"}'

        dispatch = connect(invoke)
        ref = json.loads(dispatch('[0,"import","builtins",[]]'))["value"]["py"]
        request = json.dumps([ref, "call", "getattr", [{"java": 3}, "body"]])
        self.assertEqual(json.loads(dispatch(request)), {"value": "ação"})
        self.assertEqual(calls, [[3, "get", "body", []]])

    def test_failed_response_releases_partial_references(self):
        dispatch = connect(None)
        ref = json.loads(dispatch('[0,"import","builtins",[]]'))["value"]["py"]
        request = json.dumps([ref, "call", "list", [[{"py": ref}, float("nan")]]])
        for _ in range(20):
            self.assertIn("ValueError", json.loads(dispatch(request))["error"])
        self.assertEqual(json.loads(dispatch('[0,"references","",[]]')), {"value": 1})

    def test_expired_view_cannot_reuse_java_slot(self):
        calls = []
        dispatch = connect(calls.append)
        ref = json.loads(dispatch('[0,"import","builtins",[]]'))["value"]["py"]
        def call(name, *args):
            return json.loads(dispatch(json.dumps([ref, "call", name, args])))

        saved = call("iter", [{"java": 0}])["value"]
        self.assertIn("expirada", call("next", saved)["error"])
        self.assertEqual(calls, [])

    def test_nested_callback_restores_scope(self):
        def invoke(data):
            self.assertEqual(json.loads(dispatch('[0,"references","",[]]')), {"value": 1})
            return '{"value":{"java":1}}'

        dispatch = connect(invoke)
        ref = json.loads(dispatch('[0,"import","builtins",[]]'))["value"]["py"]
        request = json.dumps([ref, "call", "getattr", [{"java": 0}, "body"]])
        self.assertEqual(json.loads(dispatch(request)), {"value": {"java": 1}})
