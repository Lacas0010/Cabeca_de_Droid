import os
import re
import json
import unicodedata
from difflib import SequenceMatcher
from typing import Any, Dict
from calculators.progression import UNKNOWN_MATERIAL, UNKNOWN_MATERIAL_EN, load_progression
from core.config import get_resource_path

TRANSLATIONS: Dict[str, str] = {}
REVERSE_TRANSLATIONS: Dict[str, str] = {}
try:
    trans_path = get_resource_path("traducoes.json")
    if os.path.exists(trans_path):
        with open(trans_path, "r", encoding="utf-8") as f:
            TRANSLATIONS = json.load(f)
            REVERSE_TRANSLATIONS = {v.lower().strip(): k for k, v in TRANSLATIONS.items()}
except Exception as te:
    print(f"[WARN] Não foi possível carregar traducoes.json: {te}")

CHARACTER_TRANSLATIONS: Dict[str, str] = {
    # HSR
    "Silver Wolf": "Loba Prateada",
    "Silver Wolf Lv. 999": "Loba Prateada Nv. 999",
    "Silver Wolf • Lv. 999": "Loba Prateada • Nv. 999",
    "Trailblazer": "Desbravador",
    "Trailblazer (Destruction)": "Desbravador (Destruição)",
    "Trailblazer (Preservation)": "Desbravador (Preservação)",
    "Trailblazer (Harmony)": "Desbravador (Harmonia)",
    "Trailblazer (Remembrance)": "Desbravador (Recordação)",
    "Trailblazer (Elation)": "Desbravador (Euforia)",
    "Trailblazer • Destruction": "Desbravador • Destruição",
    "Trailblazer • Preservation": "Desbravador • Preservação",
    "Trailblazer • Harmony": "Desbravador • Harmonia",
    "Trailblazer • Remembrance": "Desbravador • Recordação",
    "Trailblazer • Elation": "Desbravador • Euforia",
    "March 7th": "7 de Março",
    "March 7th (The Hunt)": "7 de Março (Caça)",
    "March 7th • The Hunt": "7 de Março • A Caça",
    "March 7th (Preservation)": "7 de Março (Preservação)",
    "March 7th • Preservation": "7 de Março • Preservação",
    "March 7th (Evernight)": "7 de Março (Noite Eterna)",
    "Evernight": "Noite Eterna",
    "Black Swan": "Cisne Negro",
    "Firefly": "Vaga-lume",
    "Sparkle": "Faísca",
    "Aventurine": "Aventurina",
    "The Herta": "A Herta",
    "The Dahlia": "A Dália",
    "Topaz & Numby": "Topaz e Dinheirinho",
    "Dan Heng • Imbibitor Lunae": "Dan Heng • Embebedor de Luna",
    "Tingyun • Fugue": "Tingyun • Fuga",
    "Dr. Ratio": "Doutor Ratio",
    "Sunday": "Domingo",
    "Acheron": "Aqueronte",
    # Genshin
    "Traveler": "Viajante",
    "Traveler (Anemo)": "Viajante (Anemo)",
    "Traveler (Geo)": "Viajante (Geo)",
    "Traveler (Electro)": "Viajante (Electro)",
    "Traveler (Dendro)": "Viajante (Dendro)",
    "Traveler (Hydro)": "Viajante (Hydro)",
    "Traveler (Pyro)": "Viajante (Pyro)",
    "Traveler (Cryo)": "Viajante (Cryo)",
    "Wanderer": "Andarilho",
    "Raiden Shogun": "Shogun Raiden",
    "Arlecchino": "Arlequino",
    "Mannequin": "Manequina",
    # ZZZ
    "Soldier 11": "Soldado 11",
    "Anby: Soldier 0": "Anby (Soldado 0)",
    "Cissia": "Císsia",
    "Sunbringer": "Alvorada",
    "Orphie & Magus": "Orfeu & Magus",
}

