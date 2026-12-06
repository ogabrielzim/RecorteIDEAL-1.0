#!/usr/bin/env python3
"""Recorte IDEAL local (CUDA / MPS / CPU): DougSam 1.0 -> RecorteIDEAL 1.0.

Produz exatamente a mesma estrutura de saída do `scripts/recorte_nuvem.py`:
    <saida>/pha/00000.png ...
    <saida>/mask_00.png ...
    <saida>/tempos.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Optional

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from recorte_ideal.pesos import DOUGSAM_VARIANTES, garantir_pesos  # noqa: E402


def executar_local(
    video: str,
    cliques: str,
    saida: str = "recorte",
    pesos_dir: Optional[str] = None,
    max_size: int = 1080,
    pedaco: int = 600,
    dougsam_modelo: str = "tiny",
    warmup: int = 10,
    erode: int = 10,
    dilate: int = 10,
    device: str = "auto",
) -> list:
    from recorte_ideal.pipeline import processar_plano

    with open(cliques, "r", encoding="utf-8") as f_clq:
        raw_planos = json.load(f_clq)
    planos = [raw_planos] if isinstance(raw_planos, dict) else list(raw_planos)
    if not planos:
        raise ValueError(f"Nenhum plano encontrado em {cliques}")

    for mod in sorted({p.get("dougsam_modelo") or dougsam_modelo for p in planos}):
        garantir_pesos(pesos_dir=pesos_dir, dougsam_modelo=mod)

    saida_path = Path(saida)
    pha_dir = saida_path / "pha"
    pha_dir.mkdir(parents=True, exist_ok=True)

    tempos = []
    for i, plano in enumerate(planos):
        print(
            f"[local] Plano {i + 1}/{len(planos)}: "
            f"[{plano['inicio']}..{plano['fim']}] (clique q={plano['quadro']})"
        )
        res = processar_plano(
            video_bytes_ou_caminho=video,
            plano_dict=plano,
            pesos_dir=pesos_dir,
            dougsam_modelo=dougsam_modelo,
            max_size=max_size,
            pedaco=pedaco,
            warmup=warmup,
            erode=erode,
            dilate=dilate,
            device=device,
        )
        (saida_path / f"mask_{i:02d}.png").write_bytes(res["mask_png"])
        for n, png_bytes in res["alfas"].items():
            (pha_dir / f"{int(n):05d}.png").write_bytes(png_bytes)
        tempos.append(res["tempos"])

    tempos_path = saida_path / "tempos.json"
    with open(tempos_path, "w", encoding="utf-8") as f_out:
        json.dump(tempos, f_out, indent=2, ensure_ascii=False)
    print(json.dumps(tempos, indent=2, ensure_ascii=False))
    return tempos


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Executa o pipeline Recorte IDEAL localmente (CUDA / MPS / CPU)."
    )
    parser.add_argument("--video", required=True, help="Caminho do vídeo fonte.")
    parser.add_argument("--cliques", required=True, help="Caminho do cliques.json.")
    parser.add_argument("--saida", default="recorte", help="Pasta de saída (padrão: recorte).")
    parser.add_argument("--pesos-dir", default=None, help="Pasta de pesos (padrão: pesos/).")
    parser.add_argument("--device", default="auto", help="Dispositivo: auto, cuda, mps ou cpu.")
    parser.add_argument(
        "--dougsam-modelo",
        choices=tuple(DOUGSAM_VARIANTES.keys()),
        default="tiny",
        help="Variante do DougSam 1.0 (padrão: tiny).",
    )
    parser.add_argument("--max-size", type=int, default=1080, help="Limite do menor lado (-1 = sem limite).")
    parser.add_argument("--pedaco", type=int, default=600, help="Quadros por pedaço (padrão: 600).")
    parser.add_argument("--warmup", type=int, default=10, help="Quadros de warmup (padrão: 10).")
    parser.add_argument("--erode", type=int, default=10, help="Raio de erosão (padrão: 10).")
    parser.add_argument("--dilate", type=int, default=10, help="Raio de dilatação (padrão: 10).")
    args = parser.parse_args(argv)

    executar_local(
        video=args.video,
        cliques=args.cliques,
        saida=args.saida,
        pesos_dir=args.pesos_dir,
        max_size=args.max_size,
        pedaco=args.pedaco,
        dougsam_modelo=args.dougsam_modelo,
        warmup=args.warmup,
        erode=args.erode,
        dilate=args.dilate,
        device=args.device,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
