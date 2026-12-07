---
name: recorte-ideal
description: >-
  Fluxo RECORTE PERFEITO para rotoscopia de pessoas em vídeo sem fundo verde, com alfa real 8 bits de fios de cabelo,
  barba, mãos, roupas e motion blur. Combina DougSam 1.0 (máscara binária por cliques em 1 quadro nítido em ~2 s) e
  RecorteIDEAL 1.0 (propagação bidirecional de matting com memória temporal em pedaços de vídeo longo), rodando na GPU
  em nuvem (Modal L40S/A10G/T4) ou localmente (CUDA, Apple Silicon MPS ou CPU). Cobre preparação de planos, grade de
  coordenadas, cliques.json, montagem via recorte_util.py (pessoa.mov ProRes 4444, previa.mp4 sobre magenta, folha.jpg
  com zoom 2x na pior borda), anti-halo --cor-frente para cabelo fino/contraluz, auditoria real com
  `recorte_util.py qa` (qa_report.json + painel qa_erros.jpg com cliques, quadros críticos e teste em 4 fundos),
  sub-planos para viradas fortes de pose, controle de borda seca com --niveis, licença comercial vs não comercial, QA eliminatório
  e composição em FFmpeg, HyperFrames, EffectCraft e editores. Use sempre que um vídeo precisar de pessoa recortada:
  texto atrás do corpo, cabeça atravessando tela dividida, objeto 3D atrás da pessoa, troca ou desfoque de fundo,
  palco escuro ou qualquer matte de pessoa em vídeo real.
---

# recorte-ideal — Fluxo RECORTE PERFEITO

Padrão de rotoscopia de pessoas em vídeo filmado **sem fundo verde**. Substitui segmentadores binários puros (borda serrilhada em degrau) e soluções quadro a quadro (flicker e perda de detalhe fino), entregando alfa contínuo 8 bits com fios de cabelo, barba e desfoque de movimento reais.

## Fluxo RECORTE PERFEITO (Visão Geral)

O fluxo opera em **quatro estágios enxutos e determinísticos**:

```text
[Bruto limpo]
   │
   ├─ 1. recorte_util.py planos + grade ──► cliques.json (1 item por plano de câmera)
   │
   ├─ 2. GPU (Modal ou Local):
   │     ├─ DougSam 1.0      : cliques no quadro nítido ──► máscara binária (~2 s) + mask_NN.png
   │     └─ RecorteIDEAL 1.0 : propagação bidirecional (◄── quadro ──►) em pedaços ──► pha/NNNNN.png
   │
   ├─ 3. recorte_util.py montar [--cor-frente] ─► pessoa.mov (ProRes 4444) + previa.mp4 (magenta) + folha.jpg
   │
   └─ 4. recorte_util.py qa [--cor-frente] ─────► qa_report.json (PASS/WARN/FAIL) + qa_erros.jpg (cliques, críticos, 4 fundos)
```

1. **DougSam 1.0**: recebe cliques positivos/negativos (e caixa opcional) em **um único quadro nítido** de cada plano e gera a máscara inicial da pessoa em ~2 segundos. Ele não propaga o vídeo — garante apenas a seleção exata de quem entra e quem fica de fora.
2. **RecorteIDEAL 1.0**: recebe essa máscara e propaga um **alfa de matting 8 bits** para a frente (até `fim`) e para trás (até `inicio`) a partir do quadro do clique. Em planos longos, divide automaticamente em pedaços (`--pedaco 600`), reancorando cada pedaço pela máscara do último quadro do anterior para nunca estourar VRAM. Preserva meio-tom real nos fios de cabelo, barba, dedos em movimento e bordas suaves.
3. **`recorte_util.py montar`**: combina os pixels originais da **fonte** com o alfa do RecorteIDEAL 1.0 para gerar:
   - `pessoa.mov` — ProRes 4444 (`yuva444p10le`), sem recomprimir a borda contra cor falsa;
   - `previa.mp4` — pessoa composta sobre fundo magenta (`#FF00FF`) para inspeção imediata de vazamentos e buracos;
   - `folha.jpg` — grade de QA com 10 quadros amostrados + zoom 2× na janela de 300 px com maior concentração de meio-tom (a pior borda de cada quadro);
   - com `--cor-frente`, todas as saídas usam a cor limpa de frente `F` (anti-halo) na faixa semitransparente.
4. **`recorte_util.py qa`**: audita máscaras e alfa e gera `qa_report.json` (veredito `PASS`/`WARN`/`FAIL`) + `qa_erros.jpg` (cliques sobre as máscaras, quadros críticos, pior borda em 4 fundos).

## Quem faz o quê

