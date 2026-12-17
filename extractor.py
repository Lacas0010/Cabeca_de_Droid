import os
import re
import json
from typing import Any
from curl_cffi import requests
import asyncio
import unicodedata
import genshin
import endgame_extractor
from endgame_extractor import sanitize_genshin_url  # noqa: F401 (re-export canônico)

_RE_GENDER_TAG = re.compile(r"\{([fFmM])\s*#\s*([^}]*)\}")
_RE_GENDER_BLOCK = re.compile(r"(\{[fFmM]\s*#\s*[^}]*\}\s*)+")
_RE_MULTI_SPACE = re.compile(r"\s+")
_RE_DMG_BONUS_PT = re.compile(r"Bônus de Dano (?:de )?([A-Za-zÀ-ÿ]+)", re.IGNORECASE)
_RE_BR_TAG = re.compile(r"<br\s*/?>", re.IGNORECASE)
_RE_MF_GENDER = re.compile(r"\{M#([^}]*)\}\{F#([^}]*)\}", re.IGNORECASE)
_RE_F_GENDER = re.compile(r"\{F#([^}]*)\}", re.IGNORECASE)
_RE_M_GENDER = re.compile(r"\{M#([^}]*)\}", re.IGNORECASE)
_RE_LINK_OPEN = re.compile(r"\{LINK#[^}]*\}", re.IGNORECASE)
_RE_LINK_CLOSE = re.compile(r"\{/LINK\}", re.IGNORECASE)
_RE_BRACE_TAG = re.compile(r"\{[A-Z0-9_#]+(?::[^}]*)?\}")
_RE_COLOR_OPEN = re.compile(r"<color=[^>]*>", re.IGNORECASE)
_RE_COLOR_CLOSE = re.compile(r"</color>", re.IGNORECASE)
_RE_ICON_MAP = re.compile(r"<IconMap:[^>]+>", re.IGNORECASE)
_RE_TERM_TAG = re.compile(r"</?Term(?:\s+[^>]*)?>", re.IGNORECASE)
_RE_HTML_TAG = re.compile(r"</?[a-zA-Z0-9:_-]+(?:\s+[^>]*)?>")
_RE_HSPACE = re.compile(r"[ \t]+")
_RE_MULTI_NL = re.compile(r"\n\s*\n\s*\n+")
_RE_ENTRY_ID = re.compile(r"/entry/(\d+)")
_RE_ZZZ_SKIN = re.compile(r"(?:role_square_avatar|role_vertical_painting)_(\d+)_(\d{7,})\.png")


def _extract_procs_safe(game_id: str, sub_props: Any, rarity: int = 5):
    """Extrai procs de upgrade de substatus sem risco de erro ou import circular."""
    try:
        from build_calculator import extract_substat_upgrade_procs

        return extract_substat_upgrade_procs(game_id, sub_props, rarity=rarity)
    except Exception:
        return None


def _persist_character_relics(database_mod: Any, uid: str, character_name: str, relics: list) -> None:
    """Persiste as relíquias de um personagem em lote via save_relics_batch (com fallback legado)."""
    batch_fn = getattr(database_mod, "save_relics_batch", None)
    if callable(batch_fn):
        batch_fn(uid, character_name, relics or [], clear_existing=True)
        return
    database_mod.clear_character_relics(uid, character_name)
    for r in relics or []:
        database_mod.save_relic(
            uid=uid,
            character_name=character_name,
            name=r["name"],
            slot=r["slot"],
            main_stat=r["main"],
            sub_stats=r["sub"],
            icon=r["icon"],
            rarity=r.get("rarity", 5),
            set_name=r.get("set_name", ""),
            sub_stats_procs=r.get("sub_procs"),
        )


def patch_genshin_enums():
    """
    Registra dinamicamente novos valores de enum no genshin.py para ZZZ/HSR/Genshin
    evitando que Pydantic levante ValidationError quando a API do HoYoLAB adiciona novos elementos ou especialidades (ex: element_type=300).
    """
    try:
        from genshin.models.zzz.character import ZZZElementType, ZZZSpecialty

        for val in range(200, 350):
            if val not in ZZZElementType._value2member_map_:
                member_name = f"ELEMENT_{val}"
                new_member = int.__new__(ZZZElementType, val)
                new_member._name_ = member_name
                new_member._value_ = val
                ZZZElementType._member_map_[member_name] = new_member
                ZZZElementType._value2member_map_[val] = new_member

        for val in range(1, 30):
            if val not in ZZZSpecialty._value2member_map_:
                member_name = f"SPECIALTY_{val}"
                new_member = int.__new__(ZZZSpecialty, val)
                new_member._name_ = member_name
                new_member._value_ = val
                ZZZSpecialty._member_map_[member_name] = new_member
                ZZZSpecialty._value2member_map_[val] = new_member
    except Exception as err:
        print(f"[AVISO] Falha ao aplicar patch nos enums do genshin.py: {err}")


patch_genshin_enums()

# Mapeamento de IDs de costumes (skins) para os nomes correspondentes no Enka.Network
GENSHIN_SKIN_MAP = {
    200201: "UI_AvatarIcon_AyakaCostumeFruhling",
    200301: "UI_AvatarIcon_QinCostumeSea",
    200302: "UI_AvatarIcon_QinCostumeWic",
    200601: "UI_AvatarIcon_LisaCostumeStudentin",
    201401: "UI_AvatarIcon_BarbaraCostumeSummertime",
    201501: "UI_AvatarIcon_KaeyaCostumeDancer",
    201601: "UI_AvatarIcon_DilucCostumeFlamme",
    202101: "UI_AvatarIcon_AmborCostumeWic",
    202301: "UI_AvatarIcon_XianglingCostumeWinter",
    202501: "UI_AvatarIcon_XingqiuCostumeBamboo",
    202701: "UI_AvatarIcon_NingguangCostumeFloral",
    202901: "UI_AvatarIcon_KleeCostumeWitch",
    203101: "UI_AvatarIcon_FischlCostumeHighness",
    203201: "UI_AvatarIcon_BennettCostumeSummer",
    203701: "UI_AvatarIcon_GanyuCostumeYu",
    204101: "UI_AvatarIcon_MonaCostumeWic",
    204201: "UI_AvatarIcon_KeqingCostumeFeather",
    204501: "UI_AvatarIcon_RosariaCostumeWic",
    204601: "UI_AvatarIcon_HutaoCostumeWinter",
    206001: "UI_AvatarIcon_YelanCostumeSummer",
    206101: "UI_AvatarIcon_MomokaCostumeErrantry",
    206301: "UI_AvatarIcon_ShenheCostumeDai",
    207001: "UI_AvatarIcon_NilouCostumeFairy",
    210701: "UI_AvatarIcon_CitlaliCostumeXia",
    212301: "UI_AvatarIcon_DurinCostumeWic",
}


def get_genshin_costume_info(costume_id):
    """Busca com segurança o nome da skin e arte de splash para Genshin Impact."""
    if not costume_id:
        return None
    c_name = None
    try:
        cid_int = int(costume_id)
        if cid_int in GENSHIN_SKIN_MAP:
            c_name = GENSHIN_SKIN_MAP[cid_int]
    except (ValueError, TypeError):
        pass
    if not c_name and str(costume_id) in GENSHIN_SKIN_MAP:
        c_name = GENSHIN_SKIN_MAP[str(costume_id)]

    if c_name:
        return {"icon": c_name, "art": c_name.replace("UI_AvatarIcon_", "UI_Costume_")}
    return None


_ZZZ_PRYDWEN_SPECIAL_CASES = {
    "soldier 0 anby": "soldier-0-anby",
    "soldier 0 - anby": "soldier-0-anby",
    "anby demara": "anby-demara",
    "anby": "anby-demara",
    "anton ivanov": "anton",
    "astra yao": "astra-yao",
    "ben bigger": "ben",
    "billy kid": "billy-kid",
    "billy": "billy-kid",
    "grace howard": "grace-howard",
    "grace": "grace-howard",
    "hoshimi miyabi": "miyabi",
    "asaba harumasa": "harumasa",
    "jane doe": "jane-doe",
    "jane": "jane-doe",
    "koleda belobog": "koleda",
    "nicole demara": "nicole-demara",
    "nicole": "nicole-demara",
    "orphie & magus": "orphie-and-magus",
    "orphie and magus": "orphie-and-magus",
    "orfeu & magus": "orphie-and-magus",
    "orfeu e magus": "orphie-and-magus",
    "piper wheel": "piper",
    "seth lowell": "seth",
    "soldier 11": "soldier-11",
    "n. 11": "soldier-11",
    "n.º 11": "soldier-11",
    "n.o 11": "soldier-11",
    "von lycaon": "lycaon",
    "zhu yuan": "zhu-yuan",
    # Mapeamento PT-BR de ZZZ e slugs especiais Prydwen
    "alvorada": "sunbringer",
    "sunbringer": "sunbringer",
    "yuzuha": "ukinami-yuzuha",
    "ukinami yuzuha": "ukinami-yuzuha",
    "císsia": "cissia",
    "cissia": "cissia",
    "caesar": "caesar",
    "caesar king": "caesar",
    "luciana": "lucy",
    "luciana de montefio": "lucy",
    "lucy": "lucy",
    "vovó": "lucy",
    "vovo": "lucy",
    "soukaku": "soukaku",
    "burnice": "burnice",
    "burnice white": "burnice",
    "lighter": "lighter",
    "yanagi": "yanagi",
    "tsukishiro yanagi": "yanagi",
    "miyabi": "miyabi",
    "harumasa": "harumasa",
    "evelyn": "evelyn",
    "evelyn chevalier": "evelyn",
    "pulchra": "pulchra",
    "koleda": "koleda",
    "remielle": "remielle",
    "remielle new": "remielle",
}
_ZZZ_PRYDWEN_SORTED_PATTERNS = [
    (re.compile(rf"(?<!\w){re.escape(k)}(?!\w)"), v)
    for k, v in sorted(_ZZZ_PRYDWEN_SPECIAL_CASES.items(), key=lambda kv: len(kv[0]), reverse=True)
]
_ZZZ_MANIFEST_SLUG_BY_ID: dict[str, str] | None = None


def _get_zzz_manifest_slug_by_id() -> dict[str, str]:
    """Carrega mapa {hoyolab_id: prydwen_slug} de static_data/zzz_manifest.json ignorando IDs ambíguos."""
    global _ZZZ_MANIFEST_SLUG_BY_ID
    if _ZZZ_MANIFEST_SLUG_BY_ID is not None:
        return _ZZZ_MANIFEST_SLUG_BY_ID

    manifest_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static_data", "zzz_manifest.json")
    try:
        from core.config import get_data_path

        cand = get_data_path("static_data/zzz_manifest.json")
        if cand and os.path.exists(cand):
            manifest_path = cand
    except Exception:
        pass

    by_id: dict[str, set[str]] = {}
    if os.path.exists(manifest_path):
        try:
            with open(manifest_path, "r", encoding="utf-8") as mf:
                data = json.load(mf)
            chars = data.get("characters", data) if isinstance(data, dict) else {}
            if isinstance(chars, dict):
                for entry in chars.values():
                    if not isinstance(entry, dict):
                        continue
                    hid = str(entry.get("hoyolab_id") or "").strip()
                    url = str(entry.get("url") or "").strip().rstrip("/")
                    if not hid or "/zenless/characters/" not in url:
                        continue
                    slug = url.split("/zenless/characters/")[-1].split("/")[0].strip()
                    if slug:
                        by_id.setdefault(hid, set()).add(slug)
        except Exception:
            pass

    _ZZZ_MANIFEST_SLUG_BY_ID = {
        hid: next(iter(slugs)) for hid, slugs in by_id.items() if len(slugs) == 1
    }
    return _ZZZ_MANIFEST_SLUG_BY_ID


def get_zzz_prydwen_slug(agent_name: str, char_id: Any = None) -> str:
    """Converte o nome (ou ID HoYoLAB) de um Agente do ZZZ para o slug de imagem HD no Prydwen."""
    if char_id is not None and not agent_name:
        return _get_zzz_manifest_slug_by_id().get(str(char_id).strip(), "")
    if not agent_name:
        return ""
    nfkd = unicodedata.normalize("NFKD", agent_name)
    no_accents = "".join([c for c in nfkd if not unicodedata.combining(c)])
    clean = no_accents.lower().strip()
    if clean in _ZZZ_PRYDWEN_SPECIAL_CASES:
        return _ZZZ_PRYDWEN_SPECIAL_CASES[clean]
    for pat, v in _ZZZ_PRYDWEN_SORTED_PATTERNS:
        if pat.search(clean):
            return v
    if char_id is not None:
        id_slug = _get_zzz_manifest_slug_by_id().get(str(char_id).strip())
        if id_slug:
            return id_slug
    return clean.replace("&", "").replace(" ", "-").replace("_", "-")


# Dicionários de mapeamento para traduzir Elementos e Caminhos para Português em HSR
ELEMENT_MAP = {
    "Ice": "Gelo",
    "Fire": "Fogo",
    "Wind": "Vento",
    "Lightning": "Raio",
    "Physical": "Físico",
    "Quantum": "Quântico",
    "Imaginary": "Imaginário",
    "Gelo": "Gelo",
    "Fogo": "Fogo",
    "Vento": "Vento",
    "Raio": "Raio",
    "Físico": "Físico",
    "Quântico": "Quântico",
    "Imaginário": "Imaginário",
    "ELEMENT_100": "Físico",
    "ELEMENT_200": "Fogo",
    "ELEMENT_300": "Lumiflux",
    "ELEMENT_400": "Elétrico",
    "ELEMENT_500": "Éter",
    "Element_100": "Físico",
    "Element_200": "Fogo",
    "Element_300": "Lumiflux",
    "Element_400": "Elétrico",
    "Element_500": "Éter",
    "lumiflux": "Lumiflux",
    "Lumiflux": "Lumiflux",
    "Ether": "Éter",
    "Electric": "Elétrico",
}

