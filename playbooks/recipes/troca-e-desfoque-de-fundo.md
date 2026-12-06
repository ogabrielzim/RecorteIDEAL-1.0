# Receita — Troca de Fundo, Desfoque (Bokeh) e Palco Escuro

Receita para substituir o cenário completo, aplicar desfoque cinematográfico (bokeh artificial) ou escurecer seletivamente o fundo ("palco escuro" para destaque), **preservando integralmente o meio-tom de cabelo, barba e movimento**.

## Quando aplicar

- Troca de fundo real por placa limpa/relit (ex.: luz do quarto trocada por cenário azul escuro ou estúdio virtual).
- Desfoque seletivo de fundo (`gblur` / `boxblur`) para separar o apresentador de um ambiente carregado.
- Palco escuro / vinheta dramática atrás da pessoa durante uma virada narrativa ou clímax.

## Regra crítica: NUNCA use `--niveis` nesta receita

Em troca ou desfoque de fundo, **toda a silhueta da pessoa** (incluindo fios soltos, barba rala, pelos de roupa e motion blur das mãos) fica exposta contra o novo fundo o tempo inteiro.
- **Sempre** monte com o alfa contínuo original (`recorte/pha/NNNNN.png`), **sem `--niveis`**.
- Se o fundo novo tiver luminância muito diferente do original (ex.: parede clara → palco escuro), foque em **tratamento de cor na borda (despill / foreground estimation)** em vez de endurecer o alfa.

## Passo a passo

```bash
# 1. Dividir por planos de câmera (NUNCA misturar dois planos no mesmo item)
python3 scripts/recorte_util.py planos base.mp4 cliques.json --limiar 0.35

# 2. Escolher quadro nítido e gerar grade
python3 scripts/recorte_util.py grade base.mp4 QUADRO grade_fundo.jpg

# 3. Marcar cliques generosos no cliques.json:
#    - pos: rosto, topo, cada massa de cabelo (esq/dir/pontas), barba, tronco, roupas, alças, mãos
#    - neg: fundo próximo ao contorno do cabelo (acima, esquerda, direita) e móveis/cadeira

# 4. Rodar inferência (Modal ou Local)
modal run scripts/recorte_nuvem.py --video base.mp4 --cliques cliques.json --saida recorte/ --pedaco 600

# 5. Conferir recorte/mask_NN.png antes de montar
# 6. Montar SEM --niveis
python3 scripts/recorte_util.py montar base.mp4 recorte/
```

## Receitas FFmpeg prontas

### A) Troca de fundo completa (`novo_fundo.mp4` ou imagem estática)
```bash
ffmpeg -y \
  -i novo_fundo.mp4 \
  -i base.mp4 \
  -start_number 0 -framerate 24 -i recorte/pha/%05d.png \
  -filter_complex "
    [2:v]format=gray[a];
    [1:v][a]alphamerge[fg];
    [0:v][fg]overlay=0:0:shortest=1:format=auto,format=yuv420p[out]
  " \
  -map "[out]" -map 1:a? -c:v libx264 -crf 16 -c:a copy saida_novo_fundo.mp4
```

### B) Desfoque cinematográfico de fundo (bokeh sintético)
```bash
ffmpeg -y \
  -i base.mp4 \
  -start_number 0 -framerate 24 -i recorte/pha/%05d.png \
  -filter_complex "
    [0:v]split=2[bg_src][fg_src];
    [bg_src]gblur=sigma=14[bg_blur];
    [1:v]format=gray[a];
    [fg_src][a]alphamerge[fg];
    [bg_blur][fg]overlay=0:0:shortest=1:format=auto,format=yuv420p[out]
  " \
  -map "[out]" -map 0:a? -c:v libx264 -crf 16 -c:a copy saida_fundo_desfocado.mp4
```

### C) Palco escuro (escurecer e dessaturar só o fundo mantendo a pessoa acesa)
```bash
ffmpeg -y \
  -i base.mp4 \
  -start_number 0 -framerate 24 -i recorte/pha/%05d.png \
  -filter_complex "
    [0:v]split=2[bg_src][fg_src];
    [bg_src]eq=brightness=-0.22:contrast=1.15:saturation=0.35,gblur=sigma=4[bg_dark];
    [1:v]format=gray[a];
    [fg_src][a]alphamerge[fg];
    [bg_dark][fg]overlay=0:0:shortest=1:format=auto,format=yuv420p[out]
  " \
  -map "[out]" -map 0:a? -c:v libx264 -crf 16 -c:a copy saida_palco_escuro.mp4
```

> *(Quando o trecho recortado não começar no quadro `0`, ajuste `-start_number` e aplique `select='between(n\,INICIO\,FIM)',setpts=N/FRAME_RATE/TB` nas entradas de vídeo.)*

## Boas práticas de realismo

- **Luz coerente (light wrap):** em troca de fundo drástica, um leve *light wrap* (2–4% de mistura da luz do fundo novo nas extremidades do contorno) elimina o aspecto de "recorte colado".
- **Spill de fundo claro em palco escuro:** se o fundo original era branco/bege claro e os fios claros ficarem com aura branca sobre o fundo preto, use estimativa de foreground (`pymatting`) ou escureça levemente a borda do alfa (evitando comer os fios).
- **Vãos internos:** confira sempre o vão entre braço e tronco, entre dedos e sob o queixo na `folha.jpg` — o fundo novo precisa aparecer limpo nesses espaços.
