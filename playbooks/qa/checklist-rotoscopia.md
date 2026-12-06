# Checklist de QA — Rotoscopia RECORTE PERFEITO

Protocolo obrigatório de validação quadro a quadro **antes** de entregar ou compor qualquer vídeo usando `recorte/pessoa.mov` ou `recorte/pha/`.

---

## Ordem de Inspeção (não pule etapas)

1. **Etapa A — Máscara inicial do DougSam 1.0 (`recorte/mask_NN.png`):**
   Abra cada `mask_NN.png` **antes mesmo de rodar `recorte_util.py montar`**.
   Se a máscara inicial perdeu uma manga, alça, mão ou capturou uma cadeira/intruso, **pare aqui**, corrija `cliques.json` e re-rode apenas o plano `NN`.
2. **Etapa B — Prancha de piores bordas (`recorte/folha.jpg`):**
   Olhe todos os 10 quadros e, principalmente, as colunas da direita (**zoom 2× na janela de 300 px com mais meio-tom**). É ali que halo, serrilhado e fios cortados ficam evidentes.
3. **Etapa C — Prévia em movimento sobre magenta (`recorte/previa.mp4`):**
   Assista em velocidade real e dê scrub **quadro a quadro** exatamente na janela onde o texto, o objeto 3D ou a emenda da tela dividida cruzam a pessoa. O magenta puro (`#FF00FF`) expõe instantaneamente qualquer buraco, vazamento de fundo ou piscada de 1 quadro.

---

## Os 5 Critérios Eliminatórios

Um plano só é **APROVADO** se passar em **todos os 5 critérios**:

| # | Critério Eliminatório | O que procurar em `mask_NN.png`, `folha.jpg` e `previa.mp4` | Ação corretiva se reprovar |
|---|---|---|---|
| **1** | **Zero buracos no corpo** | Pontos ou manchas magenta vazando dentro do rosto, tronco, alças, óculos, mãos em movimento rápido ou área onde havia texto queimado. | Confirme que a entrada é o bruto limpo (sem legenda). Adicione pontos positivos (`pos`) no ponto que abriu buraco ou troque `"quadro"` para um quadro mais nítido sem motion blur. |
| **2** | **Nenhuma peça de roupa ou acessório sumindo** | Blusa de cor diferente, jaqueta, alça de regata/bolsa, boné, microfone de lapela ou fone piscando ou sumindo durante o plano. | Gere `grade.jpg` do quadro do clique e adicione 2–4 cliques `pos` cobrindo cada peça contrastante (alças, barra, punho, acessório). Re-rode só esse plano. |
| **3** | **Vãos reais abertos mostrando fundo** | Espaço entre braço e tronco, entre dedos abertos, entre pescoço e gola ou sob o cabelo precisa mostrar o fundo magenta — nunca ficar "colado" como bloco sólido. | Adicione pontos negativos (`neg`) exatamente dentro do vão na `grade.jpg` do quadro de clique e re-rode o plano. |
| **4** | **Fios de cabelo, barba e bordas íntegros** | Cabelo solto com meio-tom natural (sem pontas decepadas, sem degrau pixelado, sem névoa grossa nem halo verde de `_fgr.mp4`). | Remova `--niveis` se aplicado sobre cabelo solto; confirme que a montagem usou `fonte + alfa` (`recorte_util.py montar`), nunca `_fgr.mp4`; se houver spill colorido do fundo, use estimativa de foreground (`pymatting`) ou despill na borda. |
| **5** | **Zero contaminação após cortes ou intrusos** | Outra pessoa, cadeira, microfone de mesa ou o plano de câmera seguinte "grudando" na máscara. | Verifique se houve corte de câmera dentro de `[inicio, fim]` — se sim, divida em 2 itens no `cliques.json`. Para intruso no mesmo plano, adicione cliques `neg` sobre o intruso e opcionalmente `"caixa": [x0, y0, x1, y1]`. |

---

## Critérios Extras por Caso de Uso

- **Texto atrás do corpo:**
  - [ ] Se usou `--niveis 0.35,0.65`, nenhum fio de cabelo solto foi decepado.
  - [ ] Nenhuma letra cruza os olhos; zero defeito na exata região onde a tipografia entra atrás da silhueta.
- **Tela dividida com cabeça cruzando:**
  - [ ] Sem degrau de 1 px na emenda entre o painel inferior e `pessoa.mov`.
  - [ ] Contorno do topo da cabeça limpo sobre o painel superior (sem halo colorido).
- **Objeto 3D atrás da pessoa:**
  - [ ] FPS de `pessoa.mov` idêntico ao de `base.mp4` e do render 3D (sem atraso de 1 quadro).
  - [ ] Mãos na frente do objeto 3D 100% sólidas (sem vazamento do 3D).
- **Troca ou desfoque de fundo:**
  - [ ] Montado **sem `--niveis`**, preservando cabelo e barba inteiros.
  - [ ] Transição de luz coerente nas bordas, sem recorte "adesivo".

---

## Regra Final de Entrega

> **Nunca entregue um plano com defeito visível na região de composição.** Re-rodar **apenas o plano reprovado** no `cliques.json` custa segundos na GPU e garante qualidade cinematográfica.
