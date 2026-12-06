"""CLI unificada `recorte-ideal` (Zim Studio)."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import List, Optional

from recorte_ideal.pesos import DOUGSAM_VARIANTES, RECORTEIDEAL_FILENAME, garantir_pesos, repo_root, resolver_pesos_dir


def _scripts_dir() -> Path:
    return repo_root() / "scripts"


def _encontrar_modal() -> Optional[str]:
    candidatos = [
        shutil.which("modal"),
        "/home/agentes/.local/opt/modal/bin/modal",
        str(Path.home() / ".local" / "opt" / "modal" / "bin" / "modal"),
        str(Path.home() / ".local" / "bin" / "modal"),
    ]
    for cand in candidatos:
        if cand and os.path.isfile(cand) and os.access(cand, os.X_OK):
            return cand
    return None


def _importar_recorte_util():
    sdir = str(_scripts_dir())
    if sdir not in sys.path:
        sys.path.insert(0, sdir)
    import recorte_util  # type: ignore

    return recorte_util


def _importar_recorte_local():
    sdir = str(_scripts_dir())
    if sdir not in sys.path:
        sys.path.insert(0, sdir)
    import recorte_local  # type: ignore

    return recorte_local


def _cmd_planos(args: argparse.Namespace) -> int:
    util = _importar_recorte_util()
    util.planos(args.video, args.cliques, limiar=args.limiar)
    return 0


def _cmd_grade(args: argparse.Namespace) -> int:
    util = _importar_recorte_util()
    util.grade(args.video, args.quadro, args.saida)
    return 0


def _cmd_rodar(args: argparse.Namespace) -> int:
    if args.onde == "modal":
        modal_bin = _encontrar_modal()
        if not modal_bin:
            print(
                "Erro: executável `modal` não encontrado no PATH nem em "
                "/home/agentes/.local/opt/modal/bin/modal.\n"
                "Instale o Modal CLI (`pip install modal && modal setup`) ou use `--onde local`.",
                file=sys.stderr,
            )
            return 1

        script_nuvem = _scripts_dir() / "recorte_nuvem.py"
        cmd = [
            modal_bin,
            "run",
            str(script_nuvem),
            "--video",
            str(args.video),
            "--cliques",
            str(args.cliques),
            "--saida",
            str(args.saida),
            "--max-size",
            str(args.max_size),
            "--pedaco",
            str(args.pedaco),
            "--gpu",
            str(args.gpu),
            "--dougsam-modelo",
            str(args.dougsam_modelo),
            "--warmup",
            str(args.warmup),
            "--erode",
            str(args.erode),
            "--dilate",
            str(args.dilate),
        ]
        if args.so_planos:
            cmd += ["--so-planos", str(args.so_planos)]
        if args.so_mascara:
            cmd.append("--so-mascara")
        print("Executando no Modal:", " ".join(cmd))
        proc = subprocess.run(cmd)
        return proc.returncode

    # Execução local
    if args.so_planos or args.so_mascara:
        print("Aviso: --so-planos/--so-mascara só valem com --onde modal; rodando todos os planos.", file=sys.stderr)
    recorte_local = _importar_recorte_local()
    recorte_local.executar_local(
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


def _cmd_montar(args: argparse.Namespace) -> int:
    util = _importar_recorte_util()
    fundo = tuple(int(v.strip()) for v in args.fundo.split(","))
    if len(fundo) != 3:
        raise ValueError("--fundo deve ter 3 inteiros R,G,B (ex.: 255,0,255)")
    niveis = None
    if args.niveis:
        partes = tuple(float(v.strip()) for v in args.niveis.split(","))
        if len(partes) != 2:
            raise ValueError("--niveis deve ter 2 floats lo,hi (ex.: 0.35,0.65)")
        niveis = partes
    util.montar(
        args.video,
        args.pasta,
        fundo=fundo,
        niveis=niveis,
        verde=args.verde,
        pular_mov=args.pular_mov,
        cor_frente=args.cor_frente,
    )
    return 0


def _cmd_vitrine(args: argparse.Namespace) -> int:
    util = _importar_recorte_util()
    util.vitrine(
        args.itens,
        args.saida,
        modo=args.modo,
        quadro_meio=args.quadro_meio,
        cor_frente=args.cor_frente,
    )
    return 0


def _cmd_qa(args: argparse.Namespace) -> int:
    util = _importar_recorte_util()
    rel = util.qa(args.video, args.pasta, cliques=args.cliques, cor_frente=args.cor_frente)
    status = (rel or {}).get("status") if isinstance(rel, dict) else None
    return 2 if status == "FAIL" else 0


def _cmd_pesos(args: argparse.Namespace) -> int:
    modelos = list(DOUGSAM_VARIANTES.keys()) if args.dougsam_modelo == "todos" else [args.dougsam_modelo]
    for mod in modelos:
        ckpt_sam, ckpt_rec, baixou = garantir_pesos(pesos_dir=args.dir, dougsam_modelo=mod)
        status = "baixado" if baixou else "já presente"
        print(f"[ok] ({status}) DougSam={ckpt_sam} | RecorteIDEAL={ckpt_rec}")
    return 0


def _cmd_plugar(args: argparse.Namespace) -> int:
    raiz = repo_root()
    playbooks_dir = raiz / "playbooks"
    adapters_dir = playbooks_dir / "adapters"

    alvos = {
        "claude": Path.home() / ".claude" / "skills" / "recorte-ideal",
        "codex": Path.home() / ".codex" / "skills" / "recorte-ideal",
        "opencode": Path.home() / ".config" / "opencode" / "skills" / "recorte-ideal",
        "antigravity": Path.home() / ".gemini" / "antigravity" / "skills" / "recorte-ideal",
    }

    agentes = list(alvos.keys()) if args.agente == "todos" else [args.agente]
    print(f"Repositório Recorte IDEAL: {raiz}")
    print(f"Playbooks: {playbooks_dir} ({'encontrado' if playbooks_dir.exists() else 'ausente'})")

    if adapters_dir.exists():
        adaptadores = sorted(p.name for p in adapters_dir.iterdir())
        print(f"Adapters disponíveis: {', '.join(adaptadores) if adaptadores else '(nenhum ainda)'}")

    for ag in agentes:
        destino = Path(args.destino).expanduser() if args.destino else alvos[ag]
        fonte = adapters_dir / ag if (adapters_dir / ag).exists() else playbooks_dir
        if args.aplicar:
            destino.parent.mkdir(parents=True, exist_ok=True)
            if destino.is_symlink() or destino.exists():
                print(f"[{ag}] já existe: {destino} (remova antes para substituir)")
                continue
            os.symlink(fonte, destino)
            print(f"[{ag}] link simbólico criado: {destino} -> {fonte}")
        else:
            print(f"[{ag}] sugestão: ln -s '{fonte}' '{destino}'  (ou rode com --aplicar)")
    return 0


def _cmd_doctor(args: argparse.Namespace) -> int:
    raiz = repo_root()
    checks = []

    def add(nome: str, ok: bool, detalhe: str):
        checks.append({"item": nome, "ok": ok, "detalhe": detalhe})

    add("python", sys.version_info >= (3, 10), sys.version.split()[0])

    for bin_name in ("ffmpeg", "ffprobe"):
        path = shutil.which(bin_name)
        add(bin_name, bool(path), path or "não encontrado no PATH")

    modal_bin = _encontrar_modal()
    modal_auth = bool(os.environ.get("MODAL_TOKEN_ID")) or (Path.home() / ".modal.toml").exists()
    add(
        "modal",
        bool(modal_bin),
        f"{modal_bin} (auth: {'ok' if modal_auth else 'pendente'})" if modal_bin else "não encontrado",
    )

    for pkg in ("cv2", "PIL", "numpy", "huggingface_hub"):
        try:
            m = __import__(pkg)
            ver = getattr(m, "__version__", "ok")
            add(pkg, True, str(ver))
        except Exception as exc:
            add(pkg, False, str(exc))

    try:
        import torch

        cuda = torch.cuda.is_available()
        mps = hasattr(torch.backends, "mps") and torch.backends.mps.is_built() and torch.backends.mps.is_available()
        gpu_info = torch.cuda.get_device_name(0) if cuda else ("MPS" if mps else "CPU")
        add("torch", True, f"{torch.__version__} ({gpu_info})")
    except Exception:
        add("torch", False, "não instalado localmente (ok se for rodar apenas no Modal)")

    for eng in ("DougSam1.0", "RecorteIDEAL1.0"):
        p = raiz / "engines" / eng
        add(f"engine:{eng}", p.is_dir(), str(p))

    pdir = resolver_pesos_dir(args.pesos_dir)
    rec_pth = pdir / RECORTEIDEAL_FILENAME
    sam_tiny = pdir / DOUGSAM_VARIANTES["tiny"][0]
    add("peso:recorteideal10", rec_pth.exists(), str(rec_pth))
    add("peso:dougsam10_tiny", sam_tiny.exists(), str(sam_tiny))

    if args.json:
        print(json.dumps(checks, indent=2, ensure_ascii=False))
    else:
        print("Recorte IDEAL — Doctor\n")
        for c in checks:
            tag = "OK  " if c["ok"] else "WARN"
            print(f"[{tag}] {c['item']:<22} {c['detalhe']}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="recorte-ideal",
        description="Recorte IDEAL (Zim Studio) — recorte de pessoa em vídeo com canal alfa real.",
    )
    sub = parser.add_subparsers(dest="comando", required=True)

    # planos
    p_planos = sub.add_parser("planos", help="Detecta cortes de câmera e gera o esqueleto de cliques.json.")
    p_planos.add_argument("video", help="Caminho do vídeo fonte.")
    p_planos.add_argument("cliques", help="Caminho de saída do JSON de planos/cliques.")
    p_planos.add_argument("--limiar", type=float, default=0.35, help="Limiar de detecção de cena (padrão: 0.35).")
    p_planos.set_defaults(func=_cmd_planos)

    # grade
    p_grade = sub.add_parser("grade", help="Gera imagem de um quadro com grade numerada de 100 px.")
    p_grade.add_argument("video", help="Caminho do vídeo fonte.")
    p_grade.add_argument("quadro", type=int, help="Número do quadro (0-based).")
    p_grade.add_argument("saida", help="Caminho de saída da imagem (ex.: grade.jpg).")
    p_grade.set_defaults(func=_cmd_grade)

    # rodar
    p_rodar = sub.add_parser("rodar", help="Executa DougSam 1.0 + RecorteIDEAL 1.0 no Modal ou localmente.")
    p_rodar.add_argument("--onde", choices=("modal", "local"), default="modal", help="Onde rodar: modal ou local.")
    p_rodar.add_argument("--video", required=True, help="Caminho do vídeo fonte.")
    p_rodar.add_argument("--cliques", required=True, help="Caminho do cliques.json.")
    p_rodar.add_argument("--saida", default="recorte", help="Pasta de saída (padrão: recorte).")
    p_rodar.add_argument("--gpu", default="L40S", help="GPU no Modal (ex.: L40S, A10G, T4).")
    p_rodar.add_argument("--device", default="auto", help="Dispositivo local (auto, cuda, mps, cpu).")
    p_rodar.add_argument("--pesos-dir", default=None, help="Pasta local dos pesos.")
    p_rodar.add_argument(
        "--dougsam-modelo",
        choices=tuple(DOUGSAM_VARIANTES.keys()),
        default="tiny",
        help="Porte do DougSam 1.0 (padrão: tiny).",
    )
    p_rodar.add_argument("--max-size", type=int, default=1080, help="Limite do menor lado no matting (padrão: 1080).")
    p_rodar.add_argument("--pedaco", type=int, default=600, help="Quadros por pedaço (padrão: 600).")
    p_rodar.add_argument("--warmup", type=int, default=10, help="Quadros de warmup por pedaço (padrão: 10).")
    p_rodar.add_argument("--erode", type=int, default=10, help="Raio de erosão da máscara (padrão: 10).")
    p_rodar.add_argument("--dilate", type=int, default=10, help="Raio de dilatação da máscara (padrão: 10).")
    p_rodar.add_argument("--so-planos", default="", help="Modal: re-roda só estes planos (ex.: 0,2) e mescla tempos.json.")
    p_rodar.add_argument("--so-mascara", action="store_true", help="Modal: só gera mask_NN.png (conferir cliques antes do matting).")
    p_rodar.set_defaults(func=_cmd_rodar)

    # montar
    p_montar = sub.add_parser("montar", help="Monta ProRes 4444 (pessoa.mov), prévias e folha de QA.")
    p_montar.add_argument("video", help="Caminho do vídeo fonte.")
    p_montar.add_argument("pasta", help="Pasta do recorte contendo pha/.")
    p_montar.add_argument("--fundo", default="255,0,255", help="Cor RGB da prévia principal (padrão: 255,0,255).")
    p_montar.add_argument("--niveis", default=None, help="Rampa lo,hi (ex.: 0.35,0.65) para borda seca.")
    p_montar.add_argument("--verde", action="store_true", help="Gera também previa_verde.mp4 sobre #78FF9B.")
    p_montar.add_argument("--pular-mov", action="store_true", help="Pula geração de pessoa.mov (mais rápido para QA).")
    p_montar.add_argument(
        "--cor-frente",
        action="store_true",
        help="Anti-halo: estima a cor limpa da pessoa na faixa 0<α<0.95 (prévias, folha e pessoa.mov).",
    )
    p_montar.set_defaults(func=_cmd_montar)

    # vitrine
    p_vitrine = sub.add_parser("vitrine", help="Gera prancha visual side-by-side de apresentação/QA.")
    p_vitrine.add_argument("itens", help="JSON de manifesto ou especificação de takes.")
    p_vitrine.add_argument("saida", help="Caminho do PNG final da vitrine.")
    p_vitrine.add_argument(
        "--modo",
        choices=("verde", "magenta", "niveis"),
        default="verde",
        help="Modo visual: verde, magenta ou niveis (padrão: verde).",
    )
    p_vitrine.add_argument("--quadro-meio", action="store_true", help="Prioriza o quadro do meio de cada take.")
    p_vitrine.add_argument("--cor-frente", action="store_true", help="Anti-halo em todos os takes da vitrine.")
    p_vitrine.set_defaults(func=_cmd_vitrine)

    # qa
    p_qa = sub.add_parser("qa", help="Auditoria objetiva: qa_report.json + qa_erros.jpg (sai com 2 em FAIL).")
    p_qa.add_argument("video", help="Caminho do vídeo fonte.")
    p_qa.add_argument("pasta", help="Pasta do recorte (pha/ e/ou mask_NN.png).")
    p_qa.add_argument("--cliques", default=None, help="cliques.json usado (desenha cliques na Seção A).")
    p_qa.add_argument("--cor-frente", action="store_true", help="Usa a cor de frente anti-halo nas composições.")
    p_qa.set_defaults(func=_cmd_qa)

    # pesos
    p_pesos = sub.add_parser("pesos", help="Baixa pesos de DougSam 1.0 e RecorteIDEAL 1.0.")
    p_pesos.add_argument("--dir", default=None, help="Pasta de destino dos pesos (padrão: pesos/).")
    p_pesos.add_argument(
        "--dougsam-modelo",
        choices=tuple(DOUGSAM_VARIANTES.keys()) + ("todos",),
        default="tiny",
        help="Variante do DougSam 1.0 ou 'todos' (padrão: tiny).",
    )
    p_pesos.set_defaults(func=_cmd_pesos)

    # plugar
    p_plugar = sub.add_parser("plugar", help="Conecta os playbooks do Recorte IDEAL aos agentes de código.")
    p_plugar.add_argument(
        "--agente",
        choices=("claude", "codex", "opencode", "antigravity", "todos"),
        default="todos",
        help="Agente alvo (padrão: todos).",
    )
    p_plugar.add_argument("--destino", default=None, help="Caminho de destino customizado.")
    p_plugar.add_argument("--aplicar", action="store_true", help="Cria os links simbólicos de fato.")
    p_plugar.set_defaults(func=_cmd_plugar)

    # doctor
    p_doctor = sub.add_parser("doctor", help="Diagnostica ambiente local, FFmpeg, Modal, engines e pesos.")
    p_doctor.add_argument("--pesos-dir", default=None, help="Pasta de pesos a verificar.")
    p_doctor.add_argument("--json", action="store_true", help="Imprime diagnóstico em JSON.")
    p_doctor.set_defaults(func=_cmd_doctor)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
