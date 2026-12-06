#!/usr/bin/env python3
"""Ferramentas locais do Recorte IDEAL (Zim Studio).

Subcomandos:
    python3 scripts/recorte_util.py planos  <video> <cliques.json> [--limiar 0.35]
    python3 scripts/recorte_util.py grade   <video> <quadro> <grade.jpg>
    python3 scripts/recorte_util.py montar  <video> <pasta_recorte> [--fundo 255,0,255] [--niveis 0.35,0.65] [--verde] [--pular-mov]
    python3 scripts/recorte_util.py vitrine <itens_ou_manifest.json> <saida.png> [--modo verde|magenta|niveis] [--quadro-meio]
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import subprocess
import sys
from fractions import Fraction
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple


VERDE_STUDIO_RGB = (120, 255, 155)  # #78FF9B
MAGENTA_QA_RGB = (255, 0, 255)      # #FF00FF


def _probe_fps(video: str) -> float:
    raw = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=r_frame_rate",
            "-of",
            "csv=p=0",
            video,
        ]
    ).decode().strip()
    if "/" in raw:
        return float(Fraction(raw))
    return float(raw)


def _probe_frame_count(video: str) -> int:
    raw = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-count_packets",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=nb_read_packets",
            "-of",
            "csv=p=0",
            video,
        ]
    ).decode().strip()
    if raw.isdigit():
        return int(raw)
    import cv2

    cap = cv2.VideoCapture(video)
    try:
        n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if n > 0:
            return n
        count = 0
        while cap.read()[0]:
            count += 1
        return count
    finally:
        cap.release()


def _ler_quadro_bgr(video: str, indice: int):
    import cv2

    cap = cv2.VideoCapture(video)
    if not cap.isOpened():
        raise RuntimeError(f"Não foi possível abrir o vídeo: {video}")
    try:
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(indice))
        ok, frame = cap.read()
        if ok and frame is not None:
            return frame
        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
        for i in range(int(indice) + 1):
            ok, frame = cap.read()
            if not ok or frame is None:
                raise RuntimeError(f"Quadro {indice} não existe no vídeo (parou em {i}).")
        return frame
    finally:
        cap.release()


def _encontrar_janela_pior_borda(al, win_size: int) -> Tuple[int, int, int]:
    """Retorna `(x0, y0, win)` da janela quadrada com maior densidade de meio-tom."""
    import cv2
    import numpy as np

    h, w = al.shape[:2]
    win = max(16, min(int(win_size), h, w))
    k = win if win % 2 == 1 else max(1, win - 1)
    meio = ((al > 15) & (al < 240)).astype(np.float32)
    if float(meio.sum()) < 1.0:
        # Fallback para borda binária caso o alfa não tenha pixels intermediários
        gx = cv2.Sobel(al.astype(np.float32), cv2.CV_32F, 1, 0, ksize=3)
        gy = cv2.Sobel(al.astype(np.float32), cv2.CV_32F, 0, 1, ksize=3)
        meio = (np.hypot(gx, gy) > 10.0).astype(np.float32)

    score = cv2.boxFilter(meio, -1, (k, k), normalize=False)
    cy, cx = np.unravel_index(int(np.argmax(score)), score.shape)
    half = win // 2
    y0 = max(0, min(int(cy) - half, h - win))
    x0 = max(0, min(int(cx) - half, w - win))
    return x0, y0, win


def _compor_bgr(frame_bgr, alfa_u8, fundo_rgb: Tuple[int, int, int]):
    import numpy as np

    k = (alfa_u8.astype(np.float32) / 255.0)[..., None]
    bg = np.empty_like(frame_bgr, dtype=np.float32)
    bg[:] = (fundo_rgb[2], fundo_rgb[1], fundo_rgb[0])  # RGB -> BGR
    comp = frame_bgr.astype(np.float32) * k + bg * (1.0 - k)
    return np.clip(np.round(comp), 0, 255).astype(np.uint8)


def _aplicar_niveis(alfa_u8, lo: float, hi: float):
    import numpy as np

    if hi <= lo:
        raise ValueError(f"--niveis inválido: hi ({hi}) precisa ser maior que lo ({lo})")
    al = alfa_u8.astype(np.float32) / 255.0
    out = np.clip((al - lo) / (hi - lo), 0.0, 1.0)
    return np.round(out * 255.0).astype(np.uint8)


# ---------------------------------------------------------------------------
# Subcomando 1: planos
# ---------------------------------------------------------------------------
def planos(video: str, saida: str, limiar: float = 0.35) -> List[Dict[str, Any]]:
    """Detecta cortes de câmera via FFmpeg e grava esqueleto do cliques.json."""
    n = _probe_frame_count(video)
    fps = _probe_fps(video)
    proc = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "info",
            "-i",
            video,
            "-vf",
            f"select='gt(scene,{limiar})',showinfo",
            "-an",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    ts = [
        float(line.split("pts_time:")[1].split()[0])
        for line in proc.stderr.splitlines()
        if "pts_time:" in line
    ]
    cortes = sorted({round(t * fps) for t in ts})
    bordas = [0] + [c for c in cortes if 0 < c < n] + [n]
    itens = [
        {
            "inicio": bordas[i],
            "fim": bordas[i + 1] - 1,
            "quadro": (bordas[i] + bordas[i + 1] - 1) // 2,
            "pos": [],
            "neg": [],
        }
        for i in range(len(bordas) - 1)
        if bordas[i + 1] > bordas[i]
    ]
    Path(saida).parent.mkdir(parents=True, exist_ok=True)
    with open(saida, "w", encoding="utf-8") as f_out:
        json.dump(itens, f_out, indent=2, ensure_ascii=False)
    print(
        f"{len(itens)} planos ({n} quadros, {fps:.3f} qps) -> {saida}. "
        "Apague os planos sem pessoa, confira o quadro de cada um (nítido, pessoa inteira) "
        "e marque os cliques na grade."
    )
    return itens


# ---------------------------------------------------------------------------
# Subcomando 2: grade
# ---------------------------------------------------------------------------
def grade(video: str, q: int | str, saida: str) -> None:
    """Desenha grade de 100 px numerada no quadro `q` em pixels da fonte."""
    import cv2

    qi = int(q)
    f = _ler_quadro_bgr(video, qi)
    h, w = f.shape[:2]
    for x in range(0, w, 100):
        cor = (0, 0, 255) if x % 500 == 0 else (0, 255, 255)
        cv2.line(f, (x, 0), (x, h), cor, 1)
        cv2.putText(f, str(x), (x + 3, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
    for y in range(0, h, 100):
        cor = (0, 0, 255) if y % 500 == 0 else (0, 255, 255)
        cv2.line(f, (0, y), (w, y), cor, 1)
        cv2.putText(f, str(y), (3, y + 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
    cv2.putText(
        f,
        f"q{qi}",
        (max(10, w - 160), 50),
        cv2.FONT_HERSHEY_SIMPLEX,
        1.4,
        (255, 255, 255),
        3,
    )
    Path(saida).parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(saida, f, [cv2.IMWRITE_JPEG_QUALITY, 85])
    print(f"{saida}: {w}x{h}, coordenadas em pixels da fonte")


# ---------------------------------------------------------------------------
# Subcomando 3: montar
# ---------------------------------------------------------------------------
def _renderizar_previa_mp4(
    base_cmd: List[str],
    sel: str,
    fps: float,
    w: int,
    h: int,
    cor_rgb: Tuple[int, int, int],
    destino: str,
) -> None:
    cor_hex = "0x%02X%02X%02X" % tuple(cor_rgb)
    subprocess.run(
        base_cmd
        + [
            "-filter_complex",
            (
                f"[0:v]{sel}[v];[1:v]format=gray,fps={fps}[al];[v][al]alphamerge=shortest=1[fg];"
                f"color=c={cor_hex}:s={w}x{h}:r={fps}[bg];"
                f"[bg][fg]overlay=shortest=1,format=yuv420p"
            ),
            "-c:v",
            "libx264",
            "-crf",
            "18",
            "-an",
            destino,
        ],
        check=True,
    )


def montar(
    video: str,
    pasta: str,
    fundo: Tuple[int, int, int] = MAGENTA_QA_RGB,
    niveis: Optional[Tuple[float, float]] = None,
    verde: bool = False,
    pular_mov: bool = False,
) -> None:
    """Monta pessoa.mov (ProRes 4444 com alfa), prévias MP4 e folha.jpg de QA."""
    import cv2
    import numpy as np

    pasta_p = Path(pasta)
    pha_nome = "pha"
    if niveis is not None:
        lo, hi = float(niveis[0]), float(niveis[1])
        print(
            f"[AVISO --niveis {lo:.2f},{hi:.2f}] Apertando a rampa do alfa para borda seca "
            "(indicado para texto/grafismo atrás do corpo). "
            "NÃO use --niveis em cabelo solto — isso corta os fios semitransparentes!"
        )
        pha_nome = "pha_niveis"
        out_niv = pasta_p / pha_nome
        out_niv.mkdir(parents=True, exist_ok=True)
        orig_fs = sorted(glob.glob(str(pasta_p / "pha" / "*.png")))
        if not orig_fs:
            raise SystemExit(f"nada em {pasta_p / 'pha'}")
        for fp in orig_fs:
            al = cv2.imread(fp, cv2.IMREAD_GRAYSCALE)
            cv2.imwrite(str(out_niv / os.path.basename(fp)), _aplicar_niveis(al, lo, hi))

    fs = sorted(glob.glob(str(pasta_p / pha_nome / "*.png")))
    if not fs:
        raise SystemExit(f"nada em {pasta_p / pha_nome}")

    nums = sorted(int(Path(f).stem) for f in fs)
    fps = _probe_fps(video)
    a, b = min(nums), max(nums)

    cap = cv2.VideoCapture(video)
    h, w = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)), int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    cap.release()
    if h <= 0 or w <= 0:
        f0 = _ler_quadro_bgr(video, a)
        h, w = f0.shape[:2]

    lista = str(pasta_p / ".alfas.txt")
    vazio = str(pasta_p / ".vazio.png")
    try:
        cv2.imwrite(vazio, np.zeros((h, w), np.uint8))
        have = set(nums)
        dur = 1.0 / fps
        with open(lista, "w", encoding="utf-8") as fl:
            ultimo_arq = vazio
            for n in range(a, b + 1):
                arq = os.path.abspath(
                    str(pasta_p / pha_nome / f"{n:05d}.png") if n in have else vazio
                )
                fl.write(f"file '{arq}'\nduration {dur:.9f}\n")
                ultimo_arq = arq
            # Regra do demuxer concat do FFmpeg para preservar a duração do último quadro
            fl.write(f"file '{ultimo_arq}'\n")

        sel = f"select='between(n\\,{a}\\,{b})',setpts=N/FRAME_RATE/TB"
        base = [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-i",
            video,
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            lista,
        ]

        gerados: List[str] = []

        if not pular_mov:
            mov_path = str(pasta_p / "pessoa.mov")
            subprocess.run(
                base
                + [
                    "-filter_complex",
                    f"[0:v]{sel}[v];[1:v]format=gray,fps={fps}[al];[v][al]alphamerge=shortest=1",
                    "-c:v",
                    "prores_ks",
                    "-profile:v",
                    "4444",
                    "-pix_fmt",
                    "yuva444p10le",
                    "-vendor",
                    "apl0",
                    "-an",
                    mov_path,
                ],
                check=True,
            )
            gerados.append(f"{mov_path} ({b - a + 1} quadros, a partir do quadro {a})")

        previa_path = str(pasta_p / "previa.mp4")
        _renderizar_previa_mp4(base, sel, fps, w, h, fundo, previa_path)
        gerados.append(previa_path)

        if verde:
            previa_verde_path = str(pasta_p / "previa_verde.mp4")
            _renderizar_previa_mp4(base, sel, fps, w, h, VERDE_STUDIO_RGB, previa_verde_path)
            gerados.append(previa_verde_path)

        # folha.jpg: até 10 quadros uniformes + zoom 2x na janela de até 300 px de maior meio-tom
        n_amostras = min(10, len(nums))
        if n_amostras == 1:
            escolhidos = [nums[0]]
        else:
            escolhidos = [
                nums[round(i * (len(nums) - 1) / (n_amostras - 1))]
                for i in range(n_amostras)
            ]

        linhas = []
        esc = 480.0 / float(h)
        full_w = max(1, int(round(w * esc)))
        for n in escolhidos:
            f = _ler_quadro_bgr(video, n)
            al = cv2.imread(str(pasta_p / pha_nome / f"{n:05d}.png"), cv2.IMREAD_GRAYSCALE)
            if al.shape[:2] != (h, w):
                al = cv2.resize(al, (w, h), interpolation=cv2.INTER_CUBIC)
            c = _compor_bgr(f, al, fundo)
            x0, y0, win = _encontrar_janela_pior_borda(al, 300)

            full = np.hstack(
                [
                    cv2.resize(f, (full_w, 480), interpolation=cv2.INTER_AREA),
                    cv2.resize(c, (full_w, 480), interpolation=cv2.INTER_AREA),
                ]
            )
            zoom = np.hstack(
                [
                    cv2.resize(f[y0 : y0 + win, x0 : x0 + win], (480, 480), interpolation=cv2.INTER_CUBIC),
                    cv2.resize(c[y0 : y0 + win, x0 : x0 + win], (480, 480), interpolation=cv2.INTER_CUBIC),
                ]
            )
            lin = np.hstack([full, zoom])
            cv2.putText(lin, f"q{n}", (10, 34), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 0), 4)
            cv2.putText(lin, f"q{n}", (10, 34), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2)
            linhas.append(lin)

        folha_path = str(pasta_p / "folha.jpg")
        cv2.imwrite(folha_path, np.vstack(linhas), [cv2.IMWRITE_JPEG_QUALITY, 85])
        gerados.append(folha_path)
        print(", ".join(gerados))
    finally:
        for tmp_f in (lista, vazio):
            if os.path.exists(tmp_f):
                os.remove(tmp_f)


# ---------------------------------------------------------------------------
# Subcomando 4: vitrine (prancha editorial de apresentação / QA)
# ---------------------------------------------------------------------------
def _carregar_fonte(tamanho: int, negrito: bool = False):
    from PIL import ImageFont

    candidatos = (
        [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
            "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
        ]
        if negrito
        else [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
            "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
        ]
    )
    for path in candidatos:
        if os.path.exists(path):
            return ImageFont.truetype(path, tamanho)
    return ImageFont.load_default()


def _rotulo_vertical(texto: str, largura: int, altura: int, bg_rgb=(248, 250, 252), fg_rgb=(15, 23, 42)):
    from PIL import Image, ImageDraw

    # Renderiza em alta resolução na horizontal e rotaciona 90° CCW com bicubic
    scale = 2
    fonte = _carregar_fonte(20 * scale, negrito=True)
    tmp = Image.new("RGB", (altura * scale, largura * scale), bg_rgb)
    draw = ImageDraw.Draw(tmp)
    bbox = draw.textbbox((0, 0), texto, font=fonte)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx = (altura * scale - tw) // 2 - bbox[0]
    ty = (largura * scale - th) // 2 - bbox[1]
    draw.text((tx, ty), texto, fill=fg_rgb, font=fonte)
    rot = tmp.rotate(90, expand=True)
    return rot.resize((largura, altura), Image.Resampling.LANCZOS)


def _ajustar_celula_rgb(img_rgb, alvo_w: int, alvo_h: int):
    """Redimensiona mantendo proporção com recorte central suave para preencher (alvo_w, alvo_h)."""
    from PIL import Image

    im = Image.fromarray(img_rgb)
    iw, ih = im.size
    escala = max(alvo_w / iw, alvo_h / ih)
    nw, nh = max(alvo_w, int(round(iw * escala))), max(alvo_h, int(round(ih * escala)))
    im = im.resize((nw, nh), Image.Resampling.LANCZOS)
    x0 = (nw - alvo_w) // 2
    y0 = (nh - alvo_h) // 2
    return im.crop((x0, y0, x0 + alvo_w, y0 + alvo_h)), (escala, x0, y0)


def _desenhar_pilula(draw, xy: Tuple[int, int], texto: str, fonte, bg=(15, 23, 42, 210), fg=(255, 255, 255)):
    x, y = xy
    bbox = draw.textbbox((0, 0), texto, font=fonte)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pad_x, pad_y = 8, 4
    draw.rounded_rectangle(
        [x, y, x + tw + 2 * pad_x, y + th + 2 * pad_y],
        radius=5,
        fill=bg,
    )
    draw.text((x + pad_x - bbox[0], y + pad_y - bbox[1]), texto, fill=fg, font=fonte)


def _ler_manifest_vitrine(itens_arg: str) -> Tuple[List[Dict[str, Any]], Path]:
    p = Path(itens_arg)
    if p.exists() and p.is_file():
        with open(p, "r", encoding="utf-8") as f:
            raw = json.load(f)
        if isinstance(raw, dict):
            takes = raw.get("takes") or raw.get("itens") or [raw]
        elif isinstance(raw, list):
            takes = raw
        else:
            raise ValueError(f"Formato inválido em {itens_arg}")
        return list(takes), p.parent.resolve()

    # Formato inline opcional: "titulo=video:recorte,..." ou "video:recorte,..."
    takes = []
    for idx, parte in enumerate(itens_arg.split(",")):
        parte = parte.strip()
        if not parte:
            continue
        if "=" in parte:
            titulo, resto = parte.split("=", 1)
        else:
            titulo, resto = f"Take {idx + 1:02d}", parte
        if ":" not in resto:
            raise FileNotFoundError(
                f"Arquivo '{itens_arg}' não encontrado e item inline inválido '{parte}' (use video:pasta_recorte)."
            )
        vid, rec = resto.split(":", 1)
        takes.append({"titulo": titulo.strip(), "video": vid.strip(), "recorte": rec.strip()})
    return takes, Path.cwd()


def _resolver_caminho(valor: str, base_dir: Path) -> str:
    p = Path(valor).expanduser()
    if p.is_absolute() or p.exists():
        return str(p)
    alt = base_dir / p
    return str(alt) if alt.exists() else str(p)


def _escolher_quadro_take(
    recorte_dir: Path,
    quadro_explicito: Optional[int],
    quadro_meio: bool,
    tempos_lista: Optional[List[Dict[str, Any]]] = None,
) -> Tuple[int, List[int]]:
    import cv2

    fs = sorted(glob.glob(str(recorte_dir / "pha" / "*.png")))
    if not fs:
        raise FileNotFoundError(f"Nenhum PNG de alfa encontrado em {recorte_dir / 'pha'}")
    nums = sorted(int(Path(f).stem) for f in fs)
    if quadro_explicito is not None:
        if int(quadro_explicito) in set(nums):
            return int(quadro_explicito), nums
        # mais próximo disponível
        mais_prox = min(nums, key=lambda x: abs(x - int(quadro_explicito)))
        return mais_prox, nums

    if quadro_meio:
        return nums[len(nums) // 2], nums

    # Amostra até 15 quadros e escolhe o de maior detalhe de borda (meio-tom)
    n_am = min(15, len(nums))
    if n_am == 1:
        return nums[0], nums
    candidatos = [nums[round(i * (len(nums) - 1) / (n_am - 1))] for i in range(n_am)]
    melhor_q = candidatos[len(candidatos) // 2]
    melhor_score = -1.0
    for q in candidatos:
        al = cv2.imread(str(recorte_dir / "pha" / f"{q:05d}.png"), cv2.IMREAD_GRAYSCALE)
        if al is None:
            continue
        score = float(((al > 15) & (al < 240)).sum())
        if score > melhor_score:
            melhor_score = score
            melhor_q = q
    if melhor_score <= 0 and tempos_lista:
        q_clq = tempos_lista[0].get("quadro_clique")
        if q_clq is not None and int(q_clq) in set(nums):
            return int(q_clq), nums
    return melhor_q, nums


def vitrine(
    itens_ou_manifest: str,
    saida: str,
    modo: str = "verde",
    quadro_meio: bool = False,
) -> None:
    """Gera prancha visual side-by-side (estilo paper moderno) dos takes recortados."""
    import cv2
    import numpy as np
    from PIL import Image, ImageDraw

    if modo not in ("verde", "magenta", "niveis"):
        raise ValueError(f"Modo inválido: {modo!r}. Use: verde, magenta ou niveis.")

    takes, base_dir = _ler_manifest_vitrine(itens_ou_manifest)
    if not takes:
        raise ValueError("Manifesto vazio: nenhum take para montar a vitrine.")

    # Coleta dados e quadros de cada take
    registros = []
    ratios = []
    for idx, item in enumerate(takes):
        video_path = _resolver_caminho(item["video"], base_dir)
        rec_raw = item.get("recorte") or item.get("pasta") or item.get("pasta_recorte")
        if not rec_raw:
            raise ValueError(f"Take {idx} sem campo 'recorte'/'pasta'.")
        recorte_dir = Path(_resolver_caminho(rec_raw, base_dir))

        tempos_lista = None
        tempos_file = recorte_dir / "tempos.json"
        if tempos_file.exists():
            try:
                raw_t = json.loads(tempos_file.read_text(encoding="utf-8"))
                tempos_lista = raw_t if isinstance(raw_t, list) else [raw_t]
            except Exception:
                tempos_lista = None

        q, _ = _escolher_quadro_take(
            recorte_dir,
            quadro_explicito=item.get("quadro"),
            quadro_meio=quadro_meio,
            tempos_lista=tempos_lista,
        )
        frame_bgr = _ler_quadro_bgr(video_path, q)
        h, w = frame_bgr.shape[:2]
        al = cv2.imread(str(recorte_dir / "pha" / f"{q:05d}.png"), cv2.IMREAD_GRAYSCALE)
        if al is None:
            raise FileNotFoundError(f"Alfa ausente: {recorte_dir / 'pha' / f'{q:05d}.png'}")
        if al.shape[:2] != (h, w):
            al = cv2.resize(al, (w, h), interpolation=cv2.INTER_CUBIC)

        # Telemetria para o cabeçalho discreto
        titulo = item.get("titulo") or item.get("nome") or f"Take {idx + 1:02d}"
        subtitulo = item.get("subtitulo")
        if not subtitulo:
            partes_meta = [f"q{q:04d}"]
            if tempos_lista:
                segs = sum(
                    float(t.get("segundos_total", t.get("segundos", 0.0)))
                    for t in tempos_lista
                )
                vrams = [float(t.get("vram_pico_gb", 0.0)) for t in tempos_lista]
                vram_max = max(vrams) if vrams else 0.0
                if segs > 0:
                    partes_meta.append(f"{segs:.1f}s")
                if vram_max > 0:
                    partes_meta.append(f"{vram_max:.1f} GB VRAM")
            partes_meta.append("Zim Studio")
            subtitulo = " · ".join(partes_meta)

        niv = item.get("niveis") or [0.35, 0.65]
        lo, hi = float(niv[0]), float(niv[1])

        registros.append(
            {
                "titulo": titulo,
                "subtitulo": subtitulo,
                "frame_bgr": frame_bgr,
                "frame_rgb": cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB),
                "al": al,
                "niveis": (lo, hi),
                "h": h,
                "w": w,
            }
        )
        ratios.append(h / float(w))

    # Dimensões editoriais harmônicas
    col_w = 420
    med_ratio = float(np.median(ratios))
    # Mantém altura confortável entre 260 px (landscape) e 540 px (portrait)
    cell_h = int(np.clip(round(col_w * med_ratio), 260, 520))
    zoom_h = 300

    sidebar_w = 64
    pad_outer = 24
    col_gap = 18
    row_gap = 14
    top_banner_h = 58
    col_header_h = 54

    n_cols = len(registros)
    total_w = pad_outer * 2 + sidebar_w + col_gap + n_cols * col_w + (n_cols - 1) * col_gap
    row_heights = [cell_h, cell_h, cell_h, zoom_h]
    total_h = (
        pad_outer * 2
        + top_banner_h
        + col_header_h
        + sum(row_heights)
        + row_gap * (len(row_heights) - 1)
        + 10
    )

    bg_canvas = (248, 250, 252)
    border_col = (226, 232, 240)
    text_primary = (15, 23, 42)
    text_muted = (71, 85, 105)
    accent_box = (56, 189, 248)  # sky-400 para indicar a janela do zoom 2.5x

    canvas = Image.new("RGB", (total_w, total_h), bg_canvas)
    draw = ImageDraw.Draw(canvas, "RGBA")

    f_brand = _carregar_fonte(22, negrito=True)
    f_sub_brand = _carregar_fonte(13, negrito=False)
    f_col_title = _carregar_fonte(16, negrito=True)
    f_col_meta = _carregar_fonte(12, negrito=False)
    f_pill = _carregar_fonte(12, negrito=True)

    # Barra superior editorial
    modo_titulos = {
        "verde": "Recorte IDEAL · Apresentação (Fundo Verde #78FF9B)",
        "magenta": "Recorte IDEAL · Auditoria QA (Fundo Magenta #FF00FF)",
        "niveis": "Recorte IDEAL · Alfa Suave vs. --niveis (Borda Seca)",
    }
    draw.text((pad_outer, pad_outer + 2), modo_titulos[modo], fill=text_primary, font=f_brand)
    draw.text(
        (pad_outer, pad_outer + 31),
        "Zim Studio · Motores DougSam 1.0 + RecorteIDEAL 1.0 · Sem halo, com alfa real 8-bit",
        fill=text_muted,
        font=f_sub_brand,
    )
    y_sep = pad_outer + top_banner_h - 4
    draw.line([(pad_outer, y_sep), (total_w - pad_outer, y_sep)], fill=border_col, width=1)

    # Rótulos verticais da coluna esquerda
    lo_ref, hi_ref = registros[0]["niveis"]
    if modo == "verde":
        rotulos = ["Original", "Recorte Ideal (Verde)", "Canal Alfa", "Zoom 2.5x Borda"]
    elif modo == "magenta":
        rotulos = ["Original", "Prévia Magenta (QA)", "Canal Alfa", "Zoom 2.5x Borda"]
    else:
        rotulos = [
            "Original",
            "Alfa Suave (Cabelo)",
            f"Alfa --niveis {lo_ref:.2f},{hi_ref:.2f}",
            "Zoom 2.5x Borda",
        ]

    y_rows_start = pad_outer + top_banner_h + col_header_h
    y_cursor = y_rows_start
    for rot_txt, rh in zip(rotulos, row_heights):
        lbl_img = _rotulo_vertical(rot_txt, sidebar_w, rh, bg_rgb=bg_canvas, fg_rgb=text_primary)
        canvas.paste(lbl_img, (pad_outer, y_cursor))
        y_cursor += rh + row_gap

    # Colunas dos takes
    fundo_cor = VERDE_STUDIO_RGB if modo in ("verde", "niveis") else MAGENTA_QA_RGB
    for c_idx, reg in enumerate(registros):
        x_col = pad_outer + sidebar_w + col_gap + c_idx * (col_w + col_gap)
        y_hdr = pad_outer + top_banner_h + 6

        draw.text((x_col + 2, y_hdr), reg["titulo"], fill=text_primary, font=f_col_title)
        draw.text((x_col + 2, y_hdr + 22), reg["subtitulo"], fill=text_muted, font=f_col_meta)

        frame_bgr = reg["frame_bgr"]
        frame_rgb = reg["frame_rgb"]
        al = reg["al"]
        h, w = reg["h"], reg["w"]
        lo, hi = reg["niveis"]

        comp_suave_bgr = _compor_bgr(frame_bgr, al, fundo_cor)
        comp_suave_rgb = cv2.cvtColor(comp_suave_bgr, cv2.COLOR_BGR2RGB)
        alfa_rgb = cv2.cvtColor(al, cv2.COLOR_GRAY2RGB)

        # ROI de zoom 2.5x na borda com mais meio-tom
        win_zoom = max(32, int(round(min(h, w) / 2.5)))
        zx0, zy0, zwin = _encontrar_janela_pior_borda(al, win_zoom)

        # Row 1: Original + retângulo indicando a área do zoom 2.5x
        cel1, (esc1, ox1, oy1) = _ajustar_celula_rgb(frame_rgb, col_w, cell_h)
        d1 = ImageDraw.Draw(cel1, "RGBA")
        rx0 = int(round(zx0 * esc1 - ox1))
        ry0 = int(round(zy0 * esc1 - oy1))
        rx1 = int(round((zx0 + zwin) * esc1 - ox1))
        ry1 = int(round((zy0 + zwin) * esc1 - oy1))
        rx0, ry0 = max(2, rx0), max(2, ry0)
        rx1, ry1 = min(col_w - 3, rx1), min(cell_h - 3, ry1)
        if rx1 > rx0 + 8 and ry1 > ry0 + 8:
            d1.rectangle([rx0, ry0, rx1, ry1], outline=(*accent_box, 240), width=3)

        if modo in ("verde", "magenta"):
            cel2, _ = _ajustar_celula_rgb(comp_suave_rgb, col_w, cell_h)
            cel3, _ = _ajustar_celula_rgb(alfa_rgb, col_w, cell_h)

            crop_orig = frame_rgb[zy0 : zy0 + zwin, zx0 : zx0 + zwin]
            crop_comp = comp_suave_rgb[zy0 : zy0 + zwin, zx0 : zx0 + zwin]
            half_w = col_w // 2
            left_z = Image.fromarray(crop_orig).resize((half_w, zoom_h), Image.Resampling.BICUBIC)
            right_z = Image.fromarray(crop_comp).resize((col_w - half_w, zoom_h), Image.Resampling.BICUBIC)
            cel4 = Image.new("RGB", (col_w, zoom_h))
            cel4.paste(left_z, (0, 0))
            cel4.paste(right_z, (half_w, 0))
            d4 = ImageDraw.Draw(cel4, "RGBA")
            d4.line([(half_w, 0), (half_w, zoom_h)], fill=(255, 255, 255, 245), width=2)
            _desenhar_pilula(d4, (8, 8), "Original 2.5x", f_pill)
            _desenhar_pilula(d4, (half_w + 8, 8), "Recorte 2.5x", f_pill)
        else:
            # modo == "niveis": Original | Alfa Suave (cabelo) | Alfa --niveis (borda seca) | Zoom split
            al_niv = _aplicar_niveis(al, lo, hi)
            comp_niv_rgb = cv2.cvtColor(_compor_bgr(frame_bgr, al_niv, fundo_cor), cv2.COLOR_BGR2RGB)
            cel2, _ = _ajustar_celula_rgb(comp_suave_rgb, col_w, cell_h)
            cel3, _ = _ajustar_celula_rgb(comp_niv_rgb, col_w, cell_h)

            crop_suave = comp_suave_rgb[zy0 : zy0 + zwin, zx0 : zx0 + zwin]
            crop_niv = comp_niv_rgb[zy0 : zy0 + zwin, zx0 : zx0 + zwin]
            half_w = col_w // 2
            left_z = Image.fromarray(crop_suave).resize((half_w, zoom_h), Image.Resampling.BICUBIC)
            right_z = Image.fromarray(crop_niv).resize((col_w - half_w, zoom_h), Image.Resampling.BICUBIC)
            cel4 = Image.new("RGB", (col_w, zoom_h))
            cel4.paste(left_z, (0, 0))
            cel4.paste(right_z, (half_w, 0))
            d4 = ImageDraw.Draw(cel4, "RGBA")
            d4.line([(half_w, 0), (half_w, zoom_h)], fill=(255, 255, 255, 245), width=2)
            _desenhar_pilula(d4, (8, 8), "Suave (cabelo)", f_pill)
            _desenhar_pilula(d4, (half_w + 8, 8), f"--niveis {lo:.2f},{hi:.2f}", f_pill)

        y_c = y_rows_start
        for cel, rh in zip((cel1, cel2, cel3, cel4), row_heights):
            canvas.paste(cel, (x_col, y_c))
            draw.rectangle(
                [x_col, y_c, x_col + col_w - 1, y_c + rh - 1],
                outline=border_col,
                width=1,
            )
            y_c += rh + row_gap

    out_path = Path(saida)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(str(out_path), format="PNG", optimize=True)
    print(f"Vitrine salva em {out_path} ({total_w}x{total_h}, {n_cols} take(s), modo={modo})")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def _parse_rgb(texto: str) -> Tuple[int, int, int]:
    vals = tuple(int(v.strip()) for v in texto.split(","))
    if len(vals) != 3 or any(v < 0 or v > 255 for v in vals):
        raise argparse.ArgumentTypeError("Use três inteiros 0..255 separados por vírgula (ex.: 255,0,255).")
    return vals  # type: ignore[return-value]


def _parse_niveis(texto: str) -> Tuple[float, float]:
    vals = tuple(float(v.strip()) for v in texto.split(","))
    if len(vals) != 2 or not (0.0 <= vals[0] < vals[1] <= 1.0):
        raise argparse.ArgumentTypeError("Use dois floats 0<=lo<hi<=1 (ex.: 0.35,0.65).")
    return vals  # type: ignore[return-value]


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="recorte_util.py",
        description="Utilitários locais do Recorte IDEAL (planos, grade, montar e vitrine).",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_pl = sub.add_parser("planos", help="Detecta cortes de cena e gera cliques.json.")
    p_pl.add_argument("video", help="Vídeo fonte.")
    p_pl.add_argument("cliques", help="JSON de saída.")
    p_pl.add_argument("--limiar", type=float, default=0.35, help="Limiar de cena (padrão: 0.35).")

    p_gr = sub.add_parser("grade", help="Gera imagem de um quadro com grade numerada de 100 px.")
    p_gr.add_argument("video", help="Vídeo fonte.")
    p_gr.add_argument("quadro", type=int, help="Número do quadro.")
    p_gr.add_argument("saida", help="Imagem de saída (ex.: grade.jpg).")

    p_mt = sub.add_parser("montar", help="Monta pessoa.mov, prévias MP4 e folha.jpg.")
    p_mt.add_argument("video", help="Vídeo fonte.")
    p_mt.add_argument("pasta", help="Pasta do recorte contendo pha/.")
    p_mt.add_argument("--fundo", type=_parse_rgb, default=MAGENTA_QA_RGB, help="Cor RGB da prévia (padrão: 255,0,255).")
    p_mt.add_argument("--niveis", type=_parse_niveis, default=None, help="Rampa lo,hi (ex.: 0.35,0.65).")
    p_mt.add_argument("--verde", action="store_true", help="Gera também previa_verde.mp4 sobre #78FF9B.")
    p_mt.add_argument("--pular-mov", action="store_true", help="Não gera pessoa.mov (útil para QA rápido).")

    p_vt = sub.add_parser("vitrine", help="Gera prancha side-by-side de apresentação/QA.")
    p_vt.add_argument("itens", help="Arquivo manifest JSON ou itens inline.")
    p_vt.add_argument("saida", help="PNG de saída.")
    p_vt.add_argument("--modo", choices=("verde", "magenta", "niveis"), default="verde", help="Modo visual.")
    p_vt.add_argument("--quadro-meio", action="store_true", help="Seleciona o quadro do meio de cada take.")

    args = parser.parse_args(argv)
    if args.cmd == "planos":
        planos(args.video, args.cliques, limiar=args.limiar)
    elif args.cmd == "grade":
        grade(args.video, args.quadro, args.saida)
    elif args.cmd == "montar":
        montar(
            args.video,
            args.pasta,
            fundo=args.fundo,
            niveis=args.niveis,
            verde=args.verde,
            pular_mov=args.pular_mov,
        )
    elif args.cmd == "vitrine":
        vitrine(args.itens, args.saida, modo=args.modo, quadro_meio=args.quadro_meio)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
