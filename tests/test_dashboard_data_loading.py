import unittest
from datetime import datetime
from unittest.mock import patch

from visualization import dashboard


class DashboardDataLoadingTests(unittest.TestCase):
    def setUp(self):
        dashboard._carregar_dados_completos.clear()
        self.params = {
            "fontes": ("EOLICA", "SOLAR"),
            "data_inicio": datetime(2026, 1, 1),
            "data_fim": datetime(2026, 1, 7),
            "incluir_aneel": False,
            "incluir_coff": False,
        }

    def tearDown(self):
        dashboard._carregar_dados_completos.clear()

    def test_skips_large_coff_datasets_by_default(self):
        with patch.object(dashboard, "load_generation_data", return_value=[]):
            with patch.object(dashboard, "load_pld_data", return_value=[]):
                with patch.object(dashboard, "load_aneel_profile") as load_aneel:
                    with patch.object(dashboard, "load_coff_data") as load_coff:
                        result = dashboard._carregar_dados_completos(self.params)

        self.assertEqual(result[1], [])
        self.assertEqual(result[2], [])
        load_coff.assert_not_called()
        load_aneel.assert_not_called()

    def test_loads_coff_when_explicitly_enabled(self):
        self.params["incluir_coff"] = True
        coff_records = [object()]

        with patch.object(dashboard, "load_generation_data", return_value=[]):
            with patch.object(dashboard, "load_pld_data", return_value=[]):
                with patch.object(
                    dashboard, "load_coff_data", return_value=coff_records
                ) as load_coff:
                    result = dashboard._carregar_dados_completos(self.params)

        self.assertEqual(result[1], coff_records)
        self.assertEqual(result[2], coff_records)
        self.assertEqual(load_coff.call_count, 2)


if __name__ == "__main__":
    unittest.main()
