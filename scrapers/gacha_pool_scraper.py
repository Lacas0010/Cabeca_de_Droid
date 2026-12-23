"""Pools de 5★ por banner: itens padrão e customizáveis (API oficial) e calendário de destaques (wiki).

A lista oficial identifica os itens por nome em inglês (os IDs vêm negativos); aqui cada nome é
resolvido para o ID do catálogo, e só IDs são persistidos.
"""

from __future__ import annotations

import logging
import re
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, Dict, Iterable, List, Optional, Set, Tuple

logger = logging.getLogger(__name__)

FetchJson = Callable[..., Optional[Any]]

_OFFICIAL_BASE = "https://operation-webstatic.hoyoverse.com/gacha_info"
# (caminho da API, código do banner permanente, códigos dos banners com pool customizável)
_OFFICIAL_SOURCES: Dict[str, Tuple[str, str, Set[str]]] = {
    "genshin": ("hk4e/os_usa", "200", set()),
    "hsr": ("hkrpg/prod_official_usa", "1", {"11", "12"}),
    "zzz": ("nap/prod_gf_us", "1001", {"2001", "3001"}),
}
_STANDARD_FIELDS = ("r5_prob_list", "items_avatar_star_5", "items_light_cone_star_5")
_CUSTOM_FIELDS = ("items_replace_avatar_star_5", "items_replace_light_cone_star_5", "s_group_customize_items")

# (wiki, categoria da wiki, categoria do app, campo com os 5★ em destaque)
_WIKI_SOURCES: Dict[str, Tuple[str, List[Tuple[str, str, str]]]] = {
    "genshin": (
        "genshin-impact",
        [
            ("Character Event Wishes", "character", "character_5_F"),
            ("Weapon Event Wishes", "weapon", "weapon_5_F"),
        ],
    ),
    "hsr": (
        "honkai-star-rail",
        [
            ("Character Event Warps", "character", "character_5_F"),
            ("Light Cone Event Warps", "weapon", "lightcone_5_F"),
            ("Character Collaboration Warps", "collab_character", "character_5_F"),
            ("Light Cone Collaboration Warps", "collab_weapon", "lightcone_5_F"),
        ],
    ),
    "zzz": (
        "zenless-zone-zero",
        [
            ("Exclusive Channel Signal Searches", "character", "agent_S_F"),
            ("W-Engine Channel Signal Searches", "weapon", "w-engine_S_F"),
        ],
    ),
}
_MAX_WIKI_PAGES = 20


class _NameResolver:
    """Nome em inglês -> item_id do catálogo, separado por tipo (há homônimos, como agente e Bangboo)."""

    def __init__(self, items: Dict[str, Dict[str, Any]], normalize: Callable[[str], str]) -> None:
        self._normalize = normalize
        self._exact: Dict[Tuple[str, str], str] = {}
        self._tokens: Dict[str, List[Tuple[Set[str], str]]] = {"character": [], "weapon": []}
        for entry in items.values():
            item_id = str(entry.get("item_id") or "").strip()
            kind = str(entry.get("item_type") or "")
            if not item_id or kind not in self._tokens or int(entry.get("rarity") or 0) != 5:
                continue
            for name in (entry.get("name_en"), entry.get("name_pt")):
                key = normalize(str(name or ""))
                if key:
                    self._exact.setdefault((kind, key), item_id)
            self._tokens[kind].append((set(normalize(str(entry.get("name_en") or "")).split()), item_id))

    def resolve(self, name: str, kind: str) -> str:
        """ID do item; aceita o nome completo da wiki ("Caesar King") para o curto do jogo ("Caesar")."""
        key = self._normalize(name)
        if (kind, key) in self._exact:
            return self._exact[(kind, key)]
        words = set(key.split())
        matches = sorted(((len(t), i) for t, i in self._tokens[kind] if t and t <= words), reverse=True)
        if not matches or (len(matches) > 1 and matches[0][0] == matches[1][0] and matches[0][1] != matches[1][1]):
            return ""
        return matches[0][1]


def _kind_of(category: str) -> str:
    return "weapon" if "weapon" in category else "character"


def _official_entry_names(detail: Dict[str, Any], fields: Iterable[str]) -> List[Tuple[str, str]]:
    """(nome, tipo) dos itens das listas pedidas de um banner oficial."""
    found: List[Tuple[str, str]] = []
    for field in fields:
        for item in detail.get(field) or []:
            if not isinstance(item, dict) or not item.get("item_name"):
                continue
            raw_type = str(item.get("item_type") or field).lower()
            is_weapon = any(k in raw_type for k in ("weapon", "light", "engine"))
            found.append((str(item["item_name"]), "weapon" if is_weapon else "character"))
    return found


def _fetch_official_pools(game_id: str, fetch: FetchJson, resolver: _NameResolver) -> Tuple[Set[str], Set[str]]:
    """IDs dos 5★ do pool permanente e do pool customizável pela lista oficial de banners."""
    path, standard_code, custom_codes = _OFFICIAL_SOURCES[game_id]
    listing = fetch([f"{_OFFICIAL_BASE}/{path}/gacha/list.json"])
    banners = ((listing or {}).get("data") or {}).get("list") if isinstance(listing, dict) else None
    standard: Set[str] = set()
    custom: Set[str] = set()
    pending = {standard_code} | custom_codes
    for banner in banners or []:
        code = str(banner.get("gacha_type") or "")
        if code not in pending or not banner.get("gacha_id"):
            continue
        payload = fetch([f"{_OFFICIAL_BASE}/{path}/{banner['gacha_id']}/en-us.json"])
        if not isinstance(payload, dict):
            continue
        detail = payload.get("data") if isinstance(payload.get("data"), dict) else payload
        pending.discard(code)
        if code == standard_code:
            standard |= {resolver.resolve(n, k) for n, k in _official_entry_names(detail, _STANDARD_FIELDS)}
        else:
            # O grupo customizável não informa o tipo do item: vale o tipo do banner
            kind = "weapon" if code in ("12", "3001") else "character"
            custom |= {resolver.resolve(n, kind) for n, _ in _official_entry_names(detail, _CUSTOM_FIELDS)}
    return standard - {""}, custom - standard - {""}


