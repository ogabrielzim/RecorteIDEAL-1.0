"""Gerenciamento e download de pesos do DougSam 1.0 e RecorteIDEAL 1.0."""

from __future__ import annotations

import hashlib
import os
import shutil
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict, Tuple

PESOS_BASE_URL = "https://oppwzzhxwkmzojmbsljg.supabase.co/storage/v1/object/public/pesos-zimstudio"

DOUGSAM_VARIANTES: Dict[str, Tuple[str, str, str]] = {
    "tiny": (
        "dougsam10_hiera_tiny.pt",
        "configs/dougsam10/dougsam10_hiera_t.yaml",
        f"{PESOS_BASE_URL}/dougsam10_hiera_tiny.pt",
    ),
    "small": (
        "dougsam10_hiera_small.pt",
        "configs/dougsam10/dougsam10_hiera_s.yaml",
        f"{PESOS_BASE_URL}/dougsam10_hiera_small.pt",
    ),
    "base_plus": (
        "dougsam10_hiera_base_plus.pt",
        "configs/dougsam10/dougsam10_hiera_b+.yaml",
        f"{PESOS_BASE_URL}/dougsam10_hiera_base_plus.pt",
    ),
    "large": (
        "dougsam10_hiera_large.pt",
        "configs/dougsam10/dougsam10_hiera_l.yaml",
        f"{PESOS_BASE_URL}/dougsam10_hiera_large.pt",
    ),
}

RECORTEIDEAL_FILENAME = "recorteideal10.pth"


def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def resolver_pesos_dir(pesos_dir: str | os.PathLike | None = None) -> Path:
    if pesos_dir is not None and str(pesos_dir).strip():
        return Path(pesos_dir).expanduser().resolve()
    env_dir = os.environ.get("RECORTE_IDEAL_PESOS_DIR")
    if env_dir and env_dir.strip():
        return Path(env_dir).expanduser().resolve()
    return repo_root() / "pesos"


def config_dougsam(dougsam_modelo: str = "tiny") -> str:
    if dougsam_modelo not in DOUGSAM_VARIANTES:
        opcoes = ", ".join(DOUGSAM_VARIANTES.keys())
        raise ValueError(f"Variante DougSam1.0 inválida: {dougsam_modelo!r}. Use: {opcoes}")
    return DOUGSAM_VARIANTES[dougsam_modelo][1]


def _request_stream(url: str, destino: Path, espera_sha: str | None = None) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{destino.name}.", suffix=".part", dir=str(destino.parent))
    os.close(fd)
    tmp_path = Path(tmp_name)
    sha = hashlib.sha256()
    try:
        try:
            import requests

            with requests.get(url, stream=True, timeout=60) as resp:
                resp.raise_for_status()
                with open(tmp_path, "wb") as out:
                    for chunk in resp.iter_content(chunk_size=1024 * 1024):
                        if chunk:
                            if espera_sha:
                                sha.update(chunk)
                            out.write(chunk)
        except ImportError:
            req = urllib.request.Request(url, headers={"User-Agent": "recorte-ideal/1.0"})
            with urllib.request.urlopen(req, timeout=60) as resp, open(tmp_path, "wb") as out:
                while True:
                    bloco = resp.read(1024 * 1024)
                    if not bloco:
                        break
                    if espera_sha:
                        sha.update(bloco)
                    out.write(bloco)
        if espera_sha and sha.hexdigest() != espera_sha:
            raise RuntimeError(f"Checksum divergente ao baixar {url}")
        os.replace(tmp_path, destino)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def _montar_de_partes(nome: str, destino: Path) -> None:
    """Baixa `parts/{nome}.json` e monta o arquivo a partir das partes verificadas."""
    man_url = f"{PESOS_BASE_URL}/parts/{nome}.json"
    fd, tmp_name = tempfile.mkstemp(prefix=f".{destino.name}.", suffix=".part", dir=str(destino.parent))
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        with urllib.request.urlopen(urllib.request.Request(man_url, headers={"User-Agent": "recorte-ideal/1.0"}), timeout=60) as r:
            import json

            man = json.load(r)
        partes = man["parts"]
        esperado = man.get("total", sum(p["size"] for p in partes))
        with open(tmp_path, "wb") as out:
            for p in partes:
                fd_p, tmp_p = tempfile.mkstemp(prefix=".peso-", dir="/tmp")
                os.close(fd_p)
                tmp_par = Path(tmp_p)
                try:
                    _request_stream(f"{PESOS_BASE_URL}/{p['key']}", tmp_par, espera_sha=p["sha256"])
                    out.write(tmp_par.read_bytes())
                finally:
                    tmp_par.unlink(missing_ok=True)
        if tmp_path.stat().st_size != esperado:
            raise RuntimeError(f"Tamanho final divergente ao montar {nome}: {tmp_path.stat().st_size} != {esperado}")
        os.replace(tmp_path, destino)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def _baixar_pesos(nome: str, destino: Path) -> None:
    """Baixa `nome` do bucket de pesos; caídos, monta via partes checksumadas."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    try:
        _request_stream(f"{PESOS_BASE_URL}/{nome}", destino)
    except (RuntimeError, urllib.error.URLError, OSError):
        _montar_de_partes(nome, destino)


def garantir_pesos(
    pesos_dir: str | os.PathLike | None = None,
    dougsam_modelo: str = "tiny",
) -> Tuple[str, str, bool]:
    """Garante os checkpoints de DougSam 1.0 e RecorteIDEAL 1.0 em `pesos_dir`.

    Retorna `(ckpt_dougsam, ckpt_recorteideal, baixou_algo)`.
    """
    if dougsam_modelo not in DOUGSAM_VARIANTES:
        opcoes = ", ".join(DOUGSAM_VARIANTES.keys())
        raise ValueError(f"Variante DougSam1.0 inválida: {dougsam_modelo!r}. Use: {opcoes}")

    pasta = resolver_pesos_dir(pesos_dir)
    pasta.mkdir(parents=True, exist_ok=True)

    nome_sam, _, url_sam = DOUGSAM_VARIANTES[dougsam_modelo]
    ckpt_sam = pasta / nome_sam
    ckpt_recorte = pasta / RECORTEIDEAL_FILENAME

    baixou_algo = False

    if not ckpt_sam.exists() or ckpt_sam.stat().st_size == 0:
        print(f"[pesos] Baixando DougSam 1.0 ({dougsam_modelo}) -> {ckpt_sam}")
        _baixar_pesos(Path(url_sam).name, ckpt_sam)
        baixou_algo = True

    if not ckpt_recorte.exists() or ckpt_recorte.stat().st_size == 0:
        print(f"[pesos] Baixando RecorteIDEAL 1.0 -> {ckpt_recorte}")
        _baixar_pesos(RECORTEIDEAL_FILENAME, ckpt_recorte)
        baixou_algo = True

    return str(ckpt_sam), str(ckpt_recorte), baixou_algo
