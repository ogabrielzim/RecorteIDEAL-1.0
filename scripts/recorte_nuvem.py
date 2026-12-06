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
    --so-planos 1,2           Re-roda só esses planos (índices do cliques.json) e preserva o resto
    --so-mascara              Só roda o DougSam 1.0 (grava mask_NN.png) para conferir cliques
                              com `recorte_util.py qa` antes de gastar GPU no matting

Overrides por plano no cliques.json (opcionais): "erode", "dilate", "warmup",
"dougsam_modelo" e "max_size" — caem nos valores globais acima quando ausentes.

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


@app.function(image=img, timeout=1800, volumes={"/pesos": pesos_vol})
def preparar_pesos(modelos: list) -> list:
    """Popula o Volume `/pesos` uma única vez (sem corrida entre containers de GPU)."""
    from recorte_ideal.pesos import garantir_pesos

    pesos_vol.reload()
    feitos = []
    baixou_algo = False
    for mod in modelos:
        sam, rec, baixou = garantir_pesos(pesos_dir="/pesos", dougsam_modelo=mod)
        baixou_algo = baixou_algo or baixou
        feitos.append({"modelo": mod, "dougsam": sam, "recorteideal": rec, "baixou": baixou})
    if baixou_algo:
        pesos_vol.commit()
    return feitos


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
    so_mascara: bool = False,
) -> dict:
    from recorte_ideal.pesos import garantir_pesos
    from recorte_ideal.pipeline import processar_plano

    modelo_plano = plano.get("dougsam_modelo") or dougsam_modelo
    _, _, baixou = garantir_pesos(pesos_dir="/pesos", dougsam_modelo=modelo_plano)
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
        so_mascara=so_mascara,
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
    so_planos: str = "",
    so_mascara: bool = False,
):
    with open(cliques, "r", encoding="utf-8") as f_clq:
        raw_planos = json.load(f_clq)
    planos = [raw_planos] if isinstance(raw_planos, dict) else list(raw_planos)
    if not planos:
        raise ValueError(f"Nenhum plano encontrado em {cliques}")

    indices = list(range(len(planos)))
    if so_planos.strip():
        indices = sorted({int(v) for v in so_planos.split(",") if v.strip()})
        fora = [i for i in indices if not 0 <= i < len(planos)]
        if fora:
            raise ValueError(f"--so-planos fora do intervalo 0..{len(planos) - 1}: {fora}")

    with open(video, "rb") as f_vid:
        dados = f_vid.read()

    saida_path = Path(saida)
    pha_dir = saida_path / "pha"
    pha_dir.mkdir(parents=True, exist_ok=True)

    modelos = sorted({planos[i].get("dougsam_modelo") or dougsam_modelo for i in indices})
    print("[pesos]", json.dumps(preparar_pesos.remote(modelos), ensure_ascii=False))

    fn = (
        executar_plano_nuvem.with_options(gpu=gpu)
        if gpu and gpu != "L40S"
        else executar_plano_nuvem
    )

    tarefas = [
        (dados, planos[i], max_size, pedaco, dougsam_modelo, warmup, erode, dilate, so_mascara)
        for i in indices
    ]

    if so_mascara:
        for i, res in zip(indices, list(fn.starmap(tarefas))):
            (saida_path / f"mask_{i:02d}.png").write_bytes(res["mask_png"])
            print(json.dumps(res["tempos"], ensure_ascii=False))
        return

    tempos_path = saida_path / "tempos.json"
    tempos_antigos: list = []
    if so_planos.strip() and tempos_path.exists():
        tempos_antigos = json.loads(tempos_path.read_text(encoding="utf-8"))
    tempos: list = list(tempos_antigos) + [None] * max(0, len(planos) - len(tempos_antigos))
    tempos = tempos[: len(planos)]

    for i, res in zip(indices, list(fn.starmap(tarefas))):
        (saida_path / f"mask_{i:02d}.png").write_bytes(res["mask_png"])
        for n, png_bytes in res["alfas"].items():
            (pha_dir / f"{int(n):05d}.png").write_bytes(png_bytes)
        tempos[i] = res["tempos"]

    with open(tempos_path, "w", encoding="utf-8") as f_out:
        json.dump([t for t in tempos if t is not None], f_out, indent=2, ensure_ascii=False)
    print(json.dumps(tempos, indent=2, ensure_ascii=False))
