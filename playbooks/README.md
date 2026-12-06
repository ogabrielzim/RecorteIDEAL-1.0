# Playbooks Plugáveis — Fluxo RECORTE PERFEITO

Este diretório contém o kit completo e autocontido para **plugar o fluxo RECORTE PERFEITO (`recorte-ideal`) em qualquer agente de edição de vídeo** — seja no **Claude Code**, **Codex**, **Antigravity** ou em pipelines automatizados baseados em **FFmpeg**, **HyperFrames**, **EffectCraft**, **Blender**, **Three.js/Playwright** e **DaVinci Resolve**.

## O que vem no kit

| Caminho | Função |
|---|---|
| [`PLAYBOOK-ROTOSCOPIA-PERFEITA.md`](PLAYBOOK-ROTOSCOPIA-PERFEITA.md) | Playbook operacional autocontido: árvore de decisão, contrato de entrada/saída, 6 regras invioláveis e loop de recuperação por plano. |
| [`recipes/texto-atras-do-corpo.md`](recipes/texto-atras-do-corpo.md) | Receita para palavra-tese/tipografia atrás da pessoa (uso seguro de `--niveis 0.35,0.65`, zonas de cabelo solto e comando FFmpeg/Motion). |
| [`recipes/tela-dividida-cabeca-cruzando.md`](recipes/tela-dividida-cabeca-cruzando.md) | Receita para cabeça/ombros atravessando a linha de corte da tela dividida, preservando borda e tratando spill de cor. |
| [`recipes/objeto-3d-atras-da-pessoa.md`](recipes/objeto-3d-atras-da-pessoa.md) | Receita para elementos 3D (Blender/WebGL) passando atrás da pessoa com FPS cravado e `pessoa.mov` ProRes 4444 (`yuva444p10le`). |
| [`recipes/troca-e-desfoque-de-fundo.md`](recipes/troca-e-desfoque-de-fundo.md) | Receita para substituição de cenário, desfoque de fundo e palco escuro mantendo meio-tom natural de cabelo e barba (sem `--niveis`). |
| [`qa/checklist-rotoscopia.md`](qa/checklist-rotoscopia.md) | Checklist eliminatório de aprovação: métricas de `recorte_util.py qa` (`qa_report.json` + `qa_erros.jpg`), `mask_NN.png`, `folha.jpg` e `previa.mp4` sobre magenta. |
| [`adapters/agente-edicao-snippet.md`](adapters/agente-edicao-snippet.md) | Blocos prontos de copiar/colar para `SKILL.md`, `CLAUDE.md` e `AGENTS.md`, incluindo adaptações para as skills do ecossistema. |
| [`manifest.json`](manifest.json) | Manifesto legível por máquina (ferramentas, comandos Modal/local, schemas JSON e roteamento de receitas). |

## Plugando automaticamente (recomendado)

Use o CLI em [`../scripts/plugar_agente.py`](../scripts/plugar_agente.py) (apenas biblioteca padrão do Python 3):

```bash
# 1. Instalar a skill recorte-ideal em ~/.claude/skills/recorte-ideal (via symlink ou cópia)
python3 scripts/plugar_agente.py --instalar-skill --symlink

# 2. Listar skills instaladas e ver quais já têm o playbook plugado
python3 scripts/plugar_agente.py --listar-skills

# 3. Simular a plugagem antes de gravar
python3 scripts/plugar_agente.py --plugar-em ~/.claude/skills/edit-premium-falando --dry-run

# 4. Plugar de verdade (copia references/recorte-ideal/ e injeta snippet idempotente)
python3 scripts/plugar_agente.py --plugar-em ~/.claude/skills/edit-premium-falando

# 5. Desplugar de forma limpa (remove apenas o bloco entre os marcadores)
python3 scripts/plugar_agente.py --desplugar-de ~/.claude/skills/edit-premium-falando
```

### O que `--plugar-em <pasta>` faz

1. Copia `PLAYBOOK-ROTOSCOPIA-PERFEITA.md`, `qa/checklist-rotoscopia.md` e `recipes/*.md` para `<pasta>/references/recorte-ideal/`.
2. Localiza `SKILL.md`, `AGENTS.md` ou `CLAUDE.md` no destino (ou o caminho informado em `--arquivo`).
3. Injeta (ou atualiza de forma idempotente) o bloco de instruções cercado por:
   ```html
   <!-- recorte-ideal:start -->
   ...
   <!-- recorte-ideal:end -->
   ```
4. Não altera nenhuma regra preexistente da skill de destino nem toca em outras skills instaladas.

## Plugando manualmente em qualquer agente

- **Claude Code (`CLAUDE.md` / `SKILL.md`)**: copie o bloco em [`adapters/agente-edicao-snippet.md`](adapters/agente-edicao-snippet.md) e aponte para `PLAYBOOK-ROTOSCOPIA-PERFEITA.md`.
- **Codex (`AGENTS.md`)**: adicione o bloco compacto de contrato e regras invioláveis de [`adapters/agente-edicao-snippet.md`](adapters/agente-edicao-snippet.md).
- **Antigravity / pipelines automatizados**: carregue [`manifest.json`](manifest.json) para descobrir comandos Modal/local, schemas de `cliques.json`/`tempos.json` e o mapeamento automático entre intenção de edição e receita.
