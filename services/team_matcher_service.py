ENDGAME_MODE_EN_MAP = {
    "Caos da Memória (MoC)": "Memory of Chaos (MoC)",
    "Caos da Memória": "Memory of Chaos",
    "Ficção Pura": "Pure Fiction",
    "Sombra Apocalíptica": "Apocalyptic Shadow",
    "Abismo Espiral": "Spiral Abyss",
    "Teatro Imaginário": "Imaginarium Theater",
    "Defesa Shiyu (Shiyu Defense)": "Shiyu Defense",
    "Defesa Shiyu": "Shiyu Defense",
    "Investida Fatal": "Deadly Assault",
    "Cavidade Zero": "Hollow Zero",
}
import os
import re
import json
from typing import List, Dict, Any, Optional, Set
from itertools import permutations

import database
from build_calculator import normalize_char_name
from calculators import character_roles
from calculators.account_strategy import is_battle_ready
from calculators.character_roles import canonical_element, character_profile, current_cycle
from core.config import get_data_path, get_resource_path
from schemas.team_matcher import (
    TeamMemberSubstitute,
    TeamMemberMatch,
    MatchedTeamItem,
    EndgameTeamPairingSuggestion,
    PairingSide,
    EndgameTeamMatchResponse,
)

_MODE_WORDS = {
    "moc": ("memory of chaos", "caos da memória", "moc"),
    "pure_fiction": ("pure fiction", "ficção pura", "pura ficção"),
    "apocalyptic_shadow": ("apocalyptic shadow", "sombra apocalíptica"),
    "spiral_abyss": ("spiral abyss", "abismo espiral"),
    "shiyu_defense": ("shiyu",),
    "deadly_assault": ("deadly assault", "assalto mortal", "investida fatal"),
}
_ELEMENT_PT = {
    "physical": "Físico",
    "fire": "Fogo",
    "ice": "Gelo",
    "lightning": "Raio",
    "electric": "Elétrico",
    "wind": "Vento",
    "ether": "Éter",
    "quantum": "Quântico",
    "imaginary": "Imaginário",
}
# Nota S (60) nas peças já é build completa para o endgame
_FULL_GEAR_SCORE = 60.0
_MAX_LINEUP_TEAMS = 10

_ARCHETYPES_CACHE: Optional[Dict[str, Any]] = None


def _resolve_static_file(filename: str) -> str:
    """Resolve arquivo em static_data priorizando get_data_path antes de get_resource_path."""
    rel = os.path.join("static_data", filename)
    data_p = get_data_path(rel)
    if os.path.exists(data_p):
        return data_p
    return get_resource_path(rel)


def invalidate_team_matcher_cache(game_id: Optional[str] = None) -> None:
    """Descarta funções, fraquezas e manifestos em memória; sem `game_id`, também o catálogo de times."""
    global _ARCHETYPES_CACHE
    character_roles.clear_cache()
    if not game_id:
        _ARCHETYPES_CACHE = None


def load_team_archetypes(game_id: str, force_reload: bool = False) -> List[Dict[str, Any]]:
    """Carrega o catálogo de composições de endgame de static_data/team_archetypes.json."""
    global _ARCHETYPES_CACHE
    g_clean = game_id.lower().strip()
    archetypes_file = _resolve_static_file("team_archetypes.json")

    if force_reload:
        character_roles.clear_cache()

    if _ARCHETYPES_CACHE is None or force_reload:
        if os.path.exists(archetypes_file):
            try:
                with open(archetypes_file, "r", encoding="utf-8") as f:
                    _ARCHETYPES_CACHE = json.load(f)
            except Exception as e:
                print(f"[WARN] Erro ao carregar team_archetypes.json: {e}")
                _ARCHETYPES_CACHE = {}
        else:
            _ARCHETYPES_CACHE = {}

    return _ARCHETYPES_CACHE.get(g_clean, [])


