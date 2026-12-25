import asyncio
import os
import re
import json
import threading
import time
import urllib.parse
from typing import List, Dict, Any, Optional, Tuple

import database
from core.config import get_data_path, get_resource_path
from services.media_service import get_raw_url
from services.translation_service import traduzir_item
from extractor import clean_relic_name, sanitize_stat_name, clean_hoyoverse_desc
from static_data_manager import static_data_manager
from calculators.grading import score_to_grade
from calculators.stat_reader import split_speed
from build_calculator import (
    score_relic,
    compute_relic_substat_procs,
    get_meta_data,
    extract_weights_from_guide,
    normalize_char_name,
)
import meta_comparator
from core.atomic_io import atomic_write_json


# Cache em memória para Roster e Overview com TTL e invalidação inteligente
_ROSTER_CACHE: Dict[Tuple[str, str], Tuple[float, List[Dict[str, Any]]]] = {}
_OVERVIEW_CACHE: Optional[Tuple[float, Dict[str, Any]]] = None
_META_ENDGAME_HSR_PATH_CACHE: Optional[Dict[str, str]] = None
CACHE_TTL = 60.0
# O roster só muda em sync, troca de conta ou atualização dos guias, e todos chamam invalidate_roster_cache
ROSTER_CACHE_TTL = 900.0
_ROSTER_BUILD_LOCKS: Dict[str, threading.Lock] = {g: threading.Lock() for g in ("hsr", "genshin", "zzz")}
_ROSTER_GENERATION: Dict[str, int] = {"hsr": 0, "genshin": 0, "zzz": 0}

_RE_NON_ALNUM = re.compile(r"[^a-z0-9]")
_RE_NON_ALNUM_UNDER = re.compile(r"[^a-z0-9_]")
_RE_META_ENDGAME_LINE = re.compile(r"-\s*([^(\n]+?)\s*\(\d+★\s*([^-]+?)\s*-\s*([^\)]+?)\)")


def _resolve_static_file(filename: str) -> str:
    """Resolve arquivo em static_data priorizando get_data_path antes de get_resource_path."""
    rel = os.path.join("static_data", filename)
    data_p = get_data_path(rel)
    if os.path.exists(data_p):
        return data_p
    return get_resource_path(rel)


def invalidate_roster_cache(game_id: Optional[str] = None) -> None:
    """Invalida o cache em memória do roster, overview e manifestos para forçar atualização imediata."""
    global _ROSTER_CACHE, _OVERVIEW_CACHE, _MANIFESTS_CACHE, _META_ENDGAME_HSR_PATH_CACHE, _EQUIPMENT_EFFECTS_CACHE
    _OVERVIEW_CACHE = None
    # Um cálculo iniciado antes desta chamada não pode gravar o resultado antigo no cache
    for g in [game_id.lower().strip()] if game_id else list(_ROSTER_GENERATION):
        _ROSTER_GENERATION[g] = _ROSTER_GENERATION.get(g, 0) + 1
    if game_id:
        clean_g = game_id.lower().strip()
        keys_to_del = [k for k in _ROSTER_CACHE if k[0] == clean_g]
        for k in keys_to_del:
            _ROSTER_CACHE.pop(k, None)
        _MANIFESTS_CACHE.pop(clean_g, None)
        _EQUIPMENT_EFFECTS_CACHE.pop(clean_g, None)
        if clean_g == "hsr":
            _META_ENDGAME_HSR_PATH_CACHE = None
    else:
        _ROSTER_CACHE.clear()
        _MANIFESTS_CACHE.clear()
        _EQUIPMENT_EFFECTS_CACHE.clear()
        _META_ENDGAME_HSR_PATH_CACHE = None

    try:
        from services.team_matcher_service import invalidate_team_matcher_cache

        invalidate_team_matcher_cache(game_id)
    except Exception:
        pass


# Carrega elementos conhecidos de static_data
def _load_character_elements() -> Dict[str, Dict[str, str]]:
    elements_file = _resolve_static_file("character_elements.json")
    if os.path.exists(elements_file):
        try:
            with open(elements_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"[WARN] Erro ao ler character_elements.json: {e}")
    return {"genshin": {}, "zzz": {}}


CHARACTER_ELEMENTS = _load_character_elements()

_GENSHIN_CONST_CACHE = None
_HSR_EIDOLON_CACHE = None
_ALIASES_CACHE = None
_MANIFESTS_CACHE: Dict[str, Any] = {}
_HSR_SKILLS_CACHE = None
_GENSHIN_SKILLS_CACHE = None
_ZZZ_SKILLS_CACHE = None
_EQUIPMENT_EFFECTS_CACHE: Dict[str, Dict[str, Any]] = {}


def _get_equipment_effects_index(game_id: str) -> Dict[str, Dict[str, Dict[str, Any]]]:
    """Carrega e indexa o catálogo dinâmico static_data/{game_id}_equipment_effects.json (armas e conjuntos)."""
    g = (game_id or "").lower().strip()
    if g in _EQUIPMENT_EFFECTS_CACHE:
        return _EQUIPMENT_EFFECTS_CACHE[g]

    from scrapers.equipment_effects_scraper import load_saved_equipment_effects, normalize_equipment_key

    raw = load_saved_equipment_effects(g)
    weapons_idx: Dict[str, Dict[str, Any]] = {}
    sets_idx: Dict[str, Dict[str, Any]] = {}

    for k, entry in (raw.get("weapons") or {}).items():
        if not isinstance(entry, dict):
            continue
        norm_k = normalize_equipment_key(k) or normalize_equipment_key(entry.get("name", ""))
        if norm_k:
            weapons_idx[norm_k] = entry
        for al in entry.get("aliases") or []:
            al_k = normalize_equipment_key(al)
            if al_k and al_k not in weapons_idx:
                weapons_idx[al_k] = entry

    for k, entry in (raw.get("sets") or {}).items():
        if not isinstance(entry, dict):
            continue
        norm_k = normalize_equipment_key(k) or normalize_equipment_key(entry.get("name", ""))
        if norm_k:
            sets_idx[norm_k] = entry
        for al in entry.get("aliases") or []:
            al_k = normalize_equipment_key(al)
            if al_k and al_k not in sets_idx:
                sets_idx[al_k] = entry

    indexed = {"weapons": weapons_idx, "sets": sets_idx}
    _EQUIPMENT_EFFECTS_CACHE[g] = indexed
    return indexed


def _lookup_indexed_entry(index: Dict[str, Dict[str, Any]], query: str) -> Optional[Dict[str, Any]]:
    from scrapers.equipment_effects_scraper import normalize_equipment_key

    q_norm = normalize_equipment_key(query)
    if not q_norm or not index:
        return None
    if q_norm in index:
        return index[q_norm]
    if len(q_norm) >= 5:
        best = None
        best_delta = float("inf")
        for k, v in index.items():
            if q_norm in k or k in q_norm:
                delta = abs(len(k) - len(q_norm))
                if delta < best_delta:
                    best_delta = delta
                    best = v
        return best
    return None


def lookup_weapon_effect(game_id: str, weapon_name: str, rank: int = 1) -> Dict[str, Any]:
    """Busca a passiva e descrição da arma/cone/motor-W no catálogo dinâmico para o refinamento informado."""
    if not weapon_name:
        return {}
    idx = _get_equipment_effects_index(game_id).get("weapons", {})
    entry = _lookup_indexed_entry(idx, weapon_name)
    if not entry:
        return {}

    try:
        r_int = max(1, min(5, int(rank or 1)))
    except (TypeError, ValueError):
        r_int = 1

    ranks_map = entry.get("ranks") if isinstance(entry.get("ranks"), dict) else {}
    desc = ranks_map.get(str(r_int)) or ranks_map.get("1") or entry.get("desc") or ""
    return {
        "passive_name": clean_hoyoverse_desc(entry.get("passive_name") or ""),
        "desc": clean_hoyoverse_desc(desc),
        "rarity": entry.get("rarity"),
    }


def lookup_set_effect(game_id: str, set_name: str) -> Dict[str, Any]:
    """Busca os efeitos 2p/4p de um conjunto de artefatos/relíquias/discos no catálogo dinâmico."""
    if not set_name:
        return {}
    idx = _get_equipment_effects_index(game_id).get("sets", {})
    entry = _lookup_indexed_entry(idx, set_name)
    if not entry:
        return {}
    return {
        "name": entry.get("name") or set_name,
        "two_pc": clean_hoyoverse_desc(entry.get("two_pc") or ""),
        "four_pc": clean_hoyoverse_desc(entry.get("four_pc") or ""),
        "is_planar": bool(entry.get("is_planar", False)),
    }


_EMPTY_EQUIP_PREFIXES = (
    "nenhum",
    "nenhuma",
    "sem ",
    "não informado",
    "nao informado",
    "not equipped",
    "none",
)


def _is_empty_equip_label(text: str) -> bool:
    low = str(text or "").strip().lower()
    if not low:
        return True
    return any(low.startswith(p) for p in _EMPTY_EQUIP_PREFIXES)


def enrich_weapon_info(game_id: str, weapon: Any, weapon_clean_fallback: str = "") -> Optional[Dict[str, Any]]:
    """Enriquece o dicionário da arma com título da passiva e descrição completa do efeito."""
    if isinstance(weapon, dict) and weapon.get("name") and not _is_empty_equip_label(weapon.get("name", "")):
        w = dict(weapon)
    elif weapon_clean_fallback and not _is_empty_equip_label(weapon_clean_fallback):
        w = {"name": weapon_clean_fallback, "level": 1, "rank": 1, "icon": "", "rarity": 4}
    else:
        return None

    w_name = str(w.get("name") or "").strip()
    if not w_name:
        return w

    rank_val = w.get("rank") or 1
    cat = lookup_weapon_effect(game_id, w_name, rank=rank_val)
    if cat:
        if cat.get("passive_name") and not w.get("passive_name"):
            w["passive_name"] = cat["passive_name"]
        elif game_id == "hsr" and cat.get("passive_name"):
            w["passive_name"] = cat["passive_name"]

        # Em HSR, equip.desc do HoYoLAB é texto de lore; prioriza sempre a habilidade de combate S1..S5 do catálogo
        if game_id == "hsr" and cat.get("desc"):
            w["desc"] = cat["desc"]
        elif cat.get("desc") and not w.get("desc"):
            w["desc"] = cat["desc"]

        if not w.get("rarity") and cat.get("rarity"):
            w["rarity"] = cat["rarity"]

    if w.get("passive_name"):
        w["passive_name"] = clean_hoyoverse_desc(w["passive_name"])
    if w.get("desc"):
        w["desc"] = clean_hoyoverse_desc(w["desc"])
    return w


