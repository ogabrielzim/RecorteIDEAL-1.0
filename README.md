# Recorte Ideal — Fluxo RECORTE PERFEITO

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Modal GPU](https://img.shields.io/badge/Modal_GPU-L40S_%7C_A10G_%7C_T4-10B981)](https://modal.com/)
[![Local GPU](https://img.shields.io/badge/Local-CUDA_%7C_MPS_%7C_CPU-76B900)](https://pytorch.org/)
[![Motores](https://img.shields.io/badge/Motores-DougSam_1.0_%2B_RecorteIDEAL_1.0-6366F1)](#arquitetura-recorte-perfeito)
[![Playbooks](https://img.shields.io/badge/Agentes-Playbooks_Plug%C3%A1veis-F59E0B)](playbooks/README.md)

Pipeline completo, reproduzível e plugável para **rotoscopia de pessoas em vídeo real sem fundo verde**, entregando **alfa 8 bits contínuo** com fios de cabelo, barba, mãos em movimento e roupas intactas — pronto para **FFmpeg**, **HyperFrames**, **EffectCraft**, **Blender**, **DaVinci Resolve** e qualquer **agente de edição de vídeo** (Claude Code, Codex, Antigravity).

---

## Arquitetura RECORTE PERFEITO

O fluxo **RECORTE PERFEITO** separa seleção de sujeito, propagação temporal de matting e montagem/QA em três estágios independentes:

```text
                        ┌──────────────────────────────────────────────────────┐
                        │                 FLUXO RECORTE PERFEITO               │
                        └──────────────────────────────────────────────────────┘

  base.mp4 (bruto limpo, sem legendas/grafismos)
     │
     ▼
  [1] recorte_util.py planos + grade (Local / CPU)
     │  • Detecta cortes de câmera (1 item por plano contínuo)
     │  • Encurta à janela necessária + 3 quadros de folga (Regra R52)
     │  • Gera grade numerada de 100 px ──► cliques.json
     ▼
  [2] GPU na Nuvem (Modal L40S/A10G/T4) ou Local (CUDA / MPS / CPU)
     │
     ├─► DougSam 1.0 (Segmentação em 1 quadro nítido, ~2 s)
     │     └─► mask_NN.png  ◄── GATE 1: conferir antes de montar!
     │
     └─► RecorteIDEAL 1.0 (Matting temporal bidirecional em pedaços)
           • Propaga do quadro do clique para a frente (──► fim) e para trás (inicio ◄──)
           • Fatia planos longos (--pedaco 600) com reancoragem automática
           └─► pha/NNNNN.png (alfa 8 bits na resolução original) + tempos.json
     ▼
  [3] recorte_util.py montar (Local / CPU + FFmpeg)
     │  • Composição limpa: pixels da FONTE + canal ALFA (nunca _fgr.mp4 sobre verde)
     │  • --niveis 0.35,0.65 opcional SOMENTE para borda seca longe de cabelo solto
     ├─► pessoa.mov  (ProRes 4444 yuva444p10le)
     ├─► previa.mp4  (pessoa sobre magenta #FF00FF)
     └─► folha.jpg   (10 quadros + zoom 2× na janela de 300 px de pior borda) ◄── GATE 2: QA
```

### Quem faz o quê

| Componente | Papel no fluxo | Onde roda |
|---|---|---|
| **FFmpeg** (`scripts/recorte_util.py`) | Detecção de cortes (`planos`), grade de coordenadas (`grade`), compressão opcional de borda (`--niveis`), montagem de `pessoa.mov` (ProRes 4444), `previa.mp4` (magenta) e `folha.jpg` (QA). | Máquina local (CPU leve). |
| **DougSam 1.0** (`engines/DougSam1.0`) | Converte os cliques positivos/negativos do quadro nítido em uma máscara binária precisa (`mask_NN.png`) em ~2 s. | GPU na nuvem (**Modal**) ou GPU local (**CUDA** / **MPS**). |
| **RecorteIDEAL 1.0** (`engines/RecorteIDEAL1.0`) | Propaga o alfa de matting 8 bits nos dois sentidos a partir do quadro do clique, preservando fios soltos, barba e motion blur sem flicker entre quadros. | GPU na nuvem (**Modal**, 1 container por plano em paralelo) ou GPU local (**CUDA** / **MPS** / CPU). |

---

## Vitrine de Exemplos (Zim Studio MAGI-2 & MiniMax H3)

Validação visual real em takes gerados via **Zim Studio (MAGI-2 & MiniMax H3)** cobrindo cabelo solto, gestos rápidos, roupas contrastantes e iluminação complexa:

### Comparativo Final (Original × Recorte × Composição)
![Vitrine RECORTE PERFEITO](examples/vitrine_recorte_perfeito.png)

### Inspeção de QA sobre Magenta (`#FF00FF`) + Zoom na Pior Borda
![Vitrine Magenta QA](examples/vitrine_magenta_qa.png)

### Alfa Suave vs. `--niveis 0.35,0.65` (Borda Seca)
![Vitrine Comparação --niveis](examples/vitrine_niveis_comparacao.png)

### Tempos e Métricas Medidas (GPU Modal L40S, 06/12/2026)

Medições reais nos 4 takes em `1440×1440` gerados pelo MCP do Zim Studio (`--max-size 1080`, `--pedaco 600`, variante `tiny` do DougSam 1.0):

| Take | Motor Zim Studio | Resolução / Quadros | Quadro clique | DougSam 1.0 | RecorteIDEAL 1.0 | Total (Nuvem) | VRAM pico |
|---|---|---|---|---:|---:|---:|---:|
| [`01_cabelo_vento`](examples/showcase/01_cabelo_vento_folha.jpg) | MiniMax H3 (`2K`) | 1440×1440 · 124 q (24 fps) | `q105` | 2,25 s | 17,08 s | **19,59 s** | 2,12 GB |
| [`02_barba_estudio`](examples/showcase/02_barba_estudio_folha.jpg) | MAGI-2 (`1080p`) | 1440×1440 · 125 q (25 fps) | `q60` | 2,23 s | 17,37 s | **19,90 s** | 2,12 GB |
| [`03_contra_luz`](examples/showcase/03_contra_luz_folha.jpg) | MAGI-2 (`1080p`) | 1440×1440 · 125 q (25 fps) | `q60` | 2,26 s | 18,60 s | **21,14 s** | 2,12 GB |
| [`04_acao_movimento`](examples/showcase/04_acao_movimento_folha.jpg) | MiniMax H3 (`2K`) | 1440×1440 · 124 q (24 fps) | `q60` | 2,19 s | 18,72 s | **21,21 s** | 2,12 GB |

- **Média por take (~5 s, 1440×1440):** ~2,2 s no DougSam 1.0 + ~17,9 s no RecorteIDEAL 1.0 (~20,5 s totais, 2,12 GB de VRAM).
- Os arquivos compactos de prévia (`previa.mp4`, `previa_verde.mp4`), máscaras iniciais (`mask.png`), folhas de QA (`folha.jpg`) e telemetria (`tempos.json`) estão versionados em [`examples/showcase/`](examples/showcase/) e os cliques em [`examples/cliques/`](examples/cliques/).

---

## Guia Rápido de Uso

### Passo 1 — Preparar planos e cliques (Local)

Parta sempre do **bruto limpo** (sem legendas ou grafismos queimados):

```bash
# 1. Detectar planos de câmera e gerar esqueleto cliques.json
python3 scripts/recorte_util.py planos base.mp4 cliques.json --limiar 0.35

# 2. (Edite cliques.json: remova planos sem pessoa e encurte para a janela + 3 quadros — R52)

# 3. Gerar grade de pixels para um quadro nítido do plano
python3 scripts/recorte_util.py grade base.mp4 76 grade_p00.jpg
```

Preencha `cliques.json` com `pos` (rosto, topo, massas de cabelo, tronco, roupas/alças/acessórios, mãos), `neg` (intrusos colados e fundo próximo ao cabelo) e `caixa` opcional:

```json
[
  {
    "inicio": 0,
    "fim": 153,
    "quadro": 76,
    "pos": [[620, 850], [650, 400], [450, 650], [960, 1300], [600, 1800]],
    "neg": [[150, 400], [980, 420]]
  }
]
```

### Passo 2A — Executar na Nuvem (Modal GPU: L40S / A10G / T4)

Ideal para processar vários planos em paralelo sem ocupar a máquina local:

```bash
pip install modal
modal token new   # apenas na primeira vez

modal run scripts/recorte_nuvem.py \
  --video base.mp4 \
  --cliques cliques.json \
  --saida recorte/ \
  --max-size 1080 \
  --pedaco 600
```

- Cada plano em `cliques.json` sobe em seu próprio container GPU em paralelo (padrão **L40S**; compatível com **A10G** e **T4**).
- Planos longos são fatiados automaticamente em blocos de `--pedaco 600` quadros com sobreposição e reancoragem pela última máscara.

### Passo 2B — Executar Localmente (CUDA NVIDIA / Apple Silicon MPS / CPU)

Ideal para máquinas com GPU dedicada (NVIDIA CUDA ou Mac Apple Silicon MPS):

```bash
python3 scripts/recorte_local.py \
  --video base.mp4 \
  --cliques cliques.json \
  --saida recorte/ \
  --max-size 1080 \
  --pedaco 600
```

### Passo 3 — Gate 1 (`mask_NN.png`), Montagem e Gate 2 (QA)

1. **Abra `recorte/mask_00.png` (e demais planos) ANTES de montar.** Se alguma roupa, alça ou mão ficou de fora, acrescente cliques no `cliques.json` e re-rode apenas o plano afetado.
2. **Monte os entregáveis:**
   ```bash
   # Alfa natural (cabelo solto, tela dividida, 3D, troca/desfoque de fundo)
   python3 scripts/recorte_util.py montar base.mp4 recorte/

   # Borda seca (~2,5 px) SOMENTE para texto atrás do corpo longe de cabelo solto
   python3 scripts/recorte_util.py montar base.mp4 recorte/ --niveis 0.35,0.65
   ```
3. **Inspecione `recorte/folha.jpg` e `recorte/previa.mp4` sobre magenta** usando os 5 critérios eliminatórios em [`playbooks/qa/checklist-rotoscopia.md`](playbooks/qa/checklist-rotoscopia.md).

**Artefatos gerados em `recorte/`:**
- `pha/NNNNN.png` — sequência de alfa 8 bits numerada exatamente pelo quadro da fonte.
- `mask_NN.png` — máscara inicial do DougSam 1.0 no quadro de clique de cada plano.
- `tempos.json` — telemetria de execução (`plano`, `quadros`, `segundos`, `motor`, `vram_pico_gb`).
- `pessoa.mov` — ProRes 4444 (`yuva444p10le`, pixels da fonte + alfa).
- `previa.mp4` — prévia H.264 sobre fundo magenta (`#FF00FF`).
- `folha.jpg` — folha de QA com 10 quadros + zoom 2× na pior borda de cada quadro.

---

## Playbooks Plugáveis para Agentes de Edição

O `recorte-ideal` funciona tanto como **skill autônoma** (`SKILL.md`) quanto como **playbook plugável** em qualquer outra skill ou repositório de edição (Claude Code, Codex, Antigravity, FFmpeg, HyperFrames, EffectCraft, Blender, DaVinci).

### Instalação e plugagem via CLI (`scripts/plugar_agente.py`)

Script 100% em Python 3 stdlib (zero dependências extras):

```bash
# Instalar a skill recorte-ideal em ~/.claude/skills/recorte-ideal (respeita $CLAUDE_CONFIG_DIR)
python3 scripts/plugar_agente.py --instalar-skill --symlink

# Listar skills instaladas e verificar quais já estão plugadas
python3 scripts/plugar_agente.py --listar-skills

# Simular a plugagem em uma skill de edição (sem alterar nada)
python3 scripts/plugar_agente.py --plugar-em ~/.claude/skills/edit-premium-falando --dry-run

# Plugar de forma idempotente (copia references/recorte-ideal/ e injeta snippet com marcadores)
python3 scripts/plugar_agente.py --plugar-em ~/.claude/skills/edit-premium-falando

# Desplugar de forma limpa (remove o bloco <!-- recorte-ideal:start -->..<!-- recorte-ideal:end -->)
python3 scripts/plugar_agente.py --desplugar-de ~/.claude/skills/edit-premium-falando
```

### Resumo dos Playbooks e Receitas

| Arquivo | Quando usar |
|---|---|
| [`SKILL.md`](SKILL.md) | Skill principal `recorte-ideal` com passo a passo completo, regras R52 e licença. |
| [`playbooks/PLAYBOOK-ROTOSCOPIA-PERFEITA.md`](playbooks/PLAYBOOK-ROTOSCOPIA-PERFEITA.md) | Playbook autocontido: árvore de decisão, contrato `cliques.json`/`tempos.json`, 6 regras invioláveis e loop de recuperação. |
| [`playbooks/recipes/texto-atras-do-corpo.md`](playbooks/recipes/texto-atras-do-corpo.md) | Palavra-tese e títulos atrás da pessoa (`--niveis 0.35,0.65` longe de cabelo solto + FFmpeg `alphamerge` com `-start_number`). |
| [`playbooks/recipes/tela-dividida-cabeca-cruzando.md`](playbooks/recipes/tela-dividida-cabeca-cruzando.md) | Cabeça/ombros cruzando a linha de corte do split-screen com preservação de borda e despill. |
| [`playbooks/recipes/objeto-3d-atras-da-pessoa.md`](playbooks/recipes/objeto-3d-atras-da-pessoa.md) | Render 3D (Blender/WebGL) atrás da pessoa com FPS cravado e `pessoa.mov` ProRes 4444. |
| [`playbooks/recipes/troca-e-desfoque-de-fundo.md`](playbooks/recipes/troca-e-desfoque-de-fundo.md) | Troca de cenário, bokeh sintético e palco escuro preservando cabelo e barba (sem `--niveis`). |
| [`playbooks/qa/checklist-rotoscopia.md`](playbooks/qa/checklist-rotoscopia.md) | Os 5 critérios eliminatórios de aprovação em `mask_NN.png`, `folha.jpg` e `previa.mp4`. |
| [`playbooks/adapters/agente-edicao-snippet.md`](playbooks/adapters/agente-edicao-snippet.md) | Snippets prontos para `SKILL.md`/`CLAUDE.md`/`AGENTS.md` e guias de encaixe para `showreel-premium-3d`, `edit-premium-falando`, `edicao-azul-blender`, `cortes-live-premium` e `video-use`. |
| [`playbooks/manifest.json`](playbooks/manifest.json) | Manifesto estruturado para agentes e automações (comandos, schemas JSON e roteamento de receitas). |

---

## Estrutura do Repositório

```text
recorte-ideal/
├── SKILL.md                          # Skill principal recorte-ideal (fluxo RECORTE PERFEITO)
├── README.md                         # Documentação completa e vitrine de exemplos
├── recorte_ideal/                    # Núcleo Python reutilizável (DougSam 1.0 + RecorteIDEAL 1.0)
├── scripts/
│   ├── recorte_util.py               # planos, grade, montar (ProRes 4444, magenta, folha QA)
│   ├── recorte_nuvem.py              # Execução paralela em GPU na nuvem (Modal)
│   ├── recorte_local.py              # Execução local (CUDA / MPS / CPU)
│   └── plugar_agente.py              # Instalador da skill e plugador idempotente (stdlib)
├── playbooks/
│   ├── README.md                     # Guia para plugar em qualquer agente de edição
│   ├── PLAYBOOK-ROTOSCOPIA-PERFEITA.md
│   ├── manifest.json                 # Manifesto legível por máquina
│   ├── recipes/                      # 4 receitas completas de composição
│   ├── qa/checklist-rotoscopia.md    # Checklist eliminatório quadro a quadro
│   └── adapters/agente-edicao-snippet.md
├── engines/
│   ├── DougSam1.0/                   # Motor de segmentação inicial por cliques
│   └── RecorteIDEAL1.0/              # Motor de matting temporal bidirecional
└── examples/                         # Takes de demonstração, cliques, recortes e vitrines
```

---

## Licença e Aviso de Uso Comercial

Este repositório orquestra dois motores com licenças distintas — **verifique antes de qualquer trabalho comercial**:

- **DougSam 1.0** (baseado em DougSam 1.0): licenciado sob **Apache-2.0** — uso livre, inclusive para fins comerciais.
- **RecorteIDEAL 1.0** (baseado no modelo **Matcore 2 / Matcore**, Fornecedor, Universidade fornecedora): regido pela **Licenca do Fornecedor (uso estritamente não comercial)**.
  - Uso permitido sem licença adicional: pesquisa, estudo, testes internos, P&D, conteúdo próprio não monetizado e prévias de aprovação.
  - **Para uso comercial** (trabalhos pagos de clientes, anúncios, conteúdo monetizado): é necessário solicitar autorização comercial formal aos autores do Fornecedor (Forn) conforme o `LICENSE` do modelo base **ou** substituir a etapa de matting por um motor comercialmente liberado (por exemplo, o combo **DougSam 1.0 + RVM** sob GPL-3.0, onde a GPL rege o código-fonte e não o vídeo renderizado).
  - Na dúvida se o projeto é comercial, trate-o como comercial e documente em uma linha qual motor foi utilizado.
