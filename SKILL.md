---
name: recorte-ideal
description: >-
  Fluxo RECORTE PERFEITO para rotoscopia de pessoas em vídeo sem fundo verde, com alfa real 8 bits de fios de cabelo,
  barba, mãos, roupas e motion blur. Combina DougSam 1.0 (máscara binária por cliques em 1 quadro nítido em ~2 s) e
  RecorteIDEAL 1.0 (propagação bidirecional de matting com memória temporal em pedaços de vídeo longo), rodando na GPU
  em nuvem (Modal L40S/A10G/T4) ou localmente (CUDA, Apple Silicon MPS ou CPU). Cobre preparação de planos, grade de
  coordenadas, cliques.json, montagem via recorte_util.py (pessoa.mov ProRes 4444, previa.mp4 sobre magenta, folha.jpg
  com zoom 2x na pior borda), controle de borda seca com --niveis, licença comercial vs não comercial, QA eliminatório
  e composição em FFmpeg, HyperFrames, EffectCraft e editores. Use sempre que um vídeo precisar de pessoa recortada:
  texto atrás do corpo, cabeça atravessando tela dividida, objeto 3D atrás da pessoa, troca ou desfoque de fundo,
  palco escuro ou qualquer matte de pessoa em vídeo real.
---

# recorte-ideal — Fluxo RECORTE PERFEITO

Padrão de rotoscopia de pessoas em vídeo filmado **sem fundo verde**. Substitui segmentadores binários puros (borda serrilhada em degrau) e soluções quadro a quadro (flicker e perda de detalhe fino), entregando alfa contínuo 8 bits com fios de cabelo, barba e desfoque de movimento reais.

## Fluxo RECORTE PERFEITO (Visão Geral)

O fluxo opera em **três estágios enxutos e determinísticos**:

```text
[Bruto limpo]
   │
   ├─ 1. recorte_util.py planos + grade ──► cliques.json (1 item por plano de câmera)
   │
   ├─ 2. GPU (Modal ou Local):
   │     ├─ DougSam 1.0      : cliques no quadro nítido ──► máscara binária (~2 s) + mask_NN.png
   │     └─ RecorteIDEAL 1.0 : propagação bidirecional (◄── quadro ──►) em pedaços ──► pha/NNNNN.png
   │
   └─ 3. recorte_util.py montar ──────────► pessoa.mov (ProRes 4444) + previa.mp4 (magenta) + folha.jpg (QA)
```

1. **DougSam 1.0**: recebe cliques positivos/negativos (e caixa opcional) em **um único quadro nítido** de cada plano e gera a máscara inicial da pessoa em ~2 segundos. Ele não propaga o vídeo — garante apenas a seleção exata de quem entra e quem fica de fora.
2. **RecorteIDEAL 1.0**: recebe essa máscara e propaga um **alfa de matting 8 bits** para a frente (até `fim`) e para trás (até `inicio`) a partir do quadro do clique. Em planos longos, divide automaticamente em pedaços (`--pedaco 600`), reancorando cada pedaço pela máscara do último quadro do anterior para nunca estourar VRAM. Preserva meio-tom real nos fios de cabelo, barba, dedos em movimento e bordas suaves.
3. **`recorte_util.py montar`**: combina os pixels originais da **fonte** com o alfa do RecorteIDEAL 1.0 para gerar:
   - `pessoa.mov` — ProRes 4444 (`yuva444p10le`), sem recomprimir a borda contra cor falsa;
   - `previa.mp4` — pessoa composta sobre fundo magenta (`#FF00FF`) para inspeção imediata de vazamentos e buracos;
   - `folha.jpg` — grade de QA com 10 quadros amostrados + zoom 2× na janela de 300 px com maior concentração de meio-tom (a pior borda de cada quadro).

## Quem faz o quê

