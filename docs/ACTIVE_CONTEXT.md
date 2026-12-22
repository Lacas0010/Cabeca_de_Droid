# Contexto Ativo — Cabeça de Droid

Última atualização: 2026-12-22
Estado da branch `main`: v6.2.1 / Standalone v2.2.1 publicada (401 testes `unittest` verdes; tag `v2.2.1` + deploy VM Oracle)

## Entregue em v2.2.1

- **Tooltips & Popovers sem corte (`position: fixed`):**
  - `<sakuga-tooltip>` (`tooltip.js`, `style.css`) em portal `.sk-tip-portal` no `document.body` (`z-index: 200000`, flip/clamp, hover/foco/clique/touch, `Escape`, `reduced-motion`, `22×22px` nativo).
  - `.endgame-tactical-tooltip` (`endgame.js`, `endgame_strategy.css`) via portal delegado `#endgame-tactical-floating-tooltip`, `.sync-scope-popover` (`navigation.js`, `rpg_revamp.css`) fixo em `z-index: 150000` e `.ga-floating-tooltip`/`.eg-floating-tooltip` em `z-index: 200000`.
- **Ajuda `?` em `04 Gacha → Analytics & Cruzamentos`:** 6 seções com `<sakuga-tooltip class="sk-inline-tip">` + `data-i18n-tip`/`data-i18n-label` em PT-BR/EN-US (`i18n.js`, `index.html`, `gacha_analytics.js`).
- **Documentação:** READMEs PT-BR/EN-US atualizados para SQLite 16 tabelas / schema v5 e galeria de 6 screenshots WebP (`docs/screenshots/01_home.webp`–`06_gacha_hub.webp`).

## Base de v2.2.0

- **`03 Endgame` Completa:** SQLite v5 (`endgame_cycle_history`), analytics/`Cost`/RV, simulador de Action Value HSR (`calculators/action_value.py`), Team Matcher anti-conflito, 4 sub-abas sem sidebar e `Endgame Clear Card HD (2400×1350)`.
- **`04 Gacha` Hub Completo:** catálogo dinâmico `3★/4★/5★` + Bangboos, SQLite v4, import/export multi-formato, 5 SVGs offline, Scatter Plot ROI `Gacha × RV × Endgame`, Roadmap 10k e `Gacha Card HD (2400×1350)`.

## Próximas 3 prioridades

1. Corrigir o 404 pré-existente em `static/js/modules/roster.js:2519` (`/assets/weapons/hsr/onde_os_sonhos_deveriam_repousar.png` dentro do `#build-inspector`).
2. Monitorar rotas com `[PERF-WARN]` (`/api/notes`, `/api/overview`) e avaliar cache/otimização de latência.
3. Manter catálogos `static_data/` e guias atualizados conforme viradas de patch dos 3 jogos.

## Fora de foco neste momento

- Projeto paralelo *Ag-iota* (*Silver Palace*): pausado até a API Global amadurecer.