PATH_MAP = {
    "DESTRUCTION": "Destruição",
    "THE_HUNT": "Caça",
    "ERUDITION": "Erudição",
    "HARMONY": "Harmonia",
    "NIHILITY": "Inexistência",
    "PRESERVATION": "Preservação",
    "ABUNDANCE": "Abundância",
    "REMEMBRANCE": "Recordação",
    "ELATION": "Euforia",
    "Destruction": "Destruição",
    "Hunt": "Caça",
    "The Hunt": "Caça",
    "Erudition": "Erudição",
    "Harmony": "Harmonia",
    "Nihility": "Inexistência",
    "Preservation": "Preservação",
    "Abundance": "Abundância",
    "Remembrance": "Recordação",
    "Elation": "Euforia",
}


def clean_relic_name(text: str) -> str:
    """
    Remove tags de variação de gênero (ex: {F#da Portadora}{M#do Portador})
    retornando o nome limpo da relíquia/artefato/disco.

    Exemplos:
        'Capuz {F#da Portadora}{M#do Portador}' -> 'Capuz da Portadora'
        'Manopla da Espada {F#da Portadora}{M#do Portador}' -> 'Manopla da Espada da Portadora'
        'Botas Pioneiras {F#da Portadora}{M#do Portador}' -> 'Botas Pioneiras da Portadora'
    """
    if not text or not isinstance(text, str):
        return "" if text is None else str(text)

    def replace_gender_block(match):
        block = match.group(0)
        tags = _RE_GENDER_TAG.findall(block)
        if not tags:
            return ""
        for gender, content in tags:
            if gender.upper() == "F":
                return content.strip()
        return tags[0][1].strip()

    cleaned = _RE_GENDER_BLOCK.sub(replace_gender_block, text)

    return _RE_MULTI_SPACE.sub(" ", cleaned).strip()


# Mapeamento oficial de sanitização e abreviação compacta de nomes de atributos (Stats / Substats)
STAT_SHORT_NAMES = {
    # Honkai: Star Rail (HSR)
    "Bônus de Dano de Fogo": "Dano Fogo",
    "Bônus de Dano Fogo": "Dano Fogo",
    "Bônus de Dano de Gelo": "Dano Gelo",
    "Bônus de Dano Gelo": "Dano Gelo",
    "Bônus de Dano de Raio": "Dano Raio",
    "Bônus de Dano Raio": "Dano Raio",
    "Bônus de Dano de Vento": "Dano Vento",
    "Bônus de Dano Vento": "Dano Vento",
    "Bônus de Dano Quântico": "Dano Quântico",
    "Bônus de Dano de Quântico": "Dano Quântico",
    "Bônus de Dano Imaginário": "Dano Imaginário",
    "Bônus de Dano de Imaginário": "Dano Imaginário",
    "Bônus de Dano Físico": "Dano Físico",
    "Bônus de Dano de Físico": "Dano Físico",
    "Taxa de Acerto de Efeito": "Acerto Efeito",
    "Resistência a Efeito": "RES Efeito",
    "RES a Efeito": "RES Efeito",
    "Efeito de Quebra": "Quebra",
    "Chance de CRIT": "Taxa CRIT",
    "Taxa de CRIT": "Taxa CRIT",
    "Taxa Crítica": "Taxa CRIT",
    "Dano de CRIT": "Dano CRIT",
    "Dano Crítico": "Dano CRIT",
    "Regeneração de Energia": "Regen. Energia",
    "Taxa de Reg. de Energia": "Regen. Energia",
    "Taxa de Regeneração de Energia": "Regen. Energia",
    # Genshin Impact
    "Proficiência Elemental": "Prof. Element.",
    "Recarga de Energia": "Recarga",
    "Bônus de Dano Anemo": "Dano Anemo",
    "Bônus de Dano Pyro": "Dano Pyro",
    "Bônus de Dano Hydro": "Dano Hydro",
    "Bônus de Dano Electro": "Dano Electro",
    "Bônus de Dano Cryo": "Dano Cryo",
    "Bônus de Dano Geo": "Dano Geo",
    "Bônus de Dano Dendro": "Dano Dendro",
    "Bônus de Dano Elemental": "Dano Elem.",
    # Zenless Zone Zero (ZZZ)
    "Proficiência de Anomalia": "Prof. Anomalia",
    "Taxa de Acerto de Anomalia": "Maest. Anomalia",
    "Maestria de Anomalia": "Maest. Anomalia",
    "Recuperação de Energia": "Recup. Energia",
    "Taxa de Recuperação de Energia": "Recup. Energia",
    "Taxa de Perfuração": "Perfuração",
    "Bônus de Dano Elétrico": "Dano Elétrico",
    "Bônus de Dano de Elétrico": "Dano Elétrico",
    "Bônus de Dano Éter": "Dano Éter",
    "Bônus de Dano de Éter": "Dano Éter",
    # Inglês (API HSR, ZZZ retorna em inglês em alguns idiomas)
    "CRIT Rate": "Taxa CRIT",
    "CRIT DMG": "Dano CRIT",
    "Effect Hit Rate": "Acerto Efeito",
    "Effect RES": "RES Efeito",
    "Break Effect": "Quebra",
    "Energy Regeneration Rate": "Regen. Energia",
    "Outgoing Healing Boost": "Cura Bônus",
    "Physical DMG Boost": "Dano Físico",
    "Fire DMG Boost": "Dano Fogo",
    "Ice DMG Boost": "Dano Gelo",
    "Lightning DMG Boost": "Dano Raio",
    "Wind DMG Boost": "Dano Vento",
    "Quantum DMG Boost": "Dano Quântico",
    "Imaginary DMG Boost": "Dano Imaginário",
    # ZZZ English
    "Anomaly Proficiency": "Prof. Anomalia",
    "Anomaly Mastery": "Maest. Anomalia",
    "PEN Ratio": "Perfuração",
    "Energy Regen": "Regen. Energia",
    "Impacto": "Impacto",
    "Impact": "Impacto",
    # Genshin English
    "Elemental Mastery": "Prof. Element.",
    "Energy Recharge": "Recarga",
    "Healing Bonus": "Cura Bônus",
    "Anemo DMG Bonus": "Dano Anemo",
    "Pyro DMG Bonus": "Dano Pyro",
    "Hydro DMG Bonus": "Dano Hydro",
    "Electro DMG Bonus": "Dano Electro",
    "Cryo DMG Bonus": "Dano Cryo",
    "Geo DMG Bonus": "Dano Geo",
    "Dendro DMG Bonus": "Dano Dendro",
}


def sanitize_stat_name(stat_text: str) -> str:
    """
    Substitui nomes longos de atributos por siglas e versões compactas (máx 12-14 caracteres),
    preservando valores numéricos e sufixos de porcentagem.
    """
    if not stat_text:
        return ""
    s = str(stat_text).strip()
    if s in STAT_SHORT_NAMES:
        return STAT_SHORT_NAMES[s]
    for k, v in STAT_SHORT_NAMES.items():
        if k == v:
            continue
        if k in s:
            s = re.sub(rf"(?<![A-Za-zÀ-ÿ]){re.escape(k)}(?![A-Za-zÀ-ÿ])", v, s)
    s = _RE_DMG_BONUS_PT.sub(r"Dano \1", s)
    return s


def clean_hoyoverse_desc(text: str) -> str:
    """Limpa tags HTML, tags de gênero, marcações de links e estilos do texto retornado pela API da HoYoverse."""
    if not text:
        return ""
    s = str(text)
    s = s.replace("\r", "").replace("\\r", "")
    s = s.replace("\\n", "\n")
    s = _RE_BR_TAG.sub("\n", s)
    s = _RE_MF_GENDER.sub(r"\1", s)
    s = _RE_F_GENDER.sub(r"\1", s)
    s = _RE_M_GENDER.sub(r"\1", s)
    s = _RE_LINK_OPEN.sub("", s)
    s = _RE_LINK_CLOSE.sub("", s)
    s = _RE_BRACE_TAG.sub("", s)
    s = _RE_COLOR_OPEN.sub("", s)
    s = _RE_COLOR_CLOSE.sub("", s)
    s = _RE_ICON_MAP.sub("", s)
    s = _RE_TERM_TAG.sub("", s)
    s = _RE_HTML_TAG.sub("", s)
    s = (
        s.replace("&nbsp;", " ")
        .replace("&quot;", '"')
        .replace("&amp;", "&")
        .replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&#39;", "'")
        .replace("&apos;", "'")
    )
    s = _RE_HSPACE.sub(" ", s)
    s = _RE_MULTI_NL.sub("\n\n", s)
    return s.strip()


def extract_hsr_character_skills(char) -> list:
    """Extrai todas as habilidades e rastros do personagem HSR com seus níveis atuais e máximos."""
    skills_json = []
    raw_skills = getattr(char, "skills", getattr(char, "traces", getattr(char, "skill_trees", [])))
    if not raw_skills:
        return skills_json
    anchor_type_map = {
        "Point01": (1, "Ataque Básico", 6),
        "Point02": (2, "Perícia Elemental", 10),
        "Point03": (3, "Suprema", 10),
        "Point04": (4, "Talento Passivo", 10),
        "Point05": (5, "Técnica", 1),
    }
    res = {}
    main_skills = [s for s in raw_skills if hasattr(s, "skill_stages") and len(s.skill_stages) > 0]
    for idx, s in enumerate(main_skills):
        anchor = getattr(s, "anchor", "") or ""
        order = idx + 1
        default_name = "Habilidade"
        max_lvl = 1

        if anchor in anchor_type_map:
            order, default_name, max_lvl = anchor_type_map[anchor]
        elif idx == 0:
            order, default_name, max_lvl = (1, "Ataque Básico", 6)
        elif idx == 1:
            order, default_name, max_lvl = (2, "Perícia Elemental", 10)
        elif idx == 2:
            order, default_name, max_lvl = (3, "Suprema", 10)
        elif idx == 3:
            order, default_name, max_lvl = (4, "Talento Passivo", 10)

        s_name = s.skill_stages[0].name if s.skill_stages else default_name
        s_icon = s.skill_stages[0].item_url if s.skill_stages else getattr(s, "icon", "")
        s_desc = ""
        if s.skill_stages and hasattr(s.skill_stages[0], "desc"):
            s_desc = getattr(s.skill_stages[0], "desc", "")
        if not s_desc:
            s_desc = getattr(s, "desc", getattr(s, "description", ""))

        res[order] = {
            "name": str(s_name),
            "level": int(getattr(s, "level", 1)),
            "max_level": int(max_lvl),
            "type": str(order),
            "icon": str(s_icon),
            "desc": clean_hoyoverse_desc(s_desc),
        }
    skills_json = [res[k] for k in sorted(res.keys())]
    return skills_json


def extract_genshin_character_skills(char) -> list:
    """Extrai todos os talentos e habilidades do personagem Genshin com seus níveis atuais e máximos."""
    skills_json = []
    try:
        raw_skills = getattr(char, "skills", getattr(char, "talents", []))
    except Exception:
        raw_skills = []
    if not raw_skills:
        return skills_json
    seen_names = set()
    for idx, sk in enumerate(raw_skills):
        s_name = getattr(sk, "name", getattr(sk, "title", "Habilidade"))
        if s_name in seen_names:
            continue
        seen_names.add(s_name)

        s_lvl = getattr(sk, "level", 1)
        s_type = getattr(sk, "skill_type", getattr(sk, "type", getattr(sk, "point_type", "")))
        if hasattr(s_type, "name"):
            s_type = s_type.name

        is_passive = False
        if isinstance(s_type, int) and s_type == 2:
            is_passive = True
        elif str(s_type).lower() in ("passive", "2"):
            is_passive = True
        elif idx >= 3:
            is_passive = True

        s_max = 1 if is_passive else getattr(sk, "max_level", 10)
        s_icon = getattr(sk, "icon", getattr(sk, "image", getattr(sk, "icon_url", "")))
        s_desc = getattr(sk, "description", getattr(sk, "desc", getattr(sk, "effect", "")))
        skills_json.append(
            {
                "name": str(s_name),
                "level": int(s_lvl),
                "max_level": int(s_max) if s_max else (1 if is_passive else 10),
                "type": str(s_type),
                "icon": str(s_icon),
                "desc": clean_hoyoverse_desc(s_desc),
            }
        )
    return skills_json


def extract_zzz_agent_skills(agent) -> list:
    """Extrai todas as habilidades e talentos do agente ZZZ com seus níveis atuais e máximos."""
    skills_json = []
    raw_skills = getattr(agent, "skills", getattr(agent, "talents", []))
    if not raw_skills:
        return skills_json
    seen_types = set()
    seen_names = set()
    for sk in raw_skills:
        t_type = getattr(sk, "type", None)
        if hasattr(t_type, "value"):
            t_type = t_type.value
        try:
            t_type = int(t_type) if t_type is not None else None
        except Exception:
            pass

        if t_type in (1, 2, 3, 4, 5, 6) and t_type in seen_types:
            continue
        if t_type in (1, 2, 3, 4, 5, 6):
            seen_types.add(t_type)

        t_map = {
            1: "Ataque Básico",
            2: "Esquiva",
            3: "Ataque de Suporte",
            4: "Ataque Especial",
            5: "Ataque de Cadeia / Suprema",
            6: "Habilidade Passiva Central",
        }
        s_name = getattr(sk, "title", getattr(sk, "name", None))
        if not s_name and hasattr(sk, "items") and sk.items:
            s_name = getattr(sk.items[0], "title", None)
        if not s_name and t_type in t_map:
            s_name = t_map[t_type]
        elif not s_name:
            s_name = "Habilidade do Agente"

        if s_name in seen_names:
            continue
        seen_names.add(s_name)

        s_lvl = getattr(sk, "level", 1)
        s_max = 6 if t_type == 6 else 12
        s_icon = getattr(sk, "icon", getattr(sk, "item_url", getattr(sk, "image", "")))
        if not s_icon:
            zzz_skill_icons = {
                1: "/assets/skills/zzz/basic_attack.png",
                2: "/assets/skills/zzz/dodge.png",
                3: "/assets/skills/zzz/assist.png",
                4: "/assets/skills/zzz/special.png",
                5: "/assets/skills/zzz/ultimate.png",
                6: "/assets/skills/zzz/core.png",
            }
            s_icon = zzz_skill_icons.get(t_type, "/assets/skills/zzz/basic_attack.png")
        s_desc = getattr(sk, "desc", getattr(sk, "description", ""))
        if not s_desc and hasattr(sk, "items") and sk.items:
            s_desc = getattr(sk.items[0], "text", "")

        skills_json.append(
            {
                "name": str(s_name),
                "level": int(s_lvl),
                "max_level": int(s_max),
                "type": str(t_type if t_type else ""),
                "icon": str(s_icon),
                "desc": clean_hoyoverse_desc(s_desc),
            }
        )
    return skills_json


