# visualization/background.py
"""
Execução em segundo plano da coleta de dados do dashboard.

Análises de janelas longas (ex.: 180-365 dias) exigem o download de vários
arquivos mensais do ONS (geração e COFF) além do PLD da CCEE. Fazer isso de
forma síncrona dentro do rerun do Streamlit mantém o script rodando por muito
tempo, o que leva o navegador a reconectar o websocket e reiniciar a página
(o sintoma de "voltar ao ponto inicial").

Para evitar isso, a coleta roda em uma thread de segundo plano, desacoplada do
Streamlit (não chama nenhuma API ``st.*``), e o dashboard apenas consulta o
estado do trabalho a cada rerun curto, exibindo o progresso e renderizando os
resultados quando ficam prontos.

Os coletores já mantêm cache local em disco, então janelas repetidas ou
sobrepostas são resolvidas rapidamente nas execuções seguintes.
"""

import logging
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional, Tuple

import pandas as pd

from config.settings import Settings
from models.data_models import (
    RegistroGeracao, RegistroPLD, RestricaoCOFF, TipoFonte,
)
from data_collectors.ons_collector import ONSDataCollector
from data_collectors.ccee_collector import (
    CCEEDataCollector, CCEEDatasetUnavailableError,
)
from data_collectors.aneel_collector import ANEELDataCollector

logger = logging.getLogger(__name__)

_FONTE_MAP = {
    "EOLICA": TipoFonte.EOLICA,
    "SOLAR": TipoFonte.SOLAR,
    "HIDRAULICA": TipoFonte.HIDRAULICA,
    "TERMICA": TipoFonte.TERMICA,
}

# Resultado da coleta: (geração, COFF eólica, COFF solar, PLD, perfil ANEEL)
ResultadoColeta = Tuple[
    List[RegistroGeracao], List[RestricaoCOFF], List[RestricaoCOFF],
    List[RegistroPLD], pd.DataFrame,
]


@dataclass
class DataJob:
    """
    Estado compartilhado de um trabalho de coleta em segundo plano.

    A thread de coleta escreve os campos (atribuições atômicas sob o GIL) e a
    thread principal do Streamlit apenas os lê a cada rerun - não há escrita de
    ``st.session_state`` fora da thread principal.
    """
    key: tuple
    status: str = "running"            # running | done | error
    message: str = "Iniciando coleta..."
    progress: float = 0.0              # 0.0 - 1.0 (indicativo)
    result: Optional[ResultadoColeta] = None
    error: Optional[str] = None
    started_at: float = field(default_factory=time.time)
    finished_at: Optional[float] = None

    @property
    def elapsed_s(self) -> float:
        fim = self.finished_at if self.finished_at is not None else time.time()
        return max(0.0, fim - self.started_at)


def _coletar_pld(ccee: CCEEDataCollector,
                 ons: ONSDataCollector,
                 data_inicio: datetime,
                 data_fim: datetime) -> List[RegistroPLD]:
    """PLD horário priorizando a CCEE, com fallback para o ONS (igual ao CLI)."""
    try:
        registros = ccee.get_pld_horario(data_inicio, data_fim)
        if registros:
            return registros
        logger.warning("CCEE retornou lista vazia - fallback para ONS")
    except CCEEDatasetUnavailableError as e:
        logger.warning(f"CCEE indisponível ({e}) - fallback para ONS")
    except Exception:
        logger.exception("Erro inesperado ao coletar PLD via CCEE")

    try:
        return ons.get_pld_horario(data_inicio, data_fim)
    except Exception:
        logger.exception("Erro ao coletar PLD via ONS (fallback)")
        return []


def _coletar(job: DataJob, params: dict) -> None:
    """Rotina executada na thread de segundo plano. Nunca chama ``st.*``."""
    try:
        data_inicio: datetime = params["data_inicio"]
        data_fim: datetime = params["data_fim"]
        fontes: Tuple[str, ...] = tuple(params["fontes"])
        incluir_coff: bool = params["incluir_coff"]
        incluir_aneel: bool = params["incluir_aneel"]

        ons = ONSDataCollector(cache_dir=Settings.CACHE_DIR)
        ccee = CCEEDataCollector(cache_dir=Settings.CACHE_DIR)

        # --- Geração (ONS) ---
        registros_geracao: List[RegistroGeracao] = []
        for i, fonte_str in enumerate(fontes):
            job.message = f"Coletando geração {fonte_str} (ONS)..."
            job.progress = 0.05 + 0.45 * (i / max(1, len(fontes)))
            try:
                registros_geracao.extend(
                    ons.get_geracao_por_fonte(
                        _FONTE_MAP[fonte_str], data_inicio, data_fim
                    )
                )
            except Exception:
                logger.exception(f"Falha ao coletar geração {fonte_str}")

        # --- PLD (CCEE com fallback ONS) ---
        job.message = "Coletando PLD horário (CCEE/ONS)..."
        job.progress = 0.55
        registros_pld = _coletar_pld(ccee, ons, data_inicio, data_fim)

        # --- Restrições COFF detalhadas (opcional, ONS) ---
        coff_eolica: List[RestricaoCOFF] = []
        coff_solar: List[RestricaoCOFF] = []
        if incluir_coff:
            if "EOLICA" in fontes:
                job.message = "Coletando restrição COFF eólica (ONS)..."
                job.progress = 0.7
                try:
                    coff_eolica = ons.get_restricao_coff(
                        TipoFonte.EOLICA, data_inicio, data_fim
                    )
                except Exception:
                    logger.exception("Falha ao coletar COFF eólica")
            if "SOLAR" in fontes:
                job.message = "Coletando restrição COFF solar (ONS)..."
                job.progress = 0.8
                try:
                    coff_solar = ons.get_restricao_coff(
                        TipoFonte.SOLAR, data_inicio, data_fim
                    )
                except Exception:
                    logger.exception("Falha ao coletar COFF solar")

        # --- Perfil de mercado (ANEEL, opcional) ---
        df_perfil_aneel = pd.DataFrame()
        if incluir_aneel:
            job.message = "Coletando perfil de mercado (ANEEL)..."
            job.progress = 0.9
            try:
                df_perfil_aneel = ANEELDataCollector(
                    cache_dir=Settings.CACHE_DIR
                ).build_submercado_profile()
            except Exception:
                logger.exception("Falha ao coletar perfil ANEEL (não crítico)")
                df_perfil_aneel = pd.DataFrame()

        job.result = (
            registros_geracao, coff_eolica, coff_solar,
            registros_pld, df_perfil_aneel,
        )
        job.message = "Concluído"
        job.progress = 1.0
        job.status = "done"

    except Exception as e:  # pragma: no cover - rede de segurança
        logger.exception("Falha no trabalho de coleta em segundo plano")
        job.error = f"{type(e).__name__}: {e}"
        job.status = "error"
    finally:
        job.finished_at = time.time()


def start_data_job(key: tuple, params: dict) -> DataJob:
    """Inicia a coleta em uma thread daemon e devolve o ``DataJob`` associado."""
    job = DataJob(key=key)
    thread = threading.Thread(
        target=_coletar, args=(job, params), name="bess-data-collection",
        daemon=True,
    )
    thread.start()
    logger.info(f"Trabalho de coleta iniciado em segundo plano (key={key})")
    return job
