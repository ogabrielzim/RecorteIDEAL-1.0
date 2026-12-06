# Receita — Tela Dividida com Cabeça ou Ombros Cruzando a Emenda

Receita para composições de tela dividida (split-screen horizontal ou vertical) onde a cabeça, cabelos ou ombros da pessoa **rompem a linha divisória** para dar sensação de profundidade e 3D natural.

## Quando aplicar

- Split-screen vertical 9:16 (B-roll ou gráfico no topo, apresentador embaixo com a cabeça invadindo o painel superior).
- Split-screen lateral (comparação, UI ou tela de app de um lado, pessoa do outro cruzando a divisória).
- Cartões/molduras flutuantes passando parcialmente atrás da cabeça do falante.

## Estratégia de recorte

1. **Mantenha o alfa natural (NÃO use `--niveis` se o cabelo cruzar a emenda):**
   - A linha da tela dividida costuma cruzar exatamente o topo da cabeça, orelhas e fios de cabelo.
   - Qualquer corte de meio-tom (`--niveis`) cria um degrau duro muito visível sobre o painel vizinho.
2. **Cliques focados na zona de cruzamento:**
   - Marque `pos` no topo da cabeça, em todas as massas de cabelo superiores, orelhas, ombros e braços que possam subir acima da linha divisória.
   - Marque `neg` no fundo **logo acima da cabeça** e nas laterais do pescoço/cabelo (distância de 20–40 px da borda).
3. **Recorte só o intervalo do split-screen (R52):**
   - Encurte `inicio`/`fim` ao trecho da tela dividida + **3 quadros de folga** em cada ponta (ou até a transição de whip/corte fechar).

## Passo a passo

```bash
# 1. Extrair grade no quadro nítido em que a cabeça mais invade a emenda
python3 scripts/recorte_util.py grade base.mp4 QUADRO grade_split.jpg

# 2. Inferência (Modal ou Local)
modal run scripts/recorte_nuvem.py --video base.mp4 --cliques cliques.json --saida recorte/

# 3. Conferir recorte/mask_NN.png (topo da cabeça e orelhas completos!)
# 4. Montar SEM --niveis para preservar fios na borda superior
python3 scripts/recorte_util.py montar base.mp4 recorte/
```

## Composição no FFmpeg (Split-Screen Horizontal 9:16)

Exemplo de composição 1080×1920: `broll_topo.mp4` ocupa a metade superior (`y=0..960`), `base.mp4` ocupa a metade inferior (`y=960..1920`), e `recorte/pessoa.mov` (com alfa) é sobreposto por cima da linha de emenda (`y=960`) para a cabeça cruzar suavemente:

```bash
ffmpeg -y \
  -i broll_topo.mp4 \
  -i base.mp4 \
  -i recorte/pessoa.mov \
  -filter_complex "
    [0:v]scale=1080:960:force_original_aspect_ratio=increase,crop=1080:960[top];
    [1:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920[bot_full];
    [bot_full]crop=1080:960:0:960[bot];
    [top][bot]vstack=inputs=2[split];
    [split][2:v]overlay=0:0:shortest=1:format=auto,format=yuv420p[out]
  " \
  -map "[out]" -an -c:v libx264 -crf 16 split_cabeca_cruzando.mp4
```

> **Dica de encaixe:** garanta que `base.mp4` e `recorte/pessoa.mov` passem exatamente pela mesma transformação de escala/posição (ou recorte `pessoa.mov` já na resolução/enquadramento final da câmera virtual) para não deslocar a silhueta em 1 pixel na emenda.

## Preservação de borda e limpeza de spill de cor

Quando o fundo original da pessoa tem cor forte (ex.: parede quente, LED azul/magenta ou janela estourada) e o painel superior do split-screen tem cor oposta:

1. **Não aperte o alfa** com `--niveis` (isso piora o serrilhado na linha de corte).
2. **Estime a cor de frente (foreground estimation):** use `pymatting` (MIT, `estimate_foreground_ml`) sobre `(frame_original, alfa)` para puxar a cor real dos fios de cabelo de dentro para a borda semitransparente.
3. **Despill seletivo:** em FFmpeg/DaVinci, reduza levemente a saturação da matiz do fundo antigo apenas na faixa onde `0.05 < alfa < 0.85` (anel de borda).
4. **Sombra sutil de profundidade (opcional):** adicione um drop shadow extremamente suave (`opacity ≤ 0.25`, blur 18–28 px) atrás da camada `pessoa.mov` sobre o painel superior para assentar a cabeça sem parecer colagem.

## Verificação específica

- A linha da emenda desaparece perfeitamente sob o pescoço/ombros, sem "degrau" de 1 px entre o corpo no painel inferior e o recorte?
- O topo da cabeça e fios sobre o painel superior estão livres de contorno colorido do fundo antigo?
- Quando a pessoa abaixa ou levanta a cabeça cruzando a linha, a transição é totalmente contínua?
