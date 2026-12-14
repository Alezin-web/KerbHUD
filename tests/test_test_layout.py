"""Zips de teste trazem um layout que vira o ativo na 1ª abertura (e não volta a sobrescrever as mudanças)."""
import json
import tempfile
import unittest
from pathlib import Path

from kerbhud.core.layout import LayoutStore, MODULES


class TestBundledTestLayout(unittest.TestCase):
    def test_install_once_then_keep_user_changes(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "t.json"
            src.write_text(json.dumps({"version": 6, "name": "Tested", "modules": {
                "relative": {"visible": True, "rect": [0.75, 0.8, 0.24, 0.18], "options": {}}}}), encoding="utf-8")
            store = LayoutStore(Path(d) / "layouts")
            store.ensure_defaults()
            self.assertEqual(store.install_test_layout(src), "Tested")
            self.assertEqual(store.get_active(), "Tested")
            lay = store.load("Tested")
            self.assertEqual(set(lay.modules), set(MODULES))  # módulos que o arquivo não conhece entram escondidos
            self.assertFalse(lay.modules["wind"].visible)
            lay.modules["relative"].visible = False  # a pessoa mexeu
            store.save(lay)
            store.set_active("Corrida")
            self.assertIsNone(store.install_test_layout(src))  # mesmo arquivo: não mexe em nada
            self.assertFalse(store.load("Tested").modules["relative"].visible)
            self.assertEqual(store.get_active(), "Corrida")
            self.assertEqual(store.install_test_layout(src, force=True), "Tested")  # restaurar padrões
            self.assertTrue(store.load("Tested").modules["relative"].visible)

    def test_bad_file_is_ignored(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "t.json"
            src.write_text("{nada", encoding="utf-8")
            self.assertIsNone(LayoutStore(Path(d) / "l").install_test_layout(src))
            self.assertIsNone(LayoutStore(Path(d) / "l").install_test_layout(Path(d) / "nao-existe.json"))


if __name__ == "__main__":
    unittest.main()
