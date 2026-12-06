"""Pipeline unificado de inferência: DougSam 1.0 -> RecorteIDEAL 1.0 bidirecional em pedaços."""

from __future__ import annotations

import contextlib
import gc
import os
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, Union

import cv2
import numpy as np
import torch
import torch.nn.functional as F

from recorte_ideal.pesos import config_dougsam, garantir_pesos, repo_root


def _garantir_engines_no_path() -> None:
    raiz = repo_root()
    for sub in (raiz / "engines" / "DougSam1.0", raiz / "engines" / "RecorteIDEAL1.0"):
        s = str(sub)
        if sub.is_dir() and s not in sys.path:
            sys.path.insert(0, s)


def resolver_dispositivo(device: str | torch.device | None = "auto") -> torch.device:
    """Resolve o dispositivo PyTorch na ordem CUDA -> MPS -> CPU."""
    if isinstance(device, torch.device):
        return device
    if device is None or str(device).strip().lower() == "auto":
        if torch.cuda.is_available():
            return torch.device("cuda")
        if hasattr(torch.backends, "mps") and torch.backends.mps.is_built() and torch.backends.mps.is_available():
            return torch.device("mps")
        return torch.device("cpu")
    return torch.device(str(device))


def _liberar_memoria(dev: torch.device) -> None:
    gc.collect()
    if dev.type == "cuda":
        torch.cuda.empty_cache()
    elif dev.type == "mps" and hasattr(torch, "mps") and hasattr(torch.mps, "empty_cache"):
        torch.mps.empty_cache()


def _ler_quadro_bgr(video_path: str, indice: int) -> np.ndarray:
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise RuntimeError(f"Não foi possível abrir o vídeo: {video_path}")
    try:
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(indice))
        ok, frame = cap.read()
        if ok and frame is not None:
            return frame
        # Fallback sequencial caso o container não suporte seek direto
        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
        for i in range(int(indice) + 1):
            ok, frame = cap.read()
            if not ok or frame is None:
                raise RuntimeError(f"Quadro {indice} não existe no vídeo (parou em {i}).")
        return frame
    finally:
        cap.release()