| Componente | Papel no RECORTE PERFEITO | Onde roda |
|---|---|---|
| **FFmpeg** (`scripts/recorte_util.py`) | Detecta cortes de câmera (`planos`), desenha grade de pixels (`grade`), aplica `--niveis` opcionais, monta `pessoa.mov` (ProRes 4444), `previa.mp4` (magenta) e `folha.jpg` (QA). | Máquina local (CPU leve; montagem longa em 4K pode ir para nuvem). |
| **DougSam 1.0** (`engines/DougSam1.0`) | Transforma os cliques de `cliques.json` no quadro nítido em uma máscara binária limpa (`mask_NN.png`) em ~2 s. | GPU na nuvem (**Modal** L40S / A10G / T4) ou GPU local (**CUDA** / **MPS**). |
| **RecorteIDEAL 1.0** (`engines/RecorteIDEAL1.0`) | Propaga o alfa de matting 8 bits nos dois sentidos a partir do quadro do clique, em pedaços controlados, gerando `pha/NNNNN.png` na resolução da fonte. | GPU na nuvem (**Modal** L40S / A10G / T4, 1 container por plano em paralelo) ou GPU local (**CUDA** / **MPS** / CPU fallback). |

## Quando usar e quando não

- **Use o RECORTE PERFEITO:**
  - Palavra-tese ou tipografia passando **atrás do corpo/cabeça**.
  - Cabeça ou ombros **cruzando a emenda de uma tela dividida**.
  - **Objeto 3D** (Blender, Three.js, Motion) orbitando ou passando atrás da pessoa.
  - **Troca ou desfoque de fundo**, remoção de cenário ou palco escuro focado só na pessoa.
  - Pessoa que entra no plano só depois do quadro inicial: basta clicar num quadro onde ela já aparece inteira — a propagação bidirecional reconstrói para trás até o início do plano.
- **Regra R52 — recorte só onde precisa:**
  - Recorte **apenas** os intervalos em que existe elemento atrás da pessoa (mais **3 quadros de folga** de cada lado), nunca o vídeo inteiro. O restante do A-roll permanece intacto, economizando GPU, tempo e risco de artefato.
- **Não use o RECORTE PERFEITO quando:**
  - **Há fundo verde real bem iluminado:** chroma key é determinístico, instantâneo e gratuito — use `chromakey` + `despill` no FFmpeg.
  - **É objeto parado, foto ou asset gerado:** use recorte de imagem estática (ex.: BiRefNet para fundo livre ou `recorte_verde.py` para asset gerado em verde `#00B140`).

## Passo a passo operacional

Todos os comandos abaixo assumem a raiz do repositório `recorte-ideal` (ou o diretório da skill instalada).

### 1. Parta sempre do bruto limpo (sem grafismo)
Use o bruto ou o intermediário de corte limpo, **sem legendas nem grafismos queimados**.
- Se faltar clique sobre uma letra branca em cima da pessoa, a letra abre um buraco no alfa.
- Se houver clique sobre a letra, ela vira parte opaca da pessoa e vai junto para o fundo novo.
- **Vídeos 4K:** por padrão (`--max-size 1080`), o pipeline reduz internamente para 1080 no menor lado e devolve o alfa ampliado para a resolução exata da fonte. Para fluxo 1080p nativo, prefira gerar o intermediário já em 1080p antes.

### 2. Divida por planos de câmera (`planos`)
```bash
python3 scripts/recorte_util.py planos base.mp4 cliques.json --limiar 0.35
```
- **Regra rígida: um plano de câmera por item.** Nem o DougSam 1.0 nem o RecorteIDEAL 1.0 sabem que ocorreu um corte — atravessar um corte faz a memória "grudar" na pessoa ou no grafismo do plano seguinte.
- Apague do `cliques.json` os planos sem pessoa e os trechos sem elemento atrás.
- Encurte `inicio` e `fim` para a janela exata necessária + **3 quadros de folga** em cada ponta (R52).

### 3. Escolha um quadro nítido por plano
Em cada item do `cliques.json`, defina `"quadro"` como um quadro **nítido** (sem motion blur), com a pessoa inteira visível e a pose mais aberta possível (braços/mãos separados do tronco se forem se mexer). Um quadro borrado gera máscara ruim no DougSam 1.0 e o erro se propaga pelo plano todo.

### 4. Gere a grade de coordenadas (`grade`)
```bash
python3 scripts/recorte_util.py grade base.mp4 QUADRO grade.jpg
```
Abra `grade.jpg`: a malha tem linhas a cada 100 px (destaque vermelho a cada 500 px) em coordenadas reais da fonte.

