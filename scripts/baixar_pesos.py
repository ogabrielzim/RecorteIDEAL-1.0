#!/usr/bin/env python3
"""Baixa checkpoints de DougSam 1.0 e RecorteIDEAL 1.0 para uma pasta local."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from recorte_ideal.pesos import DOUGSAM_VARIANTES, garantir_pesos  # noqa: E402


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Baixa os pesos do DougSam 1.0 e do RecorteIDEAL 1.0."
    )
    parser.add_argument(
        "--dir",
        default="pesos",
        help="Pasta de destino dos pesos (padrão: pesos).",
    )
    parser.add_argument(
        "--dougsam-modelo",
        "--modelo",
        dest="dougsam_modelo",
        choices=tuple(DOUGSAM_VARIANTES.keys()) + ("todos",),
        default="tiny",
        help="Porte do DougSam 1.0 a baixar: tiny, small, base_plus, large ou todos (padrão: tiny).",
    )
    args = parser.parse_args(argv)

    modelos = (
        list(DOUGSAM_VARIANTES.keys())
        if args.dougsam_modelo == "todos"
        else [args.dougsam_modelo]
    )
    for mod in modelos:
        ckpt_sam, ckpt_rec, baixou = garantir_pesos(pesos_dir=args.dir, dougsam_modelo=mod)
        status = "baixado" if baixou else "já presente"
        print(f"[ok] ({status}) DougSam ({mod}): {ckpt_sam}")
        print(f"[ok] ({status}) RecorteIDEAL 1.0: {ckpt_rec}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
