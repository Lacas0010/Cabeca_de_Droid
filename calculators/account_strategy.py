"""Diagnóstico estratégico de lacunas da conta e recomendador de síntese de equipamentos."""

import json
import os
import re
import unicodedata
from typing import Any, Dict, List, Set

from calculators.character_roles import canonical_element, character_profile
from calculators.grading import score_to_grade
from core.messages import msg
from core.paths import get_data_path, get_resource_path

_RE_NON_ALNUM = re.compile(r"[^a-z0-9]")
_RE_NUM_VAL = re.compile(r"-?[0-9]+(?:\.[0-9]+)?")
_ELEMENTS_JSON_CACHE: Dict[str, Dict[str, str]] | None = None
_STATIC_JSON_CACHE: Dict[str, Any] = {}


def _load_static_json(filename: str) -> Any:
    """Carrega e faz cache de um manifesto JSON de static_data/."""
    if filename in _STATIC_JSON_CACHE:
        return _STATIC_JSON_CACHE[filename]
    rel = os.path.join("static_data", filename)
    loaded: Any = {}
    for p in (get_data_path(rel), get_resource_path(rel)):
        if os.path.exists(p):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                break
            except Exception:
                continue
    _STATIC_JSON_CACHE[filename] = loaded
    return loaded


def _load_meta_tier_ranks(game_id: str) -> Dict[str, int]:
    """Lê ranks de tier (0 = T0, 1 = T0.5, 2 = T1...) dos relatórios raspados em disco."""
    g = (game_id or "").lower().strip()
    candidates = {
        "hsr": ["hsr/meta_e_tierlists_atual.md", "hsr/meta_endgame_hsr.md"],
        "zzz": ["zzz/meta_endgame_zzz.md"],
        "genshin": ["genshin/meta_endgame_genshin.md"],
    }.get(g, [])

    ranks: Dict[str, int] = {}
    for rel in candidates:
        path = None
        for cand_p in (get_data_path(rel), get_resource_path(rel)):
            if os.path.exists(cand_p):
                path = cand_p
                break
        if not path:
            continue
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                lines = f.readlines()
        except OSError:
            continue

        tier_rank = 5
        genshin_tier_idx = 0
        for raw_line in lines:
            line = raw_line.strip()
            if g == "genshin" and line.startswith("### Tier"):
                tier_rank = genshin_tier_idx
                genshin_tier_idx += 1
                continue
            m_tier = re.search(r"\bT(0\.5|0|1\.5|1|2|3|4|5)\b", line)
            if line.startswith("#") and m_tier:
                tier_map = {"0": 0, "0.5": 1, "1": 2, "1.5": 3, "2": 4, "3": 5, "4": 6, "5": 7}
                tier_rank = tier_map.get(m_tier.group(1), 5)
                continue
            if line.startswith("- ") and "(" in line:
                name_part = line[2:].split("(", 1)[0].strip()
                nk = _norm_str(name_part)
                if nk:
                    ranks[nk] = min(ranks.get(nk, 99), tier_rank)
            elif g == "genshin" and line.startswith("**Personagens:**"):
                raw_chars = line.split(":**", 1)[-1]
                for tok in raw_chars.split(","):
                    cleaned = re.sub(r"^[Cc]\d+\s*", "", tok.strip())
                    cleaned = re.sub(r"(expert|comfort|flexible|partner|high app|driver|reaction|NEW|CC).*$", "", cleaned, flags=re.I).strip()
                    nk = _norm_str(cleaned)
                    if nk:
                        ranks[nk] = min(ranks.get(nk, 99), tier_rank)
        if ranks:
            break
    return ranks


def _identity(name: Any) -> str:
    """Chave única do personagem, igual para o nome em português, em inglês ou o apelido."""
    from build_calculator import normalize_char_name

    return _norm_str(normalize_char_name(str(name or "")))


def _catalog_entries(game_id: str) -> Dict[str, Dict[str, Any]]:
    """Personagens do manifesto com função, raridade, elemento e posição no meta."""
    manifest = _load_static_json(f"{game_id}_manifest.json")
    characters = (manifest.get("characters") if isinstance(manifest, dict) else {}) or {}
    benchmarks = (_load_static_json("character_benchmarks.json") or {}).get(game_id) or {}
    benchmark_keys = {_identity(name): list(values) for name, values in benchmarks.items() if isinstance(values, dict)}

    team_roles: Dict[str, str] = {}
    for team in (_load_static_json("team_archetypes.json") or {}).get(game_id) or []:
        for member in team.get("members") or []:
            key = _identity(member.get("name"))
            team_roles[key] = f"{team_roles.get(key, '')} {member.get('role') or ''}".lower()
    tiers = {_identity(name): rank for name, rank in _load_meta_tier_ranks(game_id).items()}

    entries: Dict[str, Dict[str, Any]] = {}
    for slug, info in characters.items():
        name = str(info.get("name") or slug).strip()
        if name.startswith("{"):
            continue
        key = _identity(name)
        entries[slug] = {
            "name": name,
            "key": key,
            "rarity": _safe_int(info.get("rarity"), 4),
            "element": canonical_element(game_id, info.get("element")),
            "profile": character_profile(game_id, name, info.get("hoyolab_id") or info.get("id")),
            "team_role": team_roles.get(key, ""),
            "tier": tiers.get(key, _NO_TIER),
            "has_impact": any("impact" in _norm_str(stat) for stat in benchmark_keys.get(key, [])),
        }
    return entries


def _groups_of(game_id: str, entry: Dict[str, Any]) -> Set[str]:
    """Grupos em que o personagem conta, pela função publicada e pelo Caminho/Especialidade."""
    profile = entry["profile"]
    if not profile:
        return set()
    roles, path = profile.roles, profile.path
    five_star = entry["rarity"] == 5
    in_team = bool(entry["team_role"])
    groups: Set[str] = set()

    if game_id == "genshin":
        strong = five_star or in_team or entry["tier"] <= 3
        if "sustain" in roles:
            groups.update({"sustain_all", "sustain_t0"} if strong else {"sustain_all"})
        # Curandeiro puro não é buffer; Bennett e Xilonen são os dois
        if "support" in roles and ("sustain" not in roles or "buffer" in entry["team_role"] or entry["tier"] <= 1):
            groups.update({"buffers_all", "buffers_t0"} if strong else {"buffers_all"})
        if entry["element"] == "anemo" and roles & {"support", "sub_dps"}:
            groups.add("vv_shredders")
        if entry["element"] == "hydro" and "sub_dps" in roles:
            groups.add("offfield_hydro")
        if "dps" in roles and (entry["tier"] <= 5 or entry["tier"] == _NO_TIER):
            groups.add("main_dps")
    elif game_id == "hsr":
        if "support" in roles and (five_star or in_team or entry["tier"] <= 2):
            groups.add("harmony_t0")
        if "sustain" in roles:
            groups.update({"sustain_all", "sustain_5star"} if five_star else {"sustain_all"})
        if "break" in profile.tags:
            groups.add("break")
        if path == "erudition":
            groups.add("pf_erudition")
        if "dps" in roles:
            groups.update({"main_dps", "crit_dps"} if five_star else {"main_dps"})
    elif game_id == "zzz":
        if path == "stun" or (path == "defense" and entry["has_impact"]):
            groups.update({"stunners_all", "stunners_s"} if five_star else {"stunners_all"})
        if path in ("support", "defense"):
            groups.add("supports_all")
        if path == "anomaly":
            groups.add("anomaly_dps")
        elif "dps" in roles and path not in ("stun", "support", "defense"):
            # Ataque, Ruptura, Armeiro e o que vier: DPS que depende da janela de Atordoamento
            groups.add("attack_dps")
    return groups


