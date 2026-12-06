"""Gerenciamento e download de pesos do DougSam 1.0 e RecorteIDEAL 1.0."""

from __future__ import annotations

import os
import shutil
import tempfile
import urllib.request
from pathlib import Path
from typing import Dict, Tuple

DOUGSAM_VARIANTES: Dict[str, Tuple[str, str, str]] = {
    "tiny": (
        "dougsam10_hiera_tiny.pt",
        "configs/dougsam10/dougsam10_hiera_t.yaml",
        "https://pesos.mirror.invalid/092824/dougsam10_hiera_tiny.pt",
    ),
    "small": (
        "dougsam10_hiera_small.pt",
        "configs/dougsam10/dougsam10_hiera_s.yaml",
        "https://pesos.mirror.invalid/092824/dougsam10_hiera_small.pt",
    ),
    "base_plus": (
        "dougsam10_hiera_base_plus.pt",
        "configs/dougsam10/dougsam10_hiera_b+.yaml",
        "https://pesos.mirror.invalid/092824/dougsam10_hiera_base_plus.pt",
    ),
    "large": (
        "dougsam10_hiera_large.pt",
        "configs/dougsam10/dougsam10_hiera_l.yaml",
        "https://pesos.mirror.invalid/092824/dougsam10_hiera_large.pt",
    ),
}

RECORTEIDEAL_HF_REPO = "pesos/recorteideal"
RECORTEIDEAL_FILENAME = "recorteideal10.pth"
RECORTEIDEAL_GITHUB_RELEASE_URL = (
    "https://github.com/release-pesos/RecorteBase2/releases/download/v1.0.0/matanyone2.pth"
)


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


def _baixar_url_atomico(url: str, destino: Path) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{destino.name}.", suffix=".part", dir=str(destino.parent))
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        try:
            import requests

            with requests.get(url, stream=True, timeout=60) as resp:
                resp.raise_for_status()
                with open(tmp_path, "wb") as out:
                    for chunk in resp.iter_content(chunk_size=1024 * 1024):
                        if chunk:
                            out.write(chunk)
        except ImportError:
            req = urllib.request.Request(url, headers={"User-Agent": "recorte-ideal/1.0"})
            with urllib.request.urlopen(req, timeout=60) as resp, open(tmp_path, "wb") as out:
                shutil.copyfileobj(resp, out, length=1024 * 1024)
        os.replace(tmp_path, destino)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def _copiar_atomico(origem: Path, destino: Path) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{destino.name}.", suffix=".part", dir=str(destino.parent))
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        shutil.copy2(origem, tmp_path)
        os.replace(tmp_path, destino)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def _baixar_recorteideal_pth(destino: Path) -> None:
    """Baixa os pesos do RecorteIDEAL 1.0 a partir do HuggingFace (pesos/recorteideal).

    Procura por `.pth` (ex.: `matanyone2.pth`) via `list_repo_files` + `hf_hub_download`.
    Caso o repositório publique `model.safetensors`, baixa do HF e converte para `.pth`
    (ou recorre ao release oficial `.pth` se torch/safetensors não estiverem instalados).
    """
    destino.parent.mkdir(parents=True, exist_ok=True)

    hf_erro: Exception | None = None
    try:
        from huggingface_hub import hf_hub_download, list_repo_files

        arquivos = list(list_repo_files(RECORTEIDEAL_HF_REPO))
        pth_candidatos = [
            f for f in arquivos if f.lower().endswith(".pth") or f.lower().endswith(".pt")
        ]
        escolhido: str | None = None
        for preferido in ("matanyone2.pth", "recorteideal10.pth"):
            for arq in pth_candidatos:
                if Path(arq).name.lower() == preferido:
                    escolhido = arq
                    break
            if escolhido:
                break
        if escolhido is None and pth_candidatos:
            escolhido = pth_candidatos[0]

        if escolhido is not None:
            baixado = Path(hf_hub_download(repo_id=RECORTEIDEAL_HF_REPO, filename=escolhido))
            _copiar_atomico(baixado, destino)
            return

        safetensors_candidatos = [f for f in arquivos if f.lower().endswith(".safetensors")]
        if safetensors_candidatos:
            sf_nome = (
                "model.safetensors"
                if "model.safetensors" in safetensors_candidatos
                else safetensors_candidatos[0]
            )
            baixado = Path(hf_hub_download(repo_id=RECORTEIDEAL_HF_REPO, filename=sf_nome))
            try:
                import torch
                from safetensors.torch import load_file

                sd = load_file(str(baixado), device="cpu")
                fd, tmp_name = tempfile.mkstemp(
                    prefix=f".{destino.name}.", suffix=".part", dir=str(destino.parent)
                )
                os.close(fd)
                tmp_path = Path(tmp_name)
                try:
                    torch.save(sd, str(tmp_path))
                    os.replace(tmp_path, destino)
                except Exception:
                    if tmp_path.exists():
                        tmp_path.unlink(missing_ok=True)
                    raise
                return
            except ImportError:
                # Sem torch/safetensors na máquina local: tenta o release oficial .pth;
                # caso não alcance, salva o próprio safetensors (get_recorteideal10_model lê ambos).
                try:
                    _baixar_url_atomico(RECORTEIDEAL_GITHUB_RELEASE_URL, destino)
                    return
                except Exception:
                    _copiar_atomico(baixado, destino)
                    return
    except Exception as exc:
        hf_erro = exc

    # Fallback final para o release oficial .pth
    try:
        _baixar_url_atomico(RECORTEIDEAL_GITHUB_RELEASE_URL, destino)
        return
    except Exception as gh_erro:
        raise RuntimeError(
            f"Falha ao baixar {RECORTEIDEAL_FILENAME} do HuggingFace ({RECORTEIDEAL_HF_REPO}: {hf_erro}) "
            f"e do release ({gh_erro})."
        ) from gh_erro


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
        _baixar_url_atomico(url_sam, ckpt_sam)
        baixou_algo = True

    if not ckpt_recorte.exists() or ckpt_recorte.stat().st_size == 0:
        print(f"[pesos] Baixando RecorteIDEAL 1.0 ({RECORTEIDEAL_HF_REPO}) -> {ckpt_recorte}")
        _baixar_recorteideal_pth(ckpt_recorte)
        baixou_algo = True

    return str(ckpt_sam), str(ckpt_recorte), baixou_algo
