import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from data_collectors.ons_collector import ONSDataCollector
from models.data_models import RazaoRestricaoCOFF, TipoFonte


class ONSCOFFCollectorTests(unittest.TestCase):
    def test_reads_coff_csv_in_chunks_and_returns_period_records(self):
        rows = pd.DataFrame([
            {
                "din_instante": "2026-01-15 12:00:00",
                "nom_usina": f"Usina {index}",
                "id_subsistema": "NORDESTE",
                "flg_geracaorestrita": 1,
                "val_geracaoestimada": 100,
                "val_geracaoverificada": 70,
                "nom_razaorestricao": "ENERGÉTICA",
            }
            for index in range(3)
        ])

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "coff.csv"
            rows.to_csv(path, sep=";", index=False)
            collector = ONSDataCollector(cache_dir=directory)

            with patch.object(
                collector,
                "_listar_recursos_coff",
                return_value={(2026, 1): "https://example.test/coff.csv"},
            ):
                with patch.object(
                    collector, "_baixar_dataset_coff", return_value=path
                ):
                    records = collector.get_restricao_coff(
                        TipoFonte.EOLICA,
                        datetime(2026, 1, 1),
                        datetime(2026, 1, 31, 23, 59),
                    )

        self.assertEqual(len(records), 3)
        self.assertTrue(all(record.submercado == "NE" for record in records))
        self.assertTrue(all(record.potencia_restringida_mw == 30 for record in records))
        self.assertTrue(all(
            record.razao_restricao == RazaoRestricaoCOFF.ENERGETICA
            for record in records
        ))


if __name__ == "__main__":
    unittest.main()