PATH_TRANSLATIONS: Dict[str, str] = {
    # HSR Paths
    "Destruction": "Destruição",
    "The Hunt": "A Caça",
    "Erudition": "Erudição",
    "Harmony": "Harmonia",
    "Nihility": "Inexistência",
    "Preservation": "Preservação",
    "Abundance": "Abundância",
    "Remembrance": "Recordação",
    "Elation": "Euforia",
    # ZZZ Specialties
    "Attack": "Ataque",
    "Stun": "Atordoamento",
    "Anomaly": "Anomalia",
    "Support": "Suporte",
    "Defense": "Defesa",
    "Rupture": "Ruptura",
    "Armorer": "Armeiro",
    # Genshin Weapon Types
    "Sword": "Espada",
    "Claymore": "Espadão",
    "Polearm": "Lança",
    "Bow": "Arco",
    "Catalyst": "Catalisador",
}

STAT_TRANSLATIONS: Dict[str, str] = {
    "Speed": "Velocidade",
    "SPD": "VEL",
    "HP": "Vida",
    "Max HP": "Vida Máx.",
    "ATK": "ATQ",
    "Attack": "Ataque",
    "DEF": "DEF",
    "Defense": "Defesa",
    "CRIT Rate": "Taxa CRIT",
    "CRIT DMG": "Dano CRIT",
    "Break Effect": "Efeito de Quebra",
    "Effect Hit Rate": "Taxa de Acerto de Efeito",
    "Effect RES": "Resistência a Efeito",
    "Energy Regen Rate": "Taxa de Regeneração de Energia",
    "Energy Regen": "Regen. Energia",
    "Energy Recharge": "Recarga de Energia",
    "Elemental Mastery": "Proficiência Elemental",
    "Healing Bonus": "Bônus de Cura",
    "Incoming Healing": "Cura Recebida",
    "Anomaly Proficiency": "Proficiência de Anomalia",
    "Anomaly Mastery": "Maestria de Anomalia",
    "PEN Ratio": "Taxa de Perfuração",
    "Impact": "Impacto",
    "Physical DMG Boost": "Bônus de Dano Físico",
    "Fire DMG Boost": "Bônus de Dano de Fogo",
    "Ice DMG Boost": "Bônus de Dano de Gelo",
    "Lightning DMG Boost": "Bônus de Dano de Raio",
    "Wind DMG Boost": "Bônus de Dano de Vento",
    "Quantum DMG Boost": "Bônus de Dano Quântico",
    "Imaginary DMG Boost": "Bônus de Dano Imaginário",
    "Anemo DMG Bonus": "Bônus de Dano Anemo",
    "Pyro DMG Bonus": "Bônus de Dano Pyro",
    "Hydro DMG Bonus": "Bônus de Dano Hydro",
    "Electro DMG Bonus": "Bônus de Dano Electro",
    "Cryo DMG Bonus": "Bônus de Dano Cryo",
    "Geo DMG Bonus": "Bônus de Dano Geo",
    "Dendro DMG Bonus": "Bônus de Dano Dendro",
    "Electric DMG Boost": "Bônus de Dano Elétrico",
    "Ether DMG Boost": "Bônus de Dano Éter",
}

ELEMENT_TRANSLATIONS: Dict[str, str] = {
    "Physical": "Físico",
    "Fire": "Fogo",
    "Ice": "Gelo",
    "Lightning": "Raio",
    "Electric": "Elétrico",
    "Wind": "Vento",
    "Quantum": "Quântico",
    "Imaginary": "Imaginário",
    "Ether": "Éter",
    "Anemo": "Anemo",
    "Geo": "Geo",
    "Electro": "Electro",
    "Dendro": "Dendro",
    "Hydro": "Hydro",
    "Pyro": "Pyro",
    "Cryo": "Cryo",
}