_NO_TIER = 99
# Abaixo disto o personagem está na conta, mas ainda não luta: nível e nota A (45) nas peças
_BUILT_LEVEL = {"genshin": 70, "hsr": 70, "zzz": 50}
_BUILT_SCORE = 45.0

# (nome exibido, ícone, cor, elemento canônico)
_ELEMENT_META = {
    "genshin": [
        ("Pyro", "fa-fire", "#ef4444", "pyro"),
        ("Hydro", "fa-droplet", "#0284c7", "hydro"),
        ("Dendro", "fa-leaf", "#10b981", "dendro"),
        ("Electro", "fa-bolt", "#a855f7", "electro"),
        ("Anemo", "fa-wind", "#14b8a6", "anemo"),
        ("Cryo", "fa-snowflake", "#38bdf8", "cryo"),
        ("Geo", "fa-mountain", "#f59e0b", "geo"),
    ],
    "hsr": [
        ("Físico", "fa-hand-fist", "#e2e8f0", "physical"),
        ("Fogo", "fa-fire", "#ef4444", "fire"),
        ("Gelo", "fa-snowflake", "#38bdf8", "ice"),
        ("Raio", "fa-bolt", "#a855f7", "lightning"),
        ("Vento", "fa-wind", "#10b981", "wind"),
        ("Quântico", "fa-atom", "#6366f1", "quantum"),
        ("Imaginário", "fa-sun", "#f59e0b", "imaginary"),
    ],
    "zzz": [
        ("Físico", "fa-hand-fist", "#e2e8f0", "physical"),
        ("Fogo", "fa-fire", "#ef4444", "fire"),
        ("Gelo", "fa-snowflake", "#38bdf8", "ice"),
        ("Elétrico", "fa-bolt", "#a855f7", "electric"),
        ("Éter", "fa-circle-radiation", "#10b981", "ether"),
        ("Vento", "fa-wind", "#14b8a6", "wind"),
        ("Lumiflux", "fa-lightbulb", "#facc15", "lumiflux"),
    ],
}

# Grupo que cada cartão e cada lacuna mede, e quantos a conta precisa ter
_CARD_GROUP = {
    "genshin": {"sustain": "sustain_all", "buffers": "buffers_all", "offfield_hydro": "offfield_hydro", "main_dps": "main_dps"},
    "hsr": {"harmony": "harmony_t0", "sustain": "sustain_all", "break": "break", "pure_fiction": "pf_erudition", "main_dps": "main_dps"},
    "zzz": {"stunners": "stunners_all", "supports": "supports_all", "attack_dps": "attack_dps", "anomaly_dps": "anomaly_dps"},
}
_GAP_NEEDS = {
    "genshin_no_t0_sustain": (("sustain_t0",), 1),
    "genshin_lack_hydro": (("offfield_hydro",), 2),
    "genshin_no_vv_shred": (("vv_shredders",), 1),
    "genshin_lack_main_dps": (("main_dps",), 2),
    "hsr_lack_tier0_harmony": (("harmony_t0",), 2),
    "hsr_lack_5star_sustain": (("sustain_5star",), 2),
    "hsr_no_pure_fiction_core": (("pf_erudition",), 1),
    "hsr_lack_main_dps": (("main_dps",), 2),
    "zzz_no_s_stunner": (("stunners_s",), 1),
    "zzz_lack_support": (("supports_all",), 2),
    "zzz_lack_dps": (("attack_dps", "anomaly_dps"), 2),
}


def is_battle_ready(game_id: str, level: Any, score: Any) -> bool:
    """Nível de luta e nota mínima nas peças. Roster sem nota (texto colado) é julgado só pelo nível."""
    return _safe_int(level, 1) >= _BUILT_LEVEL.get(game_id, 70) and (score is None or _safe_float(score) >= _BUILT_SCORE)


def _safe_int(val: Any, default: int = 0) -> int:
    """Converte um valor qualquer em int com fallback seguro."""
    if val is None or isinstance(val, bool):
        return default
    if isinstance(val, (int, float)):
        return int(val)
    m = _RE_NUM_VAL.search(str(val))
    if m:
        try:
            return int(float(m.group(0)))
        except (ValueError, TypeError):
            return default
    return default


def _safe_float(val: Any, default: float = 0.0) -> float:
    """Converte um valor qualquer em float com fallback seguro."""
    if val is None or isinstance(val, bool):
        return default
    if isinstance(val, (int, float)):
        return float(val)
    m = _RE_NUM_VAL.search(str(val).replace(",", "."))
    if m:
        try:
            return float(m.group(0))
        except (ValueError, TypeError):
            return default
    return default


def _norm_str(text: str) -> str:
    """Normaliza strings removendo acentos, pontuação e espaços em excesso."""
    if not text:
        return ""
    text = unicodedata.normalize("NFKD", str(text)).encode("ASCII", "ignore").decode("utf-8").lower()
    return _RE_NON_ALNUM.sub("", text)


def _get_static_elements_map(game_id: str) -> Dict[str, str]:
    """Carrega mapa dinâmico de elemento por personagem de static_data/ (character_elements + manifest)."""
    global _ELEMENTS_JSON_CACHE
    if _ELEMENTS_JSON_CACHE is None:
        loaded: Dict[str, Dict[str, str]] = {}
        rel = os.path.join("static_data", "character_elements.json")
        for p in (get_data_path(rel), get_resource_path(rel)):
            if os.path.exists(p):
                try:
                    with open(p, "r", encoding="utf-8") as f:
                        loaded = json.load(f)
                    break
                except Exception:
                    pass
        _ELEMENTS_JSON_CACHE = loaded

    elem_map: Dict[str, str] = {}
    for k, v in (_ELEMENTS_JSON_CACHE.get(game_id) or {}).items():
        nk = _norm_str(k)
        if nk and v:
            elem_map[nk] = str(v)

    try:
        from static_data_manager import static_data_manager

        manifest_chars = static_data_manager._cache.get(game_id, {}).get("characters", {})
        for ck, cv in manifest_chars.items():
            if isinstance(cv, dict) and cv.get("element"):
                elem_val = str(cv["element"])
                for raw_key in (ck, cv.get("name", "")):
                    nk = _norm_str(raw_key)
                    if nk and nk not in elem_map:
                        elem_map[nk] = elem_val
    except Exception:
        pass
    return elem_map


def _compute_elemental_coverage(
    game_id: str, owned_chars_map: Dict[str, Dict[str, Any]]
) -> List[Dict[str, Any]]:
    """Calcula a cobertura elemental dinamicamente a partir do roster e dos manifestos de static_data/."""
    static_elems = _get_static_elements_map(game_id)
    meta_list = _ELEMENT_META.get(game_id, [])
    coverage: List[Dict[str, Any]] = []

    for elem_name, elem_icon, elem_color, element in meta_list:
        matched_names: List[str] = []
        built_count = 0
        for norm_k, info in owned_chars_map.items():
            owned_element = canonical_element(game_id, info.get("element")) or canonical_element(game_id, static_elems.get(norm_k))
            if owned_element == element:
                if info["name"] not in matched_names:
                    matched_names.append(info["name"])
                    if info["is_built"]:
                        built_count += 1
        status = "Forte" if built_count >= 2 else ("Moderado" if built_count else "Faltando")
        coverage.append(
            {
                "element": elem_name,
                "icon": elem_icon,
                "color": elem_color,
                "count": len(matched_names),
                "built_count": built_count,
                "characters": matched_names,
                "status": status,
            }
        )
    return coverage


