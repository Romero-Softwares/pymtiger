import unittest
from unittest.mock import patch

from tools import carga_telemetria as carga


class LoadTests(unittest.TestCase):
    def test_modes(self):
        for widgets in (0, 2):
            with self.subTest(widgets=widgets), patch.object(carga, "sleep"), patch.object(
                carga, "time", side_effect=[carga.time() - 1 + i / 10 for i in range(10)]
            ):
                result = carga.medir(1, widgets)
                self.assertEqual(result["aceitas"], 1000)
                self.assertEqual(result["rejeitadas"], 0)
                self.assertEqual(result["quadros_svg"], 10 if widgets else 0)
                self.assertEqual(result["media_svg_ms"] is None, not widgets)

    def test_bounds(self):
        for duration, widgets in ((0, 1), (1, -1), (1, 101)):
            with self.assertRaises(ValueError):
                carga.medir(duration, widgets)
