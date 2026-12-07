<p align="center">
  <img src="assets/recorteideal-logo-3d-chrome.png" alt="RecorteIDEAL 1.0" width="680" />
</p>

# RecorteIDEAL 1.0 — Fluxo RECORTE PERFEITO

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Modal GPU](https://img.shields.io/badge/Modal_GPU-L40S_%7C_A10G_%7C_T4-10B981)](https://modal.com/)
[![Local GPU](https://img.shields.io/badge/Local-CUDA_%7C_MPS_%7C_CPU-76B900)](https://pytorch.org/)
[![Motores](https://img.shields.io/badge/Motores-DougSam_1.0_%2B_RecorteIDEAL_1.0-6366F1)](#arquitetura-recorte-perfeito)
[![Playbooks](https://img.shields.io/badge/Agentes-Playbooks_Plug%C3%A1veis-F59E0B)](playbooks/README.md)
[![Licença AGPL-3.0](https://img.shields.io/badge/Licen%C3%A7a-AGPL--3.0-blue)](LICENSE)

Pipeline completo, reproduzível e plugável para **rotoscopia de pessoas em vídeo real sem fundo verde**, entregando **alfa 8 bits contínuo** com fios de cabelo, barba, mãos em movimento e roupas intactas — pronto para **FFmpeg**, **HyperFrames**, **EffectCraft**, **Blender**, **DaVinci Resolve** e qualquer **agente de edição de vídeo** (Claude Code, Codex, Antigravity).

## Repositório Seed (Template)

Use este repositório como **template / seed** oficial do **RecorteIDEAL 1.0** para novos projetos ou workspaces de edição:

```bash
# Criar um novo projeto a partir deste template (GitHub Template)
gh repo create meu-projeto --template ogabrielzim/RecorteIDEAL-1.0 --private --clone

# Ou clonar diretamente o seed
git clone https://github.com/ogabrielzim/RecorteIDEAL-1.0.git
```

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
     │  • --cor-frente: cor limpa de frente F na faixa semitransparente (anti-halo, sem cortar fios)
     └─► folha.jpg   (10 quadros + zoom 2× na janela de 300 px de pior borda)
     ▼
  [4] recorte_util.py qa ◄── GATE 2: qa_report.json (PASS/WARN/FAIL) + qa_erros.jpg
         (A: cliques sobre as máscaras · B: quadros críticos · C: pior borda em 4 fundos)
```

### Quem faz o quê

| Componente | Papel no fluxo | Onde roda |
|---|---|---|
| **FFmpeg** (`scripts/recorte_util.py`) | Detecção de cortes (`planos`), grade de coordenadas (`grade`), compressão opcional de borda (`--niveis`), anti-halo (`--cor-frente`), montagem de `pessoa.mov` (ProRes 4444), `previa.mp4` (magenta), `folha.jpg` e auditoria `qa` (`qa_report.json` + `qa_erros.jpg`). | Máquina local (CPU leve). |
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

Medições reais nos 4 takes `1440×1440` gerados pelo MCP do Zim Studio. Os takes das mulheres (01 e 03) foram **refeitos em sub-planos** com `--dougsam-modelo large --max-size -1` (1440 nativo), DougSam 1.0 em `float32` com refinamento em 2 passos e `"erode": 4, "dilate": 16` por plano; 02 e 04 foram aprovados e preservados (`tiny`, `--max-size 1080`). Tempos = **soma dos sub-planos** (na nuvem eles rodam em paralelo; o relógio de parede é o do plano mais lento).

| Take | Motor Zim Studio | Quadros | Planos (quadro do clique) | DougSam 1.0 | RecorteIDEAL 1.0 | Total (soma) | Parede (paralelo) | VRAM pico | QA |
|---|---|---|---|---:|---:|---:|---:|---:|:---:|
| [`01_cabelo_vento`](examples/showcase/01_cabelo_vento_qa_erros.jpg) | MiniMax H3 (`2K`) | 124 q (24 fps) | `0..47 (q28)` · `48..75 (q64)` · `76..123 (q100)` | 10,28 s | 26,34 s | **37,52 s** | 14,58 s | 5,8 GB | WARN¹ |
| [`02_barba_estudio`](examples/showcase/02_barba_estudio_qa_erros.jpg) | MAGI-2 (`1080p`) | 125 q (25 fps) | `0..124 (q60)` | 2,23 s | 17,37 s | **19,90 s** | 19,90 s | 2,12 GB | PASS |
| [`03_contra_luz`](examples/showcase/03_contra_luz_qa_erros.jpg) | MAGI-2 (`1080p`) | 125 q (25 fps) | `0..46 (q25)` · `47..72 (q60)` · `73..124 (q100)` | 12,31 s | 30,12 s | **43,31 s** | 15,28 s | 5,8 GB | WARN¹ |
| [`04_acao_movimento`](examples/showcase/04_acao_movimento_qa_erros.jpg) | MiniMax H3 (`2K`) | 124 q (24 fps) | `0..123 (q60)` | 2,19 s | 18,72 s | **21,21 s** | 21,21 s | 2,12 GB | PASS |

¹ Alertas revisados visualmente e aceitos: buracos fechados nas máscaras = **vãos reais de fundo** (entre pescoço, cachos e braço em 01; dentro do arco de cabelo em 03); salto de 0,015 em `01·q48` = emenda entre sub-planos no pico do movimento da mão; cliques positivos em fios de 3–8 px que o DougSam não incluiu (a borda sai do RecorteIDEAL). Zero quadros faltando e zero buracos transitórios relevantes nos 4 takes.

- Os arquivos compactos de prévia (`previa.mp4`, `previa_verde.mp4` em 720×720), máscaras iniciais (`mask_NN.png`), folhas (`folha.jpg`), painéis de auditoria (`qa_erros.jpg`), relatórios (`qa_report.json`) e telemetria (`tempos.json`) estão em [`examples/showcase/`](examples/showcase/); os cliques em [`examples/cliques/`](examples/cliques/).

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
- `--so-mascara`: roda só o DougSam 1.0 (segundos) e grava `mask_NN.png` para conferir os cliques com `qa` antes de gastar GPU no matting.
- `--so-planos 1,2`: re-roda só esses planos e preserva os quadros/telemetria dos demais.
- Os pesos são preparados uma única vez no Volume `/pesos` (função `preparar_pesos`) antes de subir os containers de GPU, sem corrida de download.

#### Cabelo fino, contraluz e mudança forte de pose: sub-planos + `large` nativo

Quando o take tem uma virada forte de pose/silhueta/luz **dentro do mesmo plano de câmera** (mão subindo ao cabelo, rosto virando para o perfil contraluz), um único clique propagado amputa mechas e deixa halo. Divida o take em **sub-planos** alinhados aos saltos de movimento (cada um com seu quadro nítido e cliques próprios) e rode com o DougSam 1.0 `large` em resolução nativa:

```bash
modal run scripts/recorte_nuvem.py --video examples/raw/03_contra_luz.mp4 \
  --cliques examples/cliques/03_contra_luz.json --saida examples/recortes/03_contra_luz \
  --dougsam-modelo large --max-size -1
```

Cada item do `cliques.json` aceita overrides opcionais que caem nos valores globais da CLI quando ausentes: `erode`, `dilate`, `warmup`, `dougsam_modelo` e `max_size`. Para cabelo fino/contraluz use `"erode": 4, "dilate": 16` (amplia a máscara inicial sem engolir mechas). Marque cliques **positivos dentro das mechas soltas** (ex.: o arco de cabelo voando em `03·q60`) e **nunca** ponha negativo perto delas.

O DougSam 1.0 roda em **float32 limpo** (sem autocast bf16) e em **2 passos**: 1ª passada multimáscara → escolhe a de maior IoU previsto → 2ª passada usando os logits da melhor como `mask_input`. O `tempos.json` registra `dougsam_iou` (passo 1 e 2), `dougsam_area_px`, `erode`, `dilate`, `warmup` e `max_size` efetivos por plano.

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

1. **Confira cliques e máscaras ANTES de montar.** `qa` numa pasta só com `mask_NN.png` (saída de `--so-mascara`) gera o painel de conferência; se alguma roupa, alça, mão ou mecha ficou de fora, acrescente cliques e re-rode apenas o plano afetado (`--so-planos N`).
   ```bash
   python3 scripts/recorte_util.py qa base.mp4 recorte/ --cliques cliques.json
   ```
2. **Monte os entregáveis:**
   ```bash
   # Alfa natural (cabelo solto, tela dividida, 3D, troca/desfoque de fundo)
   python3 scripts/recorte_util.py montar base.mp4 recorte/ --verde

   # Cabelo fino / contraluz / fundo contrastante: anti-halo na cor de frente
   python3 scripts/recorte_util.py montar base.mp4 recorte/ --verde --cor-frente

   # Borda seca (~2,5 px) SOMENTE para texto atrás do corpo longe de cabelo solto
   python3 scripts/recorte_util.py montar base.mp4 recorte/ --niveis 0.35,0.65
   ```
3. **Rode o QA real e leia o painel:**
   ```bash
   python3 scripts/recorte_util.py qa base.mp4 recorte/ --cliques cliques.json --cor-frente
   ```
   Depois inspecione `recorte/qa_erros.jpg`, `recorte/folha.jpg` e `recorte/previa.mp4` usando os critérios em [`playbooks/qa/checklist-rotoscopia.md`](playbooks/qa/checklist-rotoscopia.md). O comando sai com código `2` quando o veredito é `FAIL`.

#### `--cor-frente` (remoção de halo sem cortar fios)

O alfa não muda; muda a **cor** usada na faixa semitransparente (`0 < α < 0.95`). A cor limpa de frente `F` é puxada dos pixels opacos vizinhos (`α ≥ 0.92`) por blur gaussiano normalizado multi-escala em cascata (raios 4 → 12 → 28 px); fios isolados longe do corpo usam a "desmistura" `I = αF + (1−α)B`, com o fundo `B` estimado dos pixels `α ≤ 0.05`. Pixels com `α ≥ 0.95` ficam intactos e há transição suave entre 0.80 e 0.95. Vale para `previa.mp4`, `previa_verde.mp4`, `folha.jpg`, `vitrine` (`--cor-frente` ou `"cor_frente": true` no manifesto) **e** `pessoa.mov` (ProRes 4444, RGB↔YUV em BT.709). Remove o halo claro de céu e o halo escuro/marrom de prédios sem afinar a máscara, ao contrário de `--niveis`.

#### `qa` — auditoria métrica + painel visual

`recorte_util.py qa <video> <pasta> [--cliques cliques.json] [--cor-frente]` grava em `<pasta>/`:

- **`qa_report.json`**: por `mask_NN.png` — fração coberta, buracos fechados `≥ 25 px`, cliques positivos fora / negativos dentro da máscara; para `pha/` — quadros faltando, buracos no alfa sólido separados em **erro** (os vizinhos cobrem e o vídeo está parado ali), **em movimento** e **vão persistente** (fundo real), salto temporal `1−IoU` (`mean_diff`, `max_diff`, quadro), salto **não explicado** pelo movimento do vídeo, fração de meio-tom (`15 < α < 240`), `cor_frente` e veredito `status` (`PASS`/`WARN`/`FAIL`) com `alertas`.
- **`qa_erros.jpg`**: **A** — quadro de cada clique com a máscara em ciano, contorno magenta, `pos` (círculo verde), `neg` (X vermelho) e caixa, ao lado do alfa final sobre magenta e do canal alfa; **B** — os 4 quadros críticos (maior salto/buraco): original | magenta | alfa; **C** — a pior região de borda com zoom 2.5× em **4 fundos** (verde `#78FF9B`, magenta `#FF00FF`, preto, branco): halo claro aparece no preto, halo escuro no branco.

**Artefatos gerados em `recorte/`:**
- `pha/NNNNN.png` — sequência de alfa 8 bits numerada exatamente pelo quadro da fonte.
- `mask_NN.png` — máscara inicial do DougSam 1.0 no quadro de clique de cada plano.
- `tempos.json` — telemetria por plano (`plano`, `quadro_clique`, `segundos_*`, `vram_pico_gb`, `dougsam_modelo`, `dougsam_iou`, `erode`, `dilate`…).
- `pessoa.mov` — ProRes 4444 (pixels da fonte, ou `F` com `--cor-frente`, + alfa).
- `previa.mp4` / `previa_verde.mp4` — prévias H.264 sobre magenta (`#FF00FF`) e verde (`#78FF9B`).
- `folha.jpg` — folha com 10 quadros + zoom 2× na pior borda de cada quadro.
- `qa_report.json` / `qa_erros.jpg` — auditoria do comando `qa`.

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
├── LICENSE                           # GNU AGPL v3.0 (AGPL-3.0-only)
├── NOTICE                            # Cláusula de atribuição obrigatória (Seção 7(b)) e marcas (7(e))
├── SKILL.md                          # Skill principal recorte-ideal (fluxo RECORTE PERFEITO)
├── README.md                         # Documentação completa e vitrine de exemplos
├── assets/
│   └── recorteideal-logo-3d-chrome.png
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

## Licença

Este repositório é licenciado sob a **GNU Affero General Public License v3.0 apenas (`AGPL-3.0-only`)** — veja o arquivo [`LICENSE`](LICENSE) e o arquivo [`NOTICE`](NOTICE) para os termos completos.

- **Copyleft forte e uso em rede / SaaS (Seção 13):** qualquer cópia, fork, versão modificada ou serviço interativo disponibilizado pela rede/nuvem baseado neste projeto deve ser distribuído sob `AGPL-3.0-only` com acesso ao código-fonte correspondente e mantendo intactos os arquivos [`LICENSE`](LICENSE) e [`NOTICE`](NOTICE).
- **Atribuição obrigatória da base (Termo Adicional — Seção 7(b)):** todo fork, repositório derivado, documentação, CLI, API ou serviço em rede baseado neste projeto **deve exibir de forma visível a citação ao projeto base** no cabeçalho/`README` do repositório derivado e nos Avisos Legais Apropriados (Seção 0):

```text
Based on RecorteIDEAL 1.0 by Zim Studio / Gabriel Zim (https://github.com/ogabrielzim/RecorteIDEAL-1.0)
```

Você pode adicionar sua própria marca, nome de produto, tradução ou avisos de copyright referentes às suas modificações, desde que a citação obrigatória acima não seja removida, ocultada ou apresentada de forma a sugerir que o trabalho base é exclusivamente seu ou de terceiros.

- **Marcas e identidade visual (Seção 7(e)):** os nomes **RecorteIDEAL**, **DougSam**, **Zim Studio**, **Gabriel Zim** e a logo em [`assets/recorteideal-logo-3d-chrome.png`](assets/recorteideal-logo-3d-chrome.png) não são concedidos como licença de uso comercial ou endosso além do necessário para cumprir a atribuição obrigatória acima.
