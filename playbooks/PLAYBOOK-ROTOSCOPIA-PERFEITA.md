# PLAYBOOK — ROTOSCOPIA PERFEITA (`recorte-ideal`)

Manual operacional autocontido para agentes de edição executarem rotoscopia de pessoas em vídeo real com o fluxo **RECORTE PERFEITO** (**DougSam 1.0 + RecorteIDEAL 1.0 + `recorte_util.py`**).

---

## 1. Árvore de Decisão (rode ANTES de chamar qualquer motor)

```text
O vídeo/asset precisa separar sujeito do fundo?
│
├─ É imagem estática, foto, sticker ou asset 3D/IA parado?
│  ├─ Sobre fundo verde (#00B140) ──► Use recorte_verde.py / chroma estático.
│  └─ Fundo livre ──────────────────► Use BiRefNet (recorte de imagem parada).
│
├─ É vídeo gravado sobre FUNDO VERDE REAL e bem iluminado?
│  └─ SIM ──► Use FFmpeg chromakey + despill (determinístico, instantâneo, grátis).
│
└─ É PESSOA EM VÍDEO REAL sem fundo verde?
   ├─ Verifique licença comercial:
   │  ├─ Teste interno, estudo, conteúdo próprio não monetizado, prévia,
   │  │  ou autorização Fornecedor registrada ──► USE RECORTE PERFEITO (DougSam 1.0 + RecorteIDEAL 1.0).
   │  └─ Job comercial pago / anúncio sem licença Fornecedor ──► Use motor comercial (DougSam 1.0 + RVM)
   │     e registre em 1 linha o motor escolhido e o motivo.
   │
   └─ Escolha a receita de composição:
      ├─ Texto / palavra-tese atrás do corpo ────► recipes/texto-atras-do-corpo.md
      ├─ Cabeça cruzando linha da tela dividida ─► recipes/tela-dividida-cabeca-cruzando.md
      ├─ Objeto 3D passando atrás da pessoa ─────► recipes/objeto-3d-atras-da-pessoa.md
      └─ Troca de fundo / desfoque / palco escuro ► recipes/troca-e-desfoque-de-fundo.md
```

---

## 2. Contrato Estrito de Entrada e Saída

### Entrada: `cliques.json`
Lista JSON com **exatamente um objeto por plano de câmera** (coordenadas em pixels reais do vídeo fonte, obtidas via `recorte_util.py grade`):

```json
[
  {
    "inicio": 120,
    "fim": 245,
    "quadro": 182,
    "pos": [[540, 420], [540, 780], [430, 560], [650, 560], [520, 1280]],
    "neg": [[140, 380], [920, 380]],
    "caixa": [260, 180, 840, 1880]
  }
]
```

| Campo | Tipo | Obrigatório | Significado |
|---|---|---|---|
| `inicio` | `int` | Sim | Primeiro quadro do plano a recortar (0-based, incluso). Inclua 3 quadros de folga antes do efeito. |
| `fim` | `int` | Sim | Último quadro do plano a recortar (0-based, incluso). Inclua 3 quadros de folga depois do efeito. |
| `quadro` | `int` | Sim | Quadro **nítido** dentro de `[inicio, fim]` onde os cliques foram marcados. O RecorteIDEAL 1.0 propaga dele para `fim` e dele para `inicio`. |
| `pos` | `[[x, y], ...]` | Sim | Pontos positivos sobre a pessoa: rosto, topo da cabeça, massas de cabelo, tronco, roupas, alças, acessórios e mãos. |
| `neg` | `[[x, y], ...]` | Não (recomendado) | Pontos negativos: outra pessoa/objeto próximo + fundo perto do contorno do cabelo. |
| `caixa` | `[x0, y0, x1, y1]` | Não | Bounding box opcional para isolar o sujeito quando há pessoas parecidas no quadro. |
| `erode`, `dilate` | `int` | Não | Override por plano da erosão/dilatação da máscara inicial (fallback nos valores da CLI). Cabelo fino/contraluz geral: `4` / `16`; sub-plano com bolsos de céu sob arcos de cabelo no topo da cabeça: `3` / `5`. |
| `warmup` | `int` | Não | Override por plano das iterações de warmup do RecorteIDEAL 1.0. |
| `dougsam_modelo` | `str` | Não | Override por plano do porte do DougSam 1.0 (`tiny`, `small`, `base_plus`, `large`). |
| `max_size` | `int` | Não | Override por plano do menor lado no matting (`-1` = resolução nativa). |

**Sub-planos:** quando a pose, a silhueta ou a luz viram forte **dentro do mesmo plano de câmera** (mão sobe ao cabelo, rosto vira de frente para perfil contraluz), divida o plano em itens contíguos alinhados aos saltos de movimento, cada um com seu quadro nítido e cliques. Ex.: `03_contra_luz` → `0..46 (q25)`, `47..72 (q60)`, `73..124 (q100)`.

### Saída em `<saida>/`

