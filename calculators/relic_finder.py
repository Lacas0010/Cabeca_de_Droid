"""Descarte e off-pieces: mede cada peça contra todos os guias do slot antes de sugerir trocar ou reciclar."""

from functools import lru_cache
from typing import Any, Dict, List, Optional, Tuple

from core.messages import msg

# Abaixo disso a peça não serve a nenhum guia / ao personagem que a usa
USELESS_SCORE = 40.0
WEARER_MIN_SCORE = 30.0
# CRIT somado (2x Taxa + Dano) que justifica guardar a peça fora do set
DOUBLE_CRIT_KEEP_CV = 12.0
SINGLE_CRIT_KEEP_CV = 18.0
RARE_MAINS = frozenset({"crit_rate", "crit_dmg", "spd", "er", "err", "healing_bonus"})

_KEEP_USES = {
    "genshin": ("off_piece", "guardar como Off-Piece."),
    "hsr": ("two_two", "guardar para 2pc+2pc."),
    "zzz": ("four_two", "guardar para 4pc+2pc."),
}


def _pt_number(value: float) -> str:
    return f"{value:.1f}".replace(".", ",")


class _GuideIndex:
    """Guias de um jogo prontos para pontuar milhares de peças sem reler pesos e mains."""

    def __init__(self, game_id: str, meta_data: dict):
        import build_calculator as bc

        self.game_id = game_id
        self.guides: List[Dict[str, Any]] = []
        self.by_key: Dict[str, Dict[str, Any]] = {}
        seen: Dict[int, Dict[str, Any]] = {}
        for key, meta in (meta_data or {}).items():
            if not isinstance(meta, dict) or not meta.get("main_stats"):
                continue
            guide = seen.get(id(meta))
            if guide is None:
                guide = {
                    "name": meta.get("name") or key,
                    "meta": meta,
                    "weights": bc.weights_from_meta(meta),
                    "own_stat": bc.get_character_elemental_stat(game_id, key, meta),
                }
                seen[id(meta)] = guide
                self.guides.append(guide)
            self.by_key[str(key).lower()] = guide

        self._bc = bc
        self._prepare = lru_cache(maxsize=None)(self._prepare_uncached)

    def find(self, *keys: Any) -> Optional[Dict[str, Any]]:
        for key in keys:
            if key:
                hit = self.by_key.get(str(key).lower()) or self.by_key.get(self._bc.normalize_char_name(str(key)))
                if hit:
                    return hit
        return None

    def _prepare_uncached(self, index: int, slot: str, main: str) -> Tuple[float, float]:
        guide = self.guides[index]
        fixed = slot in self._bc.FIXED_MAIN_SLOTS
        mains = self._bc.get_guide_mains(guide["meta"], slot, self.game_id)
        tier = 1.0 if fixed else self._bc.main_stat_tier(main, mains, guide["weights"], guide["own_stat"])
        return tier, self._bc.max_substat_score(guide["weights"], main, fixed)

    def score(self, guide: Dict[str, Any], slot: str, main: str, rolls: List[Tuple[str, float]]) -> float:
        tier, max_sub = self._prepare(self.guides.index(guide), slot, main)
        sub_score = sum(count * guide["weights"].get(stat, 0.0) for stat, count in rolls)
        total = sum(count for _, count in rolls)
        return self._bc.combine_piece_score(tier, slot in self._bc.FIXED_MAIN_SLOTS, sub_score, max_sub, total)

    def tier(self, guide: Dict[str, Any], slot: str, main: str) -> float:
        return self._prepare(self.guides.index(guide), slot, main)[0]

    def best(self, slot: str, main: str, rolls: List[Tuple[str, float]]) -> Tuple[float, str]:
        scores = [(self.score(guide, slot, main, rolls), guide["name"]) for guide in self.guides]
        return max(scores, key=lambda item: item[0]) if scores else (0.0, "")

    def accepts_main(self, slot: str, main: str) -> bool:
        return any(self._prepare(i, slot, main)[0] >= 1.0 for i in range(len(self.guides)))