### 5. Preencha o `cliques.json`
- **Positivos (`pos`):** marque rosto, topo da cabeça, **cada massa de cabelo solto** (esquerda, direita, pontas inferiores), tronco e **cada peça de roupa ou acessório que precisa permanecer** (blusa, alças, jaqueta, boné, microfone de lapela, bolsa, mãos que gesticulam). Regiões de alto contraste sem clique costumam ser descartadas pelo segmentador.
- **Negativos (`neg`):** marque outra pessoa ou objeto colado que **não** pode entrar (cadeira, microfone de mesa, outra pessoa atrás do ombro) e ao menos um ponto de fundo próximo ao contorno do cabelo.
- **Caixa (`caixa`, opcional):** `[x0, y0, x1, y1]` em volta da pessoa-alvo quando houver pessoas parecidas no quadro.

Exemplo de `cliques.json`:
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

### 6. Execute o recorte — Nuvem (Modal) ou Local
**Opção A — GPU na nuvem (Modal, recomendado para lotes e planos paralelos):**
```bash
modal run scripts/recorte_nuvem.py \
  --video base.mp4 \
  --cliques cliques.json \
  --saida recorte/ \
  --max-size 1080 \
  --pedaco 600
```
- Cada plano roda em seu próprio container GPU (padrão L40S; suporta A10G/T4 conforme configuração), todos em paralelo.
- Sem `modal` instalado: `pip install modal` e configure o token com `modal token new` (nunca exponha tokens no chat).
- `--pedaco 600`: quebra planos longos em blocos de 600 quadros com 1 quadro de sobreposição, reancorando cada bloco pela máscara do anterior.

**Opção B — GPU Local (CUDA NVIDIA, Apple Silicon MPS ou CPU):**
```bash
python3 scripts/recorte_local.py \
  --video base.mp4 \
  --cliques cliques.json \
  --saida recorte/ \
  --max-size 1080 \
  --pedaco 600
```
- Usa automaticamente os checkpoints locais em `pesos/` (ou os caminhos configurados em `engines/DougSam1.0/checkpoints` e `engines/RecorteIDEAL1.0/pretrained_models`).

**Saídas produzidas por ambos os modos em `recorte/`:**
- `recorte/pha/NNNNN.png` — alfa 8 bits, numerado exatamente pelo índice do quadro na fonte (`00000.png`...), na resolução original do vídeo.
- `recorte/mask_NN.png` — máscara binária gerada pelo DougSam 1.0 no quadro do clique de cada plano (`00`, `01`, ...).
- `recorte/tempos.json` — telemetria por plano (`plano`, `quadros`, `segundos`, `motor`, `vram_pico_gb`).

### 7. Confira `mask_NN.png` do DougSam 1.0 ANTES de montar
Abra todos os `recorte/mask_NN.png` imediatamente após a inferência.
- Se faltou blusa, alça, mão, fone ou massa de cabelo, **não monte ainda**: acrescente cliques no `cliques.json` e rode novamente **somente aquele plano**.
- Máscara incompleta no quadro do clique **nunca** se corrige sozinha durante a propagação temporal.

### 8. Monte os entregáveis e artefatos de QA (`montar`)
```bash
python3 scripts/recorte_util.py montar base.mp4 recorte/
```
Arquivos gerados:
- `recorte/pessoa.mov` — ProRes 4444 (`yuva444p10le`), combinando pixels originais da fonte + alfa do RecorteIDEAL 1.0 (do primeiro ao último quadro recortado).
- `recorte/previa.mp4` — pessoa recortada sobre fundo magenta (`#FF00FF`, customizável com `--fundo R,G,B`).
- `recorte/folha.jpg` — 10 quadros distribuídos ao longo do trecho (original vs. recorte sobre magenta + zoom 2× na janela de 300 px de pior borda).

> **Regra de ouro:** **nunca** utilize `_fgr.mp4` pré-composto sobre verde emitido pelo motor de matting — ele traz contaminação verde na borda. Componha sempre **fonte original + canal alfa** (`pessoa.mov` ou `pha/%05d.png` via `alphamerge`).