# Mescla os dicionários base
for _d in (CHARACTER_TRANSLATIONS, PATH_TRANSLATIONS, STAT_TRANSLATIONS, ELEMENT_TRANSLATIONS):
    for k, v in _d.items():
        if k not in TRANSLATIONS:
            TRANSLATIONS[k] = v
        v_low = v.lower().strip()
        if v_low not in REVERSE_TRANSLATIONS:
            REVERSE_TRANSLATIONS[v_low] = k

# Sinônimos e variações comuns em português para busca reversa
_EXTRA_REVERSE = {
    "loba prateada": "Silver Wolf",
    "lobo prateado": "Silver Wolf",
    "loba prateada nv. 999": "Silver Wolf Lv. 999",
    "loba prateada nv 999": "Silver Wolf Lv. 999",
    "loba prateada (nv. 999)": "Silver Wolf (Lv. 999)",
    "loba prateada • nv. 999": "Silver Wolf • Lv. 999",
    "noite eterna": "Evernight",
    "7 de março (noite eterna)": "March 7th (Evernight)",
    "a dália": "The Dahlia",
    "a dalia": "The Dahlia",
    "manequina": "Mannequin",
    "anby (soldado 0)": "Anby: Soldier 0",
    "anby: soldado 0": "Anby: Soldier 0",
    "euforia": "Elation",
    "júbilo": "Elation",
    "jubilo": "Elation",
    "desbravador": "Trailblazer",
    "desbravadora": "Trailblazer",
    "desbravador(a)": "Trailblazer",
    "desbravador destruição": "Trailblazer (Destruction)",
    "desbravador preservação": "Trailblazer (Preservation)",
    "desbravador harmonia": "Trailblazer (Harmony)",
    "desbravador recordação": "Trailblazer (Remembrance)",
    "desbravador reminiscência": "Trailblazer (Remembrance)",
    "desbravadora destruição": "Trailblazer (Destruction)",
    "desbravadora preservação": "Trailblazer (Preservation)",
    "desbravadora harmonia": "Trailblazer (Harmony)",
    "desbravadora recordação": "Trailblazer (Remembrance)",
    "desbravadora reminiscência": "Trailblazer (Remembrance)",
    "viajante": "Traveler",
    "viajante anemo": "Traveler (Anemo)",
    "viajante geo": "Traveler (Geo)",
    "viajante electro": "Traveler (Electro)",
    "viajante dendro": "Traveler (Dendro)",
    "viajante hydro": "Traveler (Hydro)",
    "viajante pyro": "Traveler (Pyro)",
    "viajante cryo": "Traveler (Cryo)",
    "mochileiro": "Wanderer",
    "trotamundos": "Wanderer",
    "vagalume": "Firefly",
    "faisca": "Sparkle",
    "7 de marco": "March 7th",
    "topaz e dinhero": "Topaz & Numby",
    "topaz & dinhero": "Topaz & Numby",
    "topaz & dinheirinho": "Topaz & Numby",
    "dan heng embebedor de luna": "Dan Heng • Imbibitor Lunae",
    "embebedor de luna": "Dan Heng • Imbibitor Lunae",
    "tingyun fuga": "Tingyun • Fugue",
    "dr ratio": "Dr. Ratio",
    "soldado 11": "Soldier 11",
    "n.º 11": "Soldier 11",
    "nº 11": "Soldier 11",
    "n° 11": "Soldier 11",
    "número 11": "Soldier 11",
    "numero 11": "Soldier 11",
    "orfeu e magus": "Orphie & Magus",
    # Caminhos / Especialidades
    "caça": "The Hunt",
    "recordação": "Remembrance",
    "espada larga": "Claymore",
    # Stats
    "velocidade": "Speed",
    "vel": "SPD",
    "vida": "HP",
    "pv": "HP",
    "vida máx": "Max HP",
    "vida máx.": "Max HP",
    "pv máx.": "Max HP",
    "ataque": "ATK",
    "atq": "ATK",
    "defesa": "DEF",
    "taxa crit": "CRIT Rate",
    "taxa crítica": "CRIT Rate",
    "chance de crit": "CRIT Rate",
    "tx. cr": "CRIT Rate",
    "tx. crítica": "CRIT Rate",
    "tx. crit": "CRIT Rate",
    "dano crit": "CRIT DMG",
    "dano crítico": "CRIT DMG",
    "dano de crit": "CRIT DMG",
    "dano cr": "CRIT DMG",
    "efeito de quebra": "Break Effect",
    "quebra": "Break Effect",
    "taxa de acerto de efeito": "Effect Hit Rate",
    "acerto efeito": "Effect Hit Rate",
    "acerto de efeito": "Effect Hit Rate",
    "resistência a efeito": "Effect RES",
    "res a efeito": "Effect RES",
    "res efeito": "Effect RES",
    "taxa de regeneração de energia": "Energy Regen Rate",
    "taxa de reg. de energia": "Energy Regen Rate",
    "regeneração de energia": "Energy Regen Rate",
    "regen. energia": "Energy Regen",
    "recuperação de energia": "Energy Regen",
    "recup. energia": "Energy Regen",
    "recarga de energia": "Energy Recharge",
    "recarga": "Energy Recharge",
    "proficiência elemental": "Elemental Mastery",
    "proficiência elementar": "Elemental Mastery",
    "prof. elementar": "Elemental Mastery",
    "prof. element.": "Elemental Mastery",
    "bônus de cura": "Healing Bonus",
    "bônus cura": "Healing Bonus",
    "cura bônus": "Healing Bonus",
    "bônus de cura recebida": "Incoming Healing Bonus",
    "cura recebida": "Incoming Healing",
    "proficiência de anomalia": "Anomaly Proficiency",
    "prof. anomalia": "Anomaly Prof.",
    "prof. anom": "Anomaly Prof.",
    "taxa de acerto de anomalia": "Anomaly Mastery",
    "maestria de anomalia": "Anomaly Mastery",
    "maest. anomalia": "Anomaly Mastery",
    "taxa de perfuração": "PEN Ratio",
    "perfuração": "PEN Ratio",
    "impacto": "Impact",
}

