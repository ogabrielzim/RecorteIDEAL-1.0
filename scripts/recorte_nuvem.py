#!/usr/bin/env python3
"""Recorte IDEAL na nuvem (Modal): DougSam 1.0 -> RecorteIDEAL 1.0 em paralelo por plano.

Uso:
    modal run scripts/recorte_nuvem.py --video bruto.mp4 --cliques cliques.json --saida recorte/

Opções principais:
    --gpu L40S|A10G|T4        GPU do container no Modal (padrão: L40S)
    --dougsam-modelo tiny     Variante do DougSam 1.0: tiny, small, base_plus, large
    --max-size 1080           Limite do menor lado no RecorteIDEAL 1.0 (-1 = sem limite)
    --pedaco 600              Quadros por pedaço no matting bidirecional
    --warmup 10               Iterações de warmup por pedaço
    --erode 10                Raio de erosão da máscara inicial
    --dilate 10               Raio de dilatação da máscara inicial

Saída em <saida>/:
    pha/00000.png ...         Alfa 8 bits (numeração = quadro da fonte, resolução original)
    mask_00.png ...           Máscara binária do DougSam 1.0 no quadro do clique de cada plano
    tempos.json               Telemetria de tempo e VRAM por plano
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import modal

REPO_ROOT = Path(__file__).resolve().parent.parent

app = modal.App("recorte-ideal")
pesos_vol = modal.Volume.from_name("recorte-ideal-pesos", create_if_missing=True)

_IGNORE_PATTERNS = [
    "__pycache__",
    "*.pyc",
    "*.pyo",
    ".git",
    "*.egg-info",
    ".pytest_cache",
]

img = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install("ffmpeg", "git", "libgl1", "libglib2.0-0")
    .pip_install(
        "torch==2.5.1",
        "torchvision==0.20.1",
        "numpy<2",
        "Pillow>=9.5",
        "opencv-python-headless>=4.8",
        "scipy>=1.7",
        "tqdm>=4.66.1",
        "einops>=0.6",
        "hydra-core>=1.3.2",
        "omegaconf>=2.3.0",
        "iopath>=0.1.10",
        "imageio>=2.25.0",
        "imageio-ffmpeg",
        "huggingface_hub",
        "safetensors",
        "requests",
        "typer",
        "av>=0.5.2",
        "hatchling",
        "setuptools",
        "wheel",
    )
    .env(
        {
            "PYTHONPATH": "/opt",
            "DougSam10_BUILD_CUDA": "0",
            "DOUGSAM10_BUILD_CUDA": "0",
            "RECORTE_IDEAL_PESOS_DIR": "/pesos",
        }
    )
    .add_local_dir(
        REPO_ROOT / "engines" / "DougSam1.0",
        remote_path="/opt/engines/DougSam1.0",
        copy=True,
        ignore=_IGNORE_PATTERNS,
    )
    .add_local_dir(
        REPO_ROOT / "engines" / "RecorteIDEAL1.0",
        remote_path="/opt/engines/RecorteIDEAL1.0",
        copy=True,
        ignore=_IGNORE_PATTERNS,
    )
    .add_local_dir(
        REPO_ROOT / "recorte_ideal",
        remote_path="/opt/recorte_ideal",
        copy=True,
        ignore=_IGNORE_PATTERNS,
    )
    .run_commands(
        "pip install --no-deps --no-build-isolation /opt/engines/DougSam1.0 /opt/engines/RecorteIDEAL1.0"
    )
)


@app.function(
    image=img,
    gpu="L40S",
    timeout=3600,
    memory=65536,
    volumes={"/pesos": pesos_vol},
)
def executar_plano_nuvem(
    video: bytes,
    plano: dict,
    max_size: int = 1080,
    pedaco: int = 600,
    dougsam_modelo: str = "tiny",
    warmup: int = 10,
    erode: int = 10,
    dilate: int = 10,
) -> dict:
    from recorte_ideal.pesos import garantir_pesos
    from recorte_ideal.pipeline import processar_plano

    _, _, baixou = garantir_pesos(pesos_dir="/pesos", dougsam_modelo=dougsam_modelo)
    if baixou:
        pesos_vol.commit()

    return processar_plano(
        video_bytes_ou_caminho=video,
        plano_dict=plano,
        pesos_dir="/pesos",
        dougsam_modelo=dougsam_modelo,
        max_size=max_size,
        pedaco=pedaco,
        warmup=warmup,
        erode=erode,
        dilate=dilate,
        device="cuda",
    )


@app.local_entrypoint()
def main(
    video: str,
    cliques: str,
    saida: str = "recorte",
    max_size: int = 1080,
    pedaco: int = 600,
    gpu: str = "L40S",
    dougsam_modelo: str = "tiny",
    warmup: int = 10,
    erode: int = 10,
    dilate: int = 10,
):
    with open(cliques, "r", encoding="utf-8") as f_clq:
        raw_planos = json.load(f_clq)
    planos = [raw_planos] if isinstance(raw_planos, dict) else list(raw_planos)
    if not planos:
        raise ValueError(f"Nenhum plano encontrado em {cliques}")

    with open(video, "rb") as f_vid:
        dados = f_vid.read()

    saida_path = Path(saida)
    pha_dir = saida_path / "pha"
    pha_dir.mkdir(parents=True, exist_ok=True)

    fn = (
        executar_plano_nuvem.with_options(gpu=gpu)
        if gpu and gpu != "L40S"
        else executar_plano_nuvem
    )

    tarefas = [
        (dados, p, max_size, pedaco, dougsam_modelo, warmup, erode, dilate)
        for p in planos
    ]

    tempos = []
    for i, res in enumerate(fn.starmap(tarefas)):
        (saida_path / f"mask_{i:02d}.png").write_bytes(res["mask_png"])
        for n, png_bytes in res["alfas"].items():
            (pha_dir / f"{int(n):05d}.png").write_bytes(png_bytes)
        tempos.append(res["tempos"])

    tempos_path = saida_path / "tempos.json"
    with open(tempos_path, "w", encoding="utf-8") as f_out:
        json.dump(tempos, f_out, indent=2, ensure_ascii=False)
    print(json.dumps(tempos, indent=2, ensure_ascii=False))
