# Adaptadores — Snippets Plugáveis para Agentes e Skills de Edição

Blocos prontos de copiar e colar para conectar o fluxo **RECORTE PERFEITO (`recorte-ideal`)** a qualquer agente de edição (`SKILL.md`, `CLAUDE.md`, `AGENTS.md`) ou usar via `scripts/plugar_agente.py --plugar-em <pasta>`.

---

## 1. Snippet Padrão (injetado automaticamente por `plugar_agente.py`)

Copie este bloco inteiro para `SKILL.md`, `CLAUDE.md` ou `AGENTS.md` (os marcadores permitem atualização/remoção limpa e idempotente):

```markdown
<!-- recorte-ideal:start -->
## Rotoscopia de Pessoa — Fluxo RECORTE PERFEITO (`recorte-ideal`)

Sempre que a edição precisar separar uma pessoa do fundo em vídeo real **sem fundo verde** (texto atrás do corpo, cabeça cruzando tela dividida, objeto 3D atrás da pessoa, troca/desfoque de fundo ou palco escuro), siga o playbook em `references/recorte-ideal/PLAYBOOK-ROTOSCOPIA-PERFEITA.md` e o QA em `references/recorte-ideal/qa/checklist-rotoscopia.md`.

**Fluxo padrão (DougSam 1.0 + RecorteIDEAL 1.0 + `recorte_util.py`):**
1. **Bruto limpo + R52:** recorte sempre do bruto sem legenda/grafismo queimado e **apenas** os intervalos necessários (+3 quadros de folga de cada lado).
2. **Planos + Grade:** `python3 scripts/recorte_util.py planos base.mp4 cliques.json` e `grade base.mp4 QUADRO grade.jpg` (1 item por plano de câmera; quadro nítido; `pos` em rosto/cabelo/roupas/alças/mãos e `neg` em intrusos/fundo).
3. **Inferência GPU:** `modal run scripts/recorte_nuvem.py --video base.mp4 --cliques cliques.json --saida recorte/` (nuvem Modal) ou `python3 scripts/recorte_local.py --video base.mp4 --cliques cliques.json --saida recorte/` (CUDA/MPS/CPU). Cabelo fino, contraluz ou pose que muda muito: divida o plano em **sub-planos** (um clique por trecho, `"erode": 4, "dilate": 16`) e rode com `--dougsam-modelo large --max-size -1`. `--so-mascara` gera só as máscaras para conferir cliques; `--so-planos 0,2` re-roda só os planos citados.
4. **Gate 1 — Máscara inicial:** `python3 scripts/recorte_util.py qa base.mp4 recorte/ --cliques cliques.json` e abra `recorte/qa_erros.jpg` (cliques sobre cada `mask_NN.png`). Faltou peça? Ajuste cliques e re-rode só o plano.
5. **Montagem (`fonte + alfa`):** `python3 scripts/recorte_util.py montar base.mp4 recorte/ --cor-frente` (anti-halo: limpa a cor da borda semitransparente; use sempre em cabelo solto/contraluz). `--niveis 0.35,0.65` **somente** para borda seca longe de cabelo solto. **Nunca** use `_fgr.mp4` sobre verde.
6. **Gate 2 — QA:** `python3 scripts/recorte_util.py qa base.mp4 recorte/ --cliques cliques.json --cor-frente` (sai com código 2 em FAIL), leia `qa_erros.jpg` inteiro e valide `folha.jpg`/`previa.mp4` contra os critérios eliminatórios em `references/recorte-ideal/qa/checklist-rotoscopia.md`.
7. **Licença:** DougSam 1.0 é Apache-2.0; RecorteIDEAL 1.0 (base Matcore) segue Licenca do Fornecedor (não comercial). Em jobs comerciais sem autorização Fornecedor, use o motor comercial (DougSam 1.0 + RVM) e informe qual motor foi usado.

**Receitas disponíveis em `references/recorte-ideal/recipes/`:**
- `texto-atras-do-corpo.md` | `tela-dividida-cabeca-cruzando.md` | `objeto-3d-atras-da-pessoa.md` | `troca-e-desfoque-de-fundo.md`
<!-- recorte-ideal:end -->
```

---

## 2. Bloco Compacto para `AGENTS.md` / `CLAUDE.md` (Projetos Gerais)

Ideal para raízes de repositório de edição (Codex, Claude Code, Antigravity):