def categorize_role(role_name: str, path: str = "", specialty: str = "") -> str:
    """Classifica qualquer denominação de papel ou classe em uma das 6 categorias táticas fundamentais."""
    combined = f"{role_name} {path} {specialty}".lower()

    # 1. Sustento / Defesa / Cura / Escudo
    if any(
        k in combined
        for k in [
            "sustento",
            "sustain",
            "cura",
            "healer",
            "escudo",
            "shielder",
            "preservation",
            "preservação",
            "preservacao",
            "abundance",
            "abundância",
            "abundancia",
            "defesa",
            "defense",
        ]
    ):
        return "SUSTAIN"

    # 2. Atordoamento / Quebra (ZZZ e Stunners)
    if any(k in combined for k in ["atordoamento", "stun", "quebra", "daze", "impact"]):
        return "STUNNER"

    # 3. Debuffer / Inexistência / DoT / Shred (checado antes de buffer para evitar colisão)
    if any(
        k in combined
        for k in ["debuffer", "inexistência", "inexistencia", "nihility", "dot", "shred", "res pen", "vulnerabilidade"]
    ):
        return "DEBUFFER"

    # 4. Buffer / Amplificação / Harmonia
    if any(
        k in combined
        for k in ["buffer", "harmonia", "harmony", "amplificação", "amplificacao", "amplifier", "support", "suporte"]
    ):
        return "BUFFER"

    # 5. Sub-DPS / Aplicação Elemental
    if any(k in combined for k in ["sub-dps", "off-field", "aplicação", "aplicacao", "anomalia", "anomaly"]):
        return "SUB_DPS"

    # 6. DPS Principal / Ataque
    return "DPS"


_ROLE_CATEGORY = {"sustain": "SUSTAIN", "stun": "STUNNER", "support": "BUFFER", "sub_dps": "SUB_DPS", "dps": "DPS"}
_CATEGORY_ORDER = ("SUSTAIN", "STUNNER", "DEBUFFER", "BUFFER", "SUB_DPS", "DPS")
# Etiquetas que definem um arquétipo inteiro: quem não a tem quebra o time
_ARCHETYPE_TAGS = {"break": "Break", "dot": "DoT"}


def char_categories(game_id: str, char_name: str, char_data: Optional[Dict[str, Any]] = None) -> Set[str]:
    """Categorias táticas do personagem. Vazio quando nenhuma fonte diz a função dele."""
    data = char_data or {}
    if data.get("role"):
        return {categorize_role(data["role"])}
    profile = character_profile(game_id, char_name, data.get("char_id") or data.get("id"))
    if not profile:
        return set()
    categories = {_ROLE_CATEGORY[r] for r in profile.roles if r in _ROLE_CATEGORY}
    if profile.path == "nihility" and profile.roles != {"dps"}:
        categories.add("DEBUFFER")
    return categories


def infer_char_role(game_id: str, char_name: str, char_data: Optional[Dict[str, Any]] = None) -> str:
    """Categoria principal do personagem, ou "" se a função é desconhecida."""
    categories = char_categories(game_id.lower().strip(), char_name, char_data)
    return next((c for c in _CATEGORY_ORDER if c in categories), "")