for k, v in _EXTRA_REVERSE.items():
    REVERSE_TRANSLATIONS[k] = v


def traduzir_personagem(nome: str, lang: str = "pt") -> str:
    """Traduz o nome do personagem entre PT-BR e EN."""
    if not nome:
        return ""
    n = nome.strip()
    if lang == "en":
        n_low = n.lower()
        if n_low in REVERSE_TRANSLATIONS:
            return REVERSE_TRANSLATIONS[n_low]
        for pt_key, en_val in sorted(REVERSE_TRANSLATIONS.items(), key=lambda x: len(x[0]), reverse=True):
            if pt_key in n_low and len(pt_key) > 3:
                replaced = n_low.replace(pt_key, en_val).title()
                replaced = re.sub(r"\bNv\.\s*", "Lv. ", replaced, flags=re.IGNORECASE)
                return replaced
        return n
    else:
        if n in CHARACTER_TRANSLATIONS:
            return CHARACTER_TRANSLATIONS[n]
        n_low = n.lower()
        for en_key, pt_val in CHARACTER_TRANSLATIONS.items():
            if en_key.lower() == n_low:
                return pt_val
        return n


def traduzir_caminho(caminho: str, lang: str = "pt") -> str:
    """Traduz o caminho/especialidade/arma entre PT-BR e EN."""
    if not caminho:
        return ""
    c = caminho.strip()
    if lang == "en":
        c_low = c.lower()
        if c_low in REVERSE_TRANSLATIONS:
            return REVERSE_TRANSLATIONS[c_low]
        return c
    else:
        if c.lower() == "hunt":
            return PATH_TRANSLATIONS["The Hunt"]
        if c in PATH_TRANSLATIONS:
            return PATH_TRANSLATIONS[c]
        c_low = c.lower()
        for en_k, pt_v in PATH_TRANSLATIONS.items():
            if en_k.lower() == c_low:
                return pt_v
        return c


