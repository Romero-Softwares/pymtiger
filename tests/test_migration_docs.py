import unittest
from pathlib import Path


class MigrationDocsTests(unittest.TestCase):
    def test_migration_plan_states_compatibility_and_data_contract(self):
        root = Path(__file__).resolve().parents[1]
        guide = (root / "docs/migracao-2.0.md").read_text("utf-8")
        api = (root / "docs/api.md").read_text("utf-8")
        normalized = " ".join(guide.split())

        self.assertIn("# Plano local de compatibilidade e migração para 2.0", guide)
        self.assertIn("`pymtiger.__all__`", guide)
        self.assertIn("sem modificar a entrada nem o arquivo de origem", normalized)
        self.assertIn("antes de abrir o destino para gravação", normalized)
        self.assertIn("migracao-2.0.md", api)


if __name__ == "__main__":
    unittest.main()