def find_functional_substitutes(
    game_id: str,
    target_role: str,
    target_element: str,
    roster: List[Dict[str, Any]],
    excluded_names: Set[str],
    lang: str = "pt",
    target_name: str = "",
    archetype_tags: Optional[Set[str]] = None,
) -> List[TeamMemberSubstitute]:
    """Personagens da conta com a mesma função, ordenados por arquétipo do time, elemento e preparo."""
    g_clean = game_id.lower().strip()
    target_category = categorize_role(target_role)
    target_profile = character_profile(g_clean, target_name) if target_name else None
    wanted_element = canonical_element(g_clean, target_element)
    wanted_archetype = archetype_tags or set()
    candidates = []

    for c in roster:
        c_name = c.get("name", "").strip()
        if not c_name or normalize_char_name(c_name) in excluded_names:
            continue
        categories = char_categories(g_clean, c_name, c)
        if target_category in categories:
            score, c_category = 60.0, target_category
        elif target_category in ("BUFFER", "DEBUFFER") and categories & {"BUFFER", "DEBUFFER"}:
            score, c_category = 35.0, "BUFFER" if "BUFFER" in categories else "DEBUFFER"
        elif target_category in ("DPS", "SUB_DPS") and categories & {"DPS", "SUB_DPS"}:
            score, c_category = 40.0, "DPS" if "DPS" in categories else "SUB_DPS"
        else:
            continue

        profile = character_profile(g_clean, c_name, c.get("char_id") or c.get("id"))
        shared_archetype = sorted(wanted_archetype & profile.tags) if profile else []
        score += 30.0 * bool(shared_archetype)
        if profile and target_profile:
            score += 5.0 * min(3, len((profile.tags & target_profile.tags) - wanted_archetype))
            # No ZZZ a Especialidade decide o papel: Anomalia não troca de lugar com Ataque
            same_class = bool(profile.path) and profile.path == target_profile.path
            score += (25.0 if g_clean == "zzz" else 10.0) * same_class
        same_element = bool(wanted_element) and canonical_element(g_clean, c.get("element")) == wanted_element
        # No Genshin o elemento é parte da função: é ele que faz a reação
        score += (25.0 if g_clean == "genshin" else 10.0) * same_element

        c_level = c.get("level") or 1
        is_five_star = str(c.get("rarity", "")).startswith("5")
        built = is_battle_ready(g_clean, c_level, c.get("overall_score"))
        score += 20.0 * built + min(c_level, 90) * 0.1 + 5.0 * is_five_star

        en = lang == "en"
        reason = f"{'Same tactical role' if en else 'Mesmo papel tático'} ({target_category.capitalize()})"
        if shared_archetype:
            label = ", ".join(_ARCHETYPE_TAGS[t] for t in shared_archetype)
            reason += f", {label} {'archetype' if en else 'no kit'}"
        if same_element:
            reason += f" {'and same element' if en else 'e mesmo elemento'} ({c.get('element')})"
        if built:
            reason += f" • Lv. {c_level} battle-ready" if en else f" • Nv. {c_level} já preparado"

        candidates.append(
            (
                score,
                TeamMemberSubstitute(
                    name=c_name,
                    role=c_category,
                    element=c.get("element", ""),
                    level=c_level,
                    rarity=5 if is_five_star else 4,
                    rank_str=c.get("rank_str", "C0"),
                    icon=c.get("icon", ""),
                    is_built=built,
                    synergy_reason=reason,
                ),
            )
        )

    candidates.sort(key=lambda x: x[0], reverse=True)
    return [sub for _, sub in candidates[:3]]


def calculate_readiness_score(
    matched_members: List[TeamMemberMatch], max_level: int = 80, scores: Optional[Dict[str, Any]] = None
) -> float:
    """Preparo do time (0 a 100): nível e, quando conhecida, nota das peças. Membro faltando vale zero."""
    if not matched_members:
        return 0.0
    total = 0.0
    for m in matched_members:
        if not m.is_owned:
            continue
        level_pct = min((m.level or 1) / max_level, 1.0) * 100.0
        gear = (scores or {}).get(m.name)
        total += level_pct if gear is None else (level_pct + min(100.0, float(gear) / _FULL_GEAR_SCORE * 100.0)) / 2.0
    return round(total / len(matched_members), 1)


def _mode_id(mode_name: str) -> str:
    """ID do modo no app a partir do nome usado no catálogo de times ("Memory of Chaos" -> "moc")."""
    name = str(mode_name or "").lower()
    return next((mode for mode, words in _MODE_WORDS.items() if any(w in name for w in words)), "")