| Componente | Papel no RECORTE PERFEITO | Onde roda |
|---|---|---|
| **FFmpeg** (`scripts/recorte_util.py`) | Detecta cortes de câmera (`planos`), desenha grade de pixels (`grade`), aplica `--niveis` opcionais e o anti-halo `--cor-frente`, monta `pessoa.mov` (ProRes 4444), `previa.mp4` (magenta) e `folha.jpg`, e audita com `qa` (`qa_report.json` + `qa_erros.jpg`). | Máquina local (CPU leve; montagem longa em 4K pode ir para nuvem). |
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

### 3. Escolha um quadro nítido por plano (e sub-planos em viradas fortes)
**Sub-planos:** se dentro de um mesmo plano de câmera a pose, a silhueta ou a luz mudam muito (mão sobe ao cabelo, rosto vira de frente para perfil contraluz, mecha enorme voando), divida o plano em sub-planos contíguos alinhados aos saltos de movimento — cada um com seu quadro nítido e seus cliques. Ache os saltos com uma folha de miniaturas a cada ~8 quadros ou pela diferença média entre quadros vizinhos. Ex.: `01_cabelo_vento` → `0..47 (q28)`, `48..75 (q64)`, `76..123 (q100)`; `03_contra_luz` → `0..46 (q25)`, `47..72 (q60)`, `73..124 (q100)`.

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
- **Overrides por plano (opcionais):** `erode`, `dilate`, `warmup`, `dougsam_modelo`, `max_size` — caem nos valores globais da CLI quando ausentes. Cabelo fino/contraluz geral: `"erode": 4, "dilate": 16`; quando houver **arcos finos sobre bolsos pequenos de céu** no topo da cabeça/coroa, prefira `"erode": 3, "dilate": 5` nesse sub-plano para a dilatação não fechar pontes sólidas (`α = 255`) sobre o céu.
- **Cabelo solto voando:** marque positivos **dentro** das mechas (no próprio fio, não no céu ao lado — confira a cor do pixel) e **nunca** ponha negativo perto de fios abertos no contorno externo; um negativo a 20 px de uma mecha amputa a mecha no plano inteiro. **Exceção cirúrgica — bolsos de céu fechados sob arcos de cabelo no topo da cabeça (contraluz):** se fios em arco fecharem janelas de céu claro (25–35 px) sobre a coroa, `dilate: 16` e falta de negativo lá dentro deixam pixels estourados presos na silhueta — marque cliques `neg` **diretamente dentro dos bolsos de céu** sob os arcos, `pos` nos fios arqueados acima deles e use `"erode": 3, "dilate": 5` nesse sub-plano (conferindo primeiro com `--so-mascara` + `qa` Seção A e Seção C sobre preto). Confira também se nenhum negativo caiu na roupa.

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
- **Cabelo fino / contraluz / pose que muda:** `--dougsam-modelo large --max-size -1` (resolução nativa; L40S 48 GB sobra — pico medido 5,8 GB em 1440×1440).
- `--so-mascara`: roda só o DougSam 1.0 (segundos) e grava `mask_NN.png` para conferir os cliques com `qa` antes do matting. `--so-planos 1,2`: re-roda só esses planos e preserva o resto.
- O DougSam 1.0 roda em float32 limpo com refinamento em 2 passos (multimáscara → melhor IoU → 2ª passada com `mask_input`).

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
- `recorte/tempos.json` — telemetria por plano (`plano`, `quadro_clique`, `segundos_*`, `vram_pico_gb`, `dougsam_modelo`, `dougsam_iou`, `erode`, `dilate`, `warmup`, `max_size`).

### 7. Confira `mask_NN.png` do DougSam 1.0 ANTES de montar
Abra todos os `recorte/mask_NN.png` imediatamente após a inferência — o jeito mais rápido é o painel do `qa` (Seção A: máscara em ciano + cliques `pos`/`neg` desenhados):
```bash
python3 scripts/recorte_util.py qa base.mp4 recorte/ --cliques cliques.json
```
- Se faltou blusa, alça, mão, fone ou massa de cabelo, **não monte ainda**: acrescente cliques no `cliques.json` e rode novamente **somente aquele plano**.
- Máscara incompleta no quadro do clique **nunca** se corrige sozinha durante a propagação temporal.