def extract_hsr_character_ranks(char) -> list:
    """Extrai os 6 eidolons do personagem HSR com seus ícones, nomes e estado de ativação."""
    ranks_json = []
    char_rank = int(getattr(char, "rank", 0) or 0)
    raw_ranks = getattr(char, "ranks", getattr(char, "eidolons", []))

    if raw_ranks and len(raw_ranks) > 0:
        for r in raw_ranks:
            pos = int(getattr(r, "pos", getattr(r, "position", getattr(r, "id", len(ranks_json) + 1))))
            name = str(getattr(r, "name", f"Eidolon {pos}"))
            icon = str(getattr(r, "icon", getattr(r, "icon_url", getattr(r, "image", ""))))
            desc = clean_hoyoverse_desc(getattr(r, "desc", getattr(r, "description", "")))
            is_unlocked = bool(getattr(r, "is_unlocked", getattr(r, "unlocked", pos <= char_rank)))
            ranks_json.append({"pos": pos, "name": name, "icon": icon, "desc": desc, "is_unlocked": is_unlocked})
    else:
        for pos in range(1, 7):
            ranks_json.append(
                {"pos": pos, "name": f"Eidolon {pos}", "icon": "", "desc": "", "is_unlocked": pos <= char_rank}
            )
    return ranks_json


def extract_hsr_character_ex_ranks(char, raw_ex_ranks=None) -> list:
    """Extrai os Affinitive Eidolons (ex_ranks) do personagem HSR retornados pela API da HoYoLAB."""
    source = raw_ex_ranks if raw_ex_ranks is not None else getattr(char, "ex_ranks", None)
    if not source:
        return []

    ex_ranks_json = []
    for er in source:
        if isinstance(er, dict):
            er_id = er.get("id", "")
            pos = int(er.get("pos", 0) or 0)
            name = str(er.get("name") or "Affinitive Eidolon")
            icon = str(er.get("icon") or er.get("icon_url") or er.get("image") or "")
            desc = clean_hoyoverse_desc(er.get("desc") or er.get("description") or "")
            is_unlocked = bool(er.get("is_unlocked", er.get("unlocked", False)))
        else:
            er_id = getattr(er, "id", "")
            pos = int(getattr(er, "pos", 0) or 0)
            name = str(getattr(er, "name", "Affinitive Eidolon") or "Affinitive Eidolon")
            icon = str(getattr(er, "icon", getattr(er, "icon_url", getattr(er, "image", ""))) or "")
            desc = clean_hoyoverse_desc(getattr(er, "desc", getattr(er, "description", "")) or "")
            is_unlocked = bool(getattr(er, "is_unlocked", getattr(er, "unlocked", False)))

        ex_ranks_json.append(
            {
                "id": er_id,
                "pos": pos,
                "name": name,
                "icon": icon,
                "desc": desc,
                "is_unlocked": is_unlocked,
                "type": "affinitive",
            }
        )
    return ex_ranks_json


def resolve_hsr_variant_id(
    name: str = "",
    char_id: Any = "",
    icon: str = "",
    image: str = "",
    figure_path: str = "",
    costumes: Any = None,
    costume_id: Any = None,
) -> str:
    """Resolve com segurança o ID efetivo de personagens e skins/versões SP do HSR sem colidir com hashes MD5."""
    c_id_str = str(char_id or "").strip()
    if costume_id and str(costume_id).isdigit():
        return str(costume_id)

    if costumes and isinstance(costumes, list) and len(costumes) > 0:
        first_c = costumes[0]
        if isinstance(first_c, (int, str)) and str(first_c).isdigit():
            return str(first_c)
        c_cid = getattr(first_c, "id", None) if not isinstance(first_c, dict) else first_c.get("id")
        if c_cid and str(c_cid).isdigit():
            return str(c_cid)

    # Busca ID explícito de skin apenas em URLs estruturadas (nunca em hashes hexadecimais aleatórios)
    url_blob = f"{icon or ''} {image or ''} {figure_path or ''}".lower()
    url_skin_m = re.search(
        r"(?:avatar_(?:skin_)?image|character_(?:portrait|preview))[/=](150[1-9]|151[0-5]|1414)\b",
        url_blob,
    )
    if url_skin_m:
        return url_skin_m.group(1)

    if c_id_str.isdigit() and re.match(r"^(150[1-9]|151[0-5]|1414)$", c_id_str):
        return c_id_str

    # Regras nominais de variantes/skins restritas estritamente ao NOME do personagem
    c_name_lower = str(name or "").lower().strip()
    if "summeretto" in c_name_lower or "robin summer" in c_name_lower or "robin verão" in c_name_lower:
        return "1512"
    if "himeko - nova" in c_name_lower or "himeko nova" in c_name_lower:
        return "1510"
    if re.search(r"\bnv\.?\s*999\b", c_name_lower) or "loba prateada nv." in c_name_lower:
        return "1506"
    if "permansor" in c_name_lower:
        return "1414" if "terrae" in c_name_lower else "1505"
    if "veraneio" in c_name_lower:
        return "1513"
    if "noite de inverno" in c_name_lower or re.search(r"\bwinter\b", c_name_lower) or "sparxie" in c_name_lower:
        return "1501"
    if "evanescia" in c_name_lower:
        return "1505"
    if "mortenax" in c_name_lower:
        return "1507"
    if "tohsaka" in c_name_lower:
        return "1508"
    if "gilgamesh" in c_name_lower:
        return "1509"

    return c_id_str if c_id_str.isdigit() else c_id_str


def extract_genshin_character_constellations(char) -> list:
    """Extrai as 6 constelações do personagem Genshin com seus ícones, nomes e estado de ativação."""
    constellations_json = []
    char_constellation = int(getattr(char, "constellation", getattr(char, "actived_constellation_num", 0)) or 0)
    raw_constellations = getattr(char, "constellations", [])

    if raw_constellations and len(raw_constellations) > 0:
        for idx, c in enumerate(raw_constellations):
            pos = int(getattr(c, "pos", getattr(c, "position", idx + 1)))
            name = str(getattr(c, "name", f"Constelação {pos}"))
            icon = str(getattr(c, "icon", getattr(c, "icon_url", getattr(c, "image", ""))))
            desc = clean_hoyoverse_desc(getattr(c, "effect", getattr(c, "desc", getattr(c, "description", ""))))
            is_unlocked = bool(
                getattr(c, "is_actived", getattr(c, "activated", getattr(c, "is_unlocked", pos <= char_constellation)))
            )
            constellations_json.append(
                {"pos": pos, "name": name, "icon": icon, "desc": desc, "is_unlocked": is_unlocked}
            )
    else:
        for pos in range(1, 7):
            constellations_json.append(
                {
                    "pos": pos,
                    "name": f"Constelação {pos}",
                    "icon": "",
                    "desc": "",
                    "is_unlocked": pos <= char_constellation,
                }
            )
    return constellations_json


def extract_zzz_agent_ranks(agent) -> list:
    """Extrai os 6 mindscapes do agente ZZZ com seus ícones, nomes e estado de ativação."""
    ranks_json = []
    agent_rank = int(getattr(agent, "rank", 0) or 0)
    raw_ranks = getattr(agent, "ranks", getattr(agent, "mindscapes", []))

    if raw_ranks and len(raw_ranks) > 0:
        for idx, r in enumerate(raw_ranks):
            pos = int(getattr(r, "position", getattr(r, "pos", idx + 1)))
            name = str(getattr(r, "name", f"Cinema Mental {pos}"))
            icon = str(getattr(r, "icon", getattr(r, "icon_url", getattr(r, "image", ""))))
            if not icon:
                icon = f"/assets/mindscapes/zzz/m{pos}.png"
            desc = clean_hoyoverse_desc(getattr(r, "description", getattr(r, "desc", "")))
            is_unlocked = bool(getattr(r, "unlocked", getattr(r, "is_unlocked", pos <= agent_rank)))
            ranks_json.append({"pos": pos, "name": name, "icon": icon, "desc": desc, "is_unlocked": is_unlocked})
    else:
        for pos in range(1, 7):
            ranks_json.append(
                {
                    "pos": pos,
                    "name": f"Cinema Mental {pos}",
                    "icon": f"/assets/mindscapes/zzz/m{pos}.png",
                    "desc": "",
                    "is_unlocked": pos <= agent_rank,
                }
            )
    return ranks_json


class BaseExtractor:
    def __init__(self, cookies: dict):
        """
        Classe base para os extratores de jogos da HoYoVerse usando a biblioteca genshin.py.
        Configura o cliente com cookies e o idioma em português (pt-pt) para evitar erros da API.
        """
        self.client = genshin.Client(cookies=cookies, lang="pt-pt")

    async def get_account(self, game_biz_prefix: str) -> genshin.models.GenshinAccount:
        """
        Busca a primeira conta vinculada que corresponda ao prefixo do game_biz.
        Exemplos de prefixos:
            - "hkrpg" para Honkai: Star Rail
            - "hk4e" para Genshin Impact
            - "nap" para Zenless Zone Zero (ZZZ)
        """
        try:
            accounts = await self.client.get_game_accounts()
        except Exception as e:
            raise Exception(f"Erro ao obter contas vinculadas no HoYoLAB: {e}")

        for acc in accounts:
            if acc.game_biz.startswith(game_biz_prefix):
                return acc
        return None