def traduzir_status(status: str, lang: str = "pt") -> str:
    """Traduz o nome do atributo/substat entre PT-BR e EN."""
    if not status:
        return ""
    s = status.strip()
    if lang == "en":
        s_low = s.lower()
        if s_low in REVERSE_TRANSLATIONS:
            return REVERSE_TRANSLATIONS[s_low]
        return s
    else:
        if s in STAT_TRANSLATIONS:
            return STAT_TRANSLATIONS[s]
        s_low = s.lower()
        for en_k, pt_v in STAT_TRANSLATIONS.items():
            if en_k.lower() == s_low:
                return pt_v
        return s


def traduzir_elemento(elemento: str, lang: str = "pt") -> str:
    """Traduz o elemento entre PT-BR e EN."""
    if not elemento:
        return ""
    e = elemento.strip()
    if lang == "en":
        e_low = e.lower()
        if e_low in REVERSE_TRANSLATIONS:
            return REVERSE_TRANSLATIONS[e_low]
        return e
    else:
        if e in ELEMENT_TRANSLATIONS:
            return ELEMENT_TRANSLATIONS[e]
        e_low = e.lower()
        for en_k, pt_v in ELEMENT_TRANSLATIONS.items():
            if en_k.lower() == e_low:
                return pt_v
        return e


_SUFFIX_RE = re.compile(r"\s*(\((?:\d-PC|\d-pc|S\d|R\d)\))\s*$", re.I)
_TRANSLATIONS_LOWER: Dict[str, str] = {k.lower(): v for k, v in TRANSLATIONS.items()}
_SHORT_TRANSLATION_PATTERNS = [
    (re.compile(rf"\b{re.escape(eng_key)}\b", re.IGNORECASE), pt_val)
    for eng_key, pt_val in TRANSLATIONS.items()
    if len(eng_key) < 30
]


def traduzir_item(nome_item: str, lang: str = "pt") -> str:
    """Traduz nomes de armas, relíquias e atributos do inglês para PT-BR (ou vice-versa se lang='en')."""
    if not nome_item:
        return nome_item

    nome_clean = nome_item.strip()

    # Extrai sufixos comuns como (4-PC), (2-PC), (S1), (R5)
    suffix = ""
    match_suffix = _SUFFIX_RE.search(nome_clean)
    if match_suffix:
        suffix = " " + match_suffix.group(1)
        nome_clean = nome_clean[: match_suffix.start()].strip()

    if lang == "en":
        # Se solicitado em inglês e o termo estiver em português, reverte
        nome_lower = nome_clean.lower()
        if nome_lower in REVERSE_TRANSLATIONS:
            return REVERSE_TRANSLATIONS[nome_lower] + suffix
        return nome_clean + suffix

    # Tenta correspondência exata no dicionário (EN -> PT)
    if nome_clean in TRANSLATIONS:
        return TRANSLATIONS[nome_clean] + suffix

    # Tenta correspondência case-insensitive O(1) (EN -> PT)
    nome_lower = nome_clean.lower()
    if nome_lower in _TRANSLATIONS_LOWER:
        return _TRANSLATIONS_LOWER[nome_lower] + suffix

    # Tenta substituir termos dentro de expressões maiores (usando regexes pré-compilados)
    traduzido = nome_clean
    for pattern, pt_val in _SHORT_TRANSLATION_PATTERNS:
        traduzido = pattern.sub(pt_val, traduzido)

    return traduzido + suffix


