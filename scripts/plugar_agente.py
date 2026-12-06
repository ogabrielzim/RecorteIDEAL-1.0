#!/usr/bin/env python3
"""Instalador e plugador CLI do fluxo RECORTE PERFEITO (recorte-ideal).

Usa apenas a biblioteca padrão do Python 3 (sem dependências externas).

Exemplos de uso:
  python3 scripts/plugar_agente.py --listar-skills
  python3 scripts/plugar_agente.py --instalar-skill --symlink
  python3 scripts/plugar_agente.py --instalar-skill --destino ~/.claude/skills
  python3 scripts/plugar_agente.py --plugar-em ~/.claude/skills/edit-premium-falando --dry-run
  python3 scripts/plugar_agente.py --plugar-em ~/.claude/skills/edit-premium-falando
  python3 scripts/plugar_agente.py --desplugar-de ~/.claude/skills/edit-premium-falando
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import sys
from pathlib import Path

SKILL_NAME = "recorte-ideal"
MARKER_START = "<!-- recorte-ideal:start -->"
MARKER_END = "<!-- recorte-ideal:end -->"
CANDIDATE_DOCS = ("SKILL.md", "AGENTS.md", "CLAUDE.md")

REPO_ROOT = Path(__file__).resolve().parent.parent
PLAYBOOKS_DIR = REPO_ROOT / "playbooks"

SNIPPET_BODY = """\
## Rotoscopia de Pessoa — Fluxo RECORTE PERFEITO (`recorte-ideal`)

Sempre que a edição precisar separar uma pessoa do fundo em vídeo real **sem fundo verde** (texto atrás do corpo, cabeça cruzando tela dividida, objeto 3D atrás da pessoa, troca/desfoque de fundo ou palco escuro), siga o playbook em `references/recorte-ideal/PLAYBOOK-ROTOSCOPIA-PERFEITA.md` e o QA em `references/recorte-ideal/qa/checklist-rotoscopia.md`.

**Fluxo padrão (DougSam 1.0 + RecorteIDEAL 1.0 + `recorte_util.py`):**
1. **Bruto limpo + R52:** recorte sempre do bruto sem legenda/grafismo queimado e **apenas** os intervalos necessários (+3 quadros de folga de cada lado).
2. **Planos + Grade:** `python3 scripts/recorte_util.py planos base.mp4 cliques.json` e `grade base.mp4 QUADRO grade.jpg` (1 item por plano de câmera; quadro nítido; `pos` em rosto/cabelo/roupas/alças/mãos e `neg` em intrusos/fundo).
3. **Inferência GPU:** `modal run scripts/recorte_nuvem.py --video base.mp4 --cliques cliques.json --saida recorte/` (nuvem Modal) ou `python3 scripts/recorte_local.py --video base.mp4 --cliques cliques.json --saida recorte/` (CUDA/MPS/CPU).
4. **Gate 1 — Máscara inicial:** abra `recorte/mask_NN.png` antes de montar. Faltou peça? Ajuste cliques e re-rode só o plano.
5. **Montagem (`fonte + alfa`):** `python3 scripts/recorte_util.py montar base.mp4 recorte/` (`--niveis 0.35,0.65` **somente** para borda seca longe de cabelo solto). **Nunca** use `_fgr.mp4` sobre verde.
6. **Gate 2 — QA magenta:** valide `folha.jpg` e `previa.mp4` contra os 5 critérios eliminatórios em `references/recorte-ideal/qa/checklist-rotoscopia.md`.
7. **Licença:** DougSam 1.0 é Apache-2.0; RecorteIDEAL 1.0 (base Matcore) segue Licenca do Fornecedor (não comercial). Em jobs comerciais sem autorização Fornecedor, use o motor comercial (DougSam 1.0 + RVM) e informe qual motor foi usado.