```markdown
<!-- recorte-ideal:start -->
### Regra de Rotoscopia (`recorte-ideal` — RECORTE PERFEITO)
- **Pessoa em vídeo real (sem chroma):** use a skill `recorte-ideal` (`DougSam 1.0` + `RecorteIDEAL 1.0` + `recorte_util.py`), nunca SAM binário puro nem `_fgr.mp4` sobre verde.
- **Fundo verde real:** use FFmpeg `chromakey` + `despill`. **Imagem parada:** use BiRefNet / `recorte_verde.py`.
- **Invioláveis:** bruto sem grafismo · 1 item por plano de câmera · janela mínima + 3 quadros (R52) · conferir `mask_NN.png` antes de montar · `--niveis` nunca em cabelo solto · QA obrigatório em `folha.jpg` + `previa.mp4` (magenta).
- **Licença:** conferir licença Fornecedor (não comercial) antes de jobs pagos; na dúvida, usar motor comercial (DougSam 1.0 + RVM).
- **Playbook completo:** `references/recorte-ideal/PLAYBOOK-ROTOSCOPIA-PERFEITA.md`.
<!-- recorte-ideal:end -->
```

---

## 3. Adaptações Prontas para Skills deste Ecossistema

### A) `showreel-premium-3d` (objetos 3D Blender + placas Muse + câmera 3D)
Plugue com:
```bash
python3 scripts/plugar_agente.py --plugar-em ~/.claude/skills/showreel-premium-3d
```
Nota de integração:
- Use a receita `recipes/objeto-3d-atras-da-pessoa.md` e `recipes/troca-e-desfoque-de-fundo.md` (para `relit_branco`/`relit_azul`).
- **Atenção comercial:** anúncios pagos (ADS/FEED de cliente) exigem motor comercial (DougSam 1.0 + RVM) salvo autorização Fornecedor registrada; use o RecorteIDEAL 1.0 em prévias internas, protótipos e estudos.
- Mantenha FPS cravado em `24` (ou exatamente o `r_frame_rate` do A-roll) e consuma `recorte/pessoa.mov` ProRes 4444 ou a sequência `pha/%05d.png` no `matte_final/`.

### B) `edit-premium-falando` (palavras-tese atrás da cabeça no padrão Gabe)
Plugue com:
```bash
python3 scripts/plugar_agente.py --plugar-em ~/.claude/skills/edit-premium-falando
```
Nota de integração:
- Use a receita `recipes/texto-atras-do-corpo.md` apenas nos intervalos de `L.heroi` e `L.capa` (+ 3 quadros de folga, R52).
- Para pessoas com cabelo liso/curto onde o texto cruza a borda dura da cabeça/ombro, `--niveis 0.35,0.65` deixa o contorno limpo; para cabelo volumoso/solto, **não** use `--niveis` e posicione o texto atrás da massa sólida da cabeça/ombros.

### C) `edicao-azul-blender` (fundo expandido por IA + telas/ícones 3D Blender)
Plugue com:
```bash
python3 scripts/plugar_agente.py --plugar-em ~/.claude/skills/edicao-azul-blender
```
Nota de integração:
- Combine `recipes/troca-e-desfoque-de-fundo.md` (para assentar a pessoa sobre a placa expandida sem halo) e `recipes/objeto-3d-atras-da-pessoa.md` quando ícones ou palavras 3D passarem atrás da silhueta.
- Respeite o FPS exato da base (`23.976` = `24000/1001`) ao gerar `pessoa.mov`.

### D) `cortes-live-premium` (cortes de live/podcast com mundos claro/preto/navy e objetos 3D)
Plugue com:
```bash
python3 scripts/plugar_agente.py --plugar-em ~/.claude/skills/cortes-live-premium
```
Nota de integração:
- Use `recipes/tela-dividida-cabeca-cruzando.md` em cartões/split-screen onde o convidado cruza a moldura, e `recipes/texto-atras-do-corpo.md` nos lockups de destaque atrás da pessoa.
- Recorte sempre do arquivo `_BASE.mp4` antes de queimar textos ou faixas de live.

### E) `video-use` (edição conversacional com FFmpeg, HyperFrames, Remotion e Manim)
Plugue com:
```bash
python3 scripts/plugar_agente.py --plugar-em ~/.claude/skills/video-use
```
Nota de integração:
- Salve todos os artefatos do recorte em `<videos_dir>/edit/roto/slot_<id>/` (respeitando a Hard Rule 12 de `video-use`).
- Aplique `setpts=PTS-STARTPTS+T/TB` no `pessoa.mov` para alinhar o quadro 0 do ProRes 4444 ao início da janela na timeline (Hard Rule 4), e mantenha legendas (`master.srt`) sempre por último (Hard Rule 1).