def get_frontend_glossary() -> Dict[str, Any]:
    """
    Expõe os dicionários canônicos de tradução (Caminhos, Elementos, Personagens)
    como fonte única de verdade para hidratar o frontend sem duplicação manual.
    """
    paths_pt = {k.lower(): v for k, v in PATH_TRANSLATIONS.items()}
    paths_pt["hunt"] = PATH_TRANSLATIONS["The Hunt"]

    paths_en: Dict[str, str] = {v.lower(): k for k, v in PATH_TRANSLATIONS.items()}
    for alias_pt, canonical_en in REVERSE_TRANSLATIONS.items():
        if canonical_en in PATH_TRANSLATIONS or canonical_en in PATH_TRANSLATIONS.values():
            paths_en[alias_pt] = canonical_en
    paths_en.update(
        {
            "remembrança": "Remembrance",
            "reminiscência": "Remembrance",
            "reminiscencia": "Remembrance",
            "destruicao": "Destruction",
            "caca": "The Hunt",
            "erudicao": "Erudition",
            "inexistencia": "Nihility",
            "preservacao": "Preservation",
            "abundancia": "Abundance",
            "recordacao": "Remembrance",
            "espadao": "Claymore",
            "lanca": "Polearm",
        }
    )

    elements_pt = {k.lower(): v for k, v in ELEMENT_TRANSLATIONS.items()}
    elements_en: Dict[str, str] = {v.lower(): k for k, v in ELEMENT_TRANSLATIONS.items()}
    elements_en.update(
        {
            "fisico": "Physical",
            "eletrico": "Electric",
            "eter": "Ether",
            "quantico": "Quantum",
            "imaginario": "Imaginary",
        }
    )

    characters_en: Dict[str, str] = {v.lower(): k for k, v in CHARACTER_TRANSLATIONS.items()}
    for alias_pt, canonical_en in REVERSE_TRANSLATIONS.items():
        if any(
            canonical_en == ch or canonical_en.startswith(ch + " ")
            for ch in ("Silver Wolf", "Trailblazer", "March 7th", "Evernight", "The Dahlia", "Traveler", "Wanderer", "Firefly", "Sparkle", "Topaz & Numby", "Dan Heng", "Tingyun", "Dr. Ratio", "Soldier 11", "Anby", "Orphie", "Cissia", "Mannequin")
        ):
            characters_en[alias_pt] = canonical_en

    return {
        "paths_pt": paths_pt,
        "paths_en": paths_en,
        "elements_pt": elements_pt,
        "elements_en": elements_en,
        "characters_en": characters_en,
        "item_names": _load_official_index()["pairs"],
        "stats_pt": {k.lower(): v for k, v in STAT_TRANSLATIONS.items()},
    }

# ==============================================================================
# NOMES OFICIAIS POR ID
# ==============================================================================
_STAR_SUFFIX_RE = re.compile(r"\s*\(\d★\)\s*$")
_official_index: Dict[str, Any] = {"stamp": None, "pt_en": {}, "icons": {}, "pairs": []}


