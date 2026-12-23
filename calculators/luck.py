"""Sorte de uma peça: em que posição ela fica entre todas as peças 5★ que o jogo poderia ter dado no lugar.

Compara peças com o mesmo main e o mesmo número de rolls. O valor de cada sub vem do guia do personagem.
"""

from functools import lru_cache
from itertools import permutations
from math import erf, sqrt
from typing import Any, Dict, List, Optional, Tuple

from calculators.craft_value import _odds

SUBS_PER_PIECE = 4
# Peça que nasce com 3 subs gasta um dos 5 upgrades para abrir o quarto
MIN_FULL_UPGRADES = 4
MIN_PIECES_FOR_RANKING = 3
_ROLL_STEPS = 4


def is_fully_upgraded(rarity: Any, substats: List[Dict[str, Any]]) -> bool:
    """5★ com os quatro subs e todos os upgrades aplicados."""
    try:
        five_star = int(rarity or 0) == 5
    except (TypeError, ValueError):
        return False
    return five_star and len(substats) == SUBS_PER_PIECE and sum(s.get("procs") or 0 for s in substats) >= MIN_FULL_UPGRADES


@lru_cache(maxsize=256)
def _sub_sets(pool: Tuple[Tuple[str, float], ...]) -> Tuple[Tuple[Tuple[str, ...], float], ...]:
    """Chance de cada conjunto de 4 subs, sorteado sem repetição com os pesos do jogo."""
    weights = dict(pool)
    total = sum(weights.values())
    chances: Dict[Tuple[str, ...], float] = {}
    for combo in permutations(weights, SUBS_PER_PIECE):
        chance, left = 1.0, total
        for stat in combo:
            chance *= weights[stat] / left
            left -= weights[stat]
        key = tuple(sorted(combo))
        chances[key] = chances.get(key, 0.0) + chance
    return tuple(chances.items())


def _roll_quality(spec: Dict[str, float]) -> Tuple[float, float]:
    """Média e variância de um roll, como fração do roll máximo."""
    low, mean = spec["min"] / spec["max"], spec["avg"] / spec["max"]
    # Níveis igualmente espaçados entre o mínimo e o máximo
    return mean, (1.0 - low) ** 2 * (_ROLL_STEPS + 1) / (12 * (_ROLL_STEPS - 1))


@lru_cache(maxsize=4096)
def _outcomes(game_id: str, main: str, weights: Tuple[Tuple[str, float], ...], upgrades: int) -> Tuple[Tuple[float, float, float], ...]:
    """(chance, média, desvio) dos rolls úteis para cada conjunto possível de subs."""
    from build_calculator import GAME_ROLL_SPECS

    specs = GAME_ROLL_SPECS[game_id]["stats"]
    value = dict(weights)
    pool = tuple(sorted((s, float(w)) for s, w in (_odds(game_id).get("sub_weights") or {}).items() if s != main))
    rows = []
    for stats, chance in _sub_sets(pool):
        first = [(value.get(s, 0.0), *_roll_quality(specs[s])) for s in stats]
        means = [w * mean for w, mean, _var in first]
        spread = [w * w * var for w, _mean, var in first]
        average = sum(means) / SUBS_PER_PIECE
        per_upgrade = sum(v + m * m for v, m in zip(spread, means)) / SUBS_PER_PIECE - average**2
        rows.append((chance, sum(means) + upgrades * average, sqrt(max(0.0, sum(spread) + upgrades * per_upgrade))))
    return tuple(rows)


def piece_luck(game_id: str, main: str, weights: Dict[str, float], substats: List[Dict[str, Any]]) -> Optional[Dict[str, float]]:
    """Percentil da peça e rolls úteis obtidos/esperados. `substats` traz `stat_key`, `procs` e `roll_value`."""
    if not any(w > 0 for w in weights.values()):
        return None
    upgrades = sum(s.get("procs") or 0 for s in substats)
    rows = _outcomes(game_id, main, tuple(sorted(weights.items())), upgrades)
    if not rows:
        return None
    useful = sum(s["roll_value"] * weights.get(s["stat_key"], 0.0) for s in substats)
    below = 0.0
    for chance, mean, deviation in rows:
        if deviation < 1e-9:
            below += chance * (0.5 if abs(useful - mean) < 1e-9 else float(useful > mean))
        else:
            below += chance * 0.5 * (1.0 + erf((useful - mean) / (deviation * sqrt(2.0))))
    return {
        "percentile": round(min(1.0, below) * 100.0, 1),
        "useful_rolls": round(useful, 2),
        "expected_rolls": round(sum(chance * mean for chance, mean, _dev in rows), 2),
    }
