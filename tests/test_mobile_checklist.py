import csv
import unittest

from exemplos.mobile.android.src.main.python import campo
from pymtiger.mobile.checklist import Checklist


class ChecklistTest(unittest.TestCase):
    def test_existing_records(self):
        self.assertEqual(campo.checklist.mask, 7)
        self.assertEqual(campo.checklist.labels(), [
            "Estrutura íntegra", "Conexões firmes", "Ruído normal",
        ])
        self.assertEqual(campo.checklist.csv_columns(), "Estrutura OK;Conexões OK;Ruído OK")
        for bits in range(8):
            self.assertEqual(campo.resumo(bits), f"{bits.bit_count()}/3 em ordem")

    def test_validation(self):
        self.assertTrue(campo.validar("  ", "", 7))
        self.assertEqual(campo.validar("Motor-07", "", 0), "")

    def test_custom_columns(self):
        check = Checklist((("A", "A;1"), ("B", 'B "2"')))
        self.assertEqual(check.mask, 3)
        self.assertEqual(check.progress(5), "1/2")
        self.assertEqual(next(csv.reader([check.csv_columns()], delimiter=";")),
                         ["A;1", 'B "2"'])

    def test_android_integer_limit(self):
        items = tuple((str(i), str(i)) for i in range(32))
        self.assertEqual(Checklist(items[:31]).mask, 2**31 - 1)
        for invalid in (items, (), ((" ", "x"),), (("A", "x"), ("a", "y")),
                        (("A", "x"), ("B", "X"))):
            with self.subTest(items=invalid), self.assertRaises(ValueError):
                Checklist(invalid)
