# Contexto Ativo — Cabeça de Droid

Última atualização: 2026-12-24
Estado da branch `main` (`droid/main`): v6.4.0 / Standalone v2.4.0 (776 testes `unittest` verdes; SQLite schema v11)

## Entregue em v2.4.0

- **Desempenho:** componentes Sakuga dormem em repouso, roster e estatísticas de gacha em cache, `/api/notes` responde com a última leitura e atualiza em segundo plano, cache de imagens sem duplicatas (teto de 512 MB).
- **Correções:** regeneração dos guias na partida, guia da Anby: Soldier 0 no Windows, tetos das habilidades do ZZZ (migração v11) e textos em inglês.

## Entregue em v2.3.0

- **UI/UX Action-Cut (blocos U0–U8 e X1–X9):** cabeçalho único de `56px` (`stage_header.js`, `stage_cast.js`), acento sólido único por tela, `01 Início` em 3 colunas com faixa "agora" (`home_now.js`), Galeria em uma linha de ícones, Build Inspector abrindo no veredito (`3×2`) com atalhos globais (`shortcuts.js`), `03 Endgame` em 3 sub-abas (`Ciclo Atual`, `Montar times`, `Analytics`), `04 Gacha → Planejar` em frase editável (`gacha_plan.js`), `05 Farm` por domínio + filas de Descarte/Síntese (`gear_queue.js`), `06 Conta` (`Tier List`, `Lacunas`, `Linha do Tempo`), Kit Canvas 2D `2400×1350` (`canvas_kit.js`) sem `html2canvas`, remoção do Chat de IA legado e sanitização offline com DOMPurify.
- **Auditoria das Ferramentas de Cálculo (blocos B0–B9):** nota RV v2 (`RV_FORMULA_VERSION = 2`) com passos exatos do ZZZ e `score_to_grade` único, leitura única de status (`stat_reader.py`), Sandbox aplicando `%` sobre `base_stats_json`, descarte seguro (`relic_finder.py`), guias/manifestos por ID e Caminho, breakpoints e AV fiéis ao guia, custos oficiais por ID (`progression_*.json`), lacunas por função real, times pela fraqueza do ciclo e sorte por peça comparável.
- **Segurança, Banco v10, Confiabilidade & CI (blocos 1A–3C e R1–R3):** acesso LAN/PIN (`core/pin_guard.py`), bloqueio de origem/host (`core/network.py`), SHA-256 obrigatório no Auto-Updater, backup automático do SQLite (`core/db_backup.py`), migrações numeradas até v10 (`sync_runs`, chaves com `game_id`, histórico de endgame deduplicado e `base_stats_json`), motor único de gacha (`gacha_rules.py`), `GET /healthz`, isolamento total dos testes (`tests/isolation.py`) e CI (`.github/workflows/ci.yml`).
- **Limpeza:** removidos os relatórios temporários `audit_tools.md` e `ux_proposals.md` após conclusão de todos os blocos.

## Próximas 3 prioridades

1. Reduzir as rotas que ainda aparecem em `[PERF-WARN]`: `/api/farm/order-of-day/*`, `/api/briefing/today`, `/api/relics/craft-recommendations/*` e `/api/updater/check`.
2. Conferir periodicamente os logs de `GET /healthz` e `sync_runs` após viradas de patch dos 3 jogos.
3. Manter `static_data/progression_*.json`, `*_gacha_catalog.json` e guias atualizados conforme novos lançamentos.

## Fora de foco neste momento

- Projeto paralelo *Ag-iota* (*Silver Palace*): pausado até a API Global amadurecer.