def _parse_set_label(raw_label: str) -> Tuple[int, str]:
    """Extrai (quantidade_de_pecas, nome_do_conjunto) de labels como '4p Ator Onírico' ou 'Ator Onírico (4 peças)'."""
    txt = str(raw_label or "").strip()
    m_prefix = re.match(r"^(\d+)\s*(?:p|pc|pcs|peças|pecas)\s+(.+)$", txt, re.IGNORECASE)
    if m_prefix:
        return int(m_prefix.group(1)), clean_relic_name(m_prefix.group(2).strip())
    m_suffix = re.match(r"^(.+?)\s*\((\d+)\s*(?:p|pc|pcs|peças|pecas)\)\s*$", txt, re.IGNORECASE)
    if m_suffix:
        return int(m_suffix.group(2)), clean_relic_name(m_suffix.group(1).strip())
    return 2, clean_relic_name(txt)


def enrich_sets_detail(
    game_id: str,
    sets_labels: Optional[List[str]],
    existing_detail: Optional[List[Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    """Retorna lista estruturada de conjuntos equipados com efeitos 2p e 4p (HoYoLAB + catálogo dinâmico)."""
    from scrapers.equipment_effects_scraper import normalize_equipment_key

    live_by_key: Dict[str, Dict[str, Any]] = {}
    for item in existing_detail or []:
        if not isinstance(item, dict):
            continue
        k = normalize_equipment_key(item.get("name") or "")
        if k:
            live_by_key[k] = item

    labels = list(sets_labels or [])
    if not labels and existing_detail:
        labels = [
            it.get("label") or f"{it.get('pieces', 2)}p {it.get('name', '')}".strip()
            for it in existing_detail
            if isinstance(it, dict) and (it.get("label") or it.get("name"))
        ]

    enriched: List[Dict[str, Any]] = []
    for raw_lbl in labels:
        if not raw_lbl or _is_empty_equip_label(str(raw_lbl)):
            continue
        pieces, set_name = _parse_set_label(str(raw_lbl))
        if not set_name or _is_empty_equip_label(set_name):
            continue
        k = normalize_equipment_key(set_name)
        live = live_by_key.get(k) or {}
        cat = lookup_set_effect(game_id, set_name)

        two_pc = clean_hoyoverse_desc(live.get("two_pc") or cat.get("two_pc") or "")
        four_pc = clean_hoyoverse_desc(live.get("four_pc") or cat.get("four_pc") or "")
        is_planar = bool(cat.get("is_planar", False) or (game_id == "hsr" and two_pc and not four_pc))

        enriched.append(
            {
                "label": str(raw_lbl).strip(),
                "name": set_name,
                "pieces": pieces,
                "two_pc": two_pc,
                "four_pc": four_pc,
                "is_planar": is_planar,
            }
        )
    return enriched


def _get_skills_cache(game_id: str) -> Dict[str, Any]:
    global _HSR_SKILLS_CACHE, _GENSHIN_SKILLS_CACHE, _ZZZ_SKILLS_CACHE
    if game_id == "hsr":
        if _HSR_SKILLS_CACHE is None:
            p = _resolve_static_file("hsr_skills.json")
            if os.path.exists(p):
                try:
                    with open(p, "r", encoding="utf-8") as f:
                        _HSR_SKILLS_CACHE = json.load(f)
                except Exception:
                    _HSR_SKILLS_CACHE = {}
            else:
                _HSR_SKILLS_CACHE = {}
        return _HSR_SKILLS_CACHE
    elif game_id == "genshin":
        if _GENSHIN_SKILLS_CACHE is None:
            p = _resolve_static_file("genshin_skills.json")
            if os.path.exists(p):
                try:
                    with open(p, "r", encoding="utf-8") as f:
                        _GENSHIN_SKILLS_CACHE = json.load(f)
                except Exception:
                    _GENSHIN_SKILLS_CACHE = {}
            else:
                _GENSHIN_SKILLS_CACHE = {}
        return _GENSHIN_SKILLS_CACHE
    elif game_id == "zzz":
        if _ZZZ_SKILLS_CACHE is None:
            p = _resolve_static_file("zzz_skills.json")
            if os.path.exists(p):
                try:
                    with open(p, "r", encoding="utf-8") as f:
                        _ZZZ_SKILLS_CACHE = json.load(f)
                except Exception:
                    _ZZZ_SKILLS_CACHE = {}
            else:
                _ZZZ_SKILLS_CACHE = {}
        return _ZZZ_SKILLS_CACHE
    return {}


def enrich_character_skills(game_id: str, char_name: str, skills: list) -> list:
    """Enriquece as habilidades com ícones oficiais e descrições completas detalhadas."""
    if not skills:
        return []
    enriched = []
    cache = _get_skills_cache(game_id)
    c_norm = normalize_char_name(char_name) if char_name else ""
    c_clean = re.sub(r"[^a-z0-9_]", "", (char_name or "").lower().replace(" ", "_"))

    for idx, s in enumerate(skills):
        sk = dict(s)
        s_name = (sk.get("name") or "").strip()
        s_lower = s_name.lower()

        # 1. Ícones oficiais para ZZZ
        if game_id == "zzz":
            if (
                not sk.get("icon")
                or "sparkles" in sk.get("icon", "")
                or "magic" in sk.get("icon", "")
                or sk.get("icon") == ""
            ):
                if "básico" in s_lower or "basico" in s_lower or idx == 0:
                    sk["icon"] = "/assets/skills/zzz/basic_attack.png"
                elif "esquiva" in s_lower:
                    sk["icon"] = "/assets/skills/zzz/dodge.png"
                elif "suporte" in s_lower or "assist" in s_lower:
                    sk["icon"] = "/assets/skills/zzz/assist.png"
                elif "especial" in s_lower:
                    sk["icon"] = "/assets/skills/zzz/special.png"
                elif "cadeia" in s_lower or "suprema" in s_lower:
                    sk["icon"] = "/assets/skills/zzz/ultimate.png"
                elif "passiva" in s_lower or "núcleo" in s_lower or "principal" in s_lower:
                    sk["icon"] = "/assets/skills/zzz/core.png"
                else:
                    sk["icon"] = "/assets/skills/zzz/basic_attack.png"

        # 2. Descrições completas
        if not sk.get("desc") or sk.get("desc") == "":
            if game_id == "hsr":
                entry = cache.get(s_lower)
                if not entry:
                    for k, v in cache.items():
                        if k in s_lower or s_lower in k:
                            entry = v
                            break
                if entry:
                    sk["desc"] = entry.get("desc", "")
                    if (not sk.get("icon") or "magic" in sk.get("icon", "")) and entry.get("icon"):
                        sk["icon"] = entry.get("icon")
            elif game_id == "genshin":
                by_name = cache.get("by_name", {})
                by_char = cache.get("by_char", {})
                entry = by_name.get(s_lower)
                if not entry:
                    char_talents = by_char.get(c_clean) or by_char.get(c_norm) or []
                    if char_talents and idx < len(char_talents):
                        entry = char_talents[idx]
                if entry:
                    sk["desc"] = entry.get("desc", "")
            elif game_id == "zzz":
                by_name = cache.get("by_name", {})
                by_char = cache.get("by_char", {})
                entry = by_name.get(s_lower)
                if not entry:
                    clean_name = (
                        re.sub(
                            r"^(Ataque Básico|Ataque Especial|Ataque Especial Reforçado|Esquiva|Ataque em Cadeia|Passiva Principal|Passiva de Núcleo|Assistência Reativa|Ataque de Suporte|Suporte):\s*",
                            "",
                            s_name,
                            flags=re.IGNORECASE,
                        )
                        .strip()
                        .lower()
                    )
                    entry = by_name.get(clean_name)
                if not entry:
                    char_skills_guide = by_char.get(c_clean) or by_char.get(c_norm) or []
                    if char_skills_guide:
                        for c_sk in char_skills_guide:
                            c_sk_lower = c_sk["name"].lower()
                            if s_lower in c_sk_lower or c_sk_lower in s_lower:
                                entry = c_sk
                                break
                            cats = [
                                ("básico", "básico"),
                                ("especial", "especial"),
                                ("esquiva", "esquiva"),
                                ("cadeia", "cadeia"),
                                ("passiva", "passiva"),
                                ("suporte", "suporte"),
                                ("assist", "assist"),
                            ]
                            for cat_a, cat_b in cats:
                                if cat_a in s_lower and cat_b in c_sk_lower:
                                    entry = c_sk
                                    break
                            if entry:
                                break
                if entry:
                    sk["desc"] = entry.get("desc", "")

        if sk.get("desc"):
            sk["desc"] = clean_hoyoverse_desc(sk["desc"])
        enriched.append(sk)
    return enriched


def _get_character_aliases() -> Dict[str, Dict[str, str]]:
    global _ALIASES_CACHE
    if _ALIASES_CACHE is None:
        p = _resolve_static_file("character_aliases.json")
        if os.path.exists(p):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    _ALIASES_CACHE = json.load(f)
            except Exception:
                _ALIASES_CACHE = {}
        else:
            _ALIASES_CACHE = {}
    return _ALIASES_CACHE


def _get_manifest(game_id: str) -> Dict[str, Any]:
    global _MANIFESTS_CACHE
    g_clean = game_id.lower().strip()
    if g_clean not in _MANIFESTS_CACHE:
        p = _resolve_static_file(f"{g_clean}_manifest.json")
        if os.path.exists(p):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    _MANIFESTS_CACHE[g_clean] = json.load(f).get("characters", {})
            except Exception:
                _MANIFESTS_CACHE[g_clean] = {}
        else:
            _MANIFESTS_CACHE[g_clean] = {}
    return _MANIFESTS_CACHE[g_clean]


# Mapa de sinônimos universais comuns (PT/EN) para ID base
_COMMON_SYNONYMS = {
    "genshin": {
        "childe": "10000033",
        "tartaglia": "10000033",
        "shogun raiden": "10000052",
        "raiden shogun": "10000052",
        "raiden": "10000052",
        "wanderer": "10000075",
        "andarilho": "10000075",
        "scaramouche": "10000075",
        "baizhu": "10000082",
        "furina": "10000089",
        "neuvillette": "10000087",
        "xianyun": "10000093",
        "arlecchino": "10000096",
        "mavuika": "10000106",
        "citlali": "10000107",
        "xilonen": "10000103",
        "chasca": "10000104",
    },
    "hsr": {
        "firefly": "1310",
        "vaga-lume": "1310",
        "vagalume": "1310",
        "luciernaga": "1310",
        "march 7th": "1001",
        "7 de março": "1001",
        "7demarco": "1001",
        "acheron": "1308",
        "aqueronte": "1308",
        "robin": "1309",
        "robin - summeretto": "1512",
        "robin summeretto": "1512",
        "feixiao": "1220",
        "aventurine": "1304",
        "aventurina": "1304",
        "sparkle": "1306",
        "dan heng il": "1213",
        "imbibitor lunae": "1213",
        "black swan": "1307",
        "cisne negro": "1307",
        "the herta": "1401",
        "a herta": "1401",
        "tingyun • fugue": "1225",
        "fuga": "1225",
    },
}


def fetch_fandom_shards_for_character(char_name: str, char_id: str = None) -> List[Dict[str, Any]]:
    """Busca dinamicamente fragmentos de eidolons na API da Fandom para novos personagens não catalogados."""
    if not char_name:
        return []
    clean_name = re.sub(r"[\(\)]", "", char_name).strip()
    candidates = [clean_name, clean_name.replace(" ", "_"), clean_name.title(), clean_name.title().replace(" ", "_")]
    for c_try in candidates:
        try:
            titles = [f"File:Character {c_try} Eidolon {i}.png" for i in range(1, 7)]
            titles_str = urllib.parse.quote("|".join(titles), safe="|:")
            url = f"https://honkai-star-rail.fandom.com/api.php?action=query&titles={titles_str}&prop=imageinfo&iiprop=url&format=json"
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
            with urllib.request.urlopen(req, timeout=4) as response:
                data = json.loads(response.read().decode("utf-8"))
                pages = data.get("query", {}).get("pages", {})
                shards = {}
                for pid, p in pages.items():
                    if "imageinfo" in p and p["imageinfo"]:
                        t = p.get("title", "")
                        m = re.search(r"Eidolon\s*(\d+)", t, re.IGNORECASE)
                        if m:
                            shards[int(m.group(1))] = p["imageinfo"][0]["url"]
                if len(shards) >= 1:
                    ranks = []
                    for pos in range(1, 7):
                        s_url = shards.get(pos, "")
                        ranks.append(
                            {"pos": pos, "name": f"Eidolon {pos}", "desc": "", "shard_icon": s_url, "icon": s_url}
                        )
                    return ranks
        except Exception:
            continue
    return []


def _find_best_substring_rank_entry(db: Dict[str, Any], c_norm: str, alias_val: str = "") -> Any:
    """Busca a entrada mais próxima em tamanho por substring no dicionário de constelações/eidolons."""
    if not db:
        return None

    queries = []
    if c_norm and len(c_norm) >= 4:
        queries.append(c_norm)
    if alias_val:
        a_norm = normalize_char_name(alias_val)
        if a_norm and len(a_norm) >= 4 and a_norm not in queries:
            queries.append(a_norm)

    best_entry = None
    best_delta = float("inf")
    for k, v in db.items():
        if not isinstance(k, str):
            continue
        k_lower = k.lower()
        for q in queries:
            if q in k_lower or k_lower in q:
                delta = abs(len(k_lower) - len(q))
                if delta < best_delta:
                    best_delta = delta
                    best_entry = v
    return best_entry


def get_static_ranks_for_character(
    game_id: str,
    char_id: str = None,
    char_name: str = None,
    element: str = None,
    allow_network: bool = False,
) -> List[Dict[str, Any]]:
    """Carrega dados e ícones estáticos de Constelações (Genshin) e Eidolons (HSR) em alta definição."""
    global _GENSHIN_CONST_CACHE, _HSR_EIDOLON_CACHE
    aliases = _get_character_aliases().get(game_id, {})
    manifest = _get_manifest(game_id)
    synonyms = _COMMON_SYNONYMS.get(game_id, {})

    if game_id == "genshin":
        if _GENSHIN_CONST_CACHE is None:
            p = _resolve_static_file("genshin_constellations.json")
            if os.path.exists(p):
                try:
                    with open(p, "r", encoding="utf-8") as f:
                        _GENSHIN_CONST_CACHE = json.load(f)
                except Exception:
                    _GENSHIN_CONST_CACHE = {}
            else:
                _GENSHIN_CONST_CACHE = {}

        db = _GENSHIN_CONST_CACHE
        res = None
        if char_id and str(char_id) in db:
            res = db[str(char_id)]
        elif char_name:
            c_norm = normalize_char_name(char_name)
            c_lower = char_name.lower().strip()

            # 1. Checa sinônimos diretos
            syn_id = synonyms.get(c_lower) or synonyms.get(c_norm)
            if syn_id and str(syn_id) in db:
                return [dict(item) for item in db[str(syn_id)]]

            # 2. Checa manifest
            man_entry = manifest.get(c_lower) or manifest.get(c_norm) or manifest.get(c_lower.replace(" ", "_"))
            if man_entry:
                hid = man_entry.get("hoyolab_id") or man_entry.get("id")
                if hid and str(hid) in db:
                    return [dict(item) for item in db[str(hid)]]

            alias_val = aliases.get(c_lower) or aliases.get(c_norm) or ""
            candidates = [c_norm, c_lower]
            if alias_val:
                candidates.extend([alias_val, normalize_char_name(alias_val), alias_val.replace("_", " ")])

            for cand in candidates:
                if cand in db:
                    res = db[cand]
                    break

            if not res:
                res = _find_best_substring_rank_entry(db, c_norm, alias_val)
        if res:
            return [dict(item) for item in res]

    elif game_id == "hsr":
        if _HSR_EIDOLON_CACHE is None:
            p = _resolve_static_file("hsr_eidolons.json")
            if os.path.exists(p):
                try:
                    with open(p, "r", encoding="utf-8") as f:
                        _HSR_EIDOLON_CACHE = json.load(f)
                except Exception:
                    _HSR_EIDOLON_CACHE = {}
            else:
                _HSR_EIDOLON_CACHE = {}

        db = _HSR_EIDOLON_CACHE
        res = None
        if char_id and str(char_id) in db:
            res = db[str(char_id)]
        elif char_name:
            c_norm = normalize_char_name(char_name)
            c_lower = char_name.lower().strip()

            # 1. Checa sinônimos diretos
            syn_id = synonyms.get(c_lower) or synonyms.get(c_norm)
            if syn_id and str(syn_id) in db:
                return [dict(item) for item in db[str(syn_id)]]

            # 2. Checa manifest
            man_entry = manifest.get(c_lower) or manifest.get(c_norm) or manifest.get(c_lower.replace(" ", "_"))
            if man_entry:
                hid = man_entry.get("hoyolab_id") or man_entry.get("id")
                if hid and str(hid) in db:
                    return [dict(item) for item in db[str(hid)]]

            alias_val = aliases.get(c_lower) or aliases.get(c_norm) or ""
            candidates = [c_norm, c_lower]
            if alias_val:
                candidates.extend([alias_val, normalize_char_name(alias_val), alias_val.replace("_", " ")])

            for cand in candidates:
                if cand in db:
                    res = db[cand]
                    break

            if not res:
                res = _find_best_substring_rank_entry(db, c_norm, alias_val)

        # Se não encontrou no cache local, só busca na API quando allow_network=True (não bloqueia async get_roster)
        if not res and char_name and allow_network:
            auto_ranks = fetch_fandom_shards_for_character(char_name, char_id)
            if auto_ranks:
                res = auto_ranks
                try:
                    if char_id:
                        _HSR_EIDOLON_CACHE[str(char_id)] = auto_ranks
                    _HSR_EIDOLON_CACHE[char_name.lower().strip()] = auto_ranks
                    p_path = get_data_path(os.path.join("static_data", "hsr_eidolons.json"))
                    atomic_write_json(p_path, _HSR_EIDOLON_CACHE)
                except Exception:
                    pass

        if res:
            ranks_list = [dict(item) for item in res]
            shards_dir = get_resource_path(os.path.join("assets", "shards", "hsr"))
            c_norm = normalize_char_name(char_name) if char_name else ""
            c_clean = re.sub(r"[^a-z0-9_]", "", (char_name or "").lower().replace(" ", "_"))
            for rk in ranks_list:
                pos = rk.get("pos", 1)
                candidates = [f"{c_clean}_{pos}.png", f"{c_norm}_{pos}.png", f"{char_id}_{pos}.png" if char_id else ""]
                for cand in candidates:
                    if cand and os.path.exists(os.path.join(shards_dir, cand)):
                        rk["icon"] = f"/assets/shards/hsr/{cand}"
                        rk["shard_icon"] = f"/assets/shards/hsr/{cand}"
                        break
            return ranks_list

    elif game_id == "zzz":
        ranks_list = []
        c_clean = re.sub(r"[^a-z0-9_]", "", (char_name or "").lower().replace(" ", "_"))
        focus_path = f"assets/mindscapes/zzz/focus/{c_clean}.png"
        has_focus = os.path.exists(get_resource_path(focus_path))
        for m_pos in range(1, 7):
            icon_url = (
                f"/assets/mindscapes/zzz/focus/{c_clean}.png" if has_focus else f"/assets/mindscapes/zzz/m{m_pos}.png"
            )
            ranks_list.append({"pos": m_pos, "name": f"Cinema Mental {m_pos}", "icon": icon_url, "desc": ""})
        return ranks_list

    return []


def parse_roster_md_fallback(game_id: str) -> List[Dict[str, Any]]:
    """Fallback de parsing a partir do arquivo Markdown se o banco SQLite estiver vazio."""
    md_path = f"{game_id}/roster_{game_id}.md"
    chars: List[Dict[str, Any]] = []
    if not os.path.exists(md_path):
        return chars

    genshin_elements = CHARACTER_ELEMENTS.get("genshin", {})
    zzz_elements = CHARACTER_ELEMENTS.get("zzz", {})

    try:
        with open(md_path, "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("|") and not line.startswith("| Personagem") and not line.startswith("| :---"):
                    parts = [p.strip() for p in line.split("|")]
                    if len(parts) >= 7:
                        cname = parts[1].replace("**", "").strip()
                        lvl_str = parts[2].replace("Nv.", "").strip()
                        try:
                            lvl = int(lvl_str)
                        except Exception:
                            lvl = 1
                        stars = parts[3].count("⭐")
                        if stars == 0:
                            stars = 5 if "5" in parts[3] else 4
                        c_str = parts[4].strip()
                        w_str = parts[5].strip()
                        w_name, w_lvl, w_rank = w_str, 90, 1
                        w_m = re.search(r"^(.*?)\s*\(Nv\.\s*(\d+),\s*R(\d+)\)$", w_str)
                        if w_m:
                            w_name = w_m.group(1).strip()
                            w_lvl = int(w_m.group(2))
                            w_rank = int(w_m.group(3))

                        elem = "Anemo"
                        if game_id == "genshin":
                            elem = genshin_elements.get(cname.lower(), "Anemo")
                        elif game_id == "zzz":
                            elem = zzz_elements.get(cname.lower(), "PHYSICAL")

                        chars.append(
                            {
                                "id": "",
                                "uid": "",
                                "name": cname,
                                "level": lvl,
                                "rarity": stars,
                                "rank_str": c_str,
                                "element": elem,
                                "icon": f"/api/proxy_image?url=https%3A%2F%2Fenka.network%2Fui%2FUI_AvatarIcon_{cname}.png",
                                "gacha_art": None,
                                "weapon": {"name": w_name, "level": w_lvl, "rank": w_rank, "icon": ""}
                                if w_name and w_name != "Nenhuma"
                                else None,
                                "relics": [],
                            }
                        )
    except Exception as e:
        print(f"Aviso ao realizar parse de fallback do MD para {game_id}: {e}")
    return chars


def get_hsr_effective_id(char: Any, hsr_roster: Optional[List[Dict[str, Any]]] = None) -> str:
    """Detecta com precisão o ID efetivo (incluindo skins 1501..1515, 1414) para Honkai: Star Rail."""
    from extractor import resolve_hsr_variant_id

    if isinstance(char, dict):
        c_name = str(char.get("name") or "")
        c_id = str(char.get("id") or char.get("character_id") or "")
        c_icon = str(char.get("icon") or "")
        c_gacha = str(char.get("gacha_art") or "")
        costumes = char.get("costumes") or char.get("skins") or char.get("outfits") or []
        costume_id = char.get("costume_id") or char.get("skin_id") or char.get("outfit_id")
    else:
        c_name = str(getattr(char, "name", ""))
        c_id = str(getattr(char, "id", ""))
        c_icon = str(getattr(char, "icon", getattr(char, "image", "")))
        c_gacha = str(getattr(char, "gacha_art", ""))
        costumes = getattr(char, "costumes", getattr(char, "skins", getattr(char, "outfits", []))) or []
        costume_id = getattr(char, "costume_id", getattr(char, "skin_id", getattr(char, "outfit_id", None)))

    resolved = resolve_hsr_variant_id(
        name=c_name,
        char_id=c_id,
        icon=c_icon,
        image=c_gacha,
        costumes=costumes,
        costume_id=costume_id,
    )
    if resolved and str(resolved).isdigit():
        return str(resolved)

    # 5. Busca no banco e manifestos se c_id estiver ausente ou não numérico
    if not c_id or not str(c_id).isdigit():
        c_norm = normalize_char_name(c_name)
        c_lower = c_name.lower().strip()
        c_clean = _RE_NON_ALNUM.sub("", c_lower)

        # Carrega roster HSR uma única vez por chamada
        if hsr_roster is None:
            try:
                hsr_roster = database.get_roster_data("hsr") or []
            except Exception:
                hsr_roster = []

        # 5.1 Busca exata no banco SQLite local (Roster)
        for c in hsr_roster:
            cn = c.get("name", "")
            if _RE_NON_ALNUM.sub("", cn.lower()) == c_clean:
                cid = str(c.get("id") or c.get("character_id") or "")
                if cid and cid.isdigit():
                    return cid

        # 5.2 Busca exata no manifesto de metadados HSR
        man = _get_manifest("hsr")
        for k, v in man.items():
            k_clean = _RE_NON_ALNUM.sub("", k)
            v_name_clean = _RE_NON_ALNUM.sub("", v.get("name", "").lower())
            if k == c_lower or k == c_norm or k_clean == c_clean or v_name_clean == c_clean:
                hid = str(v.get("hoyolab_id") or v.get("id") or "")
                if hid and hid.isdigit():
                    return hid

        # 5.3 Busca no cache de Eidolons
        try:
            global _HSR_EIDOLON_CACHE
            if _HSR_EIDOLON_CACHE is None:
                p = _resolve_static_file("hsr_eidolons.json")
                if os.path.exists(p):
                    with open(p, "r", encoding="utf-8") as f:
                        _HSR_EIDOLON_CACHE = json.load(f)
            if _HSR_EIDOLON_CACHE:
                ranks = _HSR_EIDOLON_CACHE.get(c_lower) or _HSR_EIDOLON_CACHE.get(c_norm)
                if ranks:
                    for k, v in _HSR_EIDOLON_CACHE.items():
                        if k.isdigit() and v == ranks:
                            return k
        except Exception:
            pass

        # 5.4 Busca parcial / por aproximação no Roster local (reutilizando hsr_roster)
        if len(c_clean) >= 3:
            for c in hsr_roster:
                cn = c.get("name", "")
                cn_clean = _RE_NON_ALNUM.sub("", cn.lower())
                if c_clean in cn_clean or cn_clean in c_clean:
                    cid = str(c.get("id") or c.get("character_id") or "")
                    if cid and cid.isdigit():
                        return cid

        # 5.5 Busca parcial no manifesto HSR
        if len(c_clean) >= 3:
            for k, v in man.items():
                k_clean = _RE_NON_ALNUM.sub("", k)
                v_name_clean = _RE_NON_ALNUM.sub("", v.get("name", "").lower())
                if c_clean in k_clean or k_clean in c_clean or c_clean in v_name_clean or v_name_clean in c_clean:
                    hid = str(v.get("hoyolab_id") or v.get("id") or "")
                    if hid and hid.isdigit():
                        return hid

    return c_id


def enrich_ex_ranks(ex_ranks: Any) -> List[Dict[str, Any]]:
    """Normaliza descrições e aplica proxy seguro de imagens para Affinitive Eidolons (ex_ranks)."""
    if not isinstance(ex_ranks, list):
        return []
    enriched: List[Dict[str, Any]] = []
    for er in ex_ranks:
        if not isinstance(er, dict):
            continue
        item = dict(er)
        if item.get("desc"):
            item["desc"] = clean_hoyoverse_desc(item["desc"])
        if item.get("icon"):
            raw_icon = get_raw_url(item["icon"])
            if raw_icon.startswith("http"):
                item["icon"] = f"/api/proxy_image?url={urllib.parse.quote(raw_icon, safe='')}"
        item.setdefault("pos", 0)
        item.setdefault("name", "Affinitive Eidolon")
        item["is_unlocked"] = bool(item.get("is_unlocked", False))
        item.setdefault("type", "affinitive")
        enriched.append(item)
    return enriched


def _get_hsr_meta_endgame_paths() -> Dict[str, str]:
    """Lê e cacheia os caminhos de HSR a partir de hsr/meta_endgame_hsr.md uma única vez."""
    global _META_ENDGAME_HSR_PATH_CACHE
    if _META_ENDGAME_HSR_PATH_CACHE is not None:
        return _META_ENDGAME_HSR_PATH_CACHE

    parsed: Dict[str, str] = {}
    meta_path = os.path.join(database.BASE_DIR, "hsr", "meta_endgame_hsr.md")
    if os.path.exists(meta_path):
        try:
            with open(meta_path, "r", encoding="utf-8") as mf:
                for line in mf:
                    if line.startswith("-") and "(" in line and "★" in line:
                        m_cand = _RE_META_ENDGAME_LINE.search(line)
                        if m_cand:
                            cand_clean = _RE_NON_ALNUM.sub("", m_cand.group(1).lower())
                            raw_p = m_cand.group(3).strip()
                            clean_p = re.split(r"[\s\(]", raw_p)[0].strip()
                            if cand_clean and clean_p:
                                parsed[cand_clean] = clean_p.capitalize()
        except Exception:
            pass
    _META_ENDGAME_HSR_PATH_CACHE = parsed
    return _META_ENDGAME_HSR_PATH_CACHE


async def get_roster(game_id: str) -> List[Dict[str, Any]]:
    """Retorna e enriquece os dados dos personagens salvos no roster local."""
    game_id = game_id.lower().strip()
    if game_id not in ["hsr", "genshin", "zzz"]:
        raise ValueError("Jogo inválido. Escolha 'hsr', 'genshin' ou 'zzz'.")

    # São centenas de ms de CPU e SQLite: no event loop, congelariam todas as outras rotas
    return await asyncio.to_thread(_get_roster_sync, game_id)


def _get_roster_sync(game_id: str) -> List[Dict[str, Any]]:
    """Roster do cache ou recalculado, um cálculo por jogo de cada vez."""
    cache_key = (game_id, str(database.get_active_uid(game_id) or ""))

    def cached() -> Optional[List[Dict[str, Any]]]:
        entry = _ROSTER_CACHE.get(cache_key)
        return entry[1] if entry and time.time() - entry[0] < ROSTER_CACHE_TTL else None

    hit = cached()
    if hit is not None:
        return hit
    with _ROSTER_BUILD_LOCKS[game_id]:
        hit = cached()
        if hit is not None:
            return hit
        generation = _ROSTER_GENERATION[game_id]
        data = _build_roster(game_id)
        if generation == _ROSTER_GENERATION[game_id]:
            _ROSTER_CACHE[cache_key] = (time.time(), data)
        return data


def _build_roster(game_id: str) -> List[Dict[str, Any]]:
    """Carrega o roster salvo e aplica notas, artes, habilidades e metas do guia."""
    data = None
    # 1. Tenta carregar do SQLite primeiro
    try:
        data = database.get_roster_data(game_id)
    except Exception as e:
        print(f"Aviso ao carregar roster do SQLite para {game_id}: {e}")

    # 2. Se não carregou do SQLite, tenta do JSON
    if not data:
        json_path = f"{game_id}/roster_data_{game_id}.json"
        if not os.path.exists(json_path):
            json_path = get_data_path(json_path)
        if os.path.exists(json_path):
            try:
                with open(json_path, "r", encoding="utf-8") as jf:
                    data = json.load(jf)
            except Exception as e:
                raise RuntimeError(f"Erro ao carregar banco de dados local: {e}")

    # 3. Fallback de emergência APENAS se SQLite e JSON estiverem totalmente vazios
    if not data:
        data = parse_roster_md_fallback(game_id)

    if data:
        # Enriquece gacha_art e ex_ranks do JSON se faltar no banco
        json_path = f"{game_id}/roster_data_{game_id}.json"
        json_map = {}
        json_ex_ranks_map = {}
        if os.path.exists(json_path):
            try:
                with open(json_path, "r", encoding="utf-8") as jf:
                    jdata = json.load(jf)
                    for jc in jdata:
                        if jc.get("name"):
                            if jc.get("gacha_art"):
                                json_map[jc["name"]] = jc["gacha_art"]
                            if jc.get("ex_ranks"):
                                json_ex_ranks_map[jc["name"]] = jc["ex_ranks"]
            except Exception:
                pass

        # Pondera e calcula as notas de cada relíquia do roster e a nota geral da build
        max_slots = 5 if game_id == "genshin" else 6
        meta_db = get_meta_data(game_id)
        manifest = _get_manifest(game_id)
        aliases = _get_character_aliases().get(game_id, {})
        for char in data:
            if char.get("name") in json_map and json_map[char["name"]]:
                char["gacha_art"] = json_map[char["name"]]
            if not char.get("ex_ranks") and char.get("name") in json_ex_ranks_map:
                char["ex_ranks"] = json_ex_ranks_map[char["name"]]
            char["ex_ranks"] = enrich_ex_ranks(char.get("ex_ranks") or [])

            # Garante fallback de gacha_art em HD para HSR (Skins e Eidolons screen art), ZZZ e skins do Genshin
            if game_id == "hsr":
                orig_gacha = char.get("gacha_art") or ""
                raw_gacha = get_raw_url(orig_gacha)
                char_id_val = get_hsr_effective_id(char, hsr_roster=data) or str(
                    char.get("id") or char.get("character_id") or ""
                )
                if char_id_val:
                    char["id"] = char_id_val
                    char["character_id"] = char_id_val
                    eidolon_url = f"https://raw.githubusercontent.com/Mar-7th/StarRailRes/master/image/character_preview/{char_id_val}.png"
                    portrait_url = f"https://raw.githubusercontent.com/Mar-7th/StarRailRes/master/image/character_portrait/{char_id_val}.png"
                    char["eidolon_art"] = eidolon_url

                    if "avatar_skin_image" in raw_gacha:
                        char["portrait"] = raw_gacha
                        char["splash_art"] = raw_gacha
                        char["gacha_art"] = raw_gacha
                    elif (
                        char_id_val in ["1505", "1501"]
                        or "evanescia" in str(char.get("name", "")).lower()
                        or "sparxie" in str(char.get("name", "")).lower()
                    ):
                        skin_id = (
                            "1505"
                            if (char_id_val == "1505" or "evanescia" in str(char.get("name", "")).lower())
                            else "1501"
                        )
                        hoyolab_skin = f"https://act-webstatic.hoyoverse.com/game_record/hkrpg/custom/avatar_skin_image/{skin_id}@2x.png"
                        char["portrait"] = hoyolab_skin
                        char["splash_art"] = hoyolab_skin
                        char["gacha_art"] = hoyolab_skin
                    else:
                        char["portrait"] = portrait_url
                        char["splash_art"] = portrait_url
                        char["gacha_art"] = orig_gacha if orig_gacha and "avatar_image" in orig_gacha else portrait_url
            elif game_id == "zzz":
                from extractor import get_zzz_prydwen_slug

                icon_str = get_raw_url(char.get("icon") or "")
                g_art_str = get_raw_url(char.get("gacha_art") or "")
                check_str = icon_str + " " + g_art_str
                match = re.search(r"(?:role_square_avatar|role_vertical_painting)_(\d+)_(\d{7,})\.png", check_str)
                if match:
                    base_id, skin_id = match.group(1), match.group(2)
                    char["gacha_art"] = (
                        f"https://act-webstatic.hoyoverse.com/game_record/zzzv2/role_vertical_painting/role_vertical_painting_{base_id}_{skin_id}.png"
                    )
                else:
                    slug = get_zzz_prydwen_slug(char.get("name", ""), char_id=char.get("id"))
                    if slug:
                        char["gacha_art"] = (
                            f"https://cdn.prydwen.gg/images/zenless-zone-zero/characters/{slug}_full.webp"
                        )
            elif game_id == "genshin":
                from extractor import sanitize_genshin_url

                if char.get("icon"):
                    char["icon"] = sanitize_genshin_url(char["icon"])
                if char.get("gacha_art"):
                    char["gacha_art"] = sanitize_genshin_url(char["gacha_art"])

                raw_g_art = get_raw_url(char.get("gacha_art") or "")
                raw_c_icon = get_raw_url(char.get("icon") or "")
                combined_check = raw_c_icon + " " + raw_g_art

                skin_match = re.search(r"(UI_AvatarIcon_[A-Za-z0-9_]+Costume[A-Za-z0-9_]*)", combined_check)
                if skin_match:
                    skin_fn = skin_match.group(1)
                    char["gacha_art"] = (
                        f"https://enka.network/ui/{skin_fn.replace('UI_AvatarIcon_', 'UI_Costume_')}.png"
                    )
                    if not raw_c_icon or "UI_AvatarIcon_" not in raw_c_icon:
                        char["icon"] = f"https://enka.network/ui/{skin_fn}.png"

            # Garante proxy interno para URLs de imagem externas evitando 403 Forbidden e duplicação
            if char.get("icon"):
                raw_icon = get_raw_url(char["icon"])
                if raw_icon.startswith("http"):
                    char["icon"] = f"/api/proxy_image?url={urllib.parse.quote(raw_icon, safe='')}"
            if char.get("gacha_art"):
                raw_gacha = get_raw_url(char["gacha_art"])
                if raw_gacha.startswith("http"):
                    char["gacha_art"] = f"/api/proxy_image?url={urllib.parse.quote(raw_gacha, safe='')}"
            if char.get("eidolon_art"):
                raw_eid = get_raw_url(char["eidolon_art"])
                if raw_eid.startswith("http"):
                    char["eidolon_art"] = f"/api/proxy_image?url={urllib.parse.quote(raw_eid, safe='')}"
            if char.get("portrait"):
                raw_port = get_raw_url(char["portrait"])
                if raw_port.startswith("http"):
                    char["portrait"] = f"/api/proxy_image?url={urllib.parse.quote(raw_port, safe='')}"
            if char.get("splash_art"):
                raw_spl = get_raw_url(char["splash_art"])
                if raw_spl.startswith("http"):
                    char["splash_art"] = f"/api/proxy_image?url={urllib.parse.quote(raw_spl, safe='')}"
            if isinstance(char.get("weapon"), dict) and char["weapon"].get("icon"):
                raw_w_icon = get_raw_url(char["weapon"]["icon"])
                if raw_w_icon.startswith("http"):
                    char["weapon"]["icon"] = f"/api/proxy_image?url={urllib.parse.quote(raw_w_icon, safe='')}"

            # Enriquece e aplica proxy aos ícones das habilidades (skills)
            skills = char.get("skills") or []
            for sk in skills:
                if sk.get("icon"):
                    raw_s_icon = get_raw_url(sk["icon"])
                    if raw_s_icon.startswith("http"):
                        sk["icon"] = f"/api/proxy_image?url={urllib.parse.quote(raw_s_icon, safe='')}"
            char["skills"] = skills

            # Enriquece e aplica proxy aos ícones de constelações / eidolons / mindscapes (ranks)
            ranks = char.get("ranks") or char.get("constellations") or char.get("mindscapes") or []
            c_name = char.get("name") or ""
            char_id_val = str(char.get("id") or char.get("character_id") or "")
            char_elem = str(char.get("element") or "").lower()
            rank_str_val = char.get("rank_str", "C0")
            m_rank = re.search(r"\d+", str(rank_str_val))
            char_rank_num = int(m_rank.group(0)) if m_rank else 0

            static_ranks = get_static_ranks_for_character(game_id, char_id_val, c_name, char_elem)

            if not ranks:
                name_prefix = (
                    "Constelação" if game_id == "genshin" else ("Cinema Mental" if game_id == "zzz" else "Eidolon")
                )
                ranks = []
                for p in range(1, 7):
                    s_rk = static_ranks[p - 1] if len(static_ranks) >= p else {}
                    rk_icon = s_rk.get("icon", "")
                    rk_name = s_rk.get("name", f"{name_prefix} {p}")
                    if not rk_icon and char_elem:
                        rk_icon = f"/assets/elements/{game_id}_{char_elem}.png?v=2"
                    ranks.append(
                        {
                            "pos": p,
                            "name": rk_name,
                            "icon": rk_icon,
                            "desc": s_rk.get("desc", ""),
                            "is_unlocked": p <= char_rank_num,
                        }
                    )
            else:
                for idx, rk in enumerate(ranks):
                    if len(static_ranks) > idx:
                        if (
                            not rk.get("icon")
                            or rk.get("icon") == ""
                            or (game_id == "hsr" and static_ranks[idx].get("icon"))
                        ):
                            rk["icon"] = static_ranks[idx]["icon"]
                        if (
                            not rk.get("name")
                            or "Constelação" in rk.get("name", "")
                            or re.match(r"^(Eidolon|Mindscape|Constelação)\s*\d+$", rk.get("name", ""), re.IGNORECASE)
                        ):
                            if static_ranks[idx].get("name"):
                                rk["name"] = static_ranks[idx]["name"]
                        if not rk.get("desc") and static_ranks[idx].get("desc"):
                            rk["desc"] = static_ranks[idx]["desc"]
                    if not rk.get("icon") and char_elem:
                        rk["icon"] = f"/assets/elements/{game_id}_{char_elem}.png?v=2"

            for rk in ranks:
                if rk.get("icon"):
                    raw_rk_icon = get_raw_url(rk["icon"])
                    if raw_rk_icon.startswith("http"):
                        rk["icon"] = f"/api/proxy_image?url={urllib.parse.quote(raw_rk_icon, safe='')}"
            char["ranks"] = ranks
            char["constellations"] = ranks
            char["mindscapes"] = ranks

            char_id_val = str(char.get("id") or char.get("character_id") or "")
            c_name = char.get("name") or ""
            char_meta = (
                meta_db.get(char_id_val)
                or meta_db.get(c_name.lower())
                or meta_db.get(normalize_char_name(c_name))
                or {}
            )
            if char_meta:
                char["substats_priority"] = char_meta.get("substats_priority", [])
                char["substats_source"] = char_meta.get("substats_source", "guide")
                char["recommended_weights"] = extract_weights_from_guide(game_id, char_id_val)

            # Enriquece caminho (Path/Specialty) e elemento a partir do manifesto se ausente
            c_slug = (
                aliases.get(c_name.lower())
                or aliases.get(normalize_char_name(c_name))
                or c_name.lower().replace(" ", "_")
            )
            man_entry = (
                manifest.get(c_name.lower().replace(" ", "_"))
                or manifest.get(c_slug)
                or manifest.get(char_id_val)
                or manifest.get(c_name.lower())
                or {}
            )
            if man_entry:
                if not char.get("path"):
                    char["path"] = (
                        man_entry.get("path")
                        or man_entry.get("weapon")
                        or man_entry.get("weapon_type")
                        or man_entry.get("specialty")
                    )
                if not char.get("weapon_type"):
                    char["weapon_type"] = man_entry.get("weapon_type") or man_entry.get("weapon")
                if not char.get("specialty"):
                    char["specialty"] = man_entry.get("specialty") or man_entry.get("path")
                if not char.get("element") and man_entry.get("element"):
                    char["element"] = man_entry.get("element")

            if game_id == "genshin":
                if not char.get("weapon_type"):
                    w_name = (
                        (char.get("weapon") or {}).get("name")
                        if isinstance(char.get("weapon"), dict)
                        else char.get("weapon_name")
                    )
                    if w_name:
                        w_lower = str(w_name).lower()
                        if any(k in w_lower for k in ["arco", "bow", "cordas"]):
                            char["weapon_type"] = "Bow"
                        elif any(
                            k in w_lower
                            for k in [
                                "lança",
                                "lanca",
                                "spear",
                                "polearm",
                                "borla",
                                "subjugadora",
                                "perdição",
                                "perdicao",
                                "dragão",
                                "dragao",
                            ]
                        ):
                            char["weapon_type"] = "Polearm"
                        elif any(
                            k in w_lower
                            for k in [
                                "espadão",
                                "espadao",
                                "claymore",
                                "grande espada",
                                "túmulo",
                                "tumulo",
                            ]
                        ):
                            char["weapon_type"] = "Claymore"
                        elif any(
                            k in w_lower
                            for k in [
                                "espada",
                                "sword",
                                "lâmina",
                                "lamina",
                                "cortadora",
                                "farpa",
                                "espinho",
                                "chuva floral",
                            ]
                        ):
                            char["weapon_type"] = "Sword"
                        elif any(
                            k in w_lower
                            for k in [
                                "catalisador",
                                "catalyst",
                                "guia",
                                "sinfonia",
                                "contos",
                                "atlas",
                                "oração",
                                "oracao",
                                "olho",
                                "éditos",
                                "editos",
                                "memórias",
                                "memorias",
                            ]
                        ):
                            char["weapon_type"] = "Catalyst"
                if not char.get("path"):
                    char["path"] = char.get("weapon_type")
            elif game_id == "hsr":
                if not char.get("path"):
                    if "desbravador" in c_name.lower() or "trailblazer" in c_name.lower():
                        elem = (char.get("element") or "").lower()
                        if "fire" in elem or "fogo" in elem:
                            char["path"] = "Preservation"
                        elif "imaginary" in elem or "imaginário" in elem or "imaginario" in elem:
                            char["path"] = "Harmony"
                        elif "ice" in elem or "gelo" in elem:
                            char["path"] = "Remembrance"
                        elif "lightning" in elem or "raio" in elem or "elétrico" in elem:
                            char["path"] = "Erudition"
                        elif "wind" in elem or "vento" in elem:
                            char["path"] = "The Hunt"
                        elif "quantum" in elem or "quântico" in elem or "quantico" in elem:
                            char["path"] = "Nihility"
                        else:
                            char["path"] = "Destruction"
                    else:
                        prof = static_data_manager.get_character_profile("hsr", c_name)
                        if prof and prof.get("path"):
                            char["path"] = prof["path"]
                        else:
                            c_clean = _RE_NON_ALNUM.sub("", c_name.lower())
                            man_entry = manifest.get(c_name.lower().strip())
                            if man_entry and man_entry.get("path"):
                                char["path"] = man_entry["path"]
                            else:
                                meta_paths = _get_hsr_meta_endgame_paths()
                                if c_clean in meta_paths:
                                    char["path"] = meta_paths[c_clean]
                                elif len(c_clean) >= 3:
                                    for cand_clean, cand_path in meta_paths.items():
                                        if c_clean in cand_clean or cand_clean in c_clean:
                                            char["path"] = cand_path
                                            break

            # Garante que raridade e passiva da arma estejam definidas
            if isinstance(char.get("weapon"), dict):
                if not char["weapon"].get("rarity"):
                    char["weapon"]["rarity"] = database.get_weapon_rarity(game_id, char["weapon"].get("name", ""))
                enriched_w = enrich_weapon_info(game_id, char["weapon"])
                if enriched_w:
                    char["weapon"] = enriched_w

            # Garante que conjuntos com efeito ativo e detalhes 2p/4p estejam definidos
            if not char.get("sets"):
                if char.get("raw_md"):
                    char["sets"] = database.parse_sets_from_raw_md(char["raw_md"])
                else:
                    char["sets"] = []
            char["sets_detail"] = enrich_sets_detail(game_id, char.get("sets"), char.get("sets_detail"))

            relic_scores = []
            relics = char.get("relics") or char.get("artifacts") or char.get("discs") or []
            for relic in relics:
                if not relic.get("rarity"):
                    relic["rarity"] = 5
                if "name" in relic:
                    relic["name"] = clean_relic_name(relic["name"])
                if "main" in relic:
                    relic["main"] = sanitize_stat_name(relic["main"])
                if "sub" in relic and relic["sub"]:
                    subs_list = [sanitize_stat_name(s.strip()) for s in str(relic["sub"]).split(",") if s.strip()]
                    relic["sub"] = ", ".join(subs_list)
                if relic.get("icon"):
                    raw_r_icon = get_raw_url(relic["icon"])
                    if raw_r_icon.startswith("http"):
                        relic["icon"] = f"/api/proxy_image?url={urllib.parse.quote(raw_r_icon, safe='')}"

                grade, score = score_relic(
                    game_id=game_id,
                    char_id=char_id_val,
                    slot=str(relic.get("slot", "")),
                    main_stat=relic.get("main") or relic.get("main_stat") or "",
                    substats_str=relic.get("sub", ""),
                )
                relic["grade"] = grade
                relic["score"] = score
                relic["substats_detail"] = compute_relic_substat_procs(
                    game_id=game_id,
                    substats_str=relic.get("sub", ""),
                    rarity=int(relic.get("rarity") or 5),
                    exact_procs=relic.get("sub_procs"),
                )
                relic_scores.append(score)

            equipped_count = len(relic_scores)
            if relic_scores and max_slots > 0:
                avg_score = round(sum(relic_scores) / max_slots, 1)
            else:
                avg_score = 0.0

            overall_grade = score_to_grade(avg_score)

            if game_id == "hsr":
                char["speed_split"] = split_speed(char)
            char["overall_score"] = avg_score
            char["overall_grade"] = overall_grade
            char["equipped_pieces"] = equipped_count
            char["max_pieces"] = max_slots
        return data

    return []


def get_character_build_detail(game_id: str, char_name: str) -> str:
    """Busca o detalhe textual da build do personagem a partir do SQLite ou do arquivo Markdown."""
    try:
        db_md = database.get_character_build_md(game_id, char_name)
        if db_md:
            return db_md
    except Exception as e:
        print(f"Erro ao buscar build no SQLite para {char_name}: {e}")

    filepath = f"{game_id}/roster_{game_id}.md"
    if not os.path.exists(filepath):
        return ""
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()
        pattern = rf"(\*\*(?:Personagem|Agente):\*\*\s*{re.escape(char_name)}\s*(?:\||$|\r?\n).*?)(?=\n\*\*(?:Personagem|Agente):\*\*|\n## |\Z)"
        match = re.search(pattern, content, re.DOTALL | re.I)
        if match:
            return match.group(1).strip()
    except Exception as e:
        print(f"Erro ao buscar detalhes da build de {char_name}: {e}")
    return ""


def _load_roster_json_records(game_id: str) -> List[Dict[str, Any]]:
    """Carrega registros do arquivo roster_data_{game_id}.json (CWD ou diretório de dados)."""
    rel_path = f"{game_id}/roster_data_{game_id}.json"
    json_path = rel_path if os.path.exists(rel_path) else get_data_path(rel_path)
    if not os.path.exists(json_path):
        return []
    try:
        with open(json_path, "r", encoding="utf-8", errors="ignore") as jf:
            loaded = json.load(jf)
        return loaded if isinstance(loaded, list) else []
    except Exception:
        return []


def _match_character_in_roster(
    roster: List[Dict[str, Any]], char_name: str, game_id: str
) -> Optional[Dict[str, Any]]:
    """Encontra um personagem no roster por nome exato/normalizado, sinônimo de ID ou substring mais próxima."""
    if not roster:
        return None
    c_norm = normalize_char_name(char_name)
    c_lower = char_name.lower().strip()
    syn_id = _COMMON_SYNONYMS.get(game_id, {}).get(c_lower) or _COMMON_SYNONYMS.get(game_id, {}).get(c_norm)

    for c in roster:
        cand_name = c.get("name", "")
        if cand_name.lower().strip() == c_lower or normalize_char_name(cand_name) == c_norm:
            return c

    if syn_id:
        for c in roster:
            cand_name = c.get("name", "")
            cand_id = str(c.get("id") or c.get("character_id") or "")
            if cand_id == str(syn_id) or normalize_char_name(cand_name) == str(syn_id):
                return c

    if len(c_norm) >= 3:
        best_match = None
        best_delta = float("inf")
        for c in roster:
            cand_name = c.get("name", "")
            cand_norm = normalize_char_name(cand_name)
            cand_lower = cand_name.lower().strip()
            if c_norm in cand_norm or cand_norm in c_norm or c_lower in cand_lower or cand_lower in c_lower:
                delta = abs(len(cand_lower) - len(c_lower))
                if delta < best_delta:
                    best_delta = delta
                    best_match = c
        return best_match

    return None


def _format_build_pieces(
    game_id: str, c_id_val: str, raw_relics: List[Dict[str, Any]]
) -> Tuple[List[Dict[str, Any]], List[float]]:
    """Normaliza slots e pontua as peças equipadas de um personagem."""
    pieces: List[Dict[str, Any]] = []
    scores: List[float] = []
    for r in raw_relics or []:
        slot = r.get("slot", "")
        slot_clean = slot
        slot_lower = slot.lower()
        if game_id == "genshin":
            if slot in ["1", "flor", "flower"]:
                slot_clean = "Flor"
            elif slot in ["2", "pena", "plume"]:
                slot_clean = "Pena"
            elif slot in ["3", "areia", "sands"]:
                slot_clean = "Areia"
            elif slot in ["4", "copo", "calice", "goblet"]:
                slot_clean = "Copo"
            elif slot in ["5", "tiara", "coroa", "circlet"]:
                slot_clean = "Tiara"
        elif game_id == "hsr":
            if "cabeça" in slot_lower or slot == "1":
                slot_clean = "Cabeça"
            elif "mãos" in slot_lower or slot == "2":
                slot_clean = "Mãos"
            elif "corpo" in slot_lower or slot == "3":
                slot_clean = "Corpo"
            elif "pés" in slot_lower or "bota" in slot_lower or slot == "4":
                slot_clean = "Bota"
            elif "esfera" in slot_lower or slot == "5":
                slot_clean = "Esfera"
            elif "corda" in slot_lower or slot == "6":
                slot_clean = "Corda"
        elif game_id == "zzz":
            slot_clean = slot.replace("Disk", "Disco").replace("disk", "Disco").replace("slot_", "Disco ")

        main_val = r.get("main") or r.get("main_stat") or ""
        sub_val = r.get("sub") if r.get("sub") is not None else r.get("sub_stats", "")
        piece_rarity = int(r.get("rarity") or 5)
        p_grade, p_score = score_relic(
            game_id=game_id,
            char_id=c_id_val,
            slot=str(slot),
            main_stat=main_val,
            substats_str=sub_val or "",
        )
        substats_detail = compute_relic_substat_procs(
            game_id=game_id,
            substats_str=sub_val or "",
            rarity=piece_rarity,
            exact_procs=r.get("sub_procs"),
        )
        scores.append(p_score)
        pieces.append(
            {
                "slot": slot_clean,
                "name": clean_relic_name(r.get("name", "")) if r.get("name") else "",
                "main": main_val,
                "sub": sub_val or "",
                "substats_detail": substats_detail,
                "icon": r.get("icon", ""),
                "rarity": piece_rarity,
                "grade": p_grade,
                "score": p_score,
            }
        )
    return pieces, scores


def parse_character_build_data(game_id: str, char_name: str) -> Dict[str, Any]:
    """Extrai com precisão máxima os dados da build atual do jogador consultando primariamente o SQLite."""
    data: Dict[str, Any] = {
        "name": char_name,
        "weapon": "Não informado",
        "weapon_clean": "",
        "sets": [],
        "stats": {},
        "pieces": [],
    }

    # 1. Busca no SQLite; se vazio/ausente, usa o snapshot JSON local completo antes do fallback parcial em Markdown
    char_db = None
    json_roster: Optional[List[Dict[str, Any]]] = None
    try:
        roster = database.get_roster_data(game_id)
        char_db = _match_character_in_roster(roster, char_name, game_id)
    except Exception as e:
        print(f"[WARN] Erro ao consultar SQLite para {char_name}: {e}")

    if not char_db:
        json_roster = _load_roster_json_records(game_id)
        char_db = _match_character_in_roster(json_roster, char_name, game_id)

    if char_db:
        # Arma
        w = char_db.get("weapon")
        if isinstance(w, dict) and w.get("name"):
            lvl = w.get("level", 1)
            rnk = w.get("rank", 1)
            data["weapon"] = f"{w['name']} (Nv. {lvl}, R{rnk})"
            data["weapon_clean"] = w["name"]
        elif isinstance(w, str) and w:
            data["weapon"] = w
            data["weapon_clean"] = re.sub(r"\s*\([^)]*\)", "", w).strip()

        if isinstance(char_db.get("sets"), list) and char_db["sets"]:
            data["sets"] = list(char_db["sets"])

        # Combat Stats
        if char_db.get("stats"):
            data["stats"] = dict(char_db["stats"])

        # Peças de Relíquias / Artefatos / Discos
        c_id_val = str(char_db.get("id") or char_db.get("character_id") or char_name)
        max_slots_bd = 5 if game_id == "genshin" else 6
        raw_relics = char_db.get("relics") or char_db.get("artifacts") or char_db.get("discs") or []
        formatted_pieces, relic_scores_bd = _format_build_pieces(game_id, c_id_val, raw_relics)
        data["pieces"].extend(formatted_pieces)

        if relic_scores_bd:
            avg_score_bd = round(sum(relic_scores_bd) / max_slots_bd, 1)
            ov_gr = score_to_grade(avg_score_bd)
        else:
            avg_score_bd = 0.0
            ov_gr = "D"

        data["overall_score"] = avg_score_bd
        data["overall_grade"] = ov_gr
        data["equipped_pieces"] = len(relic_scores_bd)
        data["max_pieces"] = max_slots_bd

        # Skills & Ranks (Constelações / Eidolons / Mindscapes)
        data["skills"] = char_db.get("skills", [])
        char_ranks = char_db.get("ranks", char_db.get("constellations", []))
        c_id = str(char_db.get("id") or char_db.get("character_id") or "")
        c_elem = str(char_db.get("element") or "").lower()
        c_rank_str = char_db.get("rank_str", "C0")
        m_r = re.search(r"\d+", str(c_rank_str))
        c_rank_n = int(m_r.group(0)) if m_r else 0

        static_ranks = get_static_ranks_for_character(game_id, c_id, char_name, c_elem)
        if not char_ranks:
            name_prefix = (
                "Constelação" if game_id == "genshin" else ("Cinema Mental" if game_id == "zzz" else "Eidolon")
            )
            char_ranks = []
            for p in range(1, 7):
                s_rk = static_ranks[p - 1] if len(static_ranks) >= p else {}
                rk_icon = s_rk.get("icon", "")
                rk_name = s_rk.get("name", f"{name_prefix} {p}")
                if not rk_icon and c_elem:
                    rk_icon = f"/assets/elements/{game_id}_{c_elem}.png?v=2"
                char_ranks.append(
                    {
                        "pos": p,
                        "name": rk_name,
                        "icon": rk_icon,
                        "desc": s_rk.get("desc", ""),
                        "is_unlocked": p <= c_rank_n,
                    }
                )
        else:
            for idx, rk in enumerate(char_ranks):
                if len(static_ranks) > idx:
                    if (
                        not rk.get("icon")
                        or rk.get("icon") == ""
                        or (game_id == "hsr" and static_ranks[idx].get("icon"))
                    ):
                        rk["icon"] = static_ranks[idx]["icon"]
                    if (
                        not rk.get("name")
                        or "Constelação" in rk.get("name", "")
                        or re.match(r"^(Eidolon|Mindscape|Constelação)\s*\d+$", rk.get("name", ""), re.IGNORECASE)
                    ):
                        if static_ranks[idx].get("name"):
                            rk["name"] = static_ranks[idx]["name"]
                    if not rk.get("desc") and static_ranks[idx].get("desc"):
                        rk["desc"] = static_ranks[idx]["desc"]
                if not rk.get("icon") and c_elem:
                    rk["icon"] = f"/assets/elements/{game_id}_{c_elem}.png?v=2"

        if game_id == "zzz":
            c_clean = re.sub(r"[^a-z0-9_]", "", (char_name or "").lower().replace(" ", "_"))
            focus_path = f"assets/mindscapes/zzz/focus/{c_clean}.png"
            has_focus = os.path.exists(get_resource_path(focus_path))
            for idx, rk in enumerate(char_ranks):
                pos = rk.get("pos", idx + 1)
                if not rk.get("icon") or rk.get("icon") == "" or "/assets/elements/" in rk.get("icon", ""):
                    rk["icon"] = (
                        f"/assets/mindscapes/zzz/focus/{c_clean}.png"
                        if has_focus
                        else f"/assets/mindscapes/zzz/m{pos}.png"
                    )

        for rk in char_ranks:
            if rk.get("desc"):
                rk["desc"] = clean_hoyoverse_desc(rk["desc"])
            if rk.get("icon"):
                raw_rk_icon = get_raw_url(rk["icon"])
                if raw_rk_icon.startswith("http"):
                    rk["icon"] = f"/api/proxy_image?url={urllib.parse.quote(raw_rk_icon, safe='')}"

        data["skills"] = enrich_character_skills(game_id, char_name, data.get("skills", []))
        for sk in data.get("skills", []):
            if sk.get("desc"):
                sk["desc"] = clean_hoyoverse_desc(sk["desc"])

        data["ranks"] = char_ranks
        data["ex_ranks"] = enrich_ex_ranks(char_db.get("ex_ranks") or [])
        data["constellations"] = char_ranks
        data["mindscapes"] = char_ranks
        data["id"] = c_id
        data["character_id"] = c_id
        if game_id == "hsr":
            target_id = get_hsr_effective_id(char_db or {"name": char_name, "id": c_id})
            orig_gacha = (char_db.get("gacha_art") if char_db else "") or ""
            raw_gacha = get_raw_url(orig_gacha)
            if not target_id:
                c_norm = normalize_char_name(char_name)
                c_lower = char_name.lower().strip()
                target_id = (
                    _COMMON_SYNONYMS.get("hsr", {}).get(c_lower) or _COMMON_SYNONYMS.get("hsr", {}).get(c_norm) or ""
                )
                if not target_id:
                    man_e = _get_manifest("hsr").get(c_lower) or _get_manifest("hsr").get(c_norm) or {}
                    target_id = str(man_e.get("hoyolab_id") or man_e.get("id") or "")
            if target_id:
                data["id"] = target_id
                data["character_id"] = target_id
                data["eidolon_art"] = (
                    f"/api/proxy_image?url={urllib.parse.quote(f'https://raw.githubusercontent.com/Mar-7th/StarRailRes/master/image/character_preview/{target_id}.png', safe='')}"
                )

                if "avatar_skin_image" in raw_gacha:
                    data["portrait"] = f"/api/proxy_image?url={urllib.parse.quote(raw_gacha, safe='')}"
                    data["splash_art"] = data["portrait"]
                    data["gacha_art"] = data["portrait"]
                elif (
                    target_id in ["1505", "1501"] or "evanescia" in char_name.lower() or "sparxie" in char_name.lower()
                ):
                    skin_id = "1505" if (target_id == "1505" or "evanescia" in char_name.lower()) else "1501"
                    hoyolab_skin = f"https://act-webstatic.hoyoverse.com/game_record/hkrpg/custom/avatar_skin_image/{skin_id}@2x.png"
                    data["portrait"] = f"/api/proxy_image?url={urllib.parse.quote(hoyolab_skin, safe='')}"
                    data["splash_art"] = data["portrait"]
                    data["gacha_art"] = data["portrait"]
                else:
                    data["portrait"] = (
                        f"/api/proxy_image?url={urllib.parse.quote(f'https://raw.githubusercontent.com/Mar-7th/StarRailRes/master/image/character_portrait/{target_id}.png', safe='')}"
                    )
                    data["splash_art"] = data["portrait"]
                    data["gacha_art"] = data["portrait"]
        else:
            if char_db.get("eidolon_art"):
                data["eidolon_art"] = char_db["eidolon_art"]
            if char_db.get("gacha_art"):
                data["gacha_art"] = char_db["gacha_art"]

    # 2. Busca conjuntos (sets) ativos no roster_{game_id}.md ou roster_data_{game_id}.json
    try:
        raw_text = get_character_build_detail(game_id, char_name)
        if raw_text:
            m_s = re.search(r"-\s*\*\*(?:Relíquias|Artefatos|Discos):\*\*\s*(.*)", raw_text)
            if m_s:
                sets_raw = m_s.group(1).strip()
                data["sets"] = [s.strip() for s in sets_raw.split("+") if s.strip()]
            if not data["weapon"] or data["weapon"] == "Não informado":
                m_w = re.search(r"-\s*\*\*(?:Cone de Luz|Arma|W-Engine):\*\*\s*(.*)", raw_text)
                if m_w:
                    data["weapon"] = m_w.group(1).strip()
                    data["weapon_clean"] = re.sub(r"\s*\([^)]*\)", "", data["weapon"]).strip()
    except Exception as e:
        print(f"[WARN] Erro ao extrair conjuntos do markdown para {char_name}: {e}")

    # 3. Fallback de stats, skills, ranks e peças do roster_data_{game_id}.json se ainda estiver vazio
    if (
        not data["stats"]
        or not data["pieces"]
        or not data.get("skills")
        or not data.get("ranks")
        or (game_id == "hsr" and not data.get("ex_ranks"))
    ):
        try:
            roster_data = json_roster if json_roster is not None else _load_roster_json_records(game_id)
            c = _match_character_in_roster(roster_data, char_name, game_id)
            if c:
                if not data["stats"] and c.get("stats"):
                    data["stats"] = c["stats"]
                if not data["pieces"]:
                    fallback_relics = c.get("relics") or c.get("artifacts") or c.get("discs") or []
                    if fallback_relics:
                        c_fb_id = str(c.get("id") or c.get("character_id") or data.get("id") or char_name)
                        fb_pieces, _ = _format_build_pieces(game_id, c_fb_id, fallback_relics)
                        data["pieces"] = fb_pieces
                if not data.get("skills") and c.get("skills"):
                    data["skills"] = c["skills"]
                if not data.get("ranks") and (c.get("ranks") or c.get("constellations")):
                    data["ranks"] = c.get("ranks") or c.get("constellations")
                if not data.get("ex_ranks") and c.get("ex_ranks"):
                    data["ex_ranks"] = enrich_ex_ranks(c["ex_ranks"])
        except Exception:
            pass
    data.setdefault("ex_ranks", [])

    if not data.get("ranks"):
        static_ranks = get_static_ranks_for_character(game_id, None, char_name, None)
        name_prefix = "Constelação" if game_id == "genshin" else ("Cinema Mental" if game_id == "zzz" else "Eidolon")
        ranks = []
        for p in range(1, 7):
            s_rk = static_ranks[p - 1] if len(static_ranks) >= p else {}
            rk_icon = s_rk.get("icon", "")
            if rk_icon.startswith("http"):
                rk_icon = f"/api/proxy_image?url={urllib.parse.quote(rk_icon, safe='')}"
            ranks.append(
                {
                    "pos": p,
                    "name": s_rk.get("name", f"{name_prefix} {p}"),
                    "icon": rk_icon,
                    "desc": clean_hoyoverse_desc(s_rk.get("desc", "")),
                    "is_unlocked": False,
                }
            )
        data["ranks"] = ranks
        data["constellations"] = ranks
        data["mindscapes"] = ranks

    # Enriquece arma e conjuntos com descrições de passivas e efeitos 2p/4p para hover tooltip
    raw_weapon_obj = char_db.get("weapon") if isinstance(char_db, dict) else None
    raw_sets_detail = char_db.get("sets_detail") if isinstance(char_db, dict) else None
    data["weapon_info"] = enrich_weapon_info(game_id, raw_weapon_obj, data.get("weapon_clean", ""))
    data["sets_detail"] = enrich_sets_detail(game_id, data.get("sets", []), raw_sets_detail)

    return data


def parse_meta_target(game_id: str, char_name: str, element: str = "") -> Dict[str, Any]:
    """Calcula e retorna as referências do meta ideais para um personagem."""
    meta_json = get_meta_data(game_id)
    try:
        roster = database.get_roster_data(game_id)
    except Exception:
        roster = None
    return meta_comparator.parse_meta_target(
        game_id=game_id,
        char_name=char_name,
        element=element,
        meta_json=meta_json,
        roster_data=roster,
        translate_fn=traduzir_item,
    )


def compare_character_build(game_id: str, char_name: str) -> Dict[str, Any]:
    """Compara a build real do jogador contra as metas oficiais e monta o payload padronizado do Gráfico Radar."""
    from calculators.benchmark_radar import build_radar_benchmark_payload, canonicalize_benchmark_key
    from calculators.equipment_comparator import evaluate_build_comparison

    element = ""
    roster: List[Dict[str, Any]] = []
    try:
        roster = database.get_roster_data(game_id) or []
        c_norm = normalize_char_name(char_name)
        for char in roster:
            if normalize_char_name(char.get("name", "")) == c_norm or char.get("name", "").lower() == char_name.lower():
                element = char.get("element", "").lower()
                break
    except Exception as e:
        print(f"Erro ao buscar elemento do personagem no SQLite: {e}")

    build_data = parse_character_build_data(game_id, char_name)
    meta_target = parse_meta_target(game_id, char_name, element)
    player_stats = build_data.get("stats", {}) or {}
    player_build_payload = {
        "weapon": build_data.get("weapon", "Não informado"),
        "weapon_clean": build_data.get("weapon_clean", ""),
        "sets": build_data.get("sets", []),
        "stats": player_stats,
        "pieces": build_data.get("pieces", []),
    }
    meta_radar = build_radar_benchmark_payload(
        game_id=game_id,
        char_name=char_name,
        player_stats=player_stats,
        endgame_stats=meta_target.get("endgame_stats", {}) or {},
        main_stats=meta_target.get("stats", {}) or {},
        include_baseline_stats=True,
        roster_records=roster,
    )
    # "referência" = tabela de benchmarks; "estimada" = faixa por função; "guide" = número do guia
    guide_keys = {canonicalize_benchmark_key(k, game_id=game_id) for k in meta_target.get("guide_goals") or []}
    for axis in meta_radar.get("axes") or []:
        axis["goal_source"] = "guide" if axis["stat_key"] in guide_keys else meta_target.get("endgame_source", "derived")

    comparison_eval = evaluate_build_comparison(
        game_id=game_id,
        player_build=player_build_payload,
        meta_target=meta_target,
    )

    return {
        "character": char_name,
        "game_id": game_id,
        "player_build": player_build_payload,
        "meta_target": meta_target,
        "meta_radar": meta_radar,
        "comparison_eval": comparison_eval,
    }


def get_overview() -> Dict[str, Any]:
    """Resumo das contas dos 3 jogos (SQLite + cache local)."""
    global _OVERVIEW_CACHE
    now = time.time()
    if _OVERVIEW_CACHE is not None:
        cached_time, cached_val = _OVERVIEW_CACHE
        if now - cached_time < CACHE_TTL:
            return cached_val

    db_overview = {}
    try:
        db_overview = database.get_overview_data()
    except Exception as e:
        print(f"Erro ao buscar visão geral no SQLite: {e}")

    overview = {}
    for game in ["hsr", "genshin", "zzz"]:
        db_game = db_overview.get(game, {})
        has_active_db = bool(db_game and db_game.get("active") and int(db_game.get("char_count") or 0) > 0)

        # Evita leituras redundantes em disco quando o SQLite já possui dados ativos completos
        if has_active_db and db_game.get("nickname"):
            overview[game] = db_game
            continue

        fallback_info = {
            "active": False,
            "uid": "Não sincronizado",
            "nickname": "Jogador",
            "level": "N/A",
            "char_count": 0,
            "five_stars": 0,
        }

        json_path = f"{game}/roster_data_{game}.json"
        md_path = f"{game}/roster_{game}.md"

        if not has_active_db and os.path.exists(json_path):
            try:
                with open(json_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    fallback_info["char_count"] = len(data)
                    if game == "zzz":
                        fallback_info["five_stars"] = sum(1 for c in data if str(c.get("rarity")) in ["5", "S"])
                    else:
                        fallback_info["five_stars"] = sum(1 for c in data if c.get("rarity") == 5)
                    fallback_info["active"] = True
            except Exception:
                pass

        if os.path.exists(md_path):
            try:
                with open(md_path, "r", encoding="utf-8") as f:
                    content = f.read()

                m_uid = re.search(r"UID[:\*]*\s*(\d+)", content)
                if m_uid:
                    fallback_info["uid"] = m_uid.group(1)

                m_nick = re.search(r"\*\*Usu[áa]rio:\*\*\s*([^\n\(\*]+)", content)
                if m_nick:
                    fallback_info["nickname"] = m_nick.group(1).strip()

                if game == "hsr":
                    m_lvl = re.search(r"Nível de Desbravamento[:\*]*\s*(\d+)", content)
                elif game == "genshin":
                    m_lvl = re.search(r"Rank de Aventura[:\*]*\s*(\d+)", content)
                else:  # zzz
                    m_lvl = re.search(r"Nível de Intermediário[:\*]*\s*(\d+)", content)

                if m_lvl:
                    fallback_info["level"] = m_lvl.group(1)
            except Exception:
                pass

        if has_active_db:
            if (
                not db_game.get("nickname")
                and fallback_info.get("nickname")
                and fallback_info.get("nickname") != "Jogador"
            ):
                db_game["nickname"] = fallback_info["nickname"]
            elif not db_game.get("nickname"):
                db_game["nickname"] = "Jogador"
            overview[game] = db_game
        elif fallback_info["active"] and int(str(fallback_info.get("char_count") or 0)) > 0:
            overview[game] = fallback_info
        else:
            ov = db_game if db_game else fallback_info
            if ov.get("active") and not ov.get("nickname"):
                ov["nickname"] = "Jogador"
            overview[game] = ov

    _OVERVIEW_CACHE = (now, overview)
    return overview


async def get_account_audit(game_id: str) -> Dict[str, Any]:
    """Retorna relatório de auditoria de saúde da conta + Tier List dos seus personagens."""
    roster = await get_roster(game_id)
    if not roster:
        return {
            "game_id": game_id,
            "total_characters": 0,
            "avg_rv": 0.0,
            "tier_list": {"S+": [], "S": [], "A": [], "B": [], "C/D": []},
            "sss_count": 0,
            "s_count": 0,
        }

    tier_list: Dict[str, List[Dict[str, Any]]] = {"S+": [], "S": [], "A": [], "B": [], "C/D": [], "Sem Equipamento": []}
    scores = []

    for char in roster:
        name = char.get("name")
        icon = char.get("icon")
        rarity = char.get("rarity", 4)
        level = char.get("level", 1)
        score = char.get("overall_score", 0.0)
        grade = char.get("overall_grade", "D")
        eq_count = char.get("equipped_pieces", len(char.get("relics", [])))

        char_entry = {
            "name": name,
            "icon": icon,
            "rarity": rarity,
            "level": level,
            "score": score,
            "grade": grade,
            "equipped_pieces": eq_count,
        }

        if eq_count == 0 or grade == "N/A":
            tier_list["Sem Equipamento"].append(char_entry)
            continue

        scores.append(score)

        if score >= 85.0 or grade in ["SSS", "SS"]:
            tier_list["S+"].append(char_entry)
        elif score >= 65.0 or grade == "S":
            tier_list["S"].append(char_entry)
        elif score >= 45.0 or grade == "A":
            tier_list["A"].append(char_entry)
        elif score >= 30.0 or grade == "B":
            tier_list["B"].append(char_entry)
        else:
            tier_list["C/D"].append(char_entry)

    avg_rv = round(sum(scores) / len(scores), 1) if scores else 0.0

    return {
        "game_id": game_id,
        "total_characters": len(roster),
        "avg_rv": avg_rv,
        "tier_list": tier_list,
        "sss_count": sum(1 for s in scores if s >= 90.0),
        "s_count": sum(1 for s in scores if s >= 60.0),
    }


def get_character_optimization_suggestions(game_id: str, char_name: str) -> Dict[str, Any]:
    """Gera sugestões objetivas de otimização com base nos dados salvos da build do personagem."""
    build_data = parse_character_build_data(game_id, char_name)
    if not build_data.get("raw") and not build_data.get("sets") and not build_data.get("pieces"):
        return {
            "suggestions": [
                "Sem dados de build salvos para este personagem. Sincronize o roster primeiro."
            ]
        }
    return {
        "suggestions": [
            "1. Fechar os main stats recomendados nos slots principais.",
            "2. Ativar o bônus 4p (e 2p planar no HSR) do set BiS.",
            "3. Upar as peças equipadas ao +15/+20.",
        ]
    }
