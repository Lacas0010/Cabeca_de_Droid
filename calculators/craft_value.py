"""Ganho esperado de fabricar uma peça: nota média de uma peça nova menos a nota da peça atual."""

from functools import lru_cache
from itertools import permutations
from typing import Any, Dict, Tuple

# Main certo com nota acima disto já rende mais em outro slot
GOOD_PIECE_SCORE = 60.0
# Foco do endgame recente pesa mais, mas não tira ninguém da fila
FOCUS_MULTIPLIER = 1.2
# Main de drop raro vale até 50% a mais: é onde fabricar poupa mais energia
RARITY_BONUS = 0.5
# Pontos que o main vale na nota (ver `combine_piece_score`)
MAIN_STAT_SHARE = 40.0
_SUBS_PER_PIECE = 4


def _odds(game_id: str) -> Dict[str, Any]:
    from calculators.account_strategy import _load_static_json

    return (_load_static_json("relic_odds.json") or {}).get(game_id) or {}


def main_drop_chance(game_id: str, slot: str, main: str) -> float | None:
    """Chance natural do main no slot. `None` quando o jogo não publica (ZZZ)."""
    table = (_odds(game_id).get("main_odds") or {}).get(slot) or {}
    if main.endswith("_dmg") and main != "crit_dmg":
        main = "elemental"
    return table.get(main)


def rarity_weight(game_id: str, slot: str, main: str) -> float:
    """1.0 para o main mais comum do slot, até 1.5 para o mais raro. Neutro sem chance publicada."""
    chance = main_drop_chance(game_id, slot, main)
    if not chance:
        return 1.0
    common = max(_odds(game_id)["main_odds"][slot].values())
    return 1.0 + RARITY_BONUS * (1.0 - chance / common)


@lru_cache(maxsize=512)
def _sub_presence(pool: Tuple[Tuple[str, float], ...], picks: int) -> Dict[str, float]:
    """Chance de cada sub sair na peça, sorteando sem repetição com os pesos do jogo."""
    weights = dict(pool)
    if picks >= len(weights):
        return dict.fromkeys(weights, 1.0)
    presence = dict.fromkeys(weights, 0.0)
    total = sum(weights.values())
    for combo in permutations(weights, picks):
        chance, left = 1.0, total
        for stat in combo:
            chance *= weights[stat] / left
            left -= weights[stat]
        for stat in combo:
            presence[stat] += chance
    return presence


def expected_piece_score(game_id: str, main: str, weights: Dict[str, float]) -> float:
    """Nota RV média de uma peça 5★ no nível máximo, com o main escolhido e sorte normal nos subs."""
    import build_calculator as bc

    odds = _odds(game_id)
    pool = {stat: float(w) for stat, w in (odds.get("sub_weights") or {}).items() if stat != main}
    if not pool:
        return 0.0
    # O Elixir deixa escolher parte dos subs; os outros materiais só garantem o main
    wanted = sorted((s for s in pool if weights.get(s, 0.0) > 0), key=lambda s: -weights[s])
    chosen = wanted[: int(odds.get("chosen_subs") or 0)]
    random_pool = tuple(sorted((s, w) for s, w in pool.items() if s not in chosen))
    presence = {**_sub_presence(random_pool, _SUBS_PER_PIECE - len(chosen)), **dict.fromkeys(chosen, 1.0)}
    rolls_per_sub = float(odds.get("average_rolls") or 0) / _SUBS_PER_PIECE
    specs = bc.GAME_ROLL_SPECS[game_id]["stats"]
    rolls = {s: p * rolls_per_sub * specs[s]["avg"] / specs[s]["max"] for s, p in presence.items() if s in specs}
    return bc.combine_piece_score(
        1.0,
        False,
        sum(amount * weights.get(stat, 0.0) for stat, amount in rolls.items()),
        bc.max_substat_score(weights, main, False),
        sum(rolls.values()),
    )