| Artefato | Produtor | Formato e contrato |
|---|---|---|
| `pha/NNNNN.png` | `recorte_nuvem.py` / `recorte_local.py` | PNG escala de cinza 8 bits (`0` = fundo, `255` = pessoa), resolução da fonte, índice `NNNNN` = número exato do quadro na fonte. |
| `mask_NN.png` | DougSam 1.0 | Máscara binária no quadro de clique do plano `NN` (`00`, `01`, ...). **Obrigatório conferir antes de montar.** |
| `tempos.json` | `recorte_nuvem.py` / `recorte_local.py` | Lista por plano: `plano`, `quadro_clique`, `quadros`, `segundos_dougsam`, `segundos_recorteideal`, `segundos_total`, `vram_pico_gb`, `dougsam_modelo`, `dougsam_precisao`, `dougsam_iou` (passos 1 e 2), `dougsam_area_px`, `max_size`, `warmup`, `erode`, `dilate`. |
| `pha_niveis/NNNNN.png` | `recorte_util.py montar --niveis` | Alfa com rampa comprimida (gerado somente quando `--niveis a,b` é passado). |
| `pessoa.mov` | `recorte_util.py montar` | ProRes 4444 (`prores_ks`, `yuva444p10le`, `apl0`), pixels originais da fonte (ou cor de frente `F` com `--cor-frente`, BT.709) + alfa, do menor ao maior quadro recortado. |
| `previa.mp4` | `recorte_util.py montar` | H.264 sobre fundo magenta (`#FF00FF`) para inspeção rápida de vazamentos e buracos. |
| `folha.jpg` | `recorte_util.py montar` | Prancha de 10 quadros (original vs. magenta + zoom 2× na janela de 300 px de maior meio-tom). |
| `qa_report.json` | `recorte_util.py qa` | Métricas por máscara e da sequência `pha/` + `status` (`PASS`/`WARN`/`FAIL`) e `alertas`. |
| `qa_erros.jpg` | `recorte_util.py qa` | Painel: **A** cliques sobre cada `mask_NN.png`; **B** 4 quadros críticos (original/magenta/alfa); **C** pior borda com zoom 2.5× em verde, magenta, preto e branco. |

---

## 3. Comandos Padrão do Fluxo

```bash
# 1. Detectar planos de câmera
python3 scripts/recorte_util.py planos base.mp4 cliques.json --limiar 0.35

# 2. Gerar grade de pixels para o quadro nítido escolhido
python3 scripts/recorte_util.py grade base.mp4 182 grade_p00.jpg

# 3A. Rodar na nuvem (Modal GPU — L40S/A10G/T4, paralelo por plano)
modal run scripts/recorte_nuvem.py --video base.mp4 --cliques cliques.json --saida recorte/ --max-size 1080 --pedaco 600
#     Cabelo fino / contraluz / pose que vira: sub-planos + DougSam large em resolução nativa
modal run scripts/recorte_nuvem.py --video base.mp4 --cliques cliques.json --saida recorte/ --dougsam-modelo large --max-size -1
#     Só conferir os cliques (DougSam, segundos): --so-mascara · re-rodar só planos: --so-planos 1,2

# 3B. Ou rodar localmente (CUDA / MPS / CPU)
python3 scripts/recorte_local.py --video base.mp4 --cliques cliques.json --saida recorte/ --max-size 1080 --pedaco 600

# 4. Conferir cliques e mask_NN.png antes de montar (painel qa_erros.jpg, Seção A)
python3 scripts/recorte_util.py qa base.mp4 recorte/ --cliques cliques.json

# 5. Montar pessoa.mov + previa.mp4 + folha.jpg
#    --cor-frente para cabelo fino/contraluz (anti-halo); --niveis 0.35,0.65 apenas se borda seca SEM cabelo solto
python3 scripts/recorte_util.py montar base.mp4 recorte/ --verde --cor-frente

# 6. QA real (saída 2 em FAIL): qa_report.json + qa_erros.jpg
python3 scripts/recorte_util.py qa base.mp4 recorte/ --cliques cliques.json --cor-frente
```

---

## 4. As 6 Regras Invioláveis

1. **Sempre partir do bruto sem legenda/grafismo queimado.**
   Qualquer texto, lower third ou grafismo sobre a pessoa gera buraco (se não clicado) ou objeto opaco colado no recorte (se clicado). Recorte sempre o bruto limpo ou o intermediário pré-lettering.
2. **Sempre cortar por plano de câmera (`planos`) e encurtar à janela necessária + 3 quadros de folga (R52).**
   Nunca passe um corte de câmera dentro do mesmo item de `cliques.json`, pois a memória temporal gruda na cena seguinte. Nunca desperdice GPU recortando o vídeo inteiro quando o efeito só dura 4 segundos.
3. **Sempre escolher quadro nítido com pessoa inteira; marcar roupas, alças, mãos e massas de cabelo como positivos e fundo/intrusos próximos como negativos.**
   Roupas de cor contrastante (alça, jaqueta, boné, microfone) sem clique positivo costumam desaparecer. Objetos colados (encosto de cadeira, segunda pessoa) sem clique negativo costumam invadir a máscara.
