# Receita — Objeto 3D Atrás da Pessoa (Blender / WebGL / Motion)

Receita para composições em que heróis 3D (vidro, cromo, tipografia 3D do Blender, cenas Three.js/WebGL ou partículas) orbitam ou passam **atrás da pessoa**, integrados com paralaxe e iluminação coerente.

## Quando aplicar

- Objetos 3D renderizados no Blender (Cycles/EEVEE em RGBA `ProRes 4444` ou sequência `PNG/EXR`) passando atrás da cabeça/ombros.
- Palavras 3D, anéis, placas de vidro ou partículas orbitando ao redor do apresentador (parte atrás, parte na frente).
- Showreels 3D e anúncios com câmera virtual 3D sobre o A-roll original.

## Contrato obrigatório de sincronismo (FPS e quadros)

1. **FPS exato da fonte:** consulte `r_frame_rate` de `base.mp4` via `ffprobe` (`23.976` = `24000/1001`, `24`, `29.97` = `30000/1001`, `30`, `60`).
   - O render do Blender, a câmera virtual e o `pessoa.mov` **devem compartilhar exatamente o mesmo FPS**.
   - Diferença entre `24` e `23.976` causa deslizamento de 1 quadro a cada ~40 segundos e "descola" o recorte do corpo.
2. **Use `pessoa.mov` ProRes 4444 (`yuva444p10le`):**
   - Mantém 10 bits de precisão na cor e no canal alfa, evitando banding quando houver bloom, glow ou luz de recorte (rim light) vindo do objeto 3D atrás.
   - Nunca reencodar `pessoa.mov` em H.264 com matte separado se o motor aceitar ProRes 4444 ou sequência RGBA diretamente.

## Passo a passo

```bash
# 1. Conferir FPS exato e total de quadros da fonte
ffprobe -v error -select_streams v:0 -show_entries stream=r_frame_rate,nb_frames,width,height -of default=noprint_wrappers=1 base.mp4

# 2. Definir janela mínima (R52) + 3 quadros de folga no cliques.json
python3 scripts/recorte_util.py planos base.mp4 cliques.json --limiar 0.35
python3 scripts/recorte_util.py grade base.mp4 QUADRO grade_3d.jpg

# 3. Rodar DougSam 1.0 + RecorteIDEAL 1.0 (Modal ou Local)
modal run scripts/recorte_nuvem.py --video base.mp4 --cliques cliques.json --saida recorte/

# 4. Inspecionar recorte/mask_NN.png (atenção a mãos gesticulando e borda do cabelo)
# 5. Montar pessoa.mov (ProRes 4444 yuva444p10le) SEM --niveis
python3 scripts/recorte_util.py montar base.mp4 recorte/
```

## Ordem das camadas (Sanduíche 3D)

```text
Camada 4 (Opcional) : Reflexo/partícula/órbita 3D na FRENTE da pessoa (pass_front.mov)
Camada 3 (Pessoa)   : recorte/pessoa.mov (ProRes 4444 yuva444p10le, Straight Alpha)
Camada 2 (3D Atrás) : objeto3d_atras.mov (Blender RGBA, mesmo FPS e resolução)
Camada 1 (Luz/Glow) : Rim glow / luz ambiente projetada no fundo
Camada 0 (Fundo)    : base.mp4 (ou placa limpa/relit alinhada por câmera)
```

### Composição de referência no FFmpeg

Exemplo para janela de quadros `240` a `420` (com `objeto3d_atras.mov` já alinhado ao quadro `240` no mesmo FPS):

```bash
ffmpeg -y \
  -i base.mp4 \
  -i objeto3d_atras.mov \
  -i recorte/pessoa.mov \
  -filter_complex "
    [0:v]select='between(n\,240\,420)',setpts=N/FRAME_RATE/TB[bg];
    [bg][1:v]overlay=0:0:shortest=1:format=auto[bg3d];
    [bg3d][2:v]overlay=0:0:shortest=1:format=auto,format=yuv420p[out]
  " \
  -map "[out]" -an -c:v libx264 -crf 16 cena_3d_atras.mp4
```

### Integração em Blender Compositor / Three.js / HyperFrames / EffectCraft

- **Blender Compositor:** carregue `recorte/pessoa.mov` em um nó *Movie Clip / Image* com *Alpha Mode = Straight*, faça *Alpha Over* da pessoa sobre o *Render Layers* do 3D (com *Film → Transparent* ativado).
- **Three.js / HyperFrames / EffectCraft:** use `pessoa.mov` (ou quadros RGBA extraídos sem perda) em um plano frontal ortográfico ou textura de vídeo com `premultipliedAlpha: false`, sincronizado quadro a quadro pelo índice exato `n - inicio`.
- **Dica de composição ("regra da coroa"):** evite encostar objetos 3D pequenos diretamente no topo do cabelo (parece acessório acidental); dê respiro espacial ou faça o objeto cruzar claramente atrás dos ombros/cabeça.

## Verificação específica

- Nenhum "pulo" de 1 quadro entre `base.mp4` e `pessoa.mov` (FPS cravado)?
- Mãos em movimento rápido na frente do objeto 3D continuam 100% opacas (sem o 3D vazar através dos dedos)?
- Fios de cabelo na frente de superfícies brilhantes (vidro/cromo/bloom) preservam transparência natural sem borda dura?
- `folha.jpg` e `previa.mp4` aprovados antes do render final?