**Receitas disponíveis em `references/recorte-ideal/recipes/`:**
- `texto-atras-do-corpo.md` | `tela-dividida-cabeca-cruzando.md` | `objeto-3d-atras-da-pessoa.md` | `troca-e-desfoque-de-fundo.md`"""

SNIPPET_BLOCK = f"{MARKER_START}\n{SNIPPET_BODY}\n{MARKER_END}"


def resolver_pasta_skills(destino: str | None = None) -> Path:
    """Resolve o diretório raiz de skills respeitando --destino e $CLAUDE_CONFIG_DIR."""
    if destino:
        return Path(destino).expanduser().resolve()
    cfg = os.environ.get("CLAUDE_CONFIG_DIR")
    if cfg:
        return (Path(cfg).expanduser() / "skills").resolve()
    return (Path.home() / ".claude" / "skills").resolve()


def _detectar_eol(texto: str) -> str:
    return "\r\n" if "\r\n" in texto else "\n"


def _normalizar_eol(texto: str, eol: str) -> str:
    return texto.replace("\r\n", "\n").replace("\n", eol)


def _ignorar_lixo(_diretorio: str, nomes: list[str]) -> set[str]:
    ignorar = {"__pycache__", ".DS_Store", ".git", ".pytest_cache"}
    return {n for n in nomes if n in ignorar or n.endswith((".pyc", ".pyo"))}


def _localizar_doc_alvo(pasta_alvo: Path, arquivo_override: str | None) -> Path | None:
    if arquivo_override:
        p = Path(arquivo_override).expanduser()
        if not p.is_absolute():
            p = pasta_alvo / p
        return p.resolve()
    for nome in CANDIDATE_DOCS:
        candidato = pasta_alvo / nome
        if candidato.is_file():
            return candidato
    return None


def _tem_marcadores(caminho: Path) -> bool:
    if not caminho.is_file():
        return False
    try:
        conteudo = caminho.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    return MARKER_START in conteudo and MARKER_END in conteudo


def _injetar_bloco(conteudo: str, bloco: str) -> tuple[str, str]:
    """Insere ou atualiza de forma idempotente o bloco cercado por marcadores."""
    eol = _detectar_eol(conteudo)
    bloco_norm = _normalizar_eol(bloco, eol)

    tem_inicio = MARKER_START in conteudo
    tem_fim = MARKER_END in conteudo
    if tem_inicio != tem_fim:
        raise ValueError(
            f"Marcadores inconsistentes ({MARKER_START} / {MARKER_END}). "
            "Corrija manualmente antes de replugar."
        )

    if tem_inicio and tem_fim:
        padrao = re.compile(
            re.escape(MARKER_START) + r".*?" + re.escape(MARKER_END),
            flags=re.DOTALL,
        )
        novo = padrao.sub(lambda _m: bloco_norm, conteudo, count=1)
        acao = "inalterado" if novo == conteudo else "atualizado"
        return novo, acao

    base = conteudo.rstrip("\r\n")
    separador = f"{eol}{eol}" if base else ""
    novo = f"{base}{separador}{bloco_norm}{eol}"
    return novo, "injetado"


def _remover_bloco(conteudo: str) -> tuple[str, bool]:
    """Remove o bloco entre marcadores preservando formatação limpa."""
    tem_inicio = MARKER_START in conteudo
    tem_fim = MARKER_END in conteudo
    if not tem_inicio and not tem_fim:
        return conteudo, False
    if tem_inicio != tem_fim:
        raise ValueError(
            f"Marcadores inconsistentes ({MARKER_START} / {MARKER_END}). "
            "Corrija manualmente antes de desplugar."
        )

    eol = _detectar_eol(conteudo)
    texto_lf = conteudo.replace("\r\n", "\n")
    padrao = re.compile(
        r"\n*" + re.escape(MARKER_START) + r".*?" + re.escape(MARKER_END) + r"\n*",
        flags=re.DOTALL,
    )

    def _subst(match: re.Match[str]) -> str:
        inicio, fim = match.span()
        if inicio == 0 or fim == len(texto_lf):
            return "\n" if inicio > 0 else ""
        return "\n\n"

    limpo = padrao.sub(_subst, texto_lf, count=1)
    if limpo and not limpo.endswith("\n"):
        limpo += "\n"
    return _normalizar_eol(limpo, eol), True


def cmd_instalar_skill(destino: str | None, usar_symlink: bool, dry_run: bool) -> int:
    raiz_skills = resolver_pasta_skills(destino)
    alvo = raiz_skills if raiz_skills.name == SKILL_NAME else raiz_skills / SKILL_NAME

    if alvo.resolve() == REPO_ROOT and not alvo.is_symlink():
        print(f"[ERRO] Destino aponta para o próprio repositório: {alvo}", file=sys.stderr)
        return 1

    prefixo = "[DRY-RUN] " if dry_run else ""
    print(f"{prefixo}Instalando skill '{SKILL_NAME}' em: {alvo}")
    print(f"{prefixo}Modo: {'symlink -> ' + str(REPO_ROOT) if usar_symlink else 'cópia limpa (SKILL.md, playbooks/, scripts/, recorte_ideal/)'}")

    if alvo.is_symlink() or alvo.exists():
        print(f"{prefixo}Substituindo instalação anterior somente de '{SKILL_NAME}' (outras skills intocadas).")
        if not dry_run:
            if alvo.is_symlink() or alvo.is_file():
                alvo.unlink()
            else:
                shutil.rmtree(alvo)

    if usar_symlink:
        if not dry_run:
            alvo.parent.mkdir(parents=True, exist_ok=True)
            alvo.symlink_to(REPO_ROOT, target_is_directory=True)
        print(f"{prefixo}OK: symlink criado {alvo} -> {REPO_ROOT}")
        return 0

    itens_copia = [
        ("SKILL.md", False),
        ("playbooks", True),
        ("scripts", True),
        ("recorte_ideal", True),
    ]
    if not dry_run:
        alvo.mkdir(parents=True, exist_ok=True)

    for rel, eh_dir in itens_copia:
        src = REPO_ROOT / rel
        dst = alvo / rel
        if not src.exists():
            print(f"{prefixo}Aviso: '{rel}' não encontrado na origem, pulando.")
            continue
        if eh_dir:
            print(f"{prefixo}  copiar dir  {src} -> {dst}")
            if not dry_run:
                shutil.copytree(src, dst, ignore=_ignorar_lixo)
        else:
            print(f"{prefixo}  copiar arq  {src} -> {dst}")
            if not dry_run:
                shutil.copy2(src, dst)

    print(f"{prefixo}OK: skill '{SKILL_NAME}' instalada em {alvo} (pesos/ e engines/ pesados não foram duplicados).")
    return 0


def cmd_plugar_em(pasta_str: str, arquivo_override: str | None, dry_run: bool) -> int:
    pasta_alvo = Path(pasta_str).expanduser().resolve()
    if not pasta_alvo.is_dir():
        print(f"[ERRO] Pasta de destino não existe: {pasta_alvo}", file=sys.stderr)
        return 1
    if pasta_alvo == REPO_ROOT:
        print(f"[ERRO] Não é permitido plugar '{SKILL_NAME}' em si mesmo ({pasta_alvo}).", file=sys.stderr)
        return 1

    prefixo = "[DRY-RUN] " if dry_run else ""
    ref_dir = pasta_alvo / "references" / SKILL_NAME

    arquivos_copia: list[tuple[Path, Path]] = []
    playbook_src = PLAYBOOKS_DIR / "PLAYBOOK-ROTOSCOPIA-PERFEITA.md"
    qa_src = PLAYBOOKS_DIR / "qa" / "checklist-rotoscopia.md"
    recipes_dir = PLAYBOOKS_DIR / "recipes"

    if not playbook_src.is_file() or not qa_src.is_file() or not recipes_dir.is_dir():
        print(f"[ERRO] Estrutura de playbooks incompleta em {PLAYBOOKS_DIR}", file=sys.stderr)
        return 1

    arquivos_copia.append((playbook_src, ref_dir / "PLAYBOOK-ROTOSCOPIA-PERFEITA.md"))
    arquivos_copia.append((qa_src, ref_dir / "qa" / "checklist-rotoscopia.md"))
    for receita in sorted(recipes_dir.glob("*.md")):
        arquivos_copia.append((receita, ref_dir / "recipes" / receita.name))

    print(f"{prefixo}Plugando playbook '{SKILL_NAME}' em: {pasta_alvo}")
    for src, dst in arquivos_copia:
        print(f"{prefixo}  copiar {src.relative_to(REPO_ROOT)} -> {dst}")
        if not dry_run:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

    doc_alvo = _localizar_doc_alvo(pasta_alvo, arquivo_override)
    if doc_alvo is None:
        print(
            f"{prefixo}Aviso: nenhum arquivo {CANDIDATE_DOCS} encontrado em {pasta_alvo}; "
            "referências copiadas sem injeção de snippet (use --arquivo para especificar)."
        )
        return 0

    if not doc_alvo.is_file():
        print(f"[ERRO] Arquivo especificado em --arquivo não existe: {doc_alvo}", file=sys.stderr)
        return 1

    with doc_alvo.open("r", encoding="utf-8", newline="") as fh:
        conteudo = fh.read()
    try:
        novo_conteudo, acao = _injetar_bloco(conteudo, SNIPPET_BLOCK)
    except ValueError as exc:
        print(f"[ERRO] {doc_alvo}: {exc}", file=sys.stderr)
        return 1

    print(f"{prefixo}  snippet em {doc_alvo}: {acao} ({MARKER_START} ... {MARKER_END})")
    if not dry_run and acao != "inalterado":
        with doc_alvo.open("w", encoding="utf-8", newline="") as fh:
            fh.write(novo_conteudo)

    print(f"{prefixo}OK: '{SKILL_NAME}' plugado em {pasta_alvo} ({len(arquivos_copia)} arquivos de referência).")
    return 0


def cmd_desplugar_de(
    pasta_str: str,
    arquivo_override: str | None,
    remover_referencias: bool,
    dry_run: bool,
) -> int:
    pasta_alvo = Path(pasta_str).expanduser().resolve()
    if not pasta_alvo.is_dir():
        print(f"[ERRO] Pasta de destino não existe: {pasta_alvo}", file=sys.stderr)
        return 1

    prefixo = "[DRY-RUN] " if dry_run else ""
    doc_alvo = _localizar_doc_alvo(pasta_alvo, arquivo_override)

    if doc_alvo is None or not doc_alvo.is_file():
        print(f"{prefixo}Nenhum arquivo alvo encontrado em {pasta_alvo} para remover marcadores.")
    else:
        with doc_alvo.open("r", encoding="utf-8", newline="") as fh:
            conteudo = fh.read()
        try:
            novo_conteudo, removido = _remover_bloco(conteudo)
        except ValueError as exc:
            print(f"[ERRO] {doc_alvo}: {exc}", file=sys.stderr)
            return 1

        if removido:
            print(f"{prefixo}  removendo bloco {MARKER_START}..{MARKER_END} de {doc_alvo}")
            if not dry_run:
                with doc_alvo.open("w", encoding="utf-8", newline="") as fh:
                    fh.write(novo_conteudo)
        else:
            print(f"{prefixo}  nenhum bloco {MARKER_START}..{MARKER_END} presente em {doc_alvo}")

    ref_dir = pasta_alvo / "references" / SKILL_NAME
    if remover_referencias and ref_dir.exists():
        print(f"{prefixo}  removendo pasta de referências {ref_dir}")
        if not dry_run:
            shutil.rmtree(ref_dir)

    print(f"{prefixo}OK: desplugagem concluída em {pasta_alvo}.")
    return 0


def cmd_listar_skills(destino: str | None) -> int:
    raiz_skills = resolver_pasta_skills(destino)
    if not raiz_skills.is_dir():
        print(f"Pasta de skills não encontrada: {raiz_skills}")
        return 0

    entradas = sorted(
        (
            p
            for p in raiz_skills.iterdir()
            if not p.name.startswith(".") and (p.is_dir() or p.is_symlink())
        ),
        key=lambda p: p.name.lower(),
    )
    print(f"Skills em {raiz_skills} ({len(entradas)} encontradas):\n")
    if not entradas:
        print("  (nenhuma skill instalada)")
        return 0

    larg = max(len(p.name) for p in entradas) + 2
    for p in entradas:
        if p.name == SKILL_NAME:
            tipo = f"symlink -> {os.readlink(p)}" if p.is_symlink() else "cópia local"
            status = f"[SKILL PRÓPRIA - {tipo}]"
        else:
            doc = _localizar_doc_alvo(p, None)
            tem_snippet = _tem_marcadores(doc) if doc else False
            tem_refs = (p / "references" / SKILL_NAME / "PLAYBOOK-ROTOSCOPIA-PERFEITA.md").is_file()
            if tem_snippet and tem_refs:
                status = f"[PLUGADA] (snippet em {doc.name} + references/{SKILL_NAME}/)"
            elif tem_snippet:
                status = f"[PARCIAL] (snippet em {doc.name}, sem references/{SKILL_NAME}/)"
            elif tem_refs:
                status = f"[PARCIAL] (references/{SKILL_NAME}/ presente, sem snippet)"
            else:
                status = "[não plugada]"
        print(f"  {p.name:<{larg}} {status}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="plugar_agente.py",
        description="Instala a skill recorte-ideal e pluga/despluga o playbook RECORTE PERFEITO em skills ou repositórios de edição.",
    )
    grupo = parser.add_mutually_exclusive_group(required=True)
    grupo.add_argument(
        "--instalar-skill",
        action="store_true",
        help="Instala a skill recorte-ideal em ~/.claude/skills/recorte-ideal (ou --destino / $CLAUDE_CONFIG_DIR/skills).",
    )
    grupo.add_argument(
        "--plugar-em",
        metavar="PASTA",
        help="Copia o playbook para <PASTA>/references/recorte-ideal/ e injeta snippet idempotente no SKILL.md/AGENTS.md/CLAUDE.md.",
    )
    grupo.add_argument(
        "--desplugar-de",
        metavar="PASTA",
        help="Remove de forma limpa o bloco <!-- recorte-ideal:start -->..<!-- recorte-ideal:end --> do destino.",
    )
    grupo.add_argument(
        "--listar-skills",
        action="store_true",
        help="Lista todas as skills instaladas indicando se o playbook recorte-ideal já está plugado.",
    )

    parser.add_argument(
        "--destino",
        metavar="PASTA",
        help="Sobrescreve o diretório base de skills (padrão: $CLAUDE_CONFIG_DIR/skills ou ~/.claude/skills).",
    )
    parser.add_argument(
        "--symlink",
        action="store_true",
        help="Usado com --instalar-skill: cria link simbólico apontando diretamente para este repositório.",
    )
    parser.add_argument(
        "--arquivo",
        metavar="CAMINHO",
        help="Arquivo Markdown específico para injetar/remover o snippet (padrão: autodetecta SKILL.md, AGENTS.md ou CLAUDE.md).",
    )
    parser.add_argument(
        "--remover-referencias",
        action="store_true",
        help="Usado com --desplugar-de: remove também <PASTA>/references/recorte-ideal/.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simula toda a operação sem escrever, alterar ou remover arquivos.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.instalar_skill:
        return cmd_instalar_skill(args.destino, args.symlink, args.dry_run)
    if args.plugar_em:
        return cmd_plugar_em(args.plugar_em, args.arquivo, args.dry_run)
    if args.desplugar_de:
        return cmd_desplugar_de(args.desplugar_de, args.arquivo, args.remover_referencias, args.dry_run)
    if args.listar_skills:
        return cmd_listar_skills(args.destino)
    return 0


if __name__ == "__main__":
    sys.exit(main())