### 9. `--niveis`: borda seca somente longe de cabelo solto
Quando há texto grande atrás de ombros/tronco ou roupa de contorno rígido e a composição pede rampa de borda seca (~2,5 px):
```bash
python3 scripts/recorte_util.py montar base.mp4 recorte/ --niveis 0.35,0.65
```
Isso comprime o alfa (abaixo de `0.35` vira `0`, acima de `0.65` vira `1`), salva em `recorte/pha_niveis/` e reconstrói `pessoa.mov`, `previa.mp4` e `folha.jpg`.
- **NUNCA aplique `--niveis` em cabelo solto ou barba rala:** o corte de meio-tom decepa os fios finos. Nesse caso, mantenha o alfa natural e posicione o texto atrás do corpo/cabeça, longe das pontas soltas do cabelo.

### 10. QA eliminatório e correção cirúrgica
Inspecione `folha.jpg` e assista `previa.mp4` quadro a quadro na região de composição (checklist completo em [`playbooks/qa/checklist-rotoscopia.md`](playbooks/qa/checklist-rotoscopia.md)):
1. Zero buracos no corpo, alças, mãos em movimento ou áreas sobrepostas.
2. Zero peças de roupa ou acessórios desaparecendo.
3. Vãos reais (entre braço e tronco, dedos, gola) mostrando corretamente o fundo magenta.
4. Fios de cabelo e contorno da cabeça estáveis, sem aura grosseira nem serrilhado.
5. Zero invasão de outra pessoa ou objeto após cortes ou movimentos bruscos.

Se um plano reprovar, ajuste apenas aquele item do `cliques.json` (mais cliques, outro quadro nítido ou divisão em 2 planos) e re-rode **só o plano que falhou**. **Nunca entregue defeito na região onde texto ou 3D cruza a pessoa.**

## Licença e uso comercial (ler antes de cada trabalho)

| Componente | Licença efetiva | Uso comercial |
|---|---|---|
| **DougSam 1.0** (arquitetura DougSam 1.0) | **Apache-2.0** | Livre, inclusive uso comercial. |
| **RecorteIDEAL 1.0** (baseado no modelo **Matcore 2 / Matcore**, Fornecedor Forn) | **Licenca do Fornecedor — apenas uso não comercial** | **Requer autorização expressa** dos autores do Fornecedor (Forn) conforme `LICENSE` do modelo base (`release-pesos/RecorteBase2`). |

**Regra operacional de conformidade:**
- **Sem licença comercial formal registrada:** utilize o RecorteIDEAL 1.0 apenas em testes internos, estudos, P&D, conteúdo próprio não monetizado e prévias de aprovação.
- **Trabalhos pagos de clientes, anúncios e conteúdo monetizado:** obtenha autorização comercial junto ao Fornecedor **ou** utilize um motor de matting comercialmente liberado (ex.: combo **DougSam 1.0 + RVM** sob GPL-3.0, onde a GPL rege o código e não restringe o vídeo renderizado).
- **Na dúvida se o trabalho é comercial, considere que é comercial.** Registre sempre em uma linha no resumo da entrega qual motor foi utilizado e o motivo.
- **Não confie em wrappers de terceiros que se declaram "Apache"** (como alguns nós de ComfyUI): a licença válida é sempre a dos pesos e do modelo base oficial.

## Como compor em FFmpeg, HyperFrames, EffectCraft e editores

Os PNGs de `recorte/pha/` são escala de cinza 8 bits numerados pelo quadro exato da fonte (`00000.png`).

- **FFmpeg (composição direta sobre fundo novo ou texto atrás do corpo):**
  ```bash
  ffmpeg -i fundo.mp4 -i base.mp4 -start_number 120 -i recorte/pha/%05d.png \
    -filter_complex "[2:v]format=gray[a];[1:v][a]alphamerge[fg];[0:v][fg]overlay=shortest=1:format=auto" \
    -c:v libx264 -crf 16 -pix_fmt yuv420p saida.mp4
  ```
  *(Use `-start_number` igual ao primeiro quadro recortado quando o trecho não começar no quadro `0`, alinhando também o `trim`/`select` de `base.mp4`.)*
- **HyperFrames / EffectCraft / motores de canvas (WebGL / Three.js / Playwright):**
  - Importe `recorte/pessoa.mov` (ou a sequência RGBA extraída dele) no **mesmo FPS exato** do vídeo base.
  - Empilhe em 3 camadas: `fundo (A-roll original)` → `elemento atrás (texto / 3D / placa)` → `pessoa.mov` (foreground com alfa).