def _subs_line(raw_subs: Any) -> str:
    if isinstance(raw_subs, str):
        return raw_subs
    parts = []
    for sub in raw_subs or []:
        if isinstance(sub, dict):
            name, val = str(sub.get("name", "")), sub.get("val")
            parts.append(f"{name}: {val}" if val is not None and ":" not in name else name)
        else:
            parts.append(str(sub))
    return ", ".join(part for part in parts if part.strip())


def _upgrade_count(game_id: str, subs_line: str, rarity: int, exact: Any) -> int:
    from build_calculator import compute_relic_substat_procs

    return sum(item["procs"] for item in compute_relic_substat_procs(game_id, subs_line, rarity, exact))


def _keep_verdict(game_id: str, info: dict, main_label: str, main: str, main_ok: bool) -> Optional[Dict[str, Any]]:
    """Peça de alto valor fora do set: duplo CRIT, CRIT concentrado ou main raro com CRIT/VEL."""
    use_key, use_text = _KEEP_USES.get(game_id, _KEEP_USES["zzz"])
    use = msg(f"finder_use_{use_key}")
    cv = info["cv"]
    if info["has_double_crit"] and (cv or 0.0) >= DOUBLE_CRIT_KEEP_CV:
        step = 30 if cv >= 30.0 else (20 if cv >= 20.0 else 0)
        return {
            "coringa_tier": f"Duplo Crítico CV {step}+" if step else "Duplo Crítico",
            "coringa_tier_msg": msg("finder_tier_double_crit_cv", cv=step) if step else msg("finder_tier_double_crit"),
            "reason": f"CV {_pt_number(cv)} — {use_text}",
            "reason_msg": msg("finder_reason_cv", cv=cv, use=use),
        }
    if cv is not None and cv >= SINGLE_CRIT_KEEP_CV:
        return {
            "coringa_tier": "CRIT concentrado",
            "coringa_tier_msg": msg("finder_tier_single_crit"),
            "reason": f"CV {_pt_number(cv)} em um só substat — {use_text}",
            "reason_msg": msg("finder_reason_single_crit", cv=cv, use=use),
        }
    is_rare = main in RARE_MAINS or (main.endswith("_dmg") and main != "crit_dmg")
    if is_rare and main_ok and (cv or info["speed_val"]):
        return {
            "coringa_tier": "Main stat raro",
            "coringa_tier_msg": msg("finder_tier_rare_main"),
            "reason": f"Main {main_label} com CRIT ou VEL nos subs — {use_text}",
            "reason_msg": msg("finder_reason_rare_main", stat=main_label, use=use),
        }
    return None


def _discard_reason(
    main_label: str,
    main_ok: bool,
    useful_subs: List[str],
    upgrades: int,
    rarity: int,
    wearer: str,
    wearer_score: Optional[float],
    wearer_main_ok: bool,
    best: Tuple[float, str],
) -> Tuple[str, Dict[str, Any]]:
    """Motivo montado com o que a peça realmente tem: main, raridade, upgrades e subs."""
    stat = main_label.split("(")[0].strip()
    stat += "%" if "%" in main_label else ""
    if upgrades == 0:
        cause, cause_msg = f"Peça {rarity}★ sem upgrade nos subs", msg("finder_cause_no_upgrade", rarity=rarity)
    elif not main_ok:
        cause, cause_msg = f"Nenhum guia pede {stat} neste slot", msg("finder_cause_main", stat=stat)
    elif not wearer_main_ok:
        cause, cause_msg = f"Main {stat} fora do guia", msg("finder_cause_wearer_main", stat=stat)
    elif useful_subs:
        subs = " · ".join(useful_subs)
        cause, cause_msg = f"Só {subs} contam para a nota", msg("finder_cause_subs", subs=subs)
    else:
        cause, cause_msg = "Nenhum sub conta para a nota", msg("finder_cause_no_subs")

    best_score, best_name = best
    if wearer and wearer_score is not None and best_name and best_score >= USELESS_SCORE:
        return (
            f"{cause}: {_pt_number(wearer_score)} em {wearer}. Melhor uso: {best_name} ({_pt_number(best_score)}).",
            msg(
                "finder_reason_better_use",
                cause=cause_msg,
                score=wearer_score,
                char=wearer,
                best=best_name,
                best_score=best_score,
            ),
        )
    top = max(best_score, wearer_score or 0.0)
    return (
        f"{cause}. Melhor nota entre os guias: {_pt_number(top)}.",
        msg("finder_reason_no_use", cause=cause_msg, score=top),
    )