class HSRExtractor(BaseExtractor):
    def __init__(self, cookies: dict):
        super().__init__(cookies)
        self.client.game = genshin.Game.STARRAIL

    async def extrair_e_salvar(self, filename: str = "hsr/roster_hsr.md") -> str:
        """
        Busca os dados de Honkai: Star Rail e gera um arquivo Markdown formatado.
        Mantém compatibilidade total com a lógica do extrator antigo.
        """
        hsr_account = await self.get_account("hkrpg")
        if not hsr_account:
            raise Exception("Nenhuma conta ativa de Honkai: Star Rail encontrada vinculada a este perfil HoYoLAB.")

        uid = hsr_account.uid

        # 2. Obtém os dados de Battle Chronicle e a lista detalhada de personagens
        raw_ex_ranks_by_id = {}
        raw_ex_ranks_by_name = {}
        try:
            user_data = await self.client.get_starrail_user(uid)
            characters_data = None
            req_record = getattr(self.client, "_request_starrail_record", None)
            if callable(req_record):
                raw_chars = await req_record("avatar/info", uid, payload={"need_wiki": "true"})
                if isinstance(raw_chars, dict) and "avatar_list" in raw_chars:
                    characters_data = genshin.models.StarRailDetailCharacterResponse(**raw_chars)
                    for av in raw_chars.get("avatar_list", []) or []:
                        if isinstance(av, dict) and av.get("ex_ranks"):
                            av_id = str(av.get("id", ""))
                            av_name = str(av.get("name", "")).lower().strip()
                            if av_id:
                                raw_ex_ranks_by_id[av_id] = av["ex_ranks"]
                            if av_name:
                                raw_ex_ranks_by_name[av_name] = av["ex_ranks"]
            if characters_data is None:
                characters_data = await self.client.get_starrail_characters(uid)
        except Exception as e:
            if isinstance(e, genshin.errors.DataNotPublic):
                raise Exception(
                    f"Não foi possível obter dados para o UID {uid}.\n"
                    f"Certifique-se de que o perfil no HoYoLAB ('Registro de Batalha') está público nas configurações de privacidade."
                )
            else:
                raise Exception(f"Não foi possível obter dados para o UID {uid}: {e}")

        # 2.5. Coleta e traduz os nomes dos conjuntos de relíquias via API do HoYoWiki
        wiki_ids = set()
        for char in characters_data.avatar_list:
            relics_list = []
            if hasattr(char, "relics") and char.relics:
                relics_list.extend(char.relics)
            if hasattr(char, "ornaments") and char.ornaments:
                relics_list.extend(char.ornaments)
            for r in relics_list:
                if hasattr(r, "wiki") and r.wiki:
                    match = re.search(r"/entry/(\d+)", r.wiki)
                    if match:
                        wiki_ids.add(match.group(1))

        wiki_map = {}
        if wiki_ids:
            ids_str = ",".join(wiki_ids)
            url = f"https://sg-act-public-api-static.hoyolab.com/hoyowiki/hsr/wapi/entry_pages?str_entry_page_ids={ids_str}"
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
                "x-rpc-language": "pt-pt",
                "x-rpc-wiki_app": "hsr",
            }
            try:
                res = requests.get(url, headers=headers, timeout=10)
                if res.status_code == 200:
                    res_data = res.json()
                    if res_data.get("retcode") == 0 and "data" in res_data:
                        for item in res_data["data"].get("entry_pages", []):
                            wiki_map[str(item["id"])] = item["name"]
            except Exception as err:
                print(f"Erro ao traduzir conjuntos de relíquias via HoYoWiki: {err}")

        # 3. Formata e gera o conteúdo em Markdown
        stats = user_data.stats
        info = user_data.info

        lines = []
        lines.append("# Relatório de Personagens - Honkai: Star Rail")
        lines.append(f"**Usuário:** {info.nickname} (UID: {uid})")
        lines.append(f"**Nível de Desbravamento:** {info.level}")
        lines.append(f"**Dias Ativos:** {stats.active_days}")
        lines.append(f"**Personagens Obtidos:** {stats.avatar_num}")
        lines.append(f"**Conquistas Desbloqueadas:** {stats.achievement_num}")
        lines.append(f"**Baús Abertos:** {stats.chest_num}")
        lines.append(f"**Salão Esquecido:** {stats.abyss_process}")

        endgame_modes_data = []
        endgame_text = ""
        try:
            endgame_text, endgame_modes_data = await endgame_extractor.extrair_endgame_hsr_data(self.client, uid)
            if endgame_text:
                lines.append("")
                lines.append(endgame_text)
        except Exception as e:
            print(f"Aviso: Não foi possível puxar dados de Endgame HSR: {e}")

        lines.append("")
        lines.append("## Detalhes do Roster de Personagens")
        lines.append("")
        lines.append("| Personagem | Nível | Raridade | Eidolon | Caminho | Elemento |")
        lines.append("| :--- | :--- | :--- | :--- | :--- | :--- |")

        ex_ranks_cache = {}
        for char in characters_data.avatar_list:
            c_id_key = str(getattr(char, "id", ""))
            c_name_key = str(getattr(char, "name", "")).lower().strip()
            raw_ex = raw_ex_ranks_by_id.get(c_id_key) or raw_ex_ranks_by_name.get(c_name_key)
            ex_ranks_cache[c_id_key or c_name_key] = extract_hsr_character_ex_ranks(char, raw_ex)

        # Ordena por raridade (decrescente) e nível (decrescente)
        for char in sorted(characters_data.avatar_list, key=lambda c: (c.rarity, c.level), reverse=True):
            stars = "⭐" * char.rarity
            c_ex_key = str(getattr(char, "id", "")) or str(getattr(char, "name", "")).lower().strip()
            c_ex_ranks = ex_ranks_cache.get(c_ex_key, [])
            has_unlocked_ex = any(er.get("is_unlocked") for er in c_ex_ranks)
            eidolon = f"E{char.rank} + Affinitive" if has_unlocked_ex else f"E{char.rank}"

            # Tradução e tratamento do Caminho
            p_name = char.path.name if hasattr(char.path, "name") else str(char.path)
            path = PATH_MAP.get(p_name, p_name)

            # Tradução e tratamento do Elemento
            e_name = char.element.name if hasattr(char.element, "name") else str(char.element)
            element = ELEMENT_MAP.get(e_name, e_name)

            lines.append(f"| {char.name} | {char.level} | {stars} | {eidolon} | {path} | {element} |")

        # Seção de Builds para Personagens
        lines.append("")
        lines.append("## Detalhes de Builds")
        lines.append("")

        for char in sorted(characters_data.avatar_list, key=lambda c: (c.rarity, c.level), reverse=True):
            # 1. Cone de Luz
            if char.equip:
                equip_text = f"{char.equip.name} (Sobreposição {char.equip.rank})"
            else:
                equip_text = "Nenhum cone de luz equipado"

            # 2. Relíquias e Ornamentos (reutiliza payload em lote se já contiver peças)
            relics_list = []
            if hasattr(char, "relics") and char.relics:
                relics_list.extend(char.relics)
            if hasattr(char, "ornaments") and char.ornaments:
                relics_list.extend(char.ornaments)
            if not relics_list:
                try:
                    detail = await self.client.get_starrail_character_details(char.id)
                    if hasattr(detail, "relics") and detail.relics:
                        relics_list.extend(detail.relics)
                    if hasattr(detail, "ornaments") and detail.ornaments:
                        relics_list.extend(detail.ornaments)
                except Exception:
                    pass

            set_counts = {}
            for r in relics_list:
                # Tenta extrair o nome do conjunto amigável via mapeamento do HoYoWiki
                set_name = clean_relic_name(r.name)  # Fallback
                if hasattr(r, "wiki") and r.wiki:
                    match = re.search(r"/entry/(\d+)", r.wiki)
                    if match:
                        w_id = match.group(1)
                        set_name = clean_relic_name(wiki_map.get(w_id, f"Conjunto {w_id}"))
                set_counts[set_name] = set_counts.get(set_name, 0) + 1

            set_strings = []
            for s_name, count in sorted(set_counts.items(), key=lambda x: x[1], reverse=True):
                set_strings.append(f"{s_name} ({count} peças)")
            relics_text = " + ".join(set_strings) if set_strings else "Nenhuma relíquia equipada"

            # 3. Status Finais
            properties_list = []
            if hasattr(char, "properties") and char.properties:
                for prop in char.properties:
                    name = prop.info.name if (prop.info and prop.info.name) else "Atributo"
                    val = getattr(prop, "display_value", getattr(prop, "final", ""))
                    if name and val:
                        properties_list.append(f"{name}: {val}")
            properties_text = ", ".join(properties_list) if properties_list else "Status não disponíveis"

            # Escreve o bloco do personagem em linguagem natural para LLMs
            eidolon = f"E{char.rank}"
            char_skills = extract_hsr_character_skills(char)
            skills_str_list = [f"{s['name']}: Nv. {s['level']}/{s['max_level']}" for s in char_skills]
            skills_text = " | ".join(skills_str_list) if skills_str_list else "Sem informações de rastros"

            c_ex_key = str(getattr(char, "id", "")) or str(getattr(char, "name", "")).lower().strip()
            c_ex_ranks = ex_ranks_cache.get(c_ex_key, [])

            lines.append(f"**Personagem:** {char.name} | **Nível:** {char.level} | **Eidolon:** {eidolon}")
            lines.append(f"- **Cone de Luz:** {equip_text}")
            lines.append(f"- **Relíquias:** {relics_text}")
            lines.append(f"- **Rastros / Habilidades:** {skills_text}")
            if c_ex_ranks:
                ex_parts = []
                for er in c_ex_ranks:
                    status_lbl = "Ativo" if er.get("is_unlocked") else "Bloqueado"
                    part = f"{er.get('name', 'Affinitive Eidolon')} ({status_lbl})"
                    if er.get("desc"):
                        part += f" — {er['desc']}"
                    ex_parts.append(part)
                lines.append(f"- **Affinitive Eidolon:** {' | '.join(ex_parts)}")
            lines.append(f"- **Status Finais:** {properties_text}")

            if relics_list:
                lines.append("\n  **Detalhamento de Peças (Substatus):**")
                for relic in relics_list:
                    main_prop = getattr(relic, "main_property", getattr(relic, "main_stat", None))
                    if main_prop:
                        m_name = getattr(
                            getattr(main_prop, "info", main_prop),
                            "name",
                            getattr(main_prop, "property_name", getattr(main_prop, "type", "Atributo")),
                        )
                        m_val = getattr(
                            main_prop,
                            "value",
                            getattr(main_prop, "display_value", getattr(main_prop, "stat_value", "")),
                        )
                        main_stat = f"{m_name} ({m_val})"
                    else:
                        main_stat = "Desconhecido"

                    substats_str = "Sem substatus"
                    sub_props = getattr(
                        relic,
                        "properties",
                        getattr(
                            relic,
                            "sub_properties",
                            getattr(relic, "sub_stats", getattr(relic, "sub_property_list", [])),
                        ),
                    )
                    if sub_props:
                        subs = []
                        for sub in sub_props:
                            s_name = getattr(
                                getattr(sub, "info", sub),
                                "name",
                                getattr(sub, "property_name", getattr(sub, "type", "Atributo")),
                            )
                            s_val = getattr(sub, "value", getattr(sub, "display_value", getattr(sub, "stat_value", "")))
                            subs.append(f"{s_name}: {s_val}")
                        substats_str = ", ".join(subs)

                    hsr_slot_map = {
                        1: "Cabeça",
                        2: "Mãos",
                        3: "Corpo",
                        4: "Pés",
                        5: "Esfera Plana",
                        6: "Corda de Ligação",
                    }
                    pos = getattr(relic, "pos", "?")
                    pos_name = hsr_slot_map.get(pos, f"Slot {pos}")
                    lines.append(f"  • [{pos_name}] {clean_relic_name(relic.name)}")
                    lines.append(f"    - Principal: {main_stat}")
                    lines.append(f"    - Substatus: {substats_str}")

            lines.append("")
            lines.append("---")
            lines.append("")

        # Salva dados estruturados em JSON para a Galeria Visual da UI
        roster_json_path = "hsr/roster_data_hsr.json"
        try:
            char_json_list = []
            hsr_slot_map = {1: "Cabeça", 2: "Mãos", 3: "Corpo", 4: "Pés", 5: "Esfera Plana", 6: "Corda de Ligação"}
            for char in sorted(characters_data.avatar_list, key=lambda c: (c.rarity, c.level), reverse=True):
                e_name = char.element.name if hasattr(char.element, "name") else str(char.element)
                element = ELEMENT_MAP.get(e_name, e_name)

                w_info = {}
                if hasattr(char, "equip") and char.equip:
                    w_rarity = getattr(char.equip, "rarity", None)
                    if not w_rarity:
                        w_rarity = database.get_weapon_rarity("hsr", char.equip.name)
                    w_info = {
                        "name": char.equip.name,
                        "level": getattr(char.equip, "level", 80),
                        "rank": getattr(char.equip, "rank", 1),
                        "icon": getattr(char.equip, "icon", ""),
                        "rarity": w_rarity or 4,
                        "desc": clean_hoyoverse_desc(getattr(char.equip, "desc", "") or ""),
                    }

                relics_json = []
                r_list = []
                if hasattr(char, "relics") and char.relics:
                    r_list.extend(char.relics)
                if hasattr(char, "ornaments") and char.ornaments:
                    r_list.extend(char.ornaments)

                set_counts = {}
                for r in r_list:
                    set_name = clean_relic_name(r.name)
                    if hasattr(r, "wiki") and r.wiki:
                        match = re.search(r"/entry/(\d+)", r.wiki)
                        if match:
                            w_id = match.group(1)
                            set_name = clean_relic_name(wiki_map.get(w_id, f"Conjunto {w_id}"))
                    set_counts[set_name] = set_counts.get(set_name, 0) + 1

                char_sets = [
                    f"{count}p {s_name}"
                    for s_name, count in sorted(set_counts.items(), key=lambda x: x[1], reverse=True)
                    if count >= 2
                ]

                for r in r_list:
                    pos = getattr(r, "pos", "?")
                    pos_name = hsr_slot_map.get(pos, f"Slot {pos}")
                    main_prop = getattr(r, "main_property", getattr(r, "main_stat", None))
                    main_stat = "Desconhecido"
                    if main_prop:
                        m_name = getattr(
                            getattr(main_prop, "info", main_prop),
                            "name",
                            getattr(main_prop, "property_name", getattr(main_prop, "type", "Atributo")),
                        )
                        m_val = getattr(
                            main_prop,
                            "value",
                            getattr(main_prop, "display_value", getattr(main_prop, "stat_value", "")),
                        )
                        main_stat = sanitize_stat_name(f"{m_name} ({m_val})" if m_val else m_name)

                    sub_props = getattr(
                        r,
                        "properties",
                        getattr(r, "sub_properties", getattr(r, "sub_stats", getattr(r, "sub_property_list", []))),
                    )
                    subs = []
                    if sub_props:
                        for sub in sub_props:
                            s_name = getattr(
                                getattr(sub, "info", sub),
                                "name",
                                getattr(sub, "property_name", getattr(sub, "type", "Atributo")),
                            )
                            s_val = getattr(sub, "value", getattr(sub, "display_value", getattr(sub, "stat_value", "")))
                            s_clean = sanitize_stat_name(s_name)
                            subs.append(f"{s_clean}: {s_val}")

                    r_set_name = clean_relic_name(r.name)
                    if hasattr(r, "wiki") and r.wiki:
                        match = re.search(r"/entry/(\d+)", r.wiki)
                        if match:
                            w_id = match.group(1)
                            r_set_name = clean_relic_name(wiki_map.get(w_id, f"Conjunto {w_id}"))

                    r_rarity = getattr(r, "rarity", 5)
                    sub_procs = _extract_procs_safe("hsr", sub_props, rarity=r_rarity)
                    relic_entry = {
                        "name": clean_relic_name(r.name),
                        "icon": getattr(r, "icon", ""),
                        "slot": pos_name,
                        "main": main_stat,
                        "sub": ", ".join(subs) if subs else "Sem substatus",
                        "rarity": r_rarity,
                        "set_name": r_set_name,
                    }
                    if sub_procs is not None:
                        relic_entry["sub_procs"] = sub_procs
                    relics_json.append(relic_entry)

                char_icon = getattr(char, "icon", getattr(char, "image", ""))
                char_id_str = str(getattr(char, "id", ""))
                costumes = getattr(char, "costumes", getattr(char, "skins", getattr(char, "outfits", None)))
                if costumes and isinstance(costumes, list) and len(costumes) > 0:
                    c_item = costumes[0]
                    char_icon = getattr(c_item, "icon", getattr(c_item, "image", char_icon)) if not isinstance(c_item, dict) else (c_item.get("icon") or c_item.get("image") or char_icon)

                raw_image = str(getattr(char, "image", "") or "")
                raw_figure = str(getattr(char, "figure_path", "") or "")
                effective_id = resolve_hsr_variant_id(
                    name=getattr(char, "name", ""),
                    char_id=char_id_str,
                    icon=char_icon,
                    image=raw_image,
                    figure_path=raw_figure,
                    costumes=costumes,
                )

                eidolon_art_url = (
                    f"https://raw.githubusercontent.com/Mar-7th/StarRailRes/master/image/character_preview/{effective_id}.png"
                    if effective_id
                    else ""
                )
                hsr_splash = (
                    f"https://raw.githubusercontent.com/Mar-7th/StarRailRes/master/image/character_portrait/{effective_id}.png"
                    if effective_id
                    else ""
                )
                if "avatar_skin_image" in raw_image:
                    hsr_splash = raw_image
                elif "avatar_skin_image" in raw_figure:
                    hsr_splash = raw_figure

                # Extrai Status Finais (Final Stats) do personagem HSR
                hsr_stats = {}
                props = getattr(char, "properties", [])
                for prop in props or []:
                    p_name = getattr(getattr(prop, "info", prop), "name", getattr(prop, "property_name", None))
                    p_final = getattr(prop, "final", getattr(prop, "value", ""))
                    if p_name and p_final and str(p_final) not in ("", "0", "0.0%", "0.0"):
                        label = sanitize_stat_name(p_name)
                        hsr_stats[label] = str(p_final)

                skills_json = extract_hsr_character_skills(char)
                ranks_json = extract_hsr_character_ranks(char)
                c_ex_key = str(getattr(char, "id", "")) or str(getattr(char, "name", "")).lower().strip()
                ex_ranks_json = ex_ranks_cache.get(c_ex_key, [])

                char_json_list.append(
                    {
                        "id": str(effective_id or char.id),
                        "name": char.name,
                        "level": char.level,
                        "rarity": char.rarity,
                        "rank_str": f"E{char.rank}",
                        "element": element,
                        "icon": char_icon,
                        "gacha_art": hsr_splash,
                        "portrait": hsr_splash,
                        "splash_art": hsr_splash,
                        "eidolon_art": eidolon_art_url,
                        "weapon": w_info,
                        "sets": char_sets,
                        "relics": relics_json,
                        "skills": skills_json,
                        "ranks": ranks_json,
                        "ex_ranks": ex_ranks_json,
                        "stats": hsr_stats,
                    }
                )
            os.makedirs(os.path.dirname(roster_json_path) or ".", exist_ok=True)
            with open(roster_json_path, "w", encoding="utf-8") as jf:
                json.dump(char_json_list, jf, ensure_ascii=False, indent=2)
        except Exception as json_err:
            print(f"Aviso ao salvar roster_data_hsr.json: {json_err}")

        # Salva dados estruturados de endgame em JSON
        try:
            endgame_json_path = "hsr/endgame_data_hsr.json"
            os.makedirs(os.path.dirname(endgame_json_path) or ".", exist_ok=True)
            with open(endgame_json_path, "w", encoding="utf-8") as ejf:
                json.dump(endgame_modes_data, ejf, ensure_ascii=False, indent=2)
        except Exception as e_err:
            print(f"Aviso ao salvar endgame_data_hsr.json: {e_err}")

        markdown_content = "\n".join(lines)

        os.makedirs(os.path.dirname(filename) or ".", exist_ok=True)
        with open(filename, "w", encoding="utf-8") as f:
            f.write(markdown_content)

        # Salva no SQLite
        try:
            import database

            nickname = getattr(info, "nickname", "Desbravador") if info else "Desbravador"
            acc_level = getattr(info, "level", 70) if info else 70
            act_days = getattr(stats, "active_days", 0) if stats else 0
            database.save_game_account(uid, "hsr", nickname, acc_level, act_days)
            database.save_endgame_data(str(uid), "hsr", endgame_modes_data, endgame_text)
            for c in char_json_list:
                char_md = ""
                pattern = rf"(\*\*(?:Personagem):\*\*\s*{re.escape(c['name'])}\s*(?:\||$|\r?\n).*?)(?=\n\*\*(?:Personagem)|\n## |\Z)"
                match = re.search(pattern, markdown_content, re.DOTALL | re.I)
                if match:
                    char_md = match.group(1).strip()
                # NOTA: O arquivo database.py e a tabela SQLite precisarão ser atualizados para receber a nova coluna char_id
                database.save_character(
                    uid=uid,
                    game_id="hsr",
                    char_id=str(c["id"]),
                    name=c["name"],
                    level=c["level"],
                    rarity=c["rarity"],
                    rank_str=c["rank_str"],
                    element=c["element"],
                    icon=c["icon"],
                    gacha_art=c.get("gacha_art"),
                    weapon_name=c["weapon"].get("name") if c["weapon"] else None,
                    weapon_level=c["weapon"].get("level") if c["weapon"] else None,
                    weapon_rank=c["weapon"].get("rank") if c["weapon"] else None,
                    weapon_icon=c["weapon"].get("icon") if c["weapon"] else None,
                    raw_md=char_md,
                    skills_json=json.dumps(c.get("skills", [])),
                    stats_json=json.dumps(c.get("stats", {})),
                    ranks_json=json.dumps(c.get("ranks", [])),
                    weapon_rarity=c["weapon"].get("rarity") if c["weapon"] else None,
                    sets_json=json.dumps(c.get("sets", [])),
                    ex_ranks_json=json.dumps(c.get("ex_ranks", []), ensure_ascii=False),
                    weapon_info_json=json.dumps(c["weapon"], ensure_ascii=False) if c.get("weapon") else None,
                    sets_detail_json=json.dumps(c.get("sets_detail", []), ensure_ascii=False) if c.get("sets_detail") else None,
                )
                _persist_character_relics(database, uid, c["name"], c["relics"])
            print("[INFO] Roster HSR salvo com sucesso no banco de dados SQLite.")
        except Exception as sqlite_err:
            print(f"Aviso ao salvar HSR no SQLite: {sqlite_err}")

        return filename