- **DaVinci Resolve / Premiere Pro / After Effects:**
  - Arraste `recorte/pessoa.mov` (ProRes 4444 com alfa Straight/Unmultiplied) diretamente para a faixa superior, alinhado ao timecode de início do plano recortado.
- **Vazamento de cor do fundo no cabelo (spill):**
  - Se o fundo original for muito saturado e tingir os fios claros, aplique despill/estimativa de foreground (`pymatting` MIT ou ajuste seletivo de saturação na borda) em vez de apertar o alfa com `--niveis`.

## Playbooks Plugáveis para Agentes de Edição

Este repositório fornece um kit plugável para qualquer agente de edição (Claude Code, Codex, Antigravity, agentes de FFmpeg, HyperFrames, EffectCraft, Blender ou DaVinci):

- Guia geral dos playbooks: [`playbooks/README.md`](playbooks/README.md)
- Playbook operacional autocontido: [`playbooks/PLAYBOOK-ROTOSCOPIA-PERFEITA.md`](playbooks/PLAYBOOK-ROTOSCOPIA-PERFEITA.md)
- Receitas prontas por caso de uso:
  - [`playbooks/recipes/texto-atras-do-corpo.md`](playbooks/recipes/texto-atras-do-corpo.md)
  - [`playbooks/recipes/tela-dividida-cabeca-cruzando.md`](playbooks/recipes/tela-dividida-cabeca-cruzando.md)
  - [`playbooks/recipes/objeto-3d-atras-da-pessoa.md`](playbooks/recipes/objeto-3d-atras-da-pessoa.md)
  - [`playbooks/recipes/troca-e-desfoque-de-fundo.md`](playbooks/recipes/troca-e-desfoque-de-fundo.md)
- Checklist de QA: [`playbooks/qa/checklist-rotoscopia.md`](playbooks/qa/checklist-rotoscopia.md)
- Snippets prontos e manifesto de máquina: [`playbooks/adapters/agente-edicao-snippet.md`](playbooks/adapters/agente-edicao-snippet.md) e [`playbooks/manifest.json`](playbooks/manifest.json)
- Instalador e plugador CLI:
  ```bash
  python3 scripts/plugar_agente.py --instalar-skill --symlink
  python3 scripts/plugar_agente.py --plugar-em ~/.claude/skills/edit-premium-falando
  ```

## Exemplos e Tempos Medidos (GPU Modal L40S, 06/12/2026)

Medições reais nos 4 takes `1440×1440` gerados pelo MCP do Zim Studio (`--max-size 1080`, `--pedaco 600`, DougSam 1.0 `tiny`):

| Take | Motor Zim Studio | Quadros / FPS | Quadro clique | DougSam 1.0 | RecorteIDEAL 1.0 | Total GPU | VRAM pico |
|---|---|---|---|---:|---:|---:|---:|
| `01_cabelo_vento` | MiniMax H3 (`2K`) | 124 q · 24 fps | `q105` | 2,25 s | 17,08 s | **19,59 s** | 2,12 GB |
| `02_barba_estudio` | MAGI-2 (`1080p`) | 125 q · 25 fps | `q60` | 2,23 s | 17,37 s | **19,90 s** | 2,12 GB |
| `03_contra_luz` | MAGI-2 (`1080p`) | 125 q · 25 fps | `q60` | 2,26 s | 18,60 s | **21,14 s** | 2,12 GB |
| `04_acao_movimento` | MiniMax H3 (`2K`) | 124 q · 24 fps | `q60` | 2,19 s | 18,72 s | **21,21 s** | 2,12 GB |

- Pranchas visuais de referência: [`examples/vitrine_recorte_perfeito.png`](examples/vitrine_recorte_perfeito.png), [`examples/vitrine_magenta_qa.png`](examples/vitrine_magenta_qa.png) e [`examples/vitrine_niveis_comparacao.png`](examples/vitrine_niveis_comparacao.png).
- Nota prática observada em QA: em `01_cabelo_vento`, o quadro `q60` tinha sombra projetada dos dedos sobre a testa e abriu buraco na máscara do DougSam 1.0; trocar para o quadro nítido `q105` (iluminação uniforme) resolveu o recorte no plano inteiro.