def _cycle_context(game_id: str, mode_name: str, endgame_data: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Fraquezas por lado da temporada vigente e chefes que o jogador já enfrentou neste mesmo modo."""
    mode_id = _mode_id(mode_name)
    season = current_cycle(game_id, mode_id) if mode_id else None
    boss_tokens: Set[str] = set()
    saved_sides = 0
    for mode in (endgame_data or {}).get("modes") or []:
        if not isinstance(mode, dict) or str(mode.get("id") or "").lower().strip() != mode_id or not mode_id:
            continue
        teams = [t for t in mode.get("teams") or [] if isinstance(t, dict)]
        saved_sides = len(teams)
        for team in teams:
            boss = team.get("boss")
            if isinstance(boss, dict):
                boss_tokens.update(re.findall(r"[a-z0-9]{4,}", str(boss.get("name") or "").lower()))
    sides = season["sides"] if season else []
    return {
        "sides": sides,
        # No Abismo os times salvos são por câmara, não por lado
        "side_count": len(sides) or (3 if saved_sides == 3 and mode_id != "spiral_abyss" else 2),
        "boss_tokens": boss_tokens - {"chefe", "lado"},
    }


def _side_affinity(game_id: str, members: List[TeamMemberMatch], side: Dict[str, List[str]]) -> float:
    """0 a 100: quanto do dano do time acerta a fraqueza deste lado. Resistência ao DPS derruba a nota."""
    weak, resist = set(side.get("weak") or ()), set(side.get("resist") or ())
    score = 0.0
    dealers = [m for m in members if categorize_role(m.role) in ("DPS", "SUB_DPS")]
    main = next((m for m in dealers if categorize_role(m.role) == "DPS"), dealers[0] if dealers else None)
    for m in members:
        element = canonical_element(game_id, m.element)
        if m is main:
            score += 70.0 * (element in weak) - 40.0 * (element in resist)
        elif element in weak:
            score += 20.0 if m in dealers else 10.0
    return round(max(0.0, min(100.0, score)), 1)


def _compute_cycle_affinity(
    game_id: str,
    team_arch: Dict[str, Any],
    members: List[TeamMemberMatch],
    cycle_ctx: Dict[str, Any],
    lang: str = "pt",
) -> tuple[float, List[str], List[float]]:
    """Afinidade (0..100) no melhor lado, etiquetas e a afinidade de cada lado. Sem dado do ciclo, zero."""
    en = lang == "en"
    per_side = [_side_affinity(game_id, members, side) for side in cycle_ctx["sides"]]
    score = max(per_side, default=0.0)
    tags: List[str] = []
    if score > 0:
        best = per_side.index(score)
        weak = cycle_ctx["sides"][best]["weak"]
        hits = sorted({e for m in members if (e := canonical_element(game_id, m.element)) in weak})
        labels = ", ".join(e.capitalize() if en else _ELEMENT_PT.get(e, e.capitalize()) for e in hits)
        tags.append(f"Side {best + 1} weak to {labels}" if en else f"Lado {best + 1} fraco a {labels}")

    rec_text = f"{team_arch.get('recommended_buffs_bosses', '')} {team_arch.get('synergy_notes', '')}".lower()
    if any(tok in rec_text for tok in cycle_ctx["boss_tokens"]):
        score += 35.0
        tags.append("Boss Match" if en else "Afinidade Chefe")
    return round(min(100.0, score), 1), tags, per_side


def _team_effective_roster_set(team: MatchedTeamItem) -> Set[str]:
    """Retorna nomes normalizados dos personagens efetivos (possuídos + substituto principal)."""
    used: Set[str] = set()
    for m in team.members:
        if m.is_owned:
            used.add(normalize_char_name(m.name))
        elif m.substitutes:
            used.add(normalize_char_name(m.substitutes[0].name))
    return {x for x in used if x}


def _best_lineup(
    teams: List[MatchedTeamItem], sides: int, affinities: Dict[str, List[float]]
) -> Optional[tuple[float, List[MatchedTeamItem]]]:
    """Melhor combinação de um time por lado sem repetir personagem."""
    rosters = {t.team_id: _team_effective_roster_set(t) for t in teams}
    best: Optional[tuple[float, List[MatchedTeamItem]]] = None
    for lineup in permutations([t for t in teams if rosters[t.team_id]], sides):
        used = [rosters[t.team_id] for t in lineup]
        if len(set().union(*used)) != sum(len(u) for u in used):
            continue
        value = 40.0 * all(t.is_ready for t in lineup)
        for index, team in enumerate(lineup):
            per_side = affinities.get(team.team_id) or []
            affinity = per_side[index] if index < len(per_side) else team.cycle_affinity_score
            value += team.match_percentage + team.readiness_score * 0.3 + affinity * 0.5
        value /= sides
        if best is None or value > best[0]:
            best = (value, list(lineup))
    return best


def _find_best_conflict_free_pairing(
    matched_teams: List[MatchedTeamItem],
    contexts: Dict[str, Dict[str, Any]],
    affinities: Dict[str, List[float]],
    lang: str = "pt",
) -> Optional[EndgameTeamPairingSuggestion]:
    """Um time por lado, todos do mesmo modo. Se faltar time para o terceiro lado, sugere dois."""
    found: List[tuple[float, str, List[MatchedTeamItem]]] = []
    for mode in dict.fromkeys(t.mode for t in matched_teams):
        in_mode = [t for t in matched_teams if t.mode == mode]
        candidates = [t for t in in_mode if t.match_percentage >= 50.0]
        candidates = (candidates if len(candidates) >= 2 else in_mode)[:_MAX_LINEUP_TEAMS]
        for sides in range(contexts[mode]["side_count"], 1, -1):
            lineup = _best_lineup(candidates, sides, affinities)
            if lineup:
                found.append((lineup[0], mode, lineup[1]))
                break
    if not found:
        return None

    _value, mode, lineup = max(found, key=lambda row: row[0])
    season_sides = contexts[mode]["sides"]
    sides = [
        PairingSide(
            team_id=team.team_id,
            team_name=team.team_name,
            weaknesses=season_sides[i]["weak"] if i < len(season_sides) else [],
            affinity=(affinities.get(team.team_id) or [])[i] if i < len(affinities.get(team.team_id) or []) else 0.0,
        )
        for i, team in enumerate(lineup)
    ]
    avg_match = round(sum(t.match_percentage for t in lineup) / len(lineup), 1)
    avg_ready = round(sum(t.readiness_score for t in lineup) / len(lineup), 1)
    return EndgameTeamPairingSuggestion(
        mode=mode,
        sides=sides,
        side_1_team_id=lineup[0].team_id,
        side_1_name=lineup[0].team_name,
        side_2_team_id=lineup[1].team_id,
        side_2_name=lineup[1].team_name,
        combined_match_pct=avg_match,
        combined_readiness=avg_ready,
        conflict_free=True,
        shared_characters=[],
        reason=(
            f"{len(lineup)} sides with no repeated character • {avg_match:.0f}% avg match"
            if lang == "en"
            else f"{len(lineup)} lados sem repetir personagem • {avg_match:.0f}% compat. média"
        ),
    )


def match_endgame_teams(
    game_id: str,
    uid: Optional[str] = None,
    mode: Optional[str] = None,
    min_match: float = 0.0,
    lang: str = "pt",
    roster: Optional[List[Dict[str, Any]]] = None,
) -> EndgameTeamMatchResponse:
    """
    Cruza as equipes de referência de endgame com o roster real do jogador.
    Calcula percentual de compatibilidade, membros possuídos e substitutos disponíveis no roster.
    `roster` enriquecido traz a nota das peças; sem ele a prontidão olha só o nível.
    """
    g_clean = (game_id or "hsr").lower().strip()
    if g_clean not in ["hsr", "genshin", "zzz"]:
        raise ValueError("Jogo inválido. Escolha 'hsr', 'genshin' ou 'zzz'.")

    target_uid = uid or database.get_active_uid(g_clean)
    roster_data = roster or database.get_roster_data(g_clean, uid=target_uid)
    endgame_data = database.get_endgame_data(g_clean, uid=target_uid)
    contexts: Dict[str, Dict[str, Any]] = {}
    affinities: Dict[str, List[float]] = {}

    # Mapa normalizado de personagens possuídos
    owned_map: Dict[str, Dict[str, Any]] = {}
    for c in roster_data:
        c_name = c.get("name", "").strip()
        if c_name:
            norm = normalize_char_name(c_name)
            owned_map[norm] = c
            owned_map[c_name.lower()] = c

    archetypes = load_team_archetypes(g_clean)
    available_modes = sorted(list(set(t.get("mode", "") for t in archetypes if t.get("mode"))))

    matched_teams: List[MatchedTeamItem] = []
    max_lvl = 90 if g_clean == "genshin" else (80 if g_clean == "hsr" else 60)

    for t_arch in archetypes:
        t_mode = t_arch.get("mode", "")
        if mode and mode.lower() not in t_mode.lower():
            continue

        raw_members = t_arch.get("members", [])
        total_members_count = len(raw_members)
        if total_members_count == 0:
            continue

        matched_members: List[TeamMemberMatch] = []
        owned_count = 0
        excluded_names: Set[str] = set()

        # 1. Primeiro passo: identifica os membros possuídos da composição
        for m in raw_members:
            m_name = m.get("name", "").strip()
            m_norm = normalize_char_name(m_name)
            m_lower = m_name.lower()

            user_char = owned_map.get(m_norm) or owned_map.get(m_lower)
            if user_char:
                owned_count += 1
                excluded_names.add(m_norm)
                matched_members.append(
                    TeamMemberMatch(
                        name=m_name,
                        role=m.get("role", "DPS"),
                        element=user_char.get("element") or m.get("element", ""),
                        is_owned=True,
                        level=user_char.get("level", 1),
                        rarity=5 if str(user_char.get("rarity", "")).startswith("5") else 4,
                        rank_str=user_char.get("rank_str", "C0"),
                        icon=user_char.get("icon", ""),
                        is_built=is_battle_ready(g_clean, user_char.get("level"), user_char.get("overall_score")),
                        substitutes=[],
                    )
                )
            else:
                matched_members.append(
                    TeamMemberMatch(
                        name=m_name,
                        role=m.get("role", "DPS"),
                        element=m.get("element", ""),
                        is_owned=False,
                        level=None,
                        rarity=None,
                        rank_str=None,
                        icon=None,
                        substitutes=[],
                    )
                )

        profiles = [character_profile(g_clean, m.name) for m in matched_members]
        # Etiqueta presente em dois ou mais membros é o que sustenta o time (Super Quebra, DoT)
        archetype_tags = {t for t in _ARCHETYPE_TAGS if sum(1 for p in profiles if p and t in p.tags) >= 2}

        # 2. Segundo passo: busca substitutos no roster para os faltantes
        for m_item in matched_members:
            if not m_item.is_owned:
                subs = find_functional_substitutes(
                    game_id=g_clean,
                    target_role=m_item.role,
                    target_element=m_item.element or "",
                    roster=roster_data,
                    excluded_names=excluded_names,
                    lang=lang,
                    target_name=m_item.name,
                    archetype_tags=archetype_tags,
                )
                m_item.substitutes = subs
                # Evita reutilizar o mesmo substituto sugerido em outro slot faltante da mesma equipe
                if subs:
                    excluded_names.add(normalize_char_name(subs[0].name))

        match_pct = round((owned_count / total_members_count) * 100.0, 1)
        if match_pct < min_match:
            continue

        gear_scores = {
            m.name: (owned_map.get(normalize_char_name(m.name)) or owned_map.get(m.name.lower()) or {}).get("overall_score")
            for m in matched_members
            if m.is_owned
        }
        readiness = calculate_readiness_score(matched_members, max_level=max_lvl, scores=gear_scores)

        # Pronto é poder entrar hoje: todos montados, com no máximo um substituto
        is_ready = owned_count >= total_members_count - 1 and all(
            m.is_built if m.is_owned else bool(m.substitutes and m.substitutes[0].is_built) for m in matched_members
        )
        shown_mode = ENDGAME_MODE_EN_MAP.get(t_mode, t_mode) if lang == "en" else t_mode
        if shown_mode not in contexts:
            contexts[shown_mode] = _cycle_context(g_clean, t_mode, endgame_data)
        aff_score, aff_tags, per_side = _compute_cycle_affinity(
            g_clean, t_arch, matched_members, contexts[shown_mode], lang=lang
        )
        team_id = t_arch.get("team_id", f"{g_clean}_{len(matched_teams)}")
        affinities[team_id] = per_side

        matched_teams.append(
            MatchedTeamItem(
                team_id=team_id,
                team_name=t_arch.get("team_name", "Composição Metagame"),
                game_id=g_clean,
                mode=shown_mode,
                tier_or_rank=t_arch.get("tier_or_rank", ""),
                avg_performance=t_arch.get("avg_performance", ""),
                usage_rate=t_arch.get("usage_rate", ""),
                match_percentage=match_pct,
                owned_count=owned_count,
                total_count=total_members_count,
                is_ready=is_ready,
                readiness_score=readiness,
                members=matched_members,
                synergy_notes=t_arch.get("synergy_notes", ""),
                recommended_buffs_bosses=t_arch.get("recommended_buffs_bosses", ""),
                cycle_affinity_score=aff_score,
                cycle_affinity_tags=aff_tags,
            )
        )

    # Ordena: 100% primeiro, depois por match_percentage decrescente, readiness_score e afinidade com o ciclo
    matched_teams.sort(key=lambda t: (t.match_percentage, t.readiness_score, t.cycle_affinity_score), reverse=True)
    recommended_pairing = _find_best_conflict_free_pairing(matched_teams, contexts, affinities, lang=lang)

    return EndgameTeamMatchResponse(
        status="success",
        game_id=g_clean,
        uid=target_uid,
        mode_filter=mode,
        total_teams=len(matched_teams),
        ready_teams_count=sum(t.is_ready for t in matched_teams),
        teams=matched_teams,
        available_modes=[ENDGAME_MODE_EN_MAP.get(m, m) for m in available_modes] if lang == "en" else available_modes,
        recommended_pairing=recommended_pairing,
    )