class GenshinExtractor(BaseExtractor):
    def __init__(self, cookies: dict):
        super().__init__(cookies)
        self.client.game = genshin.Game.GENSHIN

    async def extrair_e_salvar(self, filename: str = "genshin/roster_genshin.md") -> str:
        """
        Busca os dados de Genshin Impact e gera um arquivo Markdown formatado.
        """
        genshin_acc = await self.get_account("hk4e")
        if not genshin_acc:
            raise Exception("Nenhuma conta ativa de Genshin Impact encontrada vinculada a este perfil HoYoLAB.")

        uid = genshin_acc.uid

        try:
            try:
                await genshin.utility.update_characters_any()
            except Exception:
                pass
            basic_chars = await self.client.get_genshin_characters(uid)
            basic_chars_map = {}
            if basic_chars:
                for b in basic_chars:
                    if hasattr(b, "id"):
                        b_id = b.id
                        b_dict = {}
                        for attr in ["name", "icon", "element", "rarity"]:
                            try:
                                val = getattr(b, attr, None)
                                if val is not None:
                                    b_dict[attr] = val
                            except Exception:
                                pass
                        if hasattr(b, "dict"):
                            try:
                                d = b.dict()
                                for k, v in d.items():
                                    if k not in b_dict and v is not None:
                                        b_dict[k] = v
                            except Exception:
                                pass
                        basic_chars_map[b_id] = b_dict

            char_ids = [c.id for c in basic_chars]
            if char_ids:
                try:
                    detail = await self.client.get_genshin_detailed_characters(uid, characters=char_ids)
                    chars = detail.characters
                except Exception as det_err:
                    print(f"[AVISO] Falha ao obter detalhes completos dos personagens de Genshin: {det_err}")
                    chars = basic_chars
            else:
                chars = basic_chars
        except Exception as e:
            if isinstance(e, genshin.errors.DataNotPublic):
                raise Exception(
                    f"Não foi possível obter dados detalhados para o UID {uid}.\n"
                    f"Certifique-se de que o Registro de Batalha de Genshin está público nas configurações de privacidade."
                )
            else:
                raise Exception(f"Não foi possível obter dados detalhados para o UID {uid}: {e}")

        def safe_char_name(c) -> str:
            try:
                name = c.name
                if name:
                    return name
            except Exception:
                pass
            if hasattr(c, "id") and c.id in basic_chars_map and basic_chars_map[c.id].get("name"):
                return basic_chars_map[c.id]["name"]
            if hasattr(c, "dict"):
                try:
                    d = c.dict()
                    if d.get("name"):
                        return d["name"]
                except Exception:
                    pass
            return f"Personagem_{getattr(c, 'id', 'Desconhecido')}"

        def safe_char_element(c) -> str:
            try:
                el = c.element
                if el:
                    return str(el)
            except Exception:
                pass
            try:
                if hasattr(c, "id") and c.id in basic_chars_map and basic_chars_map[c.id].get("element"):
                    return str(basic_chars_map[c.id]["element"])
            except Exception:
                pass
            if hasattr(c, "dict"):
                try:
                    d = c.dict()
                    if d.get("element"):
                        return str(d["element"])
                except Exception:
                    pass
            return "Anemo"

        def safe_char_rarity(c) -> int:
            try:
                r = c.rarity
                if r:
                    return int(r)
            except Exception:
                pass
            try:
                if hasattr(c, "id") and c.id in basic_chars_map and basic_chars_map[c.id].get("rarity"):
                    return int(basic_chars_map[c.id]["rarity"])
            except Exception:
                pass
            return 4

        lines = []
        lines.append("# Relatório de Personagens - Genshin Impact")
        lines.append(f"**UID:** {uid}")
        lines.append(f"**Rank de Aventura:** {genshin_acc.level}")
        lines.append(f"**Personagens Obtidos:** {len(chars)}")

        endgame_modes_data = []
        endgame_text = ""
        try:
            endgame_text, endgame_modes_data = await endgame_extractor.extrair_endgame_genshin_data(self.client, uid)
            if endgame_text:
                lines.append("")
                lines.append(endgame_text)
        except Exception as e:
            print(f"Aviso: Não foi possível puxar dados de Endgame Genshin: {e}")

        lines.append("")
        lines.append("## Detalhes do Roster de Personagens")
        lines.append("")
        lines.append("| Personagem | Nível | Raridade | Constelação | Arma | Artefatos |")
        lines.append("| :--- | :--- | :--- | :--- | :--- | :--- |")

        for char in sorted(chars, key=lambda c: (safe_char_rarity(c), getattr(c, "level", 1)), reverse=True):
            try:
                c_name = safe_char_name(char)
                stars = "⭐" * safe_char_rarity(char)
                w_name = (
                    char.weapon.name
                    if (hasattr(char, "weapon") and char.weapon and hasattr(char.weapon, "name"))
                    else "Nenhuma"
                )
                w_lvl = getattr(char.weapon, "level", 90) if hasattr(char, "weapon") and char.weapon else 1
                w_ref = getattr(char.weapon, "refinement", 1) if hasattr(char, "weapon") and char.weapon else 1
                weapon = f"{w_name} (Nv. {w_lvl}, R{w_ref})" if hasattr(char, "weapon") and char.weapon else "Nenhuma"

                # Conta conjuntos de artefatos
                art_sets = {}
                for art in getattr(char, "artifacts", []):
                    if hasattr(art, "set") and art.set:
                        s_n = getattr(art.set, "name", "Desconhecido")
                        art_sets[s_n] = art_sets.get(s_n, 0) + 1

                art_strings = []
                for s_name, count in sorted(art_sets.items(), key=lambda x: x[1], reverse=True):
                    art_strings.append(f"{s_name} ({count} peças)")
                art_str = " + ".join(art_strings) if art_strings else "Sem artefatos"

                lines.append(
                    f"| {c_name} | Nv. {getattr(char, 'level', 1)} | {stars} | C{getattr(char, 'constellation', 0)} | {weapon} | {art_str} |"
                )
            except Exception as row_err:
                print(f"[AVISO] Erro ao formatar linha markdown de personagem Genshin: {row_err}")

        # Seção de Builds para Personagens
        lines.append("")
        lines.append("## Detalhes de Builds")
        lines.append("")

        for char in sorted(chars, key=lambda c: (safe_char_rarity(c), getattr(c, "level", 1)), reverse=True):
            try:
                c_name = safe_char_name(char)
                # 1. Arma
                if hasattr(char, "weapon") and char.weapon:
                    refinement = getattr(char.weapon, "refinement", 1)
                    weapon_text = f"{char.weapon.name} (Nv. {char.weapon.level}, R{refinement})"
                else:
                    weapon_text = "Nenhuma arma equipada"

                # 2. Artefatos
                art_sets = {}
                for art in getattr(char, "artifacts", []):
                    if hasattr(art, "set") and art.set:
                        s_n = getattr(art.set, "name", "Desconhecido")
                        art_sets[s_n] = art_sets.get(s_n, 0) + 1

                set_strings = []
                for s_name, count in sorted(art_sets.items(), key=lambda x: x[1], reverse=True):
                    set_strings.append(f"{s_name} ({count} peças)")
                artifacts_text = " + ".join(set_strings) if set_strings else "Nenhum artefato equipado"

                # 3. Status Finais
                properties_list = []
                if hasattr(char, "selected_properties") and char.selected_properties:
                    for prop in char.selected_properties:
                        name = (
                            prop.info.name if (hasattr(prop, "info") and prop.info and prop.info.name) else "Atributo"
                        )
                        val = getattr(prop, "final", "")
                        if name and val:
                            properties_list.append(f"{name}: {val}")
                properties_text = ", ".join(properties_list) if properties_list else "Status não disponíveis"

                # Escreve o bloco do personagem
                constellation = f"C{getattr(char, 'constellation', 0)}"
                char_skills = extract_genshin_character_skills(char)
                skills_str_list = []
                for s in char_skills:
                    if s.get("max_level", 10) > 1:
                        skills_str_list.append(f"{s['name']}: Nv. {s['level']}/{s['max_level']}")
                    else:
                        skills_str_list.append(
                            f"{s['name']}: Desbloqueado" if s.get("level", 1) > 0 else f"{s['name']}: Bloqueado"
                        )
                skills_text = " | ".join(skills_str_list) if skills_str_list else "Sem informações de talentos"

                lines.append(
                    f"**Personagem:** {c_name} | **Nível:** {getattr(char, 'level', 1)} | **Constelação:** {constellation}"
                )
                lines.append(f"- **Arma:** {weapon_text}")
                lines.append(f"- **Artefatos:** {artifacts_text}")
                lines.append(f"- **Talentos / Habilidades:** {skills_text}")
                lines.append(f"- **Status Finais:** {properties_text}")

                if hasattr(char, "artifacts") and char.artifacts:
                    lines.append("\n  **Detalhamento de Peças (Substatus):**")
                    for art in char.artifacts:
                        main_prop = getattr(art, "main_stat", getattr(art, "main_property", None))
                        if main_prop:
                            m_name = getattr(
                                getattr(main_prop, "info", main_prop),
                                "name",
                                getattr(main_prop, "property_name", getattr(main_prop, "type", "Atributo")),
                            )
                            m_val = getattr(
                                main_prop,
                                "value",
                                getattr(main_prop, "display_value", getattr(main_prop, "stat_value", "")),
                            )
                            main_stat = f"{m_name} ({m_val})"
                        else:
                            main_stat = "Desconhecido"

                        substats_str = "Sem substatus"
                        sub_props = getattr(
                            art,
                            "properties",
                            getattr(
                                art, "sub_stats", getattr(art, "sub_properties", getattr(art, "sub_property_list", []))
                            ),
                        )
                        if sub_props:
                            subs = []
                            for sub in sub_props:
                                s_name = getattr(
                                    getattr(sub, "info", sub),
                                    "name",
                                    getattr(sub, "property_name", getattr(sub, "type", "Atributo")),
                                )
                                s_val = getattr(
                                    sub, "value", getattr(sub, "display_value", getattr(sub, "stat_value", ""))
                                )
                                subs.append(f"{s_name}: {s_val}")
                            substats_str = ", ".join(subs)

                        genshin_slot_map = {
                            "EQUIP_BRACER": "Flor da Vida",
                            "EQUIP_NECKLACE": "Pluma da Morte",
                            "EQUIP_SHOES": "Areia do Tempo",
                            "EQUIP_RING": "Cálice de Eonothem",
                            "EQUIP_DRESS": "Tiara de Logos",
                        }
                        # Genshin usa equip_type, mas tem um formato de string as vezes
                        pos = getattr(art, "pos", getattr(art, "equip_type", "?"))
                        if hasattr(pos, "name"):
                            pos = pos.name  # caso seja enum
                        pos_name = genshin_slot_map.get(str(pos), str(pos))
                        art_name = getattr(art, "name", "Artefato")
                        lines.append(f"  • [{pos_name}] {clean_relic_name(art_name)}")
                        lines.append(f"    - Principal: {main_stat}")
                        lines.append(f"    - Substatus: {substats_str}")

                lines.append("")
                lines.append("---")
                lines.append("")
            except Exception as build_err:
                print(
                    f"[AVISO] Erro ao formatar build do personagem Genshin ID {getattr(char, 'id', '?')}: {build_err}"
                )

        # Salva dados estruturados em JSON para a Galeria Visual da UI
        roster_json_path = "genshin/roster_data_genshin.json"
        try:
            char_json_list = []
            genshin_slot_map = {
                "EQUIP_BRACER": "Flor da Vida",
                "EQUIP_NECKLACE": "Pluma da Morte",
                "EQUIP_SHOES": "Areia do Tempo",
                "EQUIP_RING": "Cálice de Eonothem",
                "EQUIP_DRESS": "Tiara de Logos",
            }
            for char in sorted(chars, key=lambda c: (safe_char_rarity(c), getattr(c, "level", 1)), reverse=True):
                try:
                    c_name = safe_char_name(char)
                    w_info = {}
                    if hasattr(char, "weapon") and char.weapon:
                        w_rarity = getattr(char.weapon, "rarity", None)
                        if not w_rarity:
                            import database

                            w_rarity = database.get_weapon_rarity("genshin", getattr(char.weapon, "name", ""))
                        w_main_prop = getattr(char.weapon, "main_stat", None)
                        w_sub_prop = getattr(char.weapon, "sub_stat", None)
                        w_main_str = ""
                        w_sub_str = ""
                        if w_main_prop is not None:
                            wm_n = getattr(getattr(w_main_prop, "info", w_main_prop), "name", getattr(w_main_prop, "property_name", ""))
                            wm_v = getattr(w_main_prop, "value", getattr(w_main_prop, "display_value", ""))
                            if wm_n and wm_v:
                                w_main_str = f"{sanitize_stat_name(wm_n)} {wm_v}"
                        if w_sub_prop is not None:
                            ws_n = getattr(getattr(w_sub_prop, "info", w_sub_prop), "name", getattr(w_sub_prop, "property_name", ""))
                            ws_v = getattr(w_sub_prop, "value", getattr(w_sub_prop, "display_value", ""))
                            if ws_n and ws_v:
                                w_sub_str = f"{sanitize_stat_name(ws_n)} {ws_v}"
                        w_info = {
                            "name": getattr(char.weapon, "name", "Nenhuma"),
                            "level": getattr(char.weapon, "level", 90),
                            "rank": getattr(char.weapon, "refinement", 1),
                            "icon": getattr(char.weapon, "icon", ""),
                            "rarity": w_rarity or 4,
                            "desc": clean_hoyoverse_desc(getattr(char.weapon, "desc", getattr(char.weapon, "description", "")) or ""),
                            "main_stat": w_main_str,
                            "sub_stat": w_sub_str,
                        }
                    artifacts_json = []
                    if hasattr(char, "artifacts") and char.artifacts:
                        for art in char.artifacts:
                            pos = getattr(art, "pos", getattr(art, "equip_type", "?"))
                            if hasattr(pos, "name"):
                                pos = pos.name
                            pos_name = genshin_slot_map.get(str(pos), str(pos))
                            main_prop = getattr(art, "main_stat", getattr(art, "main_property", None))
                            main_stat = "Desconhecido"
                            if main_prop:
                                m_name = getattr(
                                    getattr(main_prop, "info", main_prop),
                                    "name",
                                    getattr(main_prop, "property_name", getattr(main_prop, "type", "Atributo")),
                                )
                                m_val = getattr(
                                    main_prop,
                                    "value",
                                    getattr(main_prop, "display_value", getattr(main_prop, "stat_value", "")),
                                )
                                main_stat = sanitize_stat_name(f"{m_name} ({m_val})" if m_val else m_name)

                            sub_props = getattr(
                                art,
                                "properties",
                                getattr(
                                    art,
                                    "sub_stats",
                                    getattr(art, "sub_properties", getattr(art, "sub_property_list", [])),
                                ),
                            )
                            subs = []
                            if sub_props:
                                for sub in sub_props:
                                    s_name = getattr(
                                        getattr(sub, "info", sub),
                                        "name",
                                        getattr(sub, "property_name", getattr(sub, "type", "Atributo")),
                                    )
                                    s_val = getattr(
                                        sub, "value", getattr(sub, "display_value", getattr(sub, "stat_value", ""))
                                    )
                                    s_clean = sanitize_stat_name(s_name)
                                    subs.append(f"{s_clean}: {s_val}")
                            art_name = getattr(art, "name", "Artefato")
                            art_set_name = ""
                            if hasattr(art, "set") and art.set:
                                art_set_name = clean_relic_name(getattr(art.set, "name", ""))
                            art_rarity = getattr(art, "rarity", 5)
                            sub_procs = _extract_procs_safe("genshin", sub_props, rarity=art_rarity)
                            art_entry = {
                                "name": clean_relic_name(art_name),
                                "icon": getattr(art, "icon", ""),
                                "slot": pos_name,
                                "main": main_stat,
                                "sub": ", ".join(subs) if subs else "Sem substatus",
                                "rarity": art_rarity,
                                "set_name": art_set_name,
                            }
                            if sub_procs is not None:
                                art_entry["sub_procs"] = sub_procs
                            artifacts_json.append(art_entry)

                    genshin_set_counts = {}
                    genshin_set_effects_map = {}
                    for art in getattr(char, "artifacts", []):
                        if hasattr(art, "set") and art.set:
                            s_n = clean_relic_name(getattr(art.set, "name", "Desconhecido"))
                            genshin_set_counts[s_n] = genshin_set_counts.get(s_n, 0) + 1
                            if s_n not in genshin_set_effects_map:
                                eff_2 = ""
                                eff_4 = ""
                                for eff in getattr(art.set, "effects", []) or []:
                                    req_n = int(getattr(eff, "required_piece_num", 0) or 0)
                                    eff_txt = clean_hoyoverse_desc(getattr(eff, "effect", "") or "")
                                    if req_n == 2 and eff_txt:
                                        eff_2 = eff_txt
                                    elif req_n == 4 and eff_txt:
                                        eff_4 = eff_txt
                                    elif req_n == 1 and eff_txt and not eff_2:
                                        eff_2 = eff_txt
                                if eff_2 or eff_4:
                                    genshin_set_effects_map[s_n] = {"two_pc": eff_2, "four_pc": eff_4}
                    genshin_sets = [
                        f"{cnt}p {s_n}"
                        for s_n, cnt in sorted(genshin_set_counts.items(), key=lambda x: x[1], reverse=True)
                        if cnt >= 2
                    ]
                    genshin_sets_detail = [
                        {
                            "label": f"{cnt}p {s_n}",
                            "name": s_n,
                            "pieces": cnt,
                            "two_pc": genshin_set_effects_map.get(s_n, {}).get("two_pc", ""),
                            "four_pc": genshin_set_effects_map.get(s_n, {}).get("four_pc", ""),
                        }
                        for s_n, cnt in sorted(genshin_set_counts.items(), key=lambda x: x[1], reverse=True)
                        if cnt >= 2
                    ]

                    char_icon = ""
                    try:
                        char_icon = getattr(char, "icon", "")
                    except Exception:
                        pass
                    if not char_icon and hasattr(char, "id") and char.id in basic_chars_map:
                        char_icon = basic_chars_map[char.id].get("icon", "")

                    char_rarity = 4
                    try:
                        char_rarity = getattr(char, "rarity", 4)
                    except Exception:
                        if hasattr(char, "id") and char.id in basic_chars_map:
                            char_rarity = basic_chars_map[char.id].get("rarity", 4)

                    genshin_splash = None

                    if hasattr(char, "costumes") and char.costumes:
                        costume = char.costumes[0]
                        costume_id = getattr(costume, "id", None)
                        c_info = get_genshin_costume_info(costume_id)
                        if c_info:
                            char_icon = f"https://enka.network/ui/{c_info['icon']}.png"
                            genshin_splash = f"https://enka.network/ui/{c_info['art']}.png"
                        elif hasattr(costume, "icon") and costume.icon:
                            c_icon_str = str(costume.icon)
                            skin_match = re.search(r"(UI_AvatarIcon_[A-Za-z0-9_]+)", c_icon_str)
                            if skin_match:
                                skin_fn = skin_match.group(1)
                                char_icon = f"https://enka.network/ui/{skin_fn}.png"
                                genshin_splash = (
                                    f"https://enka.network/ui/{skin_fn.replace('UI_AvatarIcon_', 'UI_Costume_')}.png"
                                )
                            else:
                                char_icon = c_icon_str
                                genshin_splash = getattr(
                                    costume, "gacha_art", getattr(costume, "splash_art", c_icon_str)
                                )

                    if not genshin_splash:
                        try:
                            genshin_splash = getattr(
                                char,
                                "gacha_card",
                                getattr(
                                    char,
                                    "gacha_slice",
                                    getattr(
                                        char,
                                        "gacha_art",
                                        getattr(
                                            char,
                                            "splash_art",
                                            getattr(char, "display_image", getattr(char, "card_icon", char_icon)),
                                        ),
                                    ),
                                ),
                            )
                        except Exception:
                            genshin_splash = char_icon
                        if not genshin_splash or "UI_AvatarIcon_" in str(genshin_splash):
                            if "UI_AvatarIcon_" in str(char_icon):
                                if "Costume" in str(char_icon):
                                    genshin_splash = str(char_icon).replace("UI_AvatarIcon_", "UI_Costume_")
                                else:
                                    genshin_splash = str(char_icon).replace("UI_AvatarIcon_", "UI_Gacha_AvatarImg_")

                    # Extrai Status Finais (Final Stats) do personagem Genshin
                    genshin_stats = {}
                    props = getattr(char, "properties", getattr(char, "fight_props", None))
                    if props:
                        for prop in props or []:
                            p_name = getattr(getattr(prop, "info", prop), "name", getattr(prop, "property_name", None))
                            p_final = getattr(prop, "final", getattr(prop, "value", ""))
                            if p_name and p_final and str(p_final) not in ("", "0", "0.0%", "0.0"):
                                label = sanitize_stat_name(p_name)
                                genshin_stats[label] = str(p_final)
                    else:
                        # Genshin API de Battle Chronicle não retorna fight_props diretamente;
                        # Extraímos o que está disponível no objeto do personagem
                        for attr_name in [
                            "hp",
                            "max_hp",
                            "atk",
                            "base_atk",
                            "def_",
                            "base_def",
                            "crit_rate",
                            "crit_dmg",
                            "healing_bonus",
                            "elemental_mastery",
                            "energy_recharge",
                        ]:
                            v = getattr(char, attr_name, None)
                            if v is not None and v not in (0, 0.0, "", None):
                                label_map = {
                                    "hp": "HP",
                                    "max_hp": "HP",
                                    "atk": "ATQ",
                                    "base_atk": "ATQ Base",
                                    "def_": "DEF",
                                    "base_def": "DEF Base",
                                    "crit_rate": "Taxa CRIT",
                                    "crit_dmg": "Dano CRIT",
                                    "healing_bonus": "Cura Bônus",
                                    "elemental_mastery": "Prof. Element.",
                                    "energy_recharge": "Recarga",
                                }
                                genshin_stats[label_map.get(attr_name, attr_name)] = str(v)

                    skills_json = extract_genshin_character_skills(char)
                    constellations_json = extract_genshin_character_constellations(char)

                    char_constellation = 0
                    try:
                        char_constellation = getattr(char, "constellation", 0)
                    except Exception:
                        if hasattr(char, "id") and char.id in basic_chars_map:
                            char_constellation = basic_chars_map[char.id].get("constellation", 0)

                    char_json_list.append(
                        {
                            "id": str(getattr(char, "id", "")),
                            "name": c_name,
                            "level": getattr(char, "level", 1),
                            "rarity": char_rarity,
                            "rank_str": f"C{char_constellation}",
                            "element": safe_char_element(char),
                            "icon": sanitize_genshin_url(char_icon),
                            "gacha_art": sanitize_genshin_url(genshin_splash),
                            "weapon": w_info,
                            "sets": genshin_sets,
                            "sets_detail": genshin_sets_detail,
                            "relics": artifacts_json,
                            "skills": skills_json,
                            "constellations": constellations_json,
                            "ranks": constellations_json,
                            "stats": genshin_stats,
                        }
                    )
                except Exception as c_json_err:
                    print(
                        f"[AVISO] Erro ao extrair JSON do personagem Genshin ID {getattr(char, 'id', '?')}: {c_json_err}"
                    )
            os.makedirs(os.path.dirname(roster_json_path) or ".", exist_ok=True)
            with open(roster_json_path, "w", encoding="utf-8") as jf:
                json.dump(char_json_list, jf, ensure_ascii=False, indent=2)
        except Exception as json_err:
            print(f"Aviso ao salvar roster_data_genshin.json: {json_err}")

        # Salva dados estruturados de endgame em JSON
        try:
            endgame_json_path = "genshin/endgame_data_genshin.json"
            os.makedirs(os.path.dirname(endgame_json_path) or ".", exist_ok=True)
            with open(endgame_json_path, "w", encoding="utf-8") as ejf:
                json.dump(endgame_modes_data, ejf, ensure_ascii=False, indent=2)
        except Exception as e_err:
            print(f"Aviso ao salvar endgame_data_genshin.json: {e_err}")

        markdown_content = "\n".join(lines)

        os.makedirs(os.path.dirname(filename) or ".", exist_ok=True)
        with open(filename, "w", encoding="utf-8") as f:
            f.write(markdown_content)

        # Salva no SQLite
        try:
            import database

            nickname = getattr(genshin_acc, "nickname", "Viajante") if genshin_acc else "Viajante"
            acc_level = getattr(genshin_acc, "level", 60) if genshin_acc else 60
            database.save_game_account(uid, "genshin", nickname, acc_level, 0)
            database.save_endgame_data(str(uid), "genshin", endgame_modes_data, endgame_text)
            for c in char_json_list:
                char_md = ""
                pattern = rf"(\*\*(?:Personagem):\*\*\s*{re.escape(c['name'])}\s*(?:\||$|\r?\n).*?)(?=\n\*\*(?:Personagem)|\n## |\Z)"
                match = re.search(pattern, markdown_content, re.DOTALL | re.I)
                if match:
                    char_md = match.group(1).strip()
                # NOTA: O arquivo database.py e a tabela SQLite precisarão ser atualizados para receber a nova coluna char_id
                database.save_character(
                    uid=uid,
                    game_id="genshin",
                    char_id=str(c["id"]),
                    name=c["name"],
                    level=c["level"],
                    rarity=c["rarity"],
                    rank_str=c["rank_str"],
                    element=c["element"],
                    icon=c["icon"],
                    gacha_art=c.get("gacha_art"),
                    weapon_name=c["weapon"].get("name") if c["weapon"] else None,
                    weapon_level=c["weapon"].get("level") if c["weapon"] else None,
                    weapon_rank=c["weapon"].get("rank") if c["weapon"] else None,
                    weapon_icon=c["weapon"].get("icon") if c["weapon"] else None,
                    raw_md=char_md,
                    skills_json=json.dumps(c.get("skills", [])),
                    stats_json=json.dumps(c.get("stats", {})),
                    ranks_json=json.dumps(c.get("constellations", [])),
                    weapon_rarity=c["weapon"].get("rarity") if c["weapon"] else None,
                    sets_json=json.dumps(c.get("sets", [])),
                    weapon_info_json=json.dumps(c["weapon"], ensure_ascii=False) if c.get("weapon") else None,
                    sets_detail_json=json.dumps(c.get("sets_detail", []), ensure_ascii=False) if c.get("sets_detail") else None,
                )
                _persist_character_relics(database, uid, c["name"], c["relics"])
            print("[INFO] Roster Genshin salvo com sucesso no banco de dados SQLite.")
        except Exception as sqlite_err:
            print(f"Aviso ao salvar Genshin no SQLite: {sqlite_err}")

        return filename


