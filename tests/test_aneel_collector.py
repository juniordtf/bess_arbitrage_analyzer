import tempfile
import unittest
from unittest.mock import patch

import pandas as pd

from data_collectors.aneel_collector import ANEELDataCollector
from models.data_models import TipoFonte


class ANEELCollectorTests(unittest.TestCase):
    def test_normalizes_current_siga_schema_and_kw_capacity(self):
        raw = pd.DataFrame([
            {
                "NomEmpreendimento": "Usina A",
                "CodCEG": "PCH.PH.MG.000001-0.1",
                "SigUFPrincipal": "MG",
                "SigTipoGeracao": "PCH",
                "DscFaseUsina": "Operação",
                "DatEntradaOperacao": "2000-01-01",
                "MdaPotenciaOutorgadaKw": "1.400,00",
                "MdaPotenciaFiscalizadaKw": 1200,
                "DscMuninicpios": "Nova Lima - MG",
            },
            {
                "NomEmpreendimento": "Usina B",
                "CodCEG": "PCH.PH.MG.000002-0.1",
                "SigUFPrincipal": "MG",
                "SigTipoGeracao": "PCH",
                "DscFaseUsina": "Operação",
                "DatEntradaOperacao": "2001-01-01",
                "MdaPotenciaOutorgadaKw": "900,00",
                "MdaPotenciaFiscalizadaKw": 800,
                "DscMuninicpios": "Nova Lima - MG",
            },
            {
                "NomEmpreendimento": "Usina solar",
                "CodCEG": "UFV.SOL.MG.000003-0.1",
                "SigUFPrincipal": "MG",
                "SigTipoGeracao": "UFV",
                "DscFaseUsina": "Operação",
                "DatEntradaOperacao": "2002-01-01",
                "MdaPotenciaOutorgadaKw": "5.000,00",
                "MdaPotenciaFiscalizadaKw": 4000,
                "DscMuninicpios": "Nova Lima - MG",
            },
            {
                "NomEmpreendimento": "Usina em construção",
                "CodCEG": "PCH.PH.MG.000003-0.1",
                "SigUFPrincipal": "MG",
                "SigTipoGeracao": "PCH",
                "DscFaseUsina": "Construção",
                "DatEntradaOperacao": None,
                "MdaPotenciaOutorgadaKw": "100.000,00",
                "MdaPotenciaFiscalizadaKw": 0,
                "DscMuninicpios": "Nova Lima - MG",
            },
        ])

        with tempfile.TemporaryDirectory() as cache_dir:
            collector = ANEELDataCollector(cache_dir=cache_dir)
            normalized = collector._normalize_empreendimentos(raw)
            self.assertEqual(normalized.loc[0, "potencia_outorgada_mw"], 1.4)

            with patch.object(collector, "_download_resource_csv", return_value=raw):
                capacidade = collector.get_capacidade_instalada_por_submercado()

        capacidades_por_fonte = {
            row["fonte"]: row for _, row in capacidade.iterrows()
        }
        self.assertEqual(len(capacidade), 2)
        self.assertEqual(capacidades_por_fonte[TipoFonte.HIDRAULICA]["submercado"], "SE")
        self.assertEqual(capacidades_por_fonte[TipoFonte.HIDRAULICA]["num_usinas"], 2)
        self.assertAlmostEqual(
            capacidades_por_fonte[TipoFonte.HIDRAULICA]["potencia_total_mw"], 2.0
        )
        self.assertAlmostEqual(
            capacidades_por_fonte[TipoFonte.SOLAR]["potencia_total_mw"], 4.0
        )


if __name__ == "__main__":
    unittest.main()
