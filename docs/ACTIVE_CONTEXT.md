# Contexto Ativo — Cabeça de Droid

Última atualização: 2026-12-21
Estado da branch `main`: v6.1.0 / Standalone v2.1.0 (378 testes `unittest` verdes; deploy VM Oracle sincronizado)

## Entregue em v2.1.0

- **Fase 3 estrutural RPG Action-Cut:** primitivas `.rpg-stage-hero`, `.rpg-vs-card`, `.rpg-telemetry-cell`, `.rpg-stamp`, `.rpg-split-poster` e `.rpg-op-row` aplicadas em `03 Endgame`, `04 Gacha`, `05 Farm` e `06 Tier List` / Lacunas / Índice de Sorte / Snapshots.
- **Simulador de Gacha:** percentis `P25`/`P50`/`P75`/`P90`, carimbo de veredito, prioridade de metas, barra global de KPIs, zona de Soft Pity e log colapsável no tracker UIGF/SRGF.
- **Qualidade:** validação Playwright em `1920x1080`, `1366x768` e `390x844` com `0` erros de console/página, `0px` de overflow e paridade i18n (`1084` chaves PT/EN).

## Próximas 3 prioridades

1. Refinar eventuais ajustes de ergonomia/contraste reportados em uso real após a `v2.1.0`.
2. Monitorar rotas com `[PERF-WARN]` (`/api/notes`, `/api/overview`) e avaliar otimizações de cache/latência.
3. Manter catálogos `static_data/` e guias atualizados conforme viradas de patch dos 3 jogos.

## Fora de foco neste momento

- Nova tag/release (`version.py` / `CHANGELOG.md`): aguardar pedido explícito.
- Projeto paralelo *Ag-iota* (*Silver Palace*): pausado até a API Global amadurecer.
