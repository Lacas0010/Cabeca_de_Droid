# Contexto Ativo — Cabeça de Droid

Última atualização: 2026-12-21
Estado da branch `main`: v6.2.0 / Standalone v2.2.0 publicada (401 testes `unittest` verdes; tag `v2.2.0` + deploy VM Oracle)

## Entregue em v2.2.0

- **`03 Endgame` Completa:**
  - **SQLite v5 (`endgame_cycle_history`):** histórico permanente por `(game_id, uid, mode_id, schedule_id)`, paginação `LIMIT/OFFSET`, backfill idempotente e extração de `schedule_id` nos 3 jogos.
  - **Analytics, `Cost` & RV:** `GET /api/endgame/{game_id}/analytics` (`cycle_timeline`, `cycle_diff`, `side_telemetry` com `team_cost` dinâmico sem hardcoding, `avg_rv_score`/`avg_rv_grade`, MVPs, núcleos `2+`, `benched_report` e `boss_history`) + fallback de ícones de arma via catálogo.
  - **Speed Tuning AV (HSR) & Team Matcher:** `calculators/action_value.py` + `POST /api/endgame/hsr/simulate-av` (`Ciclo 0 = 150 AV`, `Vonwacq`, `Águia 4p`, `DDD S1–S5`, breakpoints) e `recommended_pairing` anti-conflito + afinidade de ciclo.
  - **Frontend em 4 sub-abas + Clear Card HD:** `Ciclo Atual`, `Analytics & MVPs`, `Planejador & AV` e `Team Matcher` sem sidebar antiga (`endgame.js`, `endgame_analytics.js`, `endgame_tools.js`, `endgame_card_exporter.js` `2400×1350`, modal `<sakuga-button>`).
- **`04 Gacha` Hub & Analytics Completo:**
  - Catálogo dinâmico `3★/4★/5★` + Bangboos (`scrapers/gacha_catalog_scraper.py`), SQLite v4 (`gacha_pulls_history` paginado), sync anti-SSRF, import/export multi-formato (UIGF v4/v3/v2, SRGF v1, CSV etc.), `calculators/gacha_math.py` + `gacha_analytics_service.py` (5 SVGs offline, Hall da Fama, Scatter Plot ROI `Gacha × RV × Endgame`, Roadmap 10k em fila 2–4 alvos) e `Gacha Card HD (2400×1350)`.
- **Correções & QA:** troca global de jogo anti-race (`AbortController`/seq), import UIGF Genshin (`400 -> 301`) e ZZZ (`rank_type`), badges de 4 cantos sem colisão nos retratos do Endgame e Playwright aprovado em `1920×1080`, `1366×768` e `390×844` (`0px` overflow, `broken_imgs: []`, `data-motion="reduced"` ok).

## Próximas 3 prioridades

1. Corrigir o 404 pré-existente em `static/js/modules/roster.js:2519` (`/assets/weapons/hsr/onde_os_sonhos_deveriam_repousar.png` dentro do `#build-inspector`).
2. Monitorar rotas com `[PERF-WARN]` (`/api/notes`, `/api/overview`) e avaliar cache/otimização de latência.
3. Manter catálogos `static_data/` e guias atualizados conforme viradas de patch dos 3 jogos.

## Fora de foco neste momento

- Projeto paralelo *Ag-iota* (*Silver Palace*): pausado até a API Global amadurecer.
