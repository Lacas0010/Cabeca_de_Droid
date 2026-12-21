# Registro de Decisões — Cabeça de Droid

Formato: 3 linhas por decisão (o que foi decidido, por quê, quando revisitar).

## [2026-12] UI: Menu de RPG / Action-Cut (Split-Stage Diagonal)

- **Decisão:** Superfícies grafite foscas (`#0D0E11`–`#242832`), cantos chanfrados, acento dinâmico por jogo (`--game-accent`), zero glassmorphism e palco lateral de Splash Art diagonal no padrão do `#build-inspector`.
- **Motivo:** Trocar apenas bordas/cores no CSS mantinha a cara antiga de dashboard v5; o impacto visual veio da proporção e composição.
- **Revisitar se:** Alguma aba nova exigir tabela larga incompatível com coluna esquerda de 32%.

## [2026-12] Frontend: Vanilla HTML/CSS/JS + Sakuga VFX offline

- **Decisão:** Manter Vanilla ES6+ sem React/Vue/Tailwind e assets locais em `static/vendor/`.
- **Motivo:** Empacotamento `.exe` offline-first, build simples e zero dependência de CDN/bundler.
- **Revisitar se:** O frontend deixar de ser servido diretamente pelo FastAPI local.

## [2026-12] Genshin: Sem rastreador automático de baús faltantes

- **Decisão:** Descartar integração de mapa automático de baús não coletados no Cabeça de Droid.
- **Motivo:** A API do HoYoLAB expõe apenas totais globais e `%` por região (sem IDs individuais de baús abertos); ler memória/pacotes viola ToS e arrisca banimento.
- **Revisitar se:** A HoYoverse abrir endpoint oficial de sincronização de baús individuais.

## [2026-12] Cadência de Releases & Deploy

- **Decisão:** Acumular commits na `main` sem bumpar `version.py` nem gerar tags automaticamente.
- **Motivo:** Evitar releases barulhentas no GitHub Actions a cada ajuste pequeno.
- **Revisitar se:** Mudar a estratégia de distribuição do `.exe`.

## [2026-12] Endgame: Histórico permanente de ciclos em tabela dedicada

- **Decisão:** Arquivar cada temporada em `endgame_cycle_history` com chave única `(game_id, uid, mode_id, schedule_id)` sem sobrescrever ciclos anteriores.
- **Motivo:** `endgame_records` guarda só a foto atual; analytics (MVPs, núcleos, diff e chefes) exigem série temporal.
- **Revisitar se:** O crescimento do banco exigir política de retenção acima de 50+ ciclos por jogo.

## [2026-12] Endgame: `team_cost` dinâmico sem hardcoding

- **Decisão:** Calcular `team_cost` cruzando `get_standard_5stars_set`, catálogos `static_data/*_gacha_catalog.json` e armas obtidas no banner `standard` em `gacha_pulls_history`.
- **Motivo:** Evitar listas hardcoded de personagens/armas em Python e respeitar `harness.md`.
- **Revisitar se:** Fontes externas passarem a publicar flag explícita `is_standard` também para todas as armas 5★.