### 8. Monte os entregáveis e artefatos de QA (`montar`)
```bash
python3 scripts/recorte_util.py montar base.mp4 recorte/ --verde
# cabelo fino / contraluz / fundo contrastante (céu, prédios): anti-halo
python3 scripts/recorte_util.py montar base.mp4 recorte/ --verde --cor-frente
```
- **`--cor-frente`:** o alfa não muda; a cor na faixa semitransparente (`0 < α < 0.95`) vira a cor limpa de frente `F`, puxada dos pixels opacos vizinhos (`α ≥ 0.92`) por blur gaussiano normalizado em cascata (4 → 12 → 28 px); fios isolados longe do corpo usam a desmistura `I = αF + (1−α)B`. `α ≥ 0.95` fica intacto. Vale para `pessoa.mov`, prévias, `folha.jpg` e `vitrine`. Remove halo branco de céu e halo marrom de prédios **sem** cortar fios (o oposto de `--niveis`).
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
Rode o QA real e leia o painel inteiro:
```bash
python3 scripts/recorte_util.py qa base.mp4 recorte/ --cliques cliques.json --cor-frente
```
- `qa_report.json`: buracos das máscaras, cliques fora/dentro da máscara, quadros faltando, buracos no alfa sólido (**erro** = os vizinhos cobrem e o vídeo está parado; **em movimento**; **vão persistente** = fundo real), salto `1−IoU` (`mean_diff`/`max_diff`/quadro), salto **não explicado** pelo movimento do vídeo, meio-tom e `status` `PASS`/`WARN`/`FAIL` com `alertas` (código de saída 2 em `FAIL`).
- `qa_erros.jpg`: **A** cliques + máscaras; **B** 4 quadros críticos (original | magenta | alfa); **C** pior borda com zoom 2.5× em verde, magenta, preto e branco (halo claro aparece no preto, halo escuro no branco).
- `WARN` não é aprovação automática nem reprovação: leia cada alerta no painel. Buraco fechado que é fundo real entre braço e tronco é correto; emenda entre sub-planos com salto pequeno no pico do movimento é aceitável.

Depois inspecione `folha.jpg` e assista `previa.mp4` quadro a quadro na região de composição (checklist completo em [`playbooks/qa/checklist-rotoscopia.md`](playbooks/qa/checklist-rotoscopia.md)):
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

Medições reais nos 4 takes `1440×1440` gerados pelo MCP do Zim Studio. 01 e 03 (mulheres, cabelo fino) foram refeitos em 3 sub-planos com `--dougsam-modelo large --max-size -1`, `"erode": 4, "dilate": 16` e `--cor-frente`; 02 e 04 foram aprovados e preservados (`tiny`, `--max-size 1080`). Tempos = soma dos sub-planos (rodam em paralelo; a coluna "parede" é o plano mais lento).

| Take | Motor Zim Studio | Quadros / FPS | Planos (clique) | DougSam 1.0 | RecorteIDEAL 1.0 | Total (soma) | Parede | VRAM pico | QA |
|---|---|---|---|---:|---:|---:|---:|---:|:---:|
| `01_cabelo_vento` | MiniMax H3 (`2K`) | 124 q · 24 fps | `0..47 (q28)` · `48..75 (q64)` · `76..123 (q100)` | 10,28 s | 26,34 s | **37,52 s** | 14,58 s | 5,8 GB | WARN* |
| `02_barba_estudio` | MAGI-2 (`1080p`) | 125 q · 25 fps | `0..124 (q60)` | 2,23 s | 17,37 s | **19,90 s** | 19,90 s | 2,12 GB | PASS |
| `03_contra_luz` | MAGI-2 (`1080p`) | 125 q · 25 fps | `0..46 (q25)` · `47..72 (q60)` · `73..124 (q100)` | 12,31 s | 30,12 s | **43,31 s** | 15,28 s | 5,8 GB | WARN* |
| `04_acao_movimento` | MiniMax H3 (`2K`) | 124 q · 24 fps | `0..123 (q60)` | 2,19 s | 18,72 s | **21,21 s** | 21,21 s | 2,12 GB | PASS |

\* Alertas revisados no painel e aceitos: vãos reais de fundo nas máscaras (pescoço/cachos/braço em 01, interior do arco de cabelo em 03), emenda de sub-plano em `01·q48` (0,015 no pico do gesto) e cliques em fios de 3–8 px não incluídos pelo DougSam.

- Pranchas visuais de referência: [`examples/vitrine_recorte_perfeito.png`](examples/vitrine_recorte_perfeito.png), [`examples/vitrine_magenta_qa.png`](examples/vitrine_magenta_qa.png) e [`examples/vitrine_niveis_comparacao.png`](examples/vitrine_niveis_comparacao.png); painéis `qa_erros.jpg` e `qa_report.json` dos 4 takes em [`examples/showcase/`](examples/showcase/).
- Lição de `01_cabelo_vento`: um único clique em `q105` (mão no cabelo) com `tiny`/1080 propagado pelo take todo perdeu os cachos abertos de `q10..q55` e serrilhou o vão pescoço/braço; 3 sub-planos alinhados ao gesto (pico em `q52`) + `large` nativo resolveram.
- Lição de `03_contra_luz`: um negativo em `[1200, 220]` amputou o arco de cabelo voando em `q55..q65` (e outro negativo caiu na blusa), enquanto no sub-plano `0..46 (q25)` a dilatação padrão de `16` fechou dois bolsos de céu claro sob os arcos do topo da cabeça/coroa. No sub-plano `0..46 (q25)`, cliques `neg` dentro dos bolsos de céu + `pos` nos fios arqueados acima + `"erode": 3, "dilate": 5` abriram a coroa limpa sem apagar os fios; no `47..72`, positivos encaixados nos fios mantiveram o arco voando inteiro.
