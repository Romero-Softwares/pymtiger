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
