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

## [2026-12] RV: Fórmula v2 com passos exatos do ZZZ e teto fiel ao guia

- **Decisão:** Adotar `RV_FORMULA_VERSION = 2` em `calculators/grading.py`, passos fixos reais em `ZZZ_EXACT_ROLL_STEPS`, teto calculado apenas pelos subs pedidos pelo guia e função única `score_to_grade`.
- **Motivo:** Suportes eram penalizados por peso forçado de CRIT, o ZZZ usava passos estimados e telas diferentes exibiam letras distintas para a mesma nota.
- **Revisitar se:** Algum jogo alterar a faixa oficial de rolagem de substatus ou a escala de raridade das peças.

## [2026-12] Frontend: Kit Canvas 2D unificado (2400×1350) e remoção do Chat de IA / html2canvas

- **Decisão:** Renderizar todos os cards exportáveis (Build, Team, Tier List, Comparativo, Endgame e Gacha) via `canvas_kit.js` em `2400×1350` e remover `html2canvas` e o Chat de IA legado.
- **Motivo:** Reduzir dependências externas, eliminar artefatos de renderização DOM e manter identidade visual Action-Cut consistente.
- **Revisitar se:** Algum card futuro exigir layout rico impossível de manter de forma limpa em Canvas 2D.

## [2026-12] Banco e Testes: Migrações numeradas (v10) com backup automático e isolamento total da suíte

- **Decisão:** Executar mudanças de schema apenas via entradas novas em `MIGRATIONS` (`database.py`) com backup automático pré-migração (`core/db_backup.py`), e isolar a suíte em diretório temporário via `tests/isolation.py`.
- **Motivo:** Garantir evolução reversível/segura do banco do usuário e impedir que testes unitários poluam o `hoyo_app.db` real.
- **Revisitar se:** O projeto migrar de SQLite para outro mecanismo de persistência.