def find_trash_relics(game_id: str, relics: list, meta_data: dict) -> dict:
    """
    Separa peças para trocar ou reciclar das off-pieces que valem guardar.

    A peça só entra no descarte se não servir a nenhum guia do slot ou se for ruim para quem a usa.
    Peça equipada recebe `swap` (trocar); só peça solta recebe `salvage` (EXP).
    """
    import build_calculator as bc

    game_id = (game_id or "genshin").lower().strip()
    index = _GuideIndex(game_id, meta_data)
    discard: List[Dict[str, Any]] = []
    keep: List[Dict[str, Any]] = []

    for relic in relics:
        main_label = relic.get("main_stat", relic.get("main", "")) or ""
        main = bc.parse_main_stat(main_label)
        slot = bc.normalize_slot_name(relic.get("slot", ""), game_id)
        subs_line = _subs_line(relic.get("sub") or relic.get("substats") or relic.get("sub_stats") or [])
        info = bc.extract_relic_substats_data(subs_line)
        rarity = int(relic.get("rarity") or 5)
        rolls = bc.parse_substat_rolls(game_id, subs_line) if game_id in bc.GAME_ROLL_SPECS else []
        wearer = relic.get("character_name") or ""
        base = {
            "name": relic.get("name", "Relíquia Desconhecida"),
            "slot": relic.get("slot", ""),
            "main_stat": main_label,
            "substats": info["formatted_subs"],
            "character_name": wearer or None,
            "icon": relic.get("icon"),
        }

        is_fixed = slot in bc.FIXED_MAIN_SLOTS
        main_ok = is_fixed or not index.guides or index.accepts_main(slot, main)
        best = index.best(slot, main, rolls)
        wearer_guide = index.find(relic.get("character_id"), wearer)
        wearer_score = index.score(wearer_guide, slot, main, rolls) if wearer_guide else None

        kept = _keep_verdict(game_id, info, main_label, main, main_ok)
        if kept:
            keep.append({**base, "crit_value": info["cv"], **kept})
            continue

        has_guides = bool(index.guides)
        bad_for_wearer = wearer_score is not None and wearer_score < WEARER_MIN_SCORE
        # Sem guia nenhum, só dá para condenar peça sem um único sub ofensivo ou utilitário
        useful_any = [s for s in info["normalized_subs"] if s not in ("hp_flat", "atk_flat", "def_flat")]
        useless = best[0] < USELESS_SCORE if has_guides else (not useful_any and main in ("hp_pct", "def_pct"))
        serves_wearer = wearer_score is not None and wearer_score >= WEARER_MIN_SCORE
        if not bad_for_wearer and (serves_wearer or not useless):
            continue

        weights = (wearer_guide or {}).get("weights") or {}
        useful = [
            label for label, stat in zip(info["formatted_subs"], info["normalized_subs"]) if weights.get(stat, 0.0) > 0.3
        ]
        wearer_main_ok = not wearer_guide or index.tier(wearer_guide, slot, main) >= 0.6
        upgrades = _upgrade_count(game_id, subs_line, rarity, relic.get("sub_procs"))
        reason, reason_msg = _discard_reason(
            main_label, main_ok, useful, upgrades, rarity, wearer, wearer_score, wearer_main_ok, best
        )
        discard.append(
            {
                **base,
                "action": "swap" if wearer else "salvage",
                "reason": reason,
                "reason_msg": reason_msg,
                "recommendation": "Trocar" if wearer else "Converter em EXP ou Reciclar no Sintetizador",
                "score": wearer_score if wearer_score is not None else best[0],
                "best_score": best[0],
                "best_character": best[1] or None,
            }
        )

    keep.sort(key=lambda item: item["crit_value"] or 0.0, reverse=True)
    discard.sort(key=lambda item: item["score"])
    return {
        "game_id": game_id,
        "total_analyzed": len(relics),
        "good_relics_count": len(relics) - len(discard),
        "trash_count": len(discard),
        "trash_relics": discard,
        "coringa_count": len(keep),
        "coringa_relics": keep,
    }