class ZZZExtractor(BaseExtractor):
    def __init__(self, cookies: dict):
        super().__init__(cookies)
        self.client.game = genshin.Game.ZZZ

    async def extrair_e_salvar(self, filename: str = "zzz/roster_zzz.md") -> str:
        """
        Busca os dados de Zenless Zone Zero (ZZZ) e gera um arquivo Markdown formatado.
        """
        zzz_acc = await self.get_account("nap")
        if not zzz_acc:
            raise Exception(
                "Nenhuma conta ativa de Zenless Zone Zero (ZZZ) encontrada vinculada a este perfil HoYoLAB."
            )

        uid = zzz_acc.uid

        try:
            user_data = await self.client.get_zzz_user(uid)
            # Para obter W-Engines e discos, precisamos buscar os detalhes completos de cada agente
            partial_agents = await self.client.get_zzz_agents(uid)
            agent_ids = [agent.id for agent in partial_agents]

            if agent_ids:
                agents = await self.client.get_zzz_agent_info(agent_ids, uid=uid)
                # Garante que seja tratado como lista se retornar apenas um
                if not isinstance(agents, (list, tuple)):
                    agents = [agents]
            else:
                agents = []
        except Exception as e:
            if isinstance(e, genshin.errors.DataNotPublic):
                raise Exception(
                    f"Não foi possível obter dados detalhados para o UID {uid}.\n"
                    f"Certifique-se de que o Registro de Batalha de ZZZ está público nas configurações de privacidade."
                )
            else:
                raise Exception(f"Não foi possível obter dados detalhados para o UID {uid}: {e}")

        lines = []
        lines.append("# Relatório de Agentes - Zenless Zone Zero")
        lines.append(f"**UID:** {uid}")
        lines.append(f"**Nível de Intermediário:** {zzz_acc.level}")
        lines.append(f"**Reputação:** {user_data.stats.inter_knot_reputation}")
        lines.append(f"**Dias Ativos:** {user_data.stats.active_days}")
        lines.append(f"**Agentes Obtidos:** {user_data.stats.character_num}")
        lines.append(f"**Bangboos Obtidos:** {user_data.stats.bangboo_obtained}")
        lines.append(f"**Conquistas:** {user_data.stats.achievement_count}")

        endgame_modes_data = []
        endgame_text = ""
        try:
            endgame_text, endgame_modes_data = await endgame_extractor.extrair_endgame_zzz_data(self.client, uid)
            if endgame_text:
                lines.append("")
                lines.append(endgame_text)
        except Exception as e:
            print(f"Aviso: Não foi possível puxar dados de Endgame ZZZ: {e}")

        lines.append("")
        lines.append("## Detalhes do Roster de Agentes")
        lines.append("")
        lines.append("| Agente | Nível | Raridade | Cinema | W-Engine Equipado | Discos Equipados |")
        lines.append("| :--- | :--- | :--- | :--- | :--- | :--- |")

        for agent in sorted(agents, key=lambda a: (a.rarity, a.level), reverse=True):
            stars = "⭐" * (5 if agent.rarity == "S" else 4)  # ZZZ usa S e A para raridade

            w_engine = "Nenhum"
            if agent.w_engine:
                w_engine = f"{agent.w_engine.name} (Nv. {agent.w_engine.level}, R{agent.w_engine.refinement})"

            disc_sets = {}
            for disc in agent.discs:
                if hasattr(disc, "set_effect") and disc.set_effect:
                    disc_sets[disc.set_effect.name] = disc.set_effect.owned_num

            disc_strings = []
            for s_name, count in sorted(disc_sets.items(), key=lambda x: x[1], reverse=True):
                disc_strings.append(f"{s_name} ({count} peças)")
            disc_str = " + ".join(disc_strings) if disc_strings else "Sem discos"

            lines.append(
                f"| {agent.name} | Nv. {agent.level} | {agent.rarity} ({stars}) | M{agent.rank} | {w_engine} | {disc_str} |"
            )

        # Seção de Builds para Agentes
        lines.append("")
        lines.append("## Detalhes de Builds")
        lines.append("")

        for agent in sorted(agents, key=lambda a: (a.rarity, a.level), reverse=True):
            # 1. W-Engine
            if agent.w_engine:
                refinement = getattr(agent.w_engine, "refinement", 1)
                w_engine_text = f"{agent.w_engine.name} (Nv. {agent.w_engine.level}, R{refinement})"
            else:
                w_engine_text = "Nenhum W-Engine equipado"

            # 2. Discos de Áudio
            disc_sets = {}
            for disc in agent.discs:
                if hasattr(disc, "set_effect") and disc.set_effect:
                    disc_sets[disc.set_effect.name] = disc.set_effect.owned_num

            set_strings = []
            for s_name, count in sorted(disc_sets.items(), key=lambda x: x[1], reverse=True):
                set_strings.append(f"{s_name} ({count} peças)")
            discs_text = " + ".join(set_strings) if set_strings else "Nenhum disco equipado"

            # 3. Status Finais
            properties_list = []
            if hasattr(agent, "properties") and agent.properties:
                for prop in agent.properties:
                    name = getattr(prop, "name", "Atributo")
                    val = getattr(prop, "final", "")
                    if name and val:
                        properties_list.append(f"{name}: {val}")
            properties_text = ", ".join(properties_list) if properties_list else "Status não disponíveis"

            # Escreve o bloco do agente
            cinema = f"M{agent.rank}"
            agent_skills = extract_zzz_agent_skills(agent)
            skills_str_list = [f"{s['name']}: Nv. {s['level']}/{s['max_level']}" for s in agent_skills]
            skills_text = " | ".join(skills_str_list) if skills_str_list else "Sem informações de habilidades"

            lines.append(f"**Agente:** {agent.name} | **Nível:** {agent.level} | **Cinema:** {cinema}")
            lines.append(f"- **W-Engine:** {w_engine_text}")
            lines.append(f"- **Discos:** {discs_text}")
            lines.append(f"- **Habilidades / Talentos:** {skills_text}")
            lines.append(f"- **Status Finais:** {properties_text}")

            if hasattr(agent, "discs") and agent.discs:
                lines.append("\n  **Detalhamento de Peças (Substatus):**")
                for disc in agent.discs:
                    main_props_list = getattr(disc, "main_properties", getattr(disc, "main_stat", []))
                    if not isinstance(main_props_list, list):
                        main_props_list = [main_props_list]
                    main_prop = main_props_list[0] if main_props_list else None

                    if main_prop:
                        m_name = getattr(
                            getattr(main_prop, "info", main_prop),
                            "name",
                            getattr(main_prop, "property_name", getattr(main_prop, "type", "Atributo")),
                        )
                        m_val = getattr(
                            main_prop,
                            "value",
                            getattr(main_prop, "display_value", getattr(main_prop, "stat_value", "")),
                        )
                        main_stat = f"{m_name} ({m_val})"
                    else:
                        main_stat = "Desconhecido"

                    substats_str = "Sem substatus"
                    sub_props = getattr(
                        disc,
                        "properties",
                        getattr(
                            disc, "sub_stats", getattr(disc, "sub_properties", getattr(disc, "sub_property_list", []))
                        ),
                    )
                    if sub_props:
                        subs = []
                        for sub in sub_props:
                            s_name = getattr(
                                getattr(sub, "info", sub),
                                "name",
                                getattr(sub, "property_name", getattr(sub, "type", "Atributo")),
                            )
                            s_val = getattr(sub, "value", getattr(sub, "display_value", getattr(sub, "stat_value", "")))
                            subs.append(f"{s_name}: {s_val}")
                        substats_str = ", ".join(subs)

                    pos = getattr(disc, "position", getattr(disc, "pos", "?"))
                    lines.append(f"  • [Disco {pos}] {clean_relic_name(disc.name)}")
                    lines.append(f"    - Principal: {main_stat}")
                    lines.append(f"    - Substatus: {substats_str}")

            lines.append("")
            lines.append("---")
            lines.append("")

        # Salva dados estruturados em JSON para a Galeria Visual da UI
        roster_json_path = "zzz/roster_data_zzz.json"
        try:
            char_json_list = []
            for agent in sorted(agents, key=lambda a: (a.rarity, a.level), reverse=True):
                w_info = {}
                if hasattr(agent, "w_engine") and agent.w_engine:
                    raw_w_rarity = str(getattr(agent.w_engine, "rarity", "A")).upper()
                    w_rarity = 5 if raw_w_rarity in ["S", "5"] else (3 if raw_w_rarity in ["B", "3"] else 4)
                    if hasattr(agent.w_engine, "name") and agent.w_engine.name:
                        import database

                        calc_r = database.get_weapon_rarity("zzz", agent.w_engine.name)
                        if calc_r:
                            w_rarity = calc_r
                    w_main_props = getattr(agent.w_engine, "main_properties", None) or []
                    w_sub_props = getattr(agent.w_engine, "properties", None) or []
                    w_main_str = ""
                    w_sub_str = ""
                    if w_main_props:
                        mp0 = w_main_props[0]
                        mn = getattr(mp0, "name", getattr(mp0, "property_name", ""))
                        mv = getattr(mp0, "value", getattr(mp0, "base", ""))
                        if mn and mv:
                            w_main_str = f"{sanitize_stat_name(mn)} {mv}"
                    if w_sub_props:
                        sp0 = w_sub_props[0]
                        sn = getattr(sp0, "name", getattr(sp0, "property_name", ""))
                        sv = getattr(sp0, "value", getattr(sp0, "base", ""))
                        if sn and sv:
                            w_sub_str = f"{sanitize_stat_name(sn)} {sv}"
                    w_info = {
                        "name": agent.w_engine.name,
                        "level": getattr(agent.w_engine, "level", 60),
                        "rank": getattr(agent.w_engine, "refinement", 1),
                        "icon": getattr(agent.w_engine, "icon", ""),
                        "rarity": w_rarity,
                        "passive_name": clean_hoyoverse_desc(getattr(agent.w_engine, "effect_title", "") or ""),
                        "desc": clean_hoyoverse_desc(getattr(agent.w_engine, "effect_description", "") or ""),
                        "main_stat": w_main_str,
                        "sub_stat": w_sub_str,
                    }
                discs_json = []
                if hasattr(agent, "discs") and agent.discs:
                    for disc in agent.discs:
                        pos = getattr(disc, "position", getattr(disc, "pos", "?"))
                        pos_name = f"Disco {pos}"
                        main_props_list = getattr(disc, "main_properties", getattr(disc, "main_stat", []))
                        if not isinstance(main_props_list, list):
                            main_props_list = [main_props_list]
                        main_prop = main_props_list[0] if main_props_list else None
                        main_stat = "Desconhecido"
                        if main_prop:
                            m_name = getattr(
                                getattr(main_prop, "info", main_prop),
                                "name",
                                getattr(main_prop, "property_name", getattr(main_prop, "type", "Atributo")),
                            )
                            m_val = getattr(
                                main_prop,
                                "value",
                                getattr(main_prop, "display_value", getattr(main_prop, "stat_value", "")),
                            )
                            main_stat = sanitize_stat_name(f"{m_name} ({m_val})" if m_val else m_name)

                        sub_props = getattr(
                            disc,
                            "properties",
                            getattr(
                                disc,
                                "sub_stats",
                                getattr(disc, "sub_properties", getattr(disc, "sub_property_list", [])),
                            ),
                        )
                        subs = []
                        if sub_props:
                            for sub in sub_props:
                                s_name = getattr(
                                    getattr(sub, "info", sub),
                                    "name",
                                    getattr(sub, "property_name", getattr(sub, "type", "Atributo")),
                                )
                                s_val = getattr(
                                    sub, "value", getattr(sub, "display_value", getattr(sub, "stat_value", ""))
                                )
                                s_clean = sanitize_stat_name(s_name)
                                subs.append(f"{s_clean}: {s_val}")

                        raw_disc_r = str(getattr(disc, "rarity", "S")).upper()
                        disc_rarity = 5 if raw_disc_r in ["S", "5"] else (3 if raw_disc_r in ["B", "3"] else 4)
                        disc_set_name = ""
                        if hasattr(disc, "set_effect") and disc.set_effect:
                            disc_set_name = clean_relic_name(getattr(disc.set_effect, "name", ""))

                        sub_procs = _extract_procs_safe("zzz", sub_props, rarity=disc_rarity)
                        disc_entry = {
                            "name": clean_relic_name(disc.name),
                            "icon": getattr(disc, "icon", ""),
                            "slot": pos_name,
                            "main": main_stat,
                            "sub": ", ".join(subs) if subs else "Sem substatus",
                            "rarity": disc_rarity,
                            "set_name": disc_set_name,
                        }
                        if sub_procs is not None:
                            disc_entry["sub_procs"] = sub_procs
                        discs_json.append(disc_entry)

                disc_sets = {}
                disc_set_effects_map = {}
                for disc in getattr(agent, "discs", []):
                    if hasattr(disc, "set_effect") and disc.set_effect:
                        d_sname = clean_relic_name(disc.set_effect.name)
                        disc_sets[d_sname] = disc.set_effect.owned_num
                        if d_sname not in disc_set_effects_map:
                            two_d = clean_hoyoverse_desc(getattr(disc.set_effect, "two_piece_description", "") or "")
                            four_d = clean_hoyoverse_desc(getattr(disc.set_effect, "four_piece_description", "") or "")
                            if two_d or four_d:
                                disc_set_effects_map[d_sname] = {"two_pc": two_d, "four_pc": four_d}

                zzz_sets = [
                    f"{cnt}p {s_name}"
                    for s_name, cnt in sorted(disc_sets.items(), key=lambda x: x[1], reverse=True)
                    if cnt >= 2
                ]
                zzz_sets_detail = [
                    {
                        "label": f"{cnt}p {s_name}",
                        "name": s_name,
                        "pieces": cnt,
                        "two_pc": disc_set_effects_map.get(s_name, {}).get("two_pc", ""),
                        "four_pc": disc_set_effects_map.get(s_name, {}).get("four_pc", ""),
                    }
                    for s_name, cnt in sorted(disc_sets.items(), key=lambda x: x[1], reverse=True)
                    if cnt >= 2
                ]
                icon_url = getattr(agent, "square_icon", getattr(agent, "rectangle_icon", getattr(agent, "icon", "")))
                hoyolab_splash = getattr(
                    agent,
                    "portrait",
                    getattr(
                        agent,
                        "draw",
                        getattr(
                            agent,
                            "art_url",
                            getattr(
                                agent,
                                "banner_icon",
                                getattr(agent, "rectangle_icon", getattr(agent, "full_icon", icon_url)),
                            ),
                        ),
                    ),
                )

                check_str = str(icon_url) + " " + str(hoyolab_splash)
                skin_match = re.search(r"(?:role_square_avatar|role_vertical_painting)_(\d+)_(\d{7,})\.png", check_str)
                if skin_match:
                    splash_url = f"https://act-webstatic.hoyoverse.com/game_record/zzzv2/role_vertical_painting/role_vertical_painting_{skin_match.group(1)}_{skin_match.group(2)}.png"
                else:
                    zzz_slug = get_zzz_prydwen_slug(agent.name, char_id=getattr(agent, "id", None))
                    prydwen_splash = (
                        f"https://cdn.prydwen.gg/images/zenless-zone-zero/characters/{zzz_slug}_full.webp"
                        if zzz_slug
                        else ""
                    )
                    splash_url = prydwen_splash if prydwen_splash else hoyolab_splash
                rarity_num = 5 if str(agent.rarity).upper() in ["S", "5"] else 4

                # Extrai Status Finais (Final Stats) diretamente do objeto em lote; consulta fallback apenas se ausente
                zzz_stats = {}
                try:
                    full_agent = agent if getattr(agent, "properties", None) else None
                    if full_agent is None:
                        full_agents = await self.client.get_zzz_agent_info([agent.id], uid=zzz_acc.uid)
                        if not isinstance(full_agents, list):
                            full_agents = [full_agents]
                        full_agent = full_agents[0] if full_agents else None
                    if full_agent:
                        for prop in getattr(full_agent, "properties", []) or []:
                            p_name = getattr(prop, "name", None)
                            p_final = getattr(prop, "final", getattr(prop, "value", ""))
                            if p_name and p_final and str(p_final) not in ("", "0", "0.0%", "0.0"):
                                label = sanitize_stat_name(p_name)
                                zzz_stats[label] = str(p_final)
                except Exception:
                    pass

                skills_json = extract_zzz_agent_skills(agent)
                ranks_json = extract_zzz_agent_ranks(agent)

                char_json_list.append(
                    {
                        "id": str(agent.id),
                        "name": agent.name,
                        "level": agent.level,
                        "rarity": rarity_num,
                        "rank_str": f"M{agent.rank}",
                        "element": getattr(agent.element, "name", str(agent.element)),
                        "icon": icon_url,
                        "gacha_art": splash_url,
                        "weapon": w_info,
                        "sets": zzz_sets,
                        "sets_detail": zzz_sets_detail,
                        "relics": discs_json,
                        "skills": skills_json,
                        "ranks": ranks_json,
                        "mindscapes": ranks_json,
                        "stats": zzz_stats,
                    }
                )
            os.makedirs(os.path.dirname(roster_json_path) or ".", exist_ok=True)
            with open(roster_json_path, "w", encoding="utf-8") as jf:
                json.dump(char_json_list, jf, ensure_ascii=False, indent=2)
        except Exception as json_err:
            print(f"Aviso ao salvar roster_data_zzz.json: {json_err}")

        # Salva dados estruturados de endgame em JSON
        try:
            endgame_json_path = "zzz/endgame_data_zzz.json"
            os.makedirs(os.path.dirname(endgame_json_path) or ".", exist_ok=True)
            with open(endgame_json_path, "w", encoding="utf-8") as ejf:
                json.dump(endgame_modes_data, ejf, ensure_ascii=False, indent=2)
        except Exception as e_err:
            print(f"Aviso ao salvar endgame_data_zzz.json: {e_err}")

        markdown_content = "\n".join(lines)

        os.makedirs(os.path.dirname(filename) or ".", exist_ok=True)
        with open(filename, "w", encoding="utf-8") as f:
            f.write(markdown_content)

        # Salva no SQLite
        try:
            import database

            nickname = getattr(zzz_acc, "nickname", "Proxy") if zzz_acc else "Proxy"
            acc_level = getattr(zzz_acc, "level", 60) if zzz_acc else 60
            act_days = getattr(user_data.stats, "active_days", 0) if (user_data and user_data.stats) else 0
            database.save_game_account(uid, "zzz", nickname, acc_level, act_days)
            database.save_endgame_data(str(uid), "zzz", endgame_modes_data, endgame_text)
            for c in char_json_list:
                char_md = ""
                pattern = rf"(\*\*(?:Agente):\*\*\s*{re.escape(c['name'])}\s*(?:\||$|\r?\n).*?)(?=\n\*\*(?:Agente)|\n## |\Z)"
                match = re.search(pattern, markdown_content, re.DOTALL | re.I)
                if match:
                    char_md = match.group(1).strip()
                # NOTA: O arquivo database.py e a tabela SQLite precisarão ser atualizados para receber a nova coluna char_id
                database.save_character(
                    uid=uid,
                    game_id="zzz",
                    char_id=str(c["id"]),
                    name=c["name"],
                    level=c["level"],
                    rarity=c["rarity"],
                    rank_str=c["rank_str"],
                    element=c["element"],
                    icon=c["icon"],
                    gacha_art=c.get("gacha_art"),
                    weapon_name=c["weapon"].get("name") if c["weapon"] else None,
                    weapon_level=c["weapon"].get("level") if c["weapon"] else None,
                    weapon_rank=c["weapon"].get("rank") if c["weapon"] else None,
                    weapon_icon=c["weapon"].get("icon") if c["weapon"] else None,
                    raw_md=char_md,
                    skills_json=json.dumps(c.get("skills", [])),
                    stats_json=json.dumps(c.get("stats", {})),
                    ranks_json=json.dumps(c.get("ranks", [])),
                    weapon_rarity=c["weapon"].get("rarity") if c["weapon"] else None,
                    sets_json=json.dumps(c.get("sets", [])),
                    ex_ranks_json=json.dumps(c.get("ex_ranks", []), ensure_ascii=False),
                    weapon_info_json=json.dumps(c["weapon"], ensure_ascii=False) if c.get("weapon") else None,
                    sets_detail_json=json.dumps(c.get("sets_detail", []), ensure_ascii=False) if c.get("sets_detail") else None,
                )
                _persist_character_relics(database, uid, c["name"], c["relics"])
            print("[INFO] Roster ZZZ salvo com sucesso no banco de dados SQLite.")
        except Exception as sqlite_err:
            print(f"Aviso ao salvar ZZZ no SQLite: {sqlite_err}")

        return filename


