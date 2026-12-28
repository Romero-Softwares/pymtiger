import subprocess
import sys
import unittest


class PublicApiTests(unittest.TestCase):
    def test_fresh_interpreter(self):
        subprocess.run([sys.executable, "-S", "-c", """
import sys
import pymtiger as p
assert set(p.__all__) <= set(dir(p))
assert not hasattr(p, "MissingWidget")
from pymtiger import Sample
assert "pymtiger.plot" not in sys.modules
assert "pymtiger.ui" not in sys.modules
from pymtiger import *
from pymtiger.gradient import strip
assert callable(gradient)
assert Panel is p.layout.Panel
assert Sample is p.telemetry.Sample
for name in p.__all__:
    assert globals()[name] is vars(p)[name], name
"""], check=True, timeout=30)