def analyze_account_gaps(game_id: str, roster: list, endgame_data: dict = None) -> dict:
    """
    Realiza uma auditoria estratégica profunda da conta do jogador (Genshin, HSR ou ZZZ),
    identificando carências de arquétipos (Sustentação, Buffers de Ação, DPSs, Sub-DPS),
    cobertura elemental, prontidão para os modos de Endgame e recomendações ranqueadas de gacha.
    """
    _ = endgame_data
    g = game_id.lower().strip()
    game_names = {"genshin": "Genshin Impact", "hsr": "Honkai: Star Rail", "zzz": "Zenless Zone Zero"}

    catalog = _catalog_entries(g)
    catalog_by_key: Dict[str, Dict[str, Any]] = {}
    for entry in catalog.values():
        catalog_by_key.setdefault(entry["key"], entry)

    def owned_groups(name: str, char_id: Any, rarity: int, element: Any) -> Set[str]:
        known = catalog_by_key.get(_identity(name)) or {"team_role": "", "tier": _NO_TIER, "has_impact": False}
        return _groups_of(
            g,
            {
                **known,
                "rarity": rarity,
                "element": canonical_element(g, element) or known.get("element", ""),
                "profile": character_profile(g, name, char_id),
            },
        )

    # Extrai e normaliza personagens do roster
    owned_chars_map = {}
    for item in roster or []:
        if isinstance(item, dict):
            c_name = item.get("name") or ""
            c_lvl = _safe_int(item.get("level"), 1)
            c_rarity = _safe_int(item.get("rarity"), 4)
            c_rank = _safe_int(item.get("rank") or item.get("constellation") or item.get("eidolon"), 0)
            c_elem = item.get("element") or ""
            c_score = item.get("overall_score")
        elif isinstance(item, str):
            c_name = item
            c_lvl = 80
            c_rarity = 5
            c_rank = 0
            c_elem = ""
            c_score = None
        else:
            continue

        norm_key = _norm_str(c_name)
        if norm_key:
            owned_chars_map[norm_key] = {
                "name": c_name,
                "level": c_lvl,
                "rarity": c_rarity,
                "rank": c_rank,
                "element": c_elem,
                "is_built": is_battle_ready(g, c_lvl, c_score),
                "groups": owned_groups(c_name, (item.get("char_id") or item.get("id")) if isinstance(item, dict) else None, c_rarity, c_elem),
            }

    def members(*groups: str, built: bool | None = None) -> List[str]:
        """Nomes da conta que contam em algum dos grupos; `built` filtra prontos ou por montar."""
        return [
            info["name"]
            for info in owned_chars_map.values()
            if info["groups"].intersection(groups) and (built is None or info["is_built"] == built)
        ]

    def count_in_group(group: str) -> List[str]:
        return members(group, built=True)

    # Definição das matrizes por jogo
    critical_gaps = []
    pull_recommendations = []
    archetypes_summary = []
    elemental_coverage = []
    endgame_readiness = {}

    total_chars = len(owned_chars_map)
    built_chars = sum(1 for c in owned_chars_map.values() if c["is_built"])
    owned_keys = {_identity(info["name"]) for info in owned_chars_map.values()}

    def _top_unowned(group_key: str, limit: int = 4) -> List[str]:
        ranked = sorted(
            (e for e in catalog.values() if group_key in _groups_of(g, e) and e["key"] not in owned_keys),
            key=lambda e: (e["tier"], not e["team_role"], -e["rarity"], e["name"]),
        )
        return list(dict.fromkeys(e["name"] for e in ranked))[:limit]

    # ==========================================
    # 1. GENSHIN IMPACT
    # ==========================================
    if g == "genshin":
        owned_sustain_t0 = count_in_group("sustain_t0")
        owned_sustain_all = count_in_group("sustain_all")

        owned_buffers_t0 = count_in_group("buffers_t0")
        owned_buffers_all = count_in_group("buffers_all")

        owned_offfield_hydro = count_in_group("offfield_hydro")

        owned_main_dps = count_in_group("main_dps")


        # Status dos Arquétipos
        def get_status_data(count, t0_count, ideal_min=2):
            if t0_count >= ideal_min or count >= ideal_min + 2:
                return "Excelente", "#10b981"
            elif count >= ideal_min:
                return "Suficiente", "#3b82f6"
            elif count == 1:
                return "Atenção", "#f59e0b"
            else:
                return "Crítico", "#ef4444"

        st_sust, col_sust = get_status_data(len(owned_sustain_all), len(owned_sustain_t0), 2)
        archetypes_summary.append(
            {
                "key": "sustain",
                "title": "Sustentação (Shield / Healer)",
                "icon": "fa-shield-halved",
                "status": st_sust,
                "status_color": col_sust,
                "owned_count": len(owned_sustain_all),
                "target_count": 2,
                "owned_characters": owned_sustain_all,
                "description": "Sustain pros 2 lados do Abismo 12.",
            }
        )

        st_buff, col_buff = get_status_data(len(owned_buffers_all), len(owned_buffers_t0), 2)
        archetypes_summary.append(
            {
                "key": "buffers",
                "title": "Buffers & RES Shred (VV / Suportes)",
                "icon": "fa-wand-magic-sparkles",
                "status": st_buff,
                "status_color": col_buff,
                "owned_count": len(owned_buffers_all),
                "target_count": 2,
                "owned_characters": owned_buffers_all,
                "description": "Buffs globais, 4p VV e amplificação de reação.",
            }
        )

        st_hydro, col_hydro = get_status_data(len(owned_offfield_hydro), len(owned_offfield_hydro), 2)
        archetypes_summary.append(
            {
                "key": "offfield_hydro",
                "title": "Aplicadores Hydro Off-Field",
                "icon": "fa-droplet",
                "status": st_hydro,
                "status_color": col_hydro,
                "owned_count": len(owned_offfield_hydro),
                "target_count": 2,
                "owned_characters": owned_offfield_hydro,
                "description": "Base para Vaporize, Hyperbloom, Taser e Freeze.",
            }
        )

        st_dps, col_dps = get_status_data(len(owned_main_dps), len(owned_main_dps), 2)
        archetypes_summary.append(
            {
                "key": "main_dps",
                "title": "DPS Principal (Hypercarry / Driver)",
                "icon": "fa-khanda",
                "status": st_dps,
                "status_color": col_dps,
                "owned_count": len(owned_main_dps),
                "target_count": 2,
                "owned_characters": owned_main_dps,
                "description": "Carries para fechar os dois lados do Abismo.",
            }
        )

        # Cobertura Elemental (dinâmica via roster + static_data/)
        elemental_coverage.extend(_compute_elemental_coverage("genshin", owned_chars_map))

        # Lacunas Críticas
        if len(owned_sustain_t0) == 0:
            rec_sust = _top_unowned("sustain_t0", 4)
            critical_gaps.append(
                {
                    "penalty": 22,
                    "id": "genshin_no_t0_sustain",
                    "severity": "CRÍTICA",
                    "severity_color": "#ef4444",
                    "badge": "Sustain em Falta",
                    "title": "Sem Sustain T0",
                    "description": f"Nenhum healer/shielder T0 no roster ({', '.join(rec_sust[:4])}).",
                    "endgame_impact": "Interrupções e perda de rotação no Abismo 12.",
                    "suggested_archetype": "Shielder ou Healer com buff",
                    "recommended_characters": rec_sust,
                }
            )

        if len(owned_offfield_hydro) < 2:
            rec_hydro = _top_unowned("offfield_hydro", 3)
            critical_gaps.append(
                {
                    "penalty": 18,
                    "id": "genshin_lack_hydro",
                    "severity": "ALTA",
                    "severity_color": "#f97316",
                    "badge": "Falta Hydro Off-Field",
                    "title": "Menos de 2 Aplicadores Hydro Off-Field",
                    "description": f"Menos de 2 aplicadores Hydro off-field ({', '.join(rec_hydro[:3])}).",
                    "endgame_impact": "Trava times simultâneos de Vaporize, Hyperbloom ou Freeze.",
                    "suggested_archetype": "Sub-DPS / Buffer Hydro Off-Field",
                    "recommended_characters": rec_hydro,
                }
            )

        if not count_in_group("vv_shredders"):
            rec_vv = _top_unowned("vv_shredders", 3)
            critical_gaps.append(
                {
                    "penalty": 15,
                    "id": "genshin_no_vv_shred",
                    "severity": "ALTA",
                    "severity_color": "#f97316",
                    "badge": "Sem 4p VV",
                    "title": "Sem Anemo de Sombra Verde (VV)",
                    "description": "Sem buffer Anemo para aplicar 40% RES shred de 4p VV.",
                    "endgame_impact": "Perda de ~25–30% de DPS em times de reação.",
                    "suggested_archetype": "Buffer / Agrupador Anemo",
                    "recommended_characters": rec_vv,
                }
            )

        if len(owned_main_dps) < 2:
            rec_dps = _top_unowned("main_dps", 4)
            critical_gaps.append(
                {
                    "penalty": 20,
                    "id": "genshin_lack_main_dps",
                    "severity": "CRÍTICA",
                    "severity_color": "#ef4444",
                    "badge": "Falta Carry",
                    "title": "Menos de 2 Hypercarries/Drivers",
                    "description": "Falta DPS principal buildado pros dois lados do Abismo 12.",
                    "endgame_impact": "Falta teto de DPS para fechar 36★.",
                    "suggested_archetype": "Main DPS T0",
                    "recommended_characters": rec_dps,
                }
            )

        # Recomendações de Puxadas
        rank_idx = 1
        if len(members("sustain_t0")) == 0:
            pull_recommendations.append(
                {
                    "priority_rank": rank_idx,
                    "archetype": "Sustentador / Shielder T0",
                    "badge": "Prioridade Máxima",
                    "tag": "Sustain",
                    "characters": _top_unowned("sustain_t0", 3),
                    "reason": "Fecha sobrevivência e resistência a interrupção no Abismo 12.",
                    "impact_score": "Estabiliza os 2 lados do Abismo",
                }
            )
            rank_idx += 1

        if len(members("buffers_t0")) < 2:
            pull_recommendations.append(
                {
                    "priority_rank": rank_idx,
                    "archetype": "Buffer Universal (DMG% / RES Shred)",
                    "badge": "Alta Prioridade",
                    "tag": "Buff Global",
                    "characters": _top_unowned("buffers_t0", 3),
                    "reason": "Entra em quase todo time com DMG% alto e 40% RES shred.",
                    "impact_score": "+30–40% DPS no time",
                }
            )
            rank_idx += 1

        if len(members("main_dps")) < 2:
            pull_recommendations.append(
                {
                    "priority_rank": rank_idx,
                    "archetype": "Hypercarry On-Field",
                    "badge": "Alta Prioridade",
                    "tag": "Main DPS",
                    "characters": _top_unowned("main_dps", 3),
                    "reason": "Carries flexíveis com scaling alto que fecham um lado sem depender de suportes travados.",
                    "impact_score": "Fecha 1 lado do Abismo 12",
                }
            )
            rank_idx += 1

    # ==========================================
    # 2. HONKAI: STAR RAIL
    # ==========================================
    elif g == "hsr":
        owned_harmony_t0 = count_in_group("harmony_t0")

        owned_sustain_5star = count_in_group("sustain_5star")
        owned_sustain_all = count_in_group("sustain_all")

        owned_break = count_in_group("break")

        owned_pf = count_in_group("pf_erudition")

        owned_crit_dps = count_in_group("crit_dps")

        # Status dos Arquétipos
        def get_hsr_status(count, t0_count, ideal_min=2):
            if t0_count >= ideal_min:
                return "Excelente", "#10b981"
            elif count >= ideal_min:
                return "Suficiente", "#3b82f6"
            elif count == 1:
                return "Atenção", "#f59e0b"
            else:
                return "Crítico", "#ef4444"

        st_harm, col_harm = get_hsr_status(len(owned_harmony_t0), len(owned_harmony_t0), 2)
        archetypes_summary.append(
            {
                "key": "harmony",
                "title": "Harmonia & Manipulação de Ação (Tier 0)",
                "icon": "fa-music",
                "status": st_harm,
                "status_color": col_harm,
                "owned_count": len(owned_harmony_t0),
                "target_count": 2,
                "owned_characters": owned_harmony_t0,
                "description": "Avanço de ação, RES PEN e buffs de CRIT.",
            }
        )

        st_sust, col_sust = get_hsr_status(len(owned_sustain_all), len(owned_sustain_5star), 2)
        archetypes_summary.append(
            {
                "key": "sustain",
                "title": "Sustain Limitado (Preservação / Abundância)",
                "icon": "fa-shield-halved",
                "status": st_sust,
                "status_color": col_sust,
                "owned_count": len(owned_sustain_all),
                "target_count": 2,
                "owned_characters": owned_sustain_5star if owned_sustain_5star else owned_sustain_all,
                "description": "Cleanse/RES a CC, escudos e cura reativa para MoC 12 e AS 4.",
            }
        )

        st_break, col_break = (
            ("Excelente", "#10b981")
            if len(owned_break) >= 3
            else (("Suficiente", "#3b82f6") if len(owned_break) >= 2 else ("Atenção", "#f59e0b"))
        )
        archetypes_summary.append(
            {
                "key": "break",
                "title": "Núcleo de Quebra / Super Break",
                "icon": "fa-burst",
                "status": st_break,
                "status_color": col_break,
                "owned_count": len(owned_break),
                "target_count": 3,
                "owned_characters": owned_break,
                "description": "Quebra de tenacidade rápida para Sombra Apocalíptica e MoC.",
            }
        )

        st_pf, col_pf = (
            ("Excelente", "#10b981")
            if len(owned_pf) >= 2
            else (("Suficiente", "#3b82f6") if len(owned_pf) >= 1 else ("Crítico", "#ef4444"))
        )
        archetypes_summary.append(
            {
                "key": "pure_fiction",
                "title": "AoE / Pura Ficção",
                "icon": "fa-meteor",
                "status": st_pf,
                "status_color": col_pf,
                "owned_count": len(owned_pf),
                "target_count": 2,
                "owned_characters": owned_pf,
                "description": "Erudição e AoE contínuo para bater 60.000+ pts na Pura Ficção.",
            }
        )

        # Todo Caminho de dano conta, Recordação e Euforia inclusive
        owned_main_dps = count_in_group("main_dps")
        st_dps, col_dps = get_hsr_status(len(owned_main_dps), len(owned_main_dps), 2)
        archetypes_summary.append(
            {
                "key": "main_dps",
                "title": "DPS Principal (todos os Caminhos)",
                "icon": "fa-khanda",
                "status": st_dps,
                "status_color": col_dps,
                "owned_count": len(owned_main_dps),
                "target_count": 2,
                "owned_characters": owned_main_dps,
                "description": "Um carry montado para cada lado do MoC.",
            }
        )
        if len(owned_main_dps) < 2:
            critical_gaps.append(
                {
                    "penalty": 20,
                    "id": "hsr_lack_main_dps",
                    "severity": "CRÍTICA",
                    "severity_color": "#ef4444",
                    "badge": "Falta DPS",
                    "title": "Menos de 2 Main DPS",
                    "description": "Falta um DPS montado para cada lado do MoC.",
                    "endgame_impact": "Um dos lados não fecha dentro do limite de ciclos.",
                    "suggested_archetype": "Main DPS T0",
                    "recommended_characters": _top_unowned("main_dps", 4),
                }
            )

        # Cobertura Elemental (dinâmica via roster + static_data/)
        elemental_coverage.extend(_compute_elemental_coverage("hsr", owned_chars_map))

        # Lacunas Críticas
        if len(owned_harmony_t0) < 2:
            rec_harm = _top_unowned("harmony_t0", 4)
            critical_gaps.append(
                {
                    "penalty": 22,
                    "id": "hsr_lack_tier0_harmony",
                    "severity": "CRÍTICA",
                    "severity_color": "#ef4444",
                    "badge": "Déficit de Harmonia T0",
                    "title": "Menos de 2 Suportes Harmonia T0",
                    "description": f"Menos de 2 buffers Harmonia T0 no roster ({', '.join(rec_harm[:4])}).",
                    "endgame_impact": "Mais ciclos gastos no MoC e teto baixo na Pura Ficção.",
                    "suggested_archetype": "Harmonia Limitada (Action Advance / RES PEN / DMG%)",
                    "recommended_characters": rec_harm,
                }
            )

        if len(owned_sustain_5star) < 2:
            rec_sust = _top_unowned("sustain_5star", 4)
            critical_gaps.append(
                {
                    "penalty": 20,
                    "id": "hsr_lack_5star_sustain",
                    "severity": "ALTA",
                    "severity_color": "#f97316",
                    "badge": "Falta Sustain 5★",
                    "title": "Menos de 2 Sustains Limitados 5★",
                    "description": f"Faltam 2 sustains 5★ ({', '.join(rec_sust[:4])}).",
                    "endgame_impact": "Risco de CC e one-shot nos andares 11 e 12.",
                    "suggested_archetype": "Preservação / Abundância 5★",
                    "recommended_characters": rec_sust,
                }
            )

        if len(owned_pf) == 0:
            rec_pf = _top_unowned("pf_erudition", 3)
            critical_gaps.append(
                {
                    "penalty": 15,
                    "id": "hsr_no_pure_fiction_core",
                    "severity": "ALTA",
                    "severity_color": "#f97316",
                    "badge": "Falta Núcleo de PF",
                    "title": "Sem Especialista em AoE para PF",
                    "description": "Nenhum personagem de Erudição / AoE buildado.",
                    "endgame_impact": "Dificuldade para bater 60.000 pts na Pura Ficção.",
                    "suggested_archetype": "Erudição / FuA em AoE",
                    "recommended_characters": rec_pf,
                }
            )

        # Recomendações de Puxadas
        rank_idx = 1
        if len(members("harmony_t0")) < 2:
            rec_harm_pull = _top_unowned("harmony_t0", 4)
            pull_recommendations.append(
                {
                    "priority_rank": rank_idx,
                    "archetype": "Harmonia Universal (Action Advance / RES PEN)",
                    "badge": "Prioridade Máxima",
                    "tag": "Buffer de Conta",
                    "characters": rec_harm_pull,
                    "reason": "Maior ganho de dano por pull no HSR — corta ciclos em praticamente qualquer time.",
                    "impact_score": "-2 a 4 ciclos no MoC",
                }
            )
            rank_idx += 1

        if len(members("sustain_5star")) < 2:
            pull_recommendations.append(
                {
                    "priority_rank": rank_idx,
                    "archetype": "Sustain 5★ (Preservação / Abundância)",
                    "badge": "Alta Prioridade",
                    "tag": "Sustain & Utilidade",
                    "characters": _top_unowned("sustain_5star", 3),
                    "reason": "Fecha sobrevivência, cleanse e utilidade ofensiva para o MoC 12.",
                    "impact_score": "Sustain seguro no MoC 12",
                }
            )
            rank_idx += 1

        if len(members("crit_dps")) == 0 and len(members("break")) < 2:
            pull_recommendations.append(
                {
                    "priority_rank": rank_idx,
                    "archetype": "Main DPS T0 (Endgame Carry)",
                    "badge": "Alta Prioridade",
                    "tag": "Carry de Endgame",
                    "characters": _top_unowned("crit_dps", 3),
                    "reason": "Carries de alto teto com ignore de fraqueza ou burst consistente.",
                    "impact_score": "Fecha 36★ MoC / 12★ AS",
                }
            )
            rank_idx += 1

    # ==========================================
    # 3. ZENLESS ZONE ZERO
    # ==========================================
    elif g == "zzz":
        owned_stunners_s = count_in_group("stunners_s")
        owned_stunners_all = count_in_group("stunners_all")

        owned_supports_all = count_in_group("supports_all")

        owned_attack_dps = count_in_group("attack_dps")

        owned_anomaly_dps = count_in_group("anomaly_dps")

        # Status
        st_stun = (
            "Excelente" if len(owned_stunners_s) >= 2 else ("Suficiente" if len(owned_stunners_all) >= 2 else "Atenção")
        )
        col_stun = "#10b981" if st_stun == "Excelente" else ("#3b82f6" if st_stun == "Suficiente" else "#f59e0b")
        archetypes_summary.append(
            {
                "key": "stunners",
                "title": "Atordoadores (Stun / Daze)",
                "icon": "fa-bolt",
                "status": st_stun,
                "status_color": col_stun,
                "owned_count": len(owned_stunners_all),
                "target_count": 2,
                "owned_characters": owned_stunners_all,
                "description": "Multiplicador de 150%+ na janela de Stun.",
            }
        )

        st_supp = (
            "Excelente"
            if len(owned_supports_all) >= 3
            else ("Suficiente" if len(owned_supports_all) >= 2 else "Atenção")
        )
        col_supp = "#10b981" if st_supp == "Excelente" else ("#3b82f6" if st_supp == "Suficiente" else "#f59e0b")
        archetypes_summary.append(
            {
                "key": "supports",
                "title": "Suporte & Defesa (ATK / DEF Shred)",
                "icon": "fa-shield-halved",
                "status": st_supp,
                "status_color": col_supp,
                "owned_count": len(owned_supports_all),
                "target_count": 2,
                "owned_characters": owned_supports_all,
                "description": "Quick Assist, buff de ATK flat e DEF shred.",
            }
        )

        st_atk = (
            "Excelente" if len(owned_attack_dps) >= 2 else ("Suficiente" if len(owned_attack_dps) >= 1 else "Atenção")
        )
        col_atk = "#10b981" if st_atk == "Excelente" else ("#3b82f6" if st_atk == "Suficiente" else "#f59e0b")
        archetypes_summary.append(
            {
                "key": "attack_dps",
                "title": "Ataque, Ruptura e Armeiro (Dano Direto)",
                "icon": "fa-crosshairs",
                "status": st_atk,
                "status_color": col_atk,
                "owned_count": len(owned_attack_dps),
                "target_count": 2,
                "owned_characters": owned_attack_dps,
                "description": "Burst concentrado em janela de Stun e Chain Attack.",
            }
        )

        st_anom = (
            "Excelente" if len(owned_anomaly_dps) >= 2 else ("Suficiente" if len(owned_anomaly_dps) >= 1 else "Atenção")
        )
        col_anom = "#10b981" if st_anom == "Excelente" else ("#3b82f6" if st_anom == "Suficiente" else "#f59e0b")
        archetypes_summary.append(
            {
                "key": "anomaly_dps",
                "title": "Anomalia (DoT / Desordem)",
                "icon": "fa-flask-vial",
                "status": st_anom,
                "status_color": col_anom,
                "owned_count": len(owned_anomaly_dps),
                "target_count": 2,
                "owned_characters": owned_anomaly_dps,
                "description": "Procs de Anomalia e Desordem sem depender de janela de Stun.",
            }
        )

        # Cobertura de Atributos ZZZ (dinâmica via roster + static_data/)
        elemental_coverage.extend(_compute_elemental_coverage("zzz", owned_chars_map))

        # Lacunas Críticas
        if len(owned_stunners_s) == 0:
            rec_stun = _top_unowned("stunners_s", 4)
            critical_gaps.append(
                {
                    "penalty": 22,
                    "id": "zzz_no_s_stunner",
                    "severity": "CRÍTICA",
                    "severity_color": "#ef4444",
                    "badge": "Stun Lento",
                    "title": "Sem Stunner Rank S",
                    "description": "Sem atordoador Rank S para os dois lados da Shiyu.",
                    "endgame_impact": "Barra de Daze lenta nos chefes da Shiyu Crítica 5–7.",
                    "suggested_archetype": "Stunner Rank S de alto Impacto",
                    "recommended_characters": rec_stun,
                }
            )

        if len(owned_supports_all) < 2:
            critical_gaps.append(
                {
                    "penalty": 18,
                    "id": "zzz_lack_support",
                    "severity": "ALTA",
                    "severity_color": "#f97316",
                    "badge": "Falta Suporte",
                    "title": "Menos de 2 Suportes ou Defensores",
                    "description": "Cada lado da Shiyu precisa de um Suporte ou Defensor montado.",
                    "endgame_impact": "DPS sem buff no segundo lado da Shiyu.",
                    "suggested_archetype": "Suporte Rank S",
                    "recommended_characters": _top_unowned("supports_all", 4),
                }
            )

        if len(owned_attack_dps) + len(owned_anomaly_dps) < 2:
            rec_dps_z = (_top_unowned("attack_dps", 2) + _top_unowned("anomaly_dps", 2))[:4]
            critical_gaps.append(
                {
                    "penalty": 25,
                    "id": "zzz_lack_dps",
                    "severity": "CRÍTICA",
                    "severity_color": "#ef4444",
                    "badge": "Falta DPS",
                    "title": "Menos de 2 Main DPS",
                    "description": "Menos de 2 agentes de Ataque ou Anomalia buildados.",
                    "endgame_impact": "Falta DPS para Rank S nos dois lados da Shiyu.",
                    "suggested_archetype": "DPS Rank S (Ataque ou Anomalia)",
                    "recommended_characters": rec_dps_z,
                }
            )

        # Recomendações de Puxadas
        rank_idx = 1
        if len(members("stunners_s")) == 0:
            pull_recommendations.append(
                {
                    "priority_rank": rank_idx,
                    "archetype": "Stunner Rank S",
                    "badge": "Prioridade Máxima",
                    "tag": "Stun",
                    "characters": _top_unowned("stunners_s", 4),
                    "reason": "Acelera a barra de Daze e sobe o multiplicador de Stun nos chefes da Shiyu 7.",
                    "impact_score": "-40s no clear da Shiyu 7",
                }
            )
            rank_idx += 1

        if len(members("anomaly_dps")) == 0:
            pull_recommendations.append(
                {
                    "priority_rank": rank_idx,
                    "archetype": "Anomalia / Desordem",
                    "badge": "Alta Prioridade",
                    "tag": "Anomalia",
                    "characters": _top_unowned("anomaly_dps", 3),
                    "reason": "Ignora janela de Stun e fecha DPS alto via Desordem em chefes de Daze resistente.",
                    "impact_score": "Alternativa contra chefes anti-Stun",
                }
            )
            rank_idx += 1

    for card in archetypes_summary:
        # Quem a conta tem no papel, mas ainda sem nível ou nota para lutar
        card["unbuilt_characters"] = members(_CARD_GROUP[g][card["key"]], built=False)

    uncovered = [row["element"] for row in elemental_coverage if not row["built_count"]]
    if len(uncovered) >= 2:
        critical_gaps.append(
            {
                "penalty": min(16, 4 * len(uncovered)),
                "id": f"{g}_elements_uncovered",
                "severity": "MÉDIA",
                "severity_color": "#f59e0b",
                "badge": "Elemento Descoberto",
                "title": "Elementos sem ninguém montado",
                "description": f"Sem personagem pronto de: {', '.join(uncovered)}.",
                "endgame_impact": "Ciclos com essas fraquezas ficam mais caros.",
                "suggested_archetype": "Um personagem montado por elemento",
                "recommended_characters": [],
            }
        )

    for gap in critical_gaps:
        groups, needed = _GAP_NEEDS.get(gap["id"], ((), 0))
        waiting = members(*groups, built=False) if groups else []
        # Quem já está na conta cobre a lacuna com resina, sem precisar de pull
        gap["build_first"] = waiting if len(members(*groups, built=True)) + len(waiting) >= needed else []
        if gap["build_first"]:
            gap["penalty"] = gap["penalty"] // 2
            gap["recommended_characters"] = waiting[:4]
            gap["description_msg"] = msg("gap_build_first", names=", ".join(waiting[:4]))

    overall_score = max(20, 100 - sum(gap["penalty"] for gap in critical_gaps))
    if overall_score >= 85:
        score_grade = "S"
        score_label = "Cobertura fechada para endgame"
        score_color = "#10b981"
    elif overall_score >= 70:
        score_grade = "A"
        score_label = "Conta equilibrada, poucos ajustes"
        score_color = "#3b82f6"
    elif overall_score >= 50:
        score_grade = "B"
        score_label = "Faltam peças em arquétipos-base"
        score_color = "#f59e0b"
    else:
        score_grade = "C"
        score_label = "Faltam suportes e sustain de base"
        score_color = "#ef4444"

    # Avaliação de Prontidão de Endgame
    # Cada time precisa do seu DPS, de quem o mantenha vivo ou o fortaleça e de gente suficiente
    carries = members("main_dps", "attack_dps", "anomaly_dps", built=True)
    partners = members(*(("stunners_all", "supports_all") if g == "zzz" else ("sustain_all",)), built=True)
    endgame_teams_ready = min(2, len(carries), len(partners), built_chars // (3 if g == "zzz" else 4))
    endgame_readiness = {
        "status": f"{endgame_teams_ready}/2 Times Prontos",
        "teams_ready": endgame_teams_ready,
        "summary": (
            "Os 2 times fecham endgame com folga."
            if endgame_teams_ready == 2
            else "1 time fechado; falta reforçar o segundo nos arquétipos abaixo."
            if endgame_teams_ready == 1
            else "Foque resina em fechar o primeiro time completo antes de abrir novos bonecos."
        ),
        "details": [gap["title"] for gap in critical_gaps],
    }

    # Resumo formatado em Markdown consolidado
    rag_lines = [
        f"### DIAGNÓSTICO DA CONTA ({game_names.get(g, g.upper())}):",
        f"- **Nota da Conta:** {overall_score}/100 ({score_grade} — {score_label})",
        f"- **Buildados:** {built_chars} de {total_chars}",
        f"- **Endgame:** {endgame_teams_ready}/2 times",
    ]
    if critical_gaps:
        rag_lines.append("- **Gargalos:**")
        for cg in critical_gaps:
            rag_lines.append(
                f"  * [{cg['severity']}] {cg['title']}: {cg['description']} -> *Alvos:* {', '.join(cg['recommended_characters'])}"
            )
    else:
        rag_lines.append("- **Gargalos:** Nenhum gargalo crítico.")

    if pull_recommendations:
        rag_lines.append("- **Prioridade de Pulls:**")
        for pr in pull_recommendations:
            rag_lines.append(
                f"  {pr['priority_rank']}. **{pr['archetype']}** ({', '.join(pr['characters'])}): {pr['reason']}"
            )

    rag_summary_markdown = "\n".join(rag_lines)

    return {
        "game_id": g,
        "game_name": game_names.get(g, g.upper()),
        "overall_score": overall_score,
        "score_grade": score_grade,
        "score_label": score_label,
        "score_color": score_color,
        "total_characters": total_chars,
        "built_characters": built_chars,
        "archetypes_summary": archetypes_summary,
        "elemental_coverage": elemental_coverage,
        "critical_gaps": critical_gaps,
        "pull_recommendations": pull_recommendations,
        "endgame_readiness": endgame_readiness,
        "rag_summary_markdown": rag_summary_markdown,
    }


_CRAFT_MAIN_SPLIT = re.compile(r"\s*(?:>=|<=|[>=/]|\bor\b|\bou\b)\s*", re.IGNORECASE)
_MAIN_LABELS_PT = {
    "atk": "ATQ%",
    "hp": "PV%",
    "def": "DEF%",
    "spd": "Velocidade",
    "crit_rate": "Taxa Crítica",
    "crit_dmg": "Dano Crítico",
    "em": "Proficiência Elemental",
    "ehr": "Acerto de Efeito",
    "break_effect": "Efeito de Quebra",
    "healing": "Bônus de Cura",
    "pen_pct": "Taxa de Perfuração",
    "anomaly_prof": "Proficiência de Anomalia",
    "impact": "Impacto",
}
_GENSHIN_SLOT_KEYS = {"1": "flower", "2": "plume", "3": "sands", "4": "goblet", "5": "circlet"}


def craft_main_options(raw_main: Any) -> List[str]:
    """Separa "ATK% >= Energy Regen Rate" nas opções do guia, sem repetir o mesmo atributo (máx. 2)."""
    from calculators.equipment_comparator import normalize_main_stat_key

    options: List[str] = []
    seen = set()
    for part in _CRAFT_MAIN_SPLIT.split(str(raw_main or "")):
        label = part.strip(" .;,")
        key = normalize_main_stat_key(label)
        if not label or not key[0] or key in seen:
            continue
        seen.add(key)
        options.append(label if key[0] == "elem_dmg" else _MAIN_LABELS_PT.get(key[0], label))
    return options[:2]


def _craft_slot_key(slot: Any, game_id: str) -> str:
    from calculators.equipment_comparator import _unify_slot_key

    raw = str(slot or "").strip()
    if game_id == "genshin" and raw in _GENSHIN_SLOT_KEYS:
        return _GENSHIN_SLOT_KEYS[raw]
    return _unify_slot_key(raw, game_id)


def _craft_current_piece(relics: list, slot: Any, options: List[str], game_id: str) -> Dict[str, Any] | None:
    """Peça equipada no slot alvo, com nota e se o main já é um dos que o guia pede."""
    from calculators.equipment_comparator import _main_stats_match, normalize_main_stat_key

    target = _craft_slot_key(slot, game_id)
    for relic in relics or []:
        if not isinstance(relic, dict) or _craft_slot_key(relic.get("slot"), game_id) != target:
            continue
        main = str(relic.get("main") or relic.get("main_stat") or "")
        player_key = normalize_main_stat_key(main)
        return {
            "name": relic.get("name") or "",
            "icon": relic.get("icon") or "",
            "slot": relic.get("slot") or "",
            "subs": relic.get("sub") or relic.get("substats") or "",
            "main": main,
            "grade": str(relic.get("grade") or ""),
            "score": round(_safe_float(relic.get("score"), 0.0), 1),
            "main_ok": any(_main_stats_match(player_key, normalize_main_stat_key(o)) for o in options),
        }
    return None


def recommend_relic_crafting(game_id: str, roster: list, focus_names: list | None = None) -> dict:
    """
    Ordena os alvos de Resina Automodeladora (HSR), Elixir Santificador (Genshin) ou Calibrador de Discos (ZZZ)
    pelo ganho esperado: nota média de uma peça nova menos a nota da atual, com peso pela raridade do main.
    `focus_names` (endgame recente) multiplica o ganho, sem excluir ninguém. Slot já resolvido fica de fora.
    """
    import build_calculator as bc
    from calculators import craft_value

    g = game_id.lower().strip()
    game_names = {"genshin": "Genshin Impact", "hsr": "Honkai: Star Rail", "zzz": "Zenless Zone Zero"}

    item_names = {
        "genshin": "Elixir Santificador",
        "hsr": "Resina Automodeladora",
        "zzz": "Calibrador de Discos",
    }

    item_icons = {"genshin": "fa-flask-round-potion", "hsr": "fa-cube", "zzz": "fa-compact-disc"}

    top_candidates = []
    for item in roster or []:
        if isinstance(item, dict):
            c_name = item.get("name") or ""
            c_lvl = _safe_int(item.get("level"), 1)
            c_rarity = _safe_int(item.get("rarity"), 4)
            c_score = _safe_float(item.get("overall_score") or item.get("score"), 0.0)
            c_grade = str(item.get("overall_grade") or item.get("grade") or "")
            c_icon = item.get("icon")
            relics = item.get("relics") or []
            if c_lvl >= 50:
                top_candidates.append(
                    {
                        "id": str(item.get("id") or ""),
                        "name": c_name,
                        "level": c_lvl,
                        "rarity": c_rarity,
                        "score": c_score,
                        "grade": c_grade,
                        "icon": c_icon,
                        "relics": relics,
                        "substats_priority": item.get("substats_priority") or [],
                    }
                )

    # Peça vazia em quem não usa nada não é alvo; sem ninguém equipado, vale a lista toda
    top_candidates = [c for c in top_candidates if c["relics"]] or top_candidates
    focus = set(focus_names or [])

    def _substat_label(stat_key: str) -> str:
        from calculators.benchmark_radar import _STAT_DISPLAY_META

        flat_pair = str(stat_key).replace("_pct", "_flat")
        if stat_key in ("hp_pct", "atk_pct", "def_pct"):
            label = "PV" if stat_key == "hp_pct" and g != "genshin" else _STAT_DISPLAY_META[flat_pair]["pt"]
            return f"{label}%"
        return (_STAT_DISPLAY_META.get(stat_key) or _STAT_DISPLAY_META.get(flat_pair) or {}).get("pt") or str(stat_key)

    def _current_score(cand: dict, piece: dict) -> float:
        """Nota da peça; o roster do banco vem sem nota e é medido aqui pela mesma régua da Galeria."""
        if piece["score"] > 0:
            return piece["score"]
        subs = piece["subs"] if isinstance(piece["subs"], str) else ", ".join(
            f"{x.get('name')}: {x.get('val')}" if isinstance(x, dict) else str(x) for x in piece["subs"] or []
        )
        return bc.score_relic(g, cand["id"] or cand["name"], piece["slot"], piece["main"], subs)[1]

    def _slot_gain(cand: dict, slot: str, raw_main: str) -> dict:
        """Ganho de fabricar o main do guia neste slot; `value` já traz raridade e foco."""
        options = craft_main_options(raw_main) or [raw_main]
        # "ATK%" e "PV%" do guia são sempre a versão percentual nos slots de main variável
        main_key = bc.parse_main_stat(options[0])
        slot_key = bc.normalize_slot_name(_craft_slot_key(slot, g), g)
        weights = cand.setdefault("weights", bc.extract_weights_from_guide(g, cand["id"] or cand["name"]))
        expected = craft_value.expected_piece_score(g, main_key, weights)
        piece = _craft_current_piece(cand["relics"], slot, options, g)
        # Slot vazio se resolve com qualquer drop: o ganho da Síntese é só o que o main certo acrescenta
        current = max(0.0, expected - craft_value.MAIN_STAT_SHARE)
        if piece:
            current = piece["score"] = round(_current_score(cand, piece), 1)
            piece["grade"] = piece["grade"] or score_to_grade(current)
        gain = expected - current
        solved = bool(piece and piece["main_ok"] and current > craft_value.GOOD_PIECE_SCORE)
        value = 0.0 if solved else gain * craft_value.rarity_weight(g, slot_key, main_key)
        if cand["name"] in focus and value > 0:
            value *= craft_value.FOCUS_MULTIPLIER
        return {"slot": slot, "main": raw_main, "piece": piece, "expected": expected, "gain": gain, "value": value}

    def _derive_dynamic_craft_cfg(cand: dict, game_key: str) -> dict:
        """Deriva alvo de síntese dinamicamente via guia consolidado e static_data/ (sem tabelas hardcoded)."""
        # Alvo padrão quando o personagem não tem guia: o main stat de menor drop natural de cada jogo
        default_by_game = {
            "genshin": {
                "set": "Set do guia",
                "slot": "Cálice",
                "main": "Dano Elemental",
                "substats": ["Taxa Crítica", "Dano Crítico", "ATQ%", "Recarga"],
                "icon": "fa-wand-magic-sparkles",
            },
            "hsr": {
                "set": "Ornamento do guia",
                "slot": "Corda de Ligação",
                "main": "Recuperação de Energia",
                "substats": ["Velocidade", "Taxa Crítica", "Dano Crítico", "ATQ%"],
                "icon": "fa-cube",
            },
            "zzz": {
                "set": "Disco do guia",
                "slot": "Disco 5",
                "main": "Dano Elemental",
                "substats": ["Taxa Crítica", "Dano Crítico", "ATQ%", "PEN"],
                "icon": "fa-compact-disc",
            },
        }
        cfg = dict(default_by_game.get(game_key, default_by_game["hsr"]))

        try:
            from meta_comparator import find_best_guide_file, parse_meta_target

            if find_best_guide_file(game_key, cand["name"]):
                parsed = parse_meta_target(game_key, cand["name"]) or {}
            else:
                parsed = {}
        except Exception:
            parsed = {}

        sets_list = [s for s in (parsed.get("sets") or []) if s and "não informado" not in str(s).lower()]
        if sets_list:
            cfg["set"] = str(sets_list[0])

        stats_map = parsed.get("stats") or {}
        if isinstance(stats_map, dict) and stats_map:
            slot_items = [(str(k), str(v)) for k, v in stats_map.items() if v and "qualquer" not in str(v).lower()]
            best = max((_slot_gain(cand, slot, main) for slot, main in slot_items), key=lambda row: row["value"], default=None)
            if best:
                cfg.update(best, guided=True)

        subs_raw = parsed.get("substats") or [_substat_label(k) for k in cand["substats_priority"]]
        if isinstance(subs_raw, str):
            subs_list = [x.strip() for x in re.split(r"[>/=,]", subs_raw) if x.strip()]
        elif isinstance(subs_raw, list):
            subs_list = [str(x).strip() for x in subs_raw if str(x).strip()]
        else:
            subs_list = []
        if subs_list:
            cfg["substats"] = subs_list[:4]

        return cfg

    recommendations = []
    rank_counter = 1
    # Sem guia só sobra um palpite genérico; esses entram apenas quando não há guia de ninguém
    configs = [(cand, _derive_dynamic_craft_cfg(cand, g)) for cand in top_candidates]
    if any(cfg.get("guided") for _, cfg in configs):
        configs = [pair for pair in configs if pair[1].get("guided") and pair[1]["value"] > 0]
        configs.sort(key=lambda pair: (-pair[1]["value"], pair[0]["name"]))

    for cand, cfg in configs[:5]:
        main_options = craft_main_options(cfg["main"]) or [cfg["main"]]
        main_label = " ou ".join(main_options)
        piece = cfg.get("piece")
        if piece:
            piece = {k: v for k, v in piece.items() if k not in ("subs", "slot")}

        grade = "" if str(cand["grade"]).upper() == "N/A" else str(cand["grade"])
        has_score = cand["score"] > 0
        if not cand["relics"]:
            piece_status, status_msg = "Sem peças equipadas", msg("craft_status_empty")
        elif not grade:
            piece_status, status_msg = "Build sem nota", msg("craft_status_ungraded")
        elif has_score:
            piece_status = f"Build atual: {grade} ({cand['score']:.0f}%)"
            status_msg = msg("craft_status_graded_pct", grade=grade, score=round(cand["score"]))
        else:
            piece_status, status_msg = f"Build atual: {grade}", msg("craft_status_graded", grade=grade)

        recommendations.append(
            {
                "priority_rank": rank_counter,
                "character_name": cand["name"],
                "character_icon": cand["icon"],
                "target_set_name": cfg["set"],
                "slot_name": cfg["slot"],
                "slot_icon": cfg["icon"],
                "recommended_main_stat": main_label,
                "recommended_substats": cfg["substats"],
                "current_piece": piece,
                "current_piece_status": piece_status,
                "current_piece_status_msg": status_msg,
                "expected_score": round(cfg["expected"]) if cfg.get("guided") else None,
                "score_gain": round(cfg["gain"]) if cfg.get("guided") else None,
                "expected_gain": f"Fecha {main_label} em {cfg['slot']}",
                "expected_gain_msg": msg("craft_gain", main=main_label, slot=cfg["slot"]),
                "urgency": "MÁXIMA" if rank_counter <= 2 else "ALTA",
                "urgency_msg": msg("craft_urgency_max" if rank_counter <= 2 else "craft_urgency_high"),
            }
        )
        rank_counter += 1

    # A dica descreve o primeiro alvo da lista, então nunca contradiz as recomendações
    top = recommendations[0] if recommendations else None
    summary_tip, tip_msg = "", None
    if top and top["score_gain"] is not None:
        params = {
            "char": top["character_name"],
            "main": top["recommended_main_stat"],
            "slot": top["slot_name"],
            "gain": top["score_gain"],
        }
        summary_tip = "Maior ganho: **{slot}** de {main} para {char}, cerca de +{gain} na nota da peça.".format(**params)
        tip_msg = msg("craft_tip_best", **params)

    return {
        "game_id": g,
        "game_name": game_names.get(g, g.upper()),
        "crafting_item_name": item_names.get(g, "Item de Síntese"),
        "crafting_item_msg": msg(f"craft_item_{g}"),
        "crafting_item_icon": item_icons.get(g, "fa-wand-magic-sparkles"),
        "recommendations": recommendations,
        "summary_tip": summary_tip,
        "summary_tip_msg": tip_msg,
    }