def _plain(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", str(text or "").lower())
    return re.sub(r"[^a-z0-9]+", " ", "".join(c for c in decomposed if unicodedata.category(c) != "Mn")).strip()


def _load_official_index() -> Dict[str, Any]:
    """Indexa nomes PT/EN pareados por ID oficial. Nome PT com dois EN possíveis fica de fora."""
    from scrapers.gacha_catalog_scraper import load_gacha_catalog
    from scrapers.official_names_scraper import load_official_names

    names = load_official_names()
    catalogs = {game: load_gacha_catalog(game) or {} for game in ("genshin", "hsr", "zzz")}
    costs = {game: load_progression(game) for game in catalogs}
    stamp = (str(names.get("updated_at")), *(str(c.get("updated_at")) for c in (*catalogs.values(), *costs.values())))
    if _official_index["stamp"] == stamp:
        return _official_index

    candidates: Dict[str, set] = {}
    icons: Dict[str, Dict[str, str]] = {}
    pairs: set = set()
    for game, catalog in catalogs.items():
        for item in (catalog.get("items") or {}).values():
            pt, en = str(item.get("name_pt") or "").strip(), str(item.get("name_en") or "").strip()
            if pt and en:
                candidates.setdefault(_plain(pt), set()).add(en)
                pairs.add((pt, en))
        for kind in ("materials", "sets", "pieces"):
            for row in ((names.get(game) or {}).get(kind) or {}).values():
                candidates.setdefault(_plain(row["pt"]), set()).add(row["en"])
                if kind == "materials":
                    icons[f"{game}:{row.get('icon')}"] = row
                else:
                    pairs.add((row["pt"], row["en"]))
    for data in costs.values():
        for row in (data.get("items") or {}).values():
            if row.get("name") and row.get("name_en"):
                candidates.setdefault(_plain(row["name"]), set()).add(row["name_en"])
    pt_en = {key: next(iter(found)) for key, found in candidates.items() if len(found) == 1}
    _official_index.update(
        stamp=stamp,
        pt_en=pt_en,
        icons=icons,
        pairs=sorted([pt, en] for pt, en in pairs if pt != en and pt_en.get(_plain(pt)) == en),
    )
    return _official_index


def nome_oficial_en(nome: str) -> str:
    """Nome EN oficial de um item pelo nome PT-BR do catálogo; vazio quando não há par por ID."""
    return _load_official_index()["pt_en"].get(_plain(_STAR_SUFFIX_RE.sub("", nome or "")), "")


def material_en(game_id: str, nome: str, icon: str, fallback: str) -> str:
    """Nome EN de um material pelo ID do ícone.

    Parte dos manifestos traz ícone de outro item; o ID só vale quando o nome PT oficial bate com o exibido.
    """
    raw = str(nome or "").strip()
    stars = _STAR_SUFFIX_RE.search(raw)
    suffix = stars.group(0).rstrip() if stars else ""
    direct = nome_oficial_en(raw)
    if direct:
        return direct + suffix
    icon_id = os.path.splitext(os.path.basename(str(icon or "")))[0]
    row = _load_official_index()["icons"].get(f"{game_id}:{icon_id}")
    if row and SequenceMatcher(None, _plain(row["pt"]), _plain(_STAR_SUFFIX_RE.sub("", raw))).ratio() >= 0.7:
        return row["en"] + suffix
    return fallback + suffix


# Rótulo EN de um campo cujo material não foi identificado
_MATERIAL_FALLBACKS_EN = (
    ("weekly_boss", "Weekly boss material"),
    ("boss", "Ascension boss material"),
    ("talent", "Talent material"),
    ("local_specialty", "Local specialty"),
    ("ore", "Weapon EXP material"),
    ("xp_book", "Character EXP material"),
)


def localize_farm_items(game_id: str, node: Any) -> Any:
    """Troca nomes de materiais e armas do plano de farm pelos nomes EN oficiais (percorre dicionários e listas)."""
    if isinstance(node, list):
        return [localize_farm_items(game_id, child) for child in node]
    if not isinstance(node, dict):
        return node
    out: Dict[str, Any] = {}
    for key, value in node.items():
        if isinstance(value, (dict, list)):
            out[key] = localize_farm_items(game_id, value)
            continue
        out[key] = value
        if not isinstance(value, str) or key.endswith("_icon"):
            continue
        if node.get(f"{key}_en"):  # o par oficial já vem no registro do material
            out[key] = node[f"{key}_en"]
        elif value == UNKNOWN_MATERIAL:
            out[key] = UNKNOWN_MATERIAL_EN
        elif key in ("weapon_name", "currency_name"):
            out[key] = nome_oficial_en(value) or value
        else:
            base = re.sub(r"_(item_name|mat_name|name)$", "", key)
            label = next((text for prefix, text in _MATERIAL_FALLBACKS_EN if base.startswith(prefix)), "")
            if label:
                out[key] = material_en(game_id, value, node.get(f"{base}_icon") or node.get(f"{base}_mat_icon"), label)
    return out