4. **Sempre conferir `mask_NN.png` antes da montagem final.**
   A propagação do RecorteIDEAL 1.0 é fiel à máscara inicial do DougSam 1.0: se `mask_NN.png` perdeu uma manga ou pegou a cadeira, o plano inteiro vai carregar esse defeito. Corrija os cliques e re-rode só aquele plano.
5. **Nunca usar `_fgr.mp4` composto sobre verde — sempre compor `fonte + alfa`.**
   Use sempre `pessoa.mov` (ProRes 4444 gerado por `recorte_util.py montar`) ou `base.mp4 + pha/%05d.png` via `alphamerge`. O `_fgr.mp4` de preview vem pré-composto sobre verde e injeta spill verde nas bordas.
6. **Nunca aplicar `--niveis` em cabelo solto.**
   `--niveis 0.35,0.65` é excelente para borda seca (ombros, roupa, texto atrás do tronco), mas decepa fios soltos e barba fina. Em cabelo solto, preserve o alfa contínuo e posicione textos atrás de áreas sólidas da cabeça/corpo.

---

## 5. Loop de Recuperação por Plano

Sempre que `mask_NN.png`, `folha.jpg` ou `previa.mp4` acusar defeito, aplique a correção cirúrgica e **re-rode apenas o plano afetado**:

| Sintoma observado | Causa raiz provável | Ação corretiva imediata |
|---|---|---|
| **Faltou roupa, alça, mão ou acessório** | Faltou clique positivo na região de contraste diferente. | Gere `grade.jpg` do quadro de clique, adicione 2–4 pontos em `pos` (ex.: alças, barra, punho, lapela) e re-rode só esse plano. |
| **Borda borrada, trêmula ou vazando fundo** | Quadro de clique escolhido tinha motion blur ou pose fechada. | Troque `"quadro"` para um quadro nítido e com pose aberta dentro de `[inicio, fim]`, refaça a grade e os cliques. |
| **Recorte grudou em outra pessoa ou cena após corte** | Um corte de câmera ficou dentro do intervalo `[inicio, fim]`. | Divida o item em 2 planos separados no `cliques.json` (respeitando o quadro exato do corte) e rode novamente. |
| **Objeto colado (cadeira, microfone, pessoa atrás) entrou na máscara** | Ausência de clique negativo ou caixa delimitadora. | Adicione pontos em `neg` diretamente sobre o intruso (e, se houver outra pessoa parecida, adicione `"caixa": [x0,y0,x1,y1]`). |
| **Cabelo vazando cor do fundo (halo de céu claro ou prédio marrom)** | Fios semitransparentes carregam a cor do fundo original. | **Não** use `--niveis`. Mantenha o alfa natural e monte com `--cor-frente`; confira na Seção C do `qa_erros.jpg` (halo claro aparece no preto, escuro no branco). |
| **Mecha solta amputada (ex.: arco de cabelo voando)** | Negativo perto da mecha ou nenhum positivo nela; um único clique propagado por uma virada de pose. | Tire negativos de perto da mecha, ponha positivos **no próprio fio** (confira a cor do pixel), divida em sub-planos na virada e use `--dougsam-modelo large --max-size -1` com `"erode": 4, "dilate": 16`. |
| **Vão pescoço/braço serrilhado ou cachos abertos sem definição** | Clique único longe do trecho, `tiny`/1080 reduzindo os cachos. | Sub-plano com quadro nítido no trecho + `large` nativo; o vão real de fundo deve aparecer como "vão persistente" no `qa_report.json`. |
| **Bolsos de céu claro presos sob arcos de cabelo no topo da cabeça (contraluz)** | `dilate: 16` fecha pontes sobre janelas de 25–35 px ou falta clique `neg` dentro dos bolsos. | Marque `neg` diretamente dentro dos bolsos de céu, `pos` nos fios arqueados acima deles e reduza o sub-plano para `"erode": 3, "dilate": 5`; confira primeiro com `--so-mascara` e `qa` (Seção A e Seção C no fundo preto). |
| **Plano muito longo falhou por memória (OOM)** | Intervalo maior que ~60 s em 1080p sem fatiamento suficiente. | Reduza `--pedaco` (ex.: de `600` para `300`) ou encurte o intervalo aplicando a regra R52. |
| **Buraco branco/retangular no meio do tronco** | Vídeo de entrada tinha legenda ou grafismo queimado. | Troque a entrada pelo bruto limpo sem grafismos e re-execute o recorte. |

---

## 6. Portão de Aprovação (QA Obrigatório)

Antes de passar `pessoa.mov` ou `pha/` para a renderização final, rode `recorte_util.py qa`, leia `qa_report.json` e o painel `qa_erros.jpg` inteiro, e execute todos os 5 critérios eliminatórios em [`qa/checklist-rotoscopia.md`](qa/checklist-rotoscopia.md). `FAIL` bloqueia; `WARN` exige ler e justificar cada alerta no painel. Nenhum plano avança com defeito visível na zona onde texto, split-screen ou objeto 3D cruza a pessoa.