def _wiki_field(text: str, field: str) -> str:
    match = re.search(rf"^\|\s*{re.escape(field)}\s*=[ \t]*([^\n]*)$", text, re.MULTILINE)
    return match.group(1).strip() if match else ""


def parse_wiki_banner(text: str, field: str) -> Optional[Dict[str, Any]]:
    """Extrai início, fim e nomes em destaque da página de um banner; None se faltar início ou destaque."""
    clean = re.sub(r"<!--.*?-->", "", text or "", flags=re.DOTALL)
    names = [n.strip() for n in _wiki_field(clean, field).split(";") if n.strip()]
    start = _wiki_field(clean, "time_start").replace("/", "-")
    if not names or not re.match(r"\d{4}-\d{2}-\d{2}", start):
        return None
    end = _wiki_field(clean, "time_end").replace("/", "-")
    return {
        "start": start,
        "end": end if re.match(r"\d{4}-\d{2}-\d{2}", end) else None,
        "global_start": bool(_wiki_field(clean, "time_start_offset")),
        "names": names,
    }


def _fetch_wiki_category(wiki: str, wiki_category: str, fetch: FetchJson) -> Dict[str, str]:
    """Texto das páginas "Banner/AAAA-MM-DD" da categoria, seguindo a paginação da API."""
    params: Dict[str, Any] = {
        "action": "query",
        "format": "json",
        "generator": "categorymembers",
        "gcmtitle": f"Category:{wiki_category}",
        "gcmlimit": 50,
        "prop": "revisions",
        "rvprop": "content",
        "rvslots": "main",
    }
    pages: Dict[str, str] = {}
    cursor: Dict[str, Any] = {}
    for _ in range(_MAX_WIKI_PAGES):
        data = fetch([f"https://{wiki}.fandom.com/api.php?{urllib.parse.urlencode({**params, **cursor})}"], browser=False)
        if not isinstance(data, dict):
            break
        for page in ((data.get("query") or {}).get("pages") or {}).values():
            title = str(page.get("title") or "")
            revisions = page.get("revisions") or []
            if "/" in title and revisions:
                pages[title] = str(((revisions[0].get("slots") or {}).get("main") or {}).get("*") or "")
        cursor = data.get("continue") or {}
        if not cursor:
            break
    return pages


def _fetch_featured_banners(game_id: str, fetch: FetchJson, resolver: _NameResolver) -> Dict[str, Dict[str, Any]]:
    wiki, sources = _WIKI_SOURCES[game_id]
    with ThreadPoolExecutor(max_workers=len(sources)) as pool:
        texts = list(pool.map(lambda s: _fetch_wiki_category(wiki, s[0], fetch), sources))
    banners: Dict[str, Dict[str, Any]] = {}
    unresolved: Set[str] = set()
    for (_, category, field), pages in zip(sources, texts):
        for title, text in pages.items():
            parsed = parse_wiki_banner(text, field)
            if not parsed:
                continue
            names = parsed.pop("names")
            ids = {name: resolver.resolve(name, _kind_of(category)) for name in names}
            unresolved |= {name for name, item_id in ids.items() if not item_id}
            banners[title] = {"category": category, **parsed, "item_ids": sorted({i for i in ids.values() if i})}
    if unresolved:
        logger.info("[GACHA-POOL] %s: sem ID no catálogo: %s", game_id, ", ".join(sorted(unresolved)))
    return {title: b for title, b in banners.items() if b["item_ids"]}


def apply_gacha_pools(
    game_id: str,
    items: Dict[str, Dict[str, Any]],
    existing: Dict[str, Any],
    fetch: FetchJson,
    normalize: Callable[[str], str],
) -> Dict[str, Any]:
    """Marca `is_standard` nos itens e devolve os campos de pool do catálogo.

    Fonte fora do ar ou resposta vazia mantém o que já estava salvo.
    """
    resolver = _NameResolver(items, normalize)
    try:
        standard, custom = _fetch_official_pools(game_id, fetch, resolver)
    except Exception as exc:
        logger.warning("[GACHA-POOL] Pool oficial de %s indisponível: %s", game_id, exc)
        standard, custom = set(), set()
    try:
        featured = _fetch_featured_banners(game_id, fetch, resolver)
    except Exception as exc:
        logger.warning("[GACHA-POOL] Calendário de destaques de %s indisponível: %s", game_id, exc)
        featured = {}

    standard = standard or {str(i) for i in existing.get("standard_item_ids") or []}
    # O pool customizável muda entre versões; quem já fez parte continua podendo ter sido derrota
    custom |= {str(i) for i in existing.get("custom_pool_ids") or []}
    if standard:
        for entry in items.values():
            is_pullable = entry.get("item_type") in ("character", "weapon")
            entry["is_standard"] = is_pullable and str(entry.get("item_id") or "") in standard
    return {
        "standard_item_ids": sorted(standard),
        "custom_pool_ids": sorted(custom - standard),
        "featured_banners": dict(sorted({**(existing.get("featured_banners") or {}), **featured}.items())),
    }
