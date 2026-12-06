"""Recorte IDEAL — Zim Studio.

Pipeline unificado de recorte de pessoa em vídeo com alfa real:
DougSam 1.0 (segmentação inicial no quadro do clique) +
RecorteIDEAL 1.0 (matting temporal bidirecional em pedaços).
"""

from recorte_ideal.pesos import (
    DOUGSAM_VARIANTES,
    RECORTEIDEAL_FILENAME,
    RECORTEIDEAL_HF_REPO,
    config_dougsam,
    garantir_pesos,
    resolver_pesos_dir,
)

__version__ = "1.0.0"

__all__ = [
    "__version__",
    "DOUGSAM_VARIANTES",
    "RECORTEIDEAL_FILENAME",
    "RECORTEIDEAL_HF_REPO",
    "config_dougsam",
    "garantir_pesos",
    "resolver_pesos_dir",
    "resolver_dispositivo",
    "processar_plano",
]


def __getattr__(name: str):
    if name in ("resolver_dispositivo", "processar_plano"):
        from recorte_ideal import pipeline

        return getattr(pipeline, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