class MultiGameExtractor:
    def __init__(self, cookies: dict):
        self.cookies = cookies

    async def extrair_jogo(self, game: str, output_file: str = None) -> str:
        """
        Extrai os dados do jogo especificado e salva no arquivo.

        Args:
            game (str): 'hsr', 'genshin' ou 'zzz'.
            output_file (str, opcional): Caminho do arquivo de saída.

        Retorna:
            str: Caminho do arquivo de saída gerado.
        """
        game = game.lower()
        if game == "hsr":
            extractor = HSRExtractor(self.cookies)
            return await extractor.extrair_e_salvar(output_file or "hsr/roster_hsr.md")
        elif game == "genshin":
            extractor = GenshinExtractor(self.cookies)
            return await extractor.extrair_e_salvar(output_file or "genshin/roster_genshin.md")
        elif game == "zzz":
            extractor = ZZZExtractor(self.cookies)
            return await extractor.extrair_e_salvar(output_file or "zzz/roster_zzz.md")
        else:
            raise ValueError(f"Jogo não suportado: {game}")


async def redeem_promo_code(cookies: dict, game_id: str, code: str) -> dict:
    """
    Tenta resgatar um código promocional usando o cliente da biblioteca genshin com os cookies do HoYoLAB.
    """
    g = game_id.lower().strip()
    game_enum = genshin.Game.GENSHIN
    if g == "hsr":
        game_enum = genshin.Game.STARRAIL
    elif g == "zzz":
        game_enum = genshin.Game.ZZZ

    client = genshin.Client(cookies=cookies)
    for attempt in range(2):
        try:
            await client.redeem_code(code, game=game_enum)
            return {"code": code, "status": "success", "message": f"Código {code} resgatado com sucesso!"}
        except genshin.RedemptionClaimed:
            return {
                "code": code,
                "status": "claimed",
                "message": f"O código {code} já foi resgatado anteriormente nesta conta.",
            }
        except genshin.RedemptionInvalid:
            return {"code": code, "status": "invalid", "message": f"O código {code} é inválido ou expirou."}
        except genshin.RedemptionCooldown:
            if attempt == 0:
                await asyncio.sleep(5.0)
                continue
            return {
                "code": code,
                "status": "cooldown",
                "message": "A HoYoLAB solicitou aguardar (cooldown). Tente novamente em instantes.",
            }
        except genshin.GenshinException as ge:
            return {"code": code, "status": "error", "message": str(ge)}
        except Exception as e:
            return {"code": code, "status": "error", "message": f"Falha ao resgatar {code}: {str(e)}"}
