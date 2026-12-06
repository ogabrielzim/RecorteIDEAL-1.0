# Receita — Texto Atrás do Corpo (Palavra-Tese / Tipografia Editorial)

Receita para colocar palavras-tese, números grandes ou tipografia editorial **atrás da cabeça, ombros ou tronco da pessoa**, mantendo legibilidade máxima e borda cirúrgica.

## Quando aplicar

- Palavra-tese gigante atrás dos ombros/cabeça (`L.heroi`, `L.capa` ou camadas de título).
- Números ou frases de impacto revelados pelo movimento da pessoa.
- Qualquer composição em que o texto cruza a silhueta do apresentador.

## Regras de posicionamento seguro

1. **Cabelo solto ou volumoso:** posicione o texto de forma que a interseção aconteça atrás do **tronco, ombros ou massa sólida da cabeça**, **longe das pontas de fios soltos**.
2. **Olhos e boca livres:** em planos fechados, a linha do texto nunca cruza os olhos; prefira a altura da testa/têmpora ou atrás dos ombros.
3. **Janela mínima (R52):** recorte somente os quadros em que o texto está visível (incluindo entrada/saída de animação) + **3 quadros de folga** antes e depois.

## Decisão sobre `--niveis 0.35,0.65`

| Tipo de borda na área do texto | Comando `montar` | Por quê |
|---|---|---|
| **Ombros, roupa lisa, cabeça sem fios soltos cruzando o texto** | `python3 scripts/recorte_util.py montar base.mp4 recorte/ --niveis 0.35,0.65` | Aperta a rampa do alfa para ~2,5 px (borda seca), evitando halo semitransparente cinza sobre letras brancas/douradas. Grava em `recorte/pha_niveis/`. |
| **Fios de cabelo solto ou barba cruzando diretamente a letra** | `python3 scripts/recorte_util.py montar base.mp4 recorte/` *(SEM `--niveis`)* | Preserva os fios sem decepar pontas; considere deslocar a palavra alguns pixels para fora dos fios soltos se o contraste da letra acusar fundo. |

## Passo a passo

1. Prepare `cliques.json` apenas para o intervalo do letreiro (`inicio - 3` até `fim + 3`), garantindo cliques positivos nas orelhas, ombros e gola da roupa.
2. Execute `recorte_nuvem.py` (Modal) ou `recorte_local.py` (local).
3. Confira `recorte/mask_NN.png` na altura exata onde o texto cruza a silhueta.
4. Monte com `recorte_util.py montar` (com `--niveis 0.35,0.65` quando não houver cabelo solto na zona do texto).
5. Inspecione `folha.jpg` e `previa.mp4` (foco total na borda onde a tipografia entra atrás da pessoa).

## Composição no FFmpeg (`alphamerge` + `overlay` com `-start_number`)

Exemplo para um trecho recortado dos quadros `120` a `260` (a 24 fps, `120 / 24 = 5.0 s`), com uma camada de texto transparente `texto.mov` (ou `texto.png`) entre o fundo original e a pessoa:

```bash
# Se usou --niveis, troque recorte/pha/%05d.png por recorte/pha_niveis/%05d.png
ffmpeg -y \
  -i base.mp4 \
  -i texto.mov \
  -start_number 120 -framerate 24 -i recorte/pha_niveis/%05d.png \
  -filter_complex "
    [0:v]select='between(n\,120\,260)',setpts=N/FRAME_RATE/TB,split=2[bg][fg_src];
    [bg][1:v]overlay=shortest=1:format=auto[bg_txt];
    [2:v]format=gray,setpts=N/FRAME_RATE/TB[alpha];
    [fg_src][alpha]alphamerge[fg];
    [bg_txt][fg]overlay=shortest=1:format=auto,format=yuv420p[out]
  " \
  -map "[out]" -an -c:v libx264 -crf 16 trecho_texto_atras.mp4
```

> **Atenção ao `-start_number`:** o número deve bater exatamente com o menor quadro existente em `recorte/pha/` (ou `recorte/pha_niveis/`), e o `-framerate` deve ser idêntico ao `r_frame_rate` de `base.mp4`.

## Integração em motores de Canvas / Motion (HyperFrames, EffectCraft, Playwright)

Empilhe exatamente nesta ordem, travado no mesmo FPS do vídeo base:

1. **Camada 0 (Fundo):** `base.mp4` original (ou placa limpa/gradada).
2. **Camada 1 (Texto):** tipografia animada (opacidade, blur de entrada, parallax suave).
3. **Camada 2 (Pessoa):** `recorte/pessoa.mov` (ProRes 4444 com alfa) sincronizado pelo quadro `inicio`.
4. **Camada 3 (Opcional — contorno fino sobre a pessoa):** se o estilo visual usar contorno de 1 px das letras por cima do sujeito (padrão editorial), desenhe apenas o `stroke` acima da Camada 2.

## Verificação específica

- As letras somem limpas atrás da silhueta sem halo escuro ou fantasma na borda?
- O espaço entre queixo/ombro ou braço/tronco mostra corretamente a parte da letra que passa por dentro do vão?
- Em movimento rápido da cabeça, a máscara acompanha sem atraso de 1 quadro?