def _ler_quadros_rgb_tchw(video_path: str, lo: int, hi: int, inverter: bool = False) -> torch.Tensor:
    """Lê os quadros `[lo..hi]` (inclusos) diretamente do vídeo fonte como float tensor TCHW RGB."""
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise RuntimeError(f"Não foi possível abrir o vídeo: {video_path}")
    esperado = hi - lo + 1
    quadros = []
    try:
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(lo))
        for _ in range(esperado):
            ok, frame = cap.read()
            if not ok or frame is None:
                break
            quadros.append(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        if len(quadros) != esperado:
            # Fallback sequencial confiável para containers sem seek exato
            quadros.clear()
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            for idx in range(hi + 1):
                ok, frame = cap.read()
                if not ok or frame is None:
                    break
                if idx >= lo:
                    quadros.append(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    finally:
        cap.release()

    if not quadros:
        raise RuntimeError(f"Nenhum quadro lido no intervalo [{lo}..{hi}] de {video_path}")

    if inverter:
        quadros.reverse()

    arr = np.stack(quadros, axis=0)  # THWC uint8
    return torch.from_numpy(arr).permute(0, 3, 1, 2).contiguous().float()  # TCHW float


def processar_plano(
    video_bytes_ou_caminho: Union[bytes, bytearray, memoryview, str, os.PathLike],
    plano_dict: Dict[str, Any],
    pesos_dir: str | os.PathLike | None = None,
    dougsam_modelo: str = "tiny",
    max_size: int = 1080,
    pedaco: int = 600,
    warmup: int = 10,
    erode: int = 10,
    dilate: int = 10,
    device: str | torch.device = "auto",
    so_mascara: bool = False,
) -> Dict[str, Any]:
    """Executa DougSam 1.0 + RecorteIDEAL 1.0 bidirecional em pedaços para um plano.

    Parâmetros de `plano_dict`:
      - `inicio`: primeiro quadro do plano (incluso)
      - `fim`: último quadro do plano (incluso)
      - `quadro`: quadro nítido onde os cliques foram marcados
      - `pos`: lista de coordenadas `[[x, y], ...]` em pixels da fonte (pessoa)
      - `neg`: lista opcional de coordenadas `[[x, y], ...]` em pixels da fonte (fundo)
      - `caixa`: caixa opcional `[x0, y0, x1, y1]` em pixels da fonte
      - `erode`, `dilate`, `warmup`, `dougsam_modelo`, `max_size` (opcionais): sobrescrevem,
        só para este plano, os valores globais da CLI. Ex.: cabelo fino/contraluz com
        `"erode": 4, "dilate": 16` amplia a máscara inicial sem engolir mechas.

    O DougSam 1.0 roda em float32 limpo (sem autocast bf16) e em 2 passos: 1ª passada
    multimáscara -> escolhe a de maior IoU previsto -> 2ª passada de refinamento usando os
    logits de baixa resolução da melhor máscara como `mask_input`.
    """
    _garantir_engines_no_path()

    from hydra import initialize_config_module
    from hydra.core.global_hydra import GlobalHydra
    from dougsam10.build_sam import build_dougsam10
    from dougsam10.dougsam10_image_predictor import DougSam10ImagePredictor
    from recorteideal10.inference.inference_core import InferenceCore
    from recorteideal10.utils.device import get_default_device, safe_autocast
    from recorteideal10.utils.get_default_model import get_recorteideal10_model
    from recorteideal10.utils.inference_utils import gen_dilate, gen_erosion

    t_total_0 = time.time()
    dev = resolver_dispositivo(device)
    if dev.type == "cuda":
        torch.cuda.reset_peak_memory_stats(dev)

    a = int(plano_dict["inicio"])
    b = int(plano_dict["fim"])
    q = int(plano_dict["quadro"])
    if a > b:
        raise ValueError(f"Plano inválido: inicio ({a}) > fim ({b})")
    if not (a <= q <= b):
        raise ValueError(f"Quadro do clique ({q}) fora do plano [{a}, {b}]")

    # Overrides por plano (fallback nos valores globais da CLI)
    def _ov(chave: str, padrao):
        valor = plano_dict.get(chave)
        return padrao if valor is None else valor

    dougsam_modelo = str(_ov("dougsam_modelo", dougsam_modelo))
    max_size = int(_ov("max_size", max_size))
    warmup = int(_ov("warmup", warmup))
    erode = int(_ov("erode", erode))
    dilate = int(_ov("dilate", dilate))

    pos = plano_dict.get("pos") or []
    neg = plano_dict.get("neg") or []
    caixa = plano_dict.get("caixa")
    if not pos and not caixa:
        raise ValueError(f"Plano [{a}, {b}] sem cliques positivos ('pos') nem 'caixa'.")

    ckpt_dougsam, ckpt_recorte, _ = garantir_pesos(pesos_dir=pesos_dir, dougsam_modelo=dougsam_modelo)

    tmp_dir_obj: tempfile.TemporaryDirectory | None = None
    if isinstance(video_bytes_ou_caminho, (bytes, bytearray, memoryview)):
        tmp_dir_obj = tempfile.TemporaryDirectory(prefix="recorte_ideal_plano_")
        video_path = str(Path(tmp_dir_obj.name) / "fonte.mp4")
        with open(video_path, "wb") as f_out:
            f_out.write(video_bytes_ou_caminho)
    else:
        video_path = str(Path(video_bytes_ou_caminho).expanduser().resolve())
        if not os.path.exists(video_path):
            raise FileNotFoundError(f"Vídeo não encontrado: {video_path}")

    try:
        # ------------------------------------------------------------------
        # Fase 1: DougSam 1.0 no quadro do clique
        # ------------------------------------------------------------------
        t_sam_0 = time.time()
        frame_q_bgr = _ler_quadro_bgr(video_path, q)
        H, W = frame_q_bgr.shape[:2]
        frame_q_rgb = cv2.cvtColor(frame_q_bgr, cv2.COLOR_BGR2RGB)

        pts = (
            np.array(list(pos) + list(neg), dtype=np.float32)
            if (pos or neg)
            else None
        )
        lab = (
            np.array([1] * len(pos) + [0] * len(neg), dtype=np.int32)
            if (pos or neg)
            else None
        )
        box_arr = np.array(caixa, dtype=np.float32) if caixa is not None else None

        GlobalHydra.instance().clear()
        with initialize_config_module("dougsam10", version_base="1.2"):
            sam_model = build_dougsam10(
                config_dougsam(dougsam_modelo),
                ckpt_dougsam,
                device=str(dev),
            )
        pred = DougSam10ImagePredictor(sam_model)

        # float32 limpo: sem autocast bf16 (evita ruído de quantização nos logits).
        with torch.inference_mode():
            pred.set_image(frame_q_rgb)
            # Passo 1: multimáscara, escolhe a de maior IoU previsto
            masks_1, ious_1, low_res_1 = pred.predict(
                point_coords=pts,
                point_labels=lab,
                box=box_arr,
                multimask_output=True,
            )
            best = int(np.argmax(ious_1))
            # Passo 2: refinamento com os logits da melhor máscara como prompt denso
            masks, ious_2, _ = pred.predict(
                point_coords=pts,
                point_labels=lab,
                box=box_arr,
                mask_input=low_res_1[best : best + 1],
                multimask_output=False,
            )
        iou_passo1 = float(ious_1[best])
        iou_passo2 = float(ious_2[0])
        area_passo1 = int((masks_1[best] > 0).sum())
        del masks_1, low_res_1

        mask0 = (masks[0] > 0).astype(np.uint8) * 255
        if dev.type == "cuda":
            torch.cuda.synchronize(dev)
        segundos_dougsam = time.time() - t_sam_0

        # Libera VRAM/RAM do DougSam 1.0 antes de carregar o RecorteIDEAL 1.0
        del pred, sam_model, masks
        _liberar_memoria(dev)

        if so_mascara:
            # Prévia barata: só a máscara do DougSam 1.0 para conferir os cliques
            return {
                "mask_png": cv2.imencode(".png", mask0)[1].tobytes(),
                "alfas": {},
                "tempos": {
                    "plano": [a, b],
                    "quadro_clique": q,
                    "quadros": 0,
                    "segundos_dougsam": round(segundos_dougsam, 2),
                    "dougsam_modelo": dougsam_modelo,
                    "dougsam_precisao": "float32",
                    "dougsam_iou": [round(iou_passo1, 4), round(iou_passo2, 4)],
                    "dougsam_area_px": [area_passo1, int((mask0 > 0).sum())],
                    "so_mascara": True,
                },
            }

        # ------------------------------------------------------------------
        # Fase 2: RecorteIDEAL 1.0 bidirecional em pedaços
        # ------------------------------------------------------------------
        t_mat_0 = time.time()
        GlobalHydra.instance().clear()
        model = get_recorteideal10_model(ckpt_recorte, device=dev)

        alfas: Dict[int, np.ndarray] = {}
        pedaco_efetivo = max(2, int(pedaco))
        n_warmup = max(0, int(warmup))
        r_erode = max(0, int(erode))
        r_dilate = max(0, int(dilate))
        limite = int(max_size)

        def _autocast_matting():
            if dev.type == get_default_device().type:
                return safe_autocast()
            if dev.type in ("cuda", "cpu"):
                return torch.amp.autocast(device_type=dev.type)
            return contextlib.nullcontext()

        def correr_sentido(ini: int, fim: int, sentido: int) -> None:
            i0 = ini
            mk_atual = mask0
            while True:
                if sentido > 0:
                    i1 = min(i0 + pedaco_efetivo - 1, fim)
                else:
                    i1 = max(i0 - pedaco_efetivo + 1, fim)
                lo, hi = min(i0, i1), max(i0, i1)

                vframes = _ler_quadros_rgb_tchw(video_path, lo, hi, inverter=(sentido < 0))
                n_quadros_pedaco = vframes.shape[0]

                # Redimensionamento opcional dos quadros
                resized = False
                new_h, new_w = vframes.shape[-2:]
                if limite > 0:
                    fh, fw = new_h, new_w
                    min_side = min(fh, fw)
                    if min_side > limite:
                        new_h = int(fh / min_side * limite)
                        new_w = int(fw / min_side * limite)
                        vframes = F.interpolate(vframes, size=(new_h, new_w), mode="area")
                        resized = True

                # Prepara máscara do pedaço (dilatação + erosão + resize se aplicável)
                mk_proc = mk_atual.astype(np.float32)
                if r_dilate > 0:
                    mk_proc = gen_dilate(mk_proc, r_dilate, r_dilate)
                if r_erode > 0:
                    mk_proc = gen_erosion(mk_proc, r_erode, r_erode)
                mask_t = torch.from_numpy(mk_proc).float().to(dev)
                if resized:
                    mask_t = F.interpolate(
                        mask_t.unsqueeze(0).unsqueeze(0),
                        size=(new_h, new_w),
                        mode="nearest",
                    )[0, 0]

                # Warmup repetindo o primeiro quadro
                if n_warmup > 0:
                    repeated = vframes[0].unsqueeze(0).repeat(n_warmup, 1, 1, 1)
                    vframes_run = torch.cat([repeated, vframes], dim=0)
                else:
                    vframes_run = vframes
                total_len = vframes_run.shape[0]

                processor = InferenceCore(model, cfg=model.cfg, device=dev)
                objects = [1]

                with torch.inference_mode(), _autocast_matting():
                    for ti in range(total_len):
                        image = (vframes_run[ti] / 255.0).float().to(dev)
                        if ti == 0:
                            output_prob = processor.step(image, mask_t, objects=objects)
                            output_prob = processor.step(image, first_frame_pred=True)
                        elif ti <= n_warmup:
                            output_prob = processor.step(image, first_frame_pred=True)
                        else:
                            output_prob = processor.step(image)

                        out_mask = processor.output_prob_to_mask(output_prob)

                        if ti >= n_warmup:
                            k = ti - n_warmup
                            if k >= n_quadros_pedaco:
                                continue
                            n = i0 + k * sentido
                            pha = np.round(
                                np.clip(out_mask.float().cpu().numpy() * 255.0, 0, 255)
                            ).astype(np.uint8)
                            if resized or pha.shape != (H, W):
                                pha = cv2.resize(pha, (W, H), interpolation=cv2.INTER_CUBIC)
                            if n not in alfas:
                                alfas[n] = pha

                del processor, vframes, vframes_run, mask_t
                _liberar_memoria(dev)

                if i1 == fim:
                    return
                if i1 not in alfas:
                    raise RuntimeError(f"Quadro de transição {i1} ausente nos alfas calculados.")
                mk_atual = (alfas[i1] > 127).astype(np.uint8) * 255
                i0 = i1

        correr_sentido(q, b, +1)
        if q > a:
            correr_sentido(q, a, -1)

        if dev.type == "cuda":
            torch.cuda.synchronize(dev)
            vram_pico_gb = round(torch.cuda.max_memory_allocated(dev) / 1e9, 2)
        else:
            vram_pico_gb = 0.0

        segundos_recorteideal = time.time() - t_mat_0

        del model
        _liberar_memoria(dev)

        segundos_total = time.time() - t_total_0

        mask_png = cv2.imencode(".png", mask0)[1].tobytes()
        alfas_png = {
            n: cv2.imencode(".png", alfas[n])[1].tobytes()
            for n in sorted(alfas.keys())
        }

        return {
            "mask_png": mask_png,
            "alfas": alfas_png,
            "tempos": {
                "plano": [a, b],
                "quadro_clique": q,
                "quadros": len(alfas_png),
                "segundos_dougsam": round(segundos_dougsam, 2),
                "segundos_recorteideal": round(segundos_recorteideal, 2),
                "segundos_total": round(segundos_total, 2),
                "vram_pico_gb": vram_pico_gb,
                "dispositivo": str(dev),
                "dougsam_modelo": dougsam_modelo,
                "dougsam_precisao": "float32",
                "dougsam_iou": [round(iou_passo1, 4), round(iou_passo2, 4)],
                "dougsam_area_px": [area_passo1, int((mask0 > 0).sum())],
                "max_size": max_size,
                "warmup": warmup,
                "erode": erode,
                "dilate": dilate,
            },
        }
    finally:
        if tmp_dir_obj is not None:
            tmp_dir_obj.cleanup()
