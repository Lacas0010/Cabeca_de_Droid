"""Custos e materiais de evolução por ID oficial, gravados em `static_data/progression_{jogo}.json`.

Fontes: Yatta (Genshin e HSR), Nanoka (ZZZ) e as tabelas do cliente publicadas pelo Dimbreath.
O drop médio por corrida não existe em fonte oficial: vem de calculadoras da comunidade e fica marcado como estimativa.
"""

import json
import logging
import os
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

from curl_cffi import requests

from core.atomic_io import atomic_write_json
from core.config import get_resource_path
from core.paths import get_data_path

logger = logging.getLogger(__name__)

SCHEMA_VERSION = 1
GAMES = ("genshin", "hsr", "zzz")
_REFRESH_SECONDS = 86400
_WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")

_GI = "https://gi.yatta.moe/api/v2"
_SR = "https://sr.yatta.moe/api/v2"
_ZZZ = "https://static.nanoka.cc"
_GI_TABLES = "https://gitlab.com/Dimbreath/AnimeGameData2/-/raw/main/ExcelBinOutput"
_GI_TABLES_MIRROR = "https://raw.githubusercontent.com/theBowja/GenshinData-1/master/ExcelBinOutput"
_SR_TABLES = "https://gitlab.com/Dimbreath/turnbasedgamedata/-/raw/main/ExcelOutput"
_ZZZ_TABLES = "https://git.mero.moe/dimbreath/ZenlessData/raw/branch/master"
_GI_ICON = "https://enka.network/ui/{}.png"
_SR_ICON = "https://raw.githubusercontent.com/Mar-7th/StarRailRes/master/icon/item/{}.png"
_ZZZ_ICON = "https://static.nanoka.cc/assets/zzz/{}.webp"

# Regras fixas do jogo: ID da moeda, moeda cobrada por ponto de EXP e energia de uma corrida
_RULES: Dict[str, Dict[str, Any]] = {
    "genshin": {
        "coin": "202",
        "coin_per_exp": {"character": 0.2, "weapon": 0.1},
        "run_cost": {"talent": 20, "weapon": 20, "boss": 40, "exp": 20, "coin": 20},
        "exp_items": {"character": (104001, 104002, 104003), "weapon": (104011, 104012, 104013)},
        "crown": "104319",
    },
    "hsr": {
        "coin": "2",
        "coin_per_exp": {"character": 0.1, "weapon": 0.5},
        "run_cost": {"talent": 10, "boss": 30, "exp": 10, "coin": 10},
        "crown": "241",
    },
    "zzz": {
        "coin": "10",
        "coin_per_exp": {"character": 0, "weapon": 0},
        "run_cost": {"talent": 20, "weapon": 20, "seal": 20, "boss": 40, "exp": 20, "coin": 20},
        "exp_items": {"character": (300001, 300002, 300003), "weapon": (301001, 301002, 301003)},
        "crown": "100941",
    },
}

# Energia por unidade lida das calculadoras: (página, {campo: (regex do valor, transformação)})
_ENERGY_PAGES: Dict[str, List[Tuple[str, Dict[str, Tuple[str, Callable[[float], float]]]]]] = {
    "genshin": [
        (
            "https://west-games.com/genshin-resource-calculator/",
            {
                "boss": (r'id="wgGrBossYield\d+"[^>]*value="([\d.]+)"', lambda y: 40 / y),
                # Rendimento em livros roxos equivalentes: 3 azuis ou 9 verdes viram 1 roxo
                "top": (r'id="wgGrDomainYield\d+"[^>]*value="([\d.]+)"', lambda y: 20 / y),
                "exp": (r"expGap / (\d+) \* 20", lambda y: 20 / y),
                "coin": (r"moraGap / (\d+) \* 20", lambda y: 20 / y),
            },
        )
    ],
    "hsr": [
        (
            "https://west-games.com/honkai-star-rail-resource-calculator/",
            {
                "boss": (r'id="wgHsrShadowYield\d+"[^>]*value="([\d.]+)"', lambda y: 30 / y),
                "piece": (r'id="wgHsrCalyxYield\d+"[^>]*value="([\d.]+)"', lambda y: 10 / y),
                "exp": (r"expPower = guideGap \* ([\d.]+)", lambda p: p / 20000),
            },
        ),
        (
            "https://game8.co/games/Honkai-Star-Rail/archives/409295",
            {"coin": (r"(?i)up to (?:<[^>]+>)*([\d,]+)(?:<[^>]+>)* credits", lambda y: 10 / y)},
        ),
    ],
    "zzz": [
        (
            "https://west-games.com/zzz-resource-calculator/",
            {
                "boss": (r"hddBattery = hddMiss \* ([\d.]+)", lambda p: p),
                "talent_score": (r"skillBattery = chipScoreMiss \* ([\d.]+)", lambda p: p),
                "weapon_score": (r"engineBattery = compScoreMiss \* ([\d.]+)", lambda p: p),
                "seal1": (r"sealBasicMiss \* ([\d.]+)", lambda p: p),
                "seal2": (r"sealAdvMiss \* ([\d.]+)", lambda p: p),
                "seal3": (r"sealSpecMiss \* ([\d.]+)", lambda p: p),
                "exp": (r"expBattery = logMiss \* ([\d.]+)", lambda p: p / 3000),
                "coin": (r"dennyBattery = dennyMiss / ([\d.]+)", lambda y: 1 / y),
            },
        )
    ],
}
# Faixa aceita para cada custo; fora dela a página mudou e o valor anterior é mantido
_ENERGY_BOUNDS = {"exp": (1e-5, 1e-2), "coin": (1e-5, 1e-2)}
_ENERGY_BOUNDS_DEFAULT = (0.5, 60)


class IncompleteSourceError(RuntimeError):
    """Uma tabela base veio vazia ou incompleta; o arquivo salvo não pode ser trocado."""


def _path(game_id: str) -> str:
    return get_data_path(os.path.join("static_data", f"progression_{game_id}.json"))


def load_saved_progression(game_id: str) -> Dict[str, Any]:
    name = os.path.join("static_data", f"progression_{game_id}.json")
    for path in (_path(game_id), get_resource_path(name)):
        try:
            with open(path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, json.JSONDecodeError):
            continue
        if data.get("schema") == SCHEMA_VERSION:
            return data
    return {}


def _get(urls: Iterable[str], timeout: int = 25) -> Optional[Any]:
    """Primeira resposta 200 da lista. Devolve a resposta para o chamador escolher JSON ou texto."""
    for url in urls:
        for _attempt in range(2):
            try:
                resp = requests.get(url, impersonate="chrome", timeout=timeout)
            except Exception as exc:  # rede externa: tenta de novo e depois o espelho
                logger.debug("[PROGRESSO] %s: %s", url, exc)
                continue
            if resp.status_code == 200:
                return resp
            if resp.status_code == 404:
                break
    return None


def _json(*urls: str, timeout: int = 25) -> Any:
    resp = _get(urls, timeout)
    if resp is None:
        return None
    try:
        return resp.json()
    except ValueError:
        return None


def _required(label: str, value: Any) -> Any:
    if not value:
        raise IncompleteSourceError(f"{label} veio vazio")
    return value


def _data(url: str) -> Dict[str, Any]:
    return (_json(url) or {}).get("data") or {}


def _exp_steps(rows: Dict[int, int], max_level: int, label: str) -> List[int]:
    """EXP de cada nível para o próximo; posição 0 é do nível 1 para o 2."""
    steps = [int(rows.get(level) or 0) for level in range(1, max_level)]
    if not all(steps):
        raise IncompleteSourceError(f"{label}: níveis sem EXP")
    return steps


def _exp_value(description: str) -> int:
    """Lê quanto de EXP o item concede do texto oficial ('Concede 20000 de EXP', '+3.000 EXP')."""
    found = re.search(r"(\d[\d.]*)\s*(?:de\s+)?EXP", re.sub(r"<[^>]+>", "", str(description or "")))
    return int(found.group(1).replace(".", "")) if found else 0


class _Builder:
    """Acumula itens e moldes de custo; personagens da mesma raridade dividem o mesmo molde."""

    def __init__(self, game_id: str, saved: Dict[str, Any], catalog: Dict[str, Dict[str, Any]]):
        self.game_id = game_id
        self.coin = _RULES[game_id]["coin"]
        self.catalog = catalog
        self.items: Dict[str, Dict[str, Any]] = dict(saved.get("items") or {})
        self.templates: Dict[str, Any] = dict(saved.get("templates") or {})
        self._by_body = {json.dumps(body, sort_keys=True): key for key, body in self.templates.items()}

    def _template(self, prefix: str, body: Any) -> str:
        frozen = json.dumps(body, sort_keys=True)
        if frozen not in self._by_body:
            used = [int(k.split("-")[1]) for k in self.templates if k.startswith(f"{prefix}-")]
            key = f"{prefix}-{max(used, default=0) + 1}"
            self.templates[key] = body
            self._by_body[frozen] = key
        return self._by_body[frozen]

    def split(self, cost: Dict[str, Any], tokens: Dict[str, str], coin: Any = 0) -> Dict[str, Any]:
        """Troca IDs por papel+raridade ('talent4') e guarda em `tokens` qual ID ocupa cada papel."""
        mats: Dict[str, int] = {}
        total_coin = int(coin or 0)
        for item_id, amount in sorted((cost or {}).items(), key=lambda kv: int(kv[0])):
            item_id = str(item_id)
            if item_id == self.coin:
                total_coin += int(amount)
                continue
            info = self.catalog.get(item_id)
            if not info:
                raise KeyError(f"item {item_id} fora do catálogo")
            self.items[item_id] = info
            token = f"{info['role']}{info['rarity']}"
            while tokens.get(token, item_id) != item_id:
                token += "b"
            tokens[token] = item_id
            mats[token] = mats.get(token, 0) + int(amount)
        return {"coin": total_coin, "mats": mats}

    def ascension(self, phases: List[Tuple[int, Dict[str, Any], Any]], tokens: Dict[str, str]) -> str:
        body = [{"cap": int(cap), **self.split(cost, tokens, coin)} for cap, cost, coin in phases if cost or coin]
        return self._template("asc", body)

    def skill(self, levels: Dict[int, Tuple[Dict[str, Any], Any]], tokens: Dict[str, str]) -> str:
        body = {
            str(level): self.split(cost, tokens, coin)
            for level, (cost, coin) in sorted(levels.items())
            if cost or coin
        }
        return self._template("skill", body) if body else ""


def _collect(ids: Iterable[str], fetch: Callable[[str], Any], build: Callable[[str, Any], Dict[str, Any]]) -> Dict[str, Any]:
    """Baixa em paralelo e monta em série, na ordem dos IDs, para os moldes saírem sempre iguais."""
    ids = list(ids)
    out: Dict[str, Any] = {}
    with ThreadPoolExecutor(max_workers=8) as pool:
        for item_id, payload in zip(ids, pool.map(fetch, ids)):
            if not payload:
                logger.warning("[PROGRESSO] %s sem resposta; fica fora até o próximo sync.", item_id)
                continue
            try:
                entry = build(item_id, payload)
                if entry["mats"]:  # manequins e registros de teste não têm custo
                    out[item_id] = entry
            except (KeyError, TypeError, ValueError, AttributeError) as exc:
                logger.warning("[PROGRESSO] %s ignorado: %s", item_id, exc)
    return out


def _pending(saved: Dict[str, Any], ids: Iterable[str]) -> List[str]:
    return sorted((i for i in ids if not (saved.get(i) or {}).get("mats")), key=str)


# ----------------------------------------------------------------- Genshin
def _gi_role(item_id: str, info: Dict[str, Any]) -> str:
    kind, rarity = str(info.get("type") or ""), int(info.get("rank") or 0)
    if item_id == _RULES["genshin"]["crown"]:
        return "crown"
    if kind == "characterLevelUpMaterial":
        return "weekly" if rarity >= 5 else "boss"
    if kind.startswith("localSpecialty"):
        return "specialty"
    return {
        "characterTalentMaterial": "talent",
        "characterAscensionMaterial": "gem",
        "weaponAscensionMaterial": "weapon",
        "characterandWeaponEnhancementMaterial": "enemy",
    }.get(kind, "other")


def _fetch_genshin(saved: Dict[str, Any]) -> Dict[str, Any]:
    materials = _required("materiais", _data(f"{_GI}/pt/material").get("items"))
    names_en = _data(f"{_GI}/en/material").get("items") or {}
    catalog = {
        str(item_id): {
            "name": info.get("name") or "",
            "name_en": (names_en.get(item_id) or {}).get("name") or info.get("route") or "",
            "rarity": int(info.get("rank") or 0),
            "icon": _GI_ICON.format(info.get("icon")),
            "role": _gi_role(str(item_id), info),
        }
        for item_id, info in materials.items()
    }
    builder = _Builder("genshin", saved, catalog)

    def build_character(_cid: str, data: Dict[str, Any]) -> Dict[str, Any]:
        tokens: Dict[str, str] = {}
        phases = data["upgrade"]["promote"]
        ascension = builder.ascension(
            [(phases[i - 1]["unlockMaxLevel"], p.get("costItems"), p.get("coinCost")) for i, p in enumerate(phases) if i],
            tokens,
        )
        skills, by_name = [], {}
        for talent in data["talent"].values():
            levels = {
                int(level): (row.get("costItems"), row.get("coinCost"))
                for level, row in (talent.get("promote") or {}).items()
                if row.get("costItems")
            }
            key = builder.skill(levels, tokens)
            if key:
                by_name[talent["name"]] = len(skills)
                skills.append({"name": talent["name"], "cost": key, "max": max(levels)})
        bonus: Dict[str, Dict[str, int]] = {}
        for rank, star in enumerate((data.get("constellation") or {}).values(), start=1):
            extra = ((star.get("extraData") or {}).get("addTalentExtraLevel") or {}).get("extraLevel")
            text = str(star.get("description") or "")
            target = next((idx for name, idx in by_name.items() if name in text), None)
            if extra and target is not None:
                bonus[str(rank)] = {str(target): int(extra)}
        return {
            "name": data["name"],
            "rarity": int(data["rank"]) % 100,
            "ascension": ascension,
            "skills": skills,
            "bonus": bonus,
            "mats": tokens,
        }

    def build_weapon(_wid: str, data: Dict[str, Any]) -> Dict[str, Any]:
        tokens: Dict[str, str] = {}
        phases = data["upgrade"]["promote"]
        ascension = builder.ascension(
            [(phases[i - 1]["unlockMaxLevel"], p.get("costItems"), p.get("coinCost")) for i, p in enumerate(phases) if i],
            tokens,
        )
        return {"name": data["name"], "rarity": int(data["rank"]), "ascension": ascension, "mats": tokens}

    avatars = _required("personagens", _data(f"{_GI}/pt/avatar").get("items"))
    weapons = _required("armas", _data(f"{_GI}/pt/weapon").get("items"))
    weapon_ids = [i for i, w in weapons.items() if not w.get("isWeaponSkin")]
    characters, arms = dict(saved.get("characters") or {}), dict(saved.get("weapons") or {})
    characters.update(
        _collect(_pending(characters, avatars), lambda i: _data(f"{_GI}/pt/avatar/{i}"), build_character)
    )
    arms.update(_collect(_pending(arms, weapon_ids), lambda i: _data(f"{_GI}/pt/weapon/{i}"), build_weapon))

    levels = _required("EXP de personagem", _json(*(f"{b}/AvatarLevelExcelConfigData.json" for b in (_GI_TABLES, _GI_TABLES_MIRROR))))
    weapon_levels = _json(*(f"{b}/WeaponLevelExcelConfigData.json" for b in (_GI_TABLES, _GI_TABLES_MIRROR))) or []
    max_level = max(int(p["unlockMaxLevel"]) for p in _data(f"{_GI}/pt/avatar/{next(iter(avatars))}")["upgrade"]["promote"])
    exp: Dict[str, Any] = {
        "character": _exp_steps({int(r["level"]): int(r["exp"]) for r in levels}, max_level, "personagem"),
        "weapon": {},
    }
    for rarity in range(1, 6):
        rows = {int(r["level"]): int(r["requiredExps"][rarity - 1] or 0) for r in weapon_levels}
        try:
            exp["weapon"][str(rarity)] = _exp_steps(rows, max_level if rarity > 2 else 70, f"arma {rarity}★")
        except IncompleteSourceError as exc:
            logger.warning("[PROGRESSO] %s", exc)

    def exp_item(item_id: int) -> List[int]:
        return [item_id, _exp_value(_data(f"{_GI}/pt/material/{item_id}").get("description"))]

    exp_items = {kind: [exp_item(i) for i in ids] for kind, ids in _RULES["genshin"]["exp_items"].items()}
    domains, days = _genshin_domains(catalog, characters)
    return {
        "max_level": max_level,
        "exp": exp,
        "exp_items": exp_items,
        "catalog": catalog,
        "builder": builder,
        "characters": characters,
        "weapons": arms,
        "domains": domains or saved.get("domains") or [],
        "days": days or saved.get("days") or {},
        "sources": [_GI, _GI_TABLES],
    }


def _genshin_domains(catalog: Dict[str, Any], characters: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], Dict[str, List[int]]]:
    """Agenda semanal dos domínios de talento e arma, por ID do material."""
    schedule = _data(f"{_GI}/pt/dailyDungeon")
    found: Dict[Tuple[str, Tuple[str, ...]], Dict[str, Any]] = {}
    days: Dict[str, List[int]] = {}
    for weekday, name in enumerate(_WEEKDAYS):
        for dungeon in (schedule.get(name) or {}).values():
            rewards = [str(i) for i in dungeon.get("reward") or []]
            items = tuple(i for i in rewards if (catalog.get(i) or {}).get("role") in ("talent", "weapon"))
            if not items:
                continue
            row = found.setdefault(
                (dungeon["name"], items),
                {"name": dungeon["name"], "kind": catalog[items[0]]["role"], "items": sorted(items), "days": []},
            )
            row["days"].append(weekday)
            for item_id in items:
                days.setdefault(item_id, []).append(weekday)
    return sorted(found.values(), key=lambda d: (d["kind"], d["items"])), {i: sorted(set(d)) for i, d in sorted(days.items())}


# --------------------------------------------------------------------- HSR
def _sr_role(item_id: str, info: Dict[str, Any]) -> str:
    if item_id == _RULES["hsr"]["crown"]:
        return "crown"
    tags = set(info.get("tags") or [])
    for tag, role in (
        ("WeeklyMonsterDrop", "weekly"),
        ("TracePath", "talent"),
        ("AvatarRank", "boss"),
        ("CommonMonsterDrop", "enemy"),
    ):
        if tag in tags:
            return role
    return "other"


def _fetch_hsr(saved: Dict[str, Any]) -> Dict[str, Any]:
    items = _required("itens", _data(f"{_SR}/pt/item").get("items"))
    names_en = _data(f"{_SR}/en/item").get("items") or {}
    catalog = {
        str(item_id): {
            "name": info.get("name") or "",
            "name_en": (names_en.get(item_id) or {}).get("name") or "",
            "rarity": int(info.get("rank") or 0),
            "icon": _SR_ICON.format(item_id),
            "role": _sr_role(str(item_id), info),
        }
        for item_id, info in items.items()
    }
    builder = _Builder("hsr", saved, catalog)

    def phases(data: Dict[str, Any]) -> List[Tuple[int, Any, Any]]:
        return [(p["maxLevel"], p.get("costItems"), 0) for p in data["upgrade"]]

    def build_character(_cid: str, data: Dict[str, Any]) -> Dict[str, Any]:
        tokens: Dict[str, str] = {}
        traces = data["traces"]
        servant = traces.get("servantSkills") or {}
        groups = [
            traces.get("mainSkills") or {},
            servant.get("skills") or {},
            servant.get("talents") or {},
            traces.get("subSkills") or {},
        ]
        skills, owner = [], {}
        for group in groups:
            for point in group.values():
                levels = {
                    int(level): (row.get("costItems"), 0)
                    for level, row in (point.get("promote") or {}).items()
                    if row and row.get("costItems")
                }
                # Traço de nível único custa ao desbloquear; a perícia começa no nível 1 de graça
                key = builder.skill(levels, tokens)
                listed = list((point.get("skillList") or {}).items())
                # O ponto da Euforia traz nome genérico; o da perícia é o que aparece na ficha
                name = (listed[0][1].get("name") if listed else "") or point.get("name") or ""
                for skill_id, _row in listed:
                    owner[str(skill_id)] = len(skills)
                if key:
                    skills.append(
                        {"name": re.sub(r"<[^>]+>", "", name), "cost": key, "max": int(point.get("maxLevel") or 1)}
                    )
        bonus: Dict[str, Dict[str, int]] = {}
        for star in (data.get("eidolons") or {}).values():
            for skill_id, extra in (star.get("skillAddLevelList") or {}).items():
                if str(skill_id) in owner:
                    bonus.setdefault(str(star["rank"]), {})[str(owner[str(skill_id)])] = int(extra)
        return {
            "name": re.sub(r"\{M#([^}]*)\}\{F#[^}]*\}", r"\1", data["name"]),
            "rarity": int(data["rank"]),
            "ascension": builder.ascension(phases(data), tokens),
            "skills": skills,
            "bonus": bonus,
            "mats": tokens,
        }

    def build_weapon(_wid: str, data: Dict[str, Any]) -> Dict[str, Any]:
        tokens: Dict[str, str] = {}
        return {
            "name": data["name"],
            "rarity": int(data["rank"]),
            "ascension": builder.ascension(phases(data), tokens),
            "mats": tokens,
        }

    avatars = _required("personagens", _data(f"{_SR}/pt/avatar").get("items"))
    cones = _required("cones", _data(f"{_SR}/pt/equipment").get("items"))
    characters, arms = dict(saved.get("characters") or {}), dict(saved.get("weapons") or {})
    characters.update(
        _collect(_pending(characters, avatars), lambda i: _data(f"{_SR}/pt/avatar/{i}"), build_character)
    )
    arms.update(_collect(_pending(arms, cones), lambda i: _data(f"{_SR}/pt/equipment/{i}"), build_weapon))

    max_level = max(int(p["maxLevel"]) for p in _data(f"{_SR}/pt/avatar/{next(iter(avatars))}")["upgrade"])
    char_exp = _required("EXP de personagem", _json(f"{_SR_TABLES}/ExpType.json"))
    cone_exp = _json(f"{_SR_TABLES}/EquipmentExpType.json") or []
    exp: Dict[str, Any] = {
        "character": _exp_steps(
            {int(r["Level"]): int(r.get("Exp") or 0) for r in char_exp if r.get("TypeID") == 1}, max_level, "personagem"
        ),
        "weapon": {},
    }
    for rarity in (3, 4, 5):
        # EquipmentExpType numera o tipo pela raridade: 1 = 3★, 2 = 4★, 3 = 5★
        rows = {int(r["Level"]): int(r.get("Exp") or 0) for r in cone_exp if r.get("ExpType") == rarity - 2}
        try:
            exp["weapon"][str(rarity)] = _exp_steps(rows, max_level, f"cone {rarity}★")
        except IncompleteSourceError as exc:
            logger.warning("[PROGRESSO] %s", exc)
    exp_items = {
        "character": [[int(r["ItemID"]), int(r["Exp"])] for r in _json(f"{_SR_TABLES}/AvatarExpItemConfig.json") or []],
        "weapon": [
            [int(r["ItemID"]), int(r["ExpProvide"])] for r in _json(f"{_SR_TABLES}/EquipmentExpItemConfig.json") or []
        ],
    }
    return {
        "max_level": max_level,
        "exp": exp,
        "exp_items": exp_items,
        "catalog": catalog,
        "builder": builder,
        "characters": characters,
        "weapons": arms,
        "sources": [_SR, _SR_TABLES],
    }


# --------------------------------------------------------------------- ZZZ
def _zzz_names_pt(needed: Iterable[str], known: Dict[str, str]) -> Tuple[Dict[str, str], Dict[str, str]]:
    """Nome PT-BR e descrição por ID. O TextMap tem 50 MB: só é baixado quando falta nome."""
    missing = {str(i) for i in needed if not known.get(str(i))}
    if not missing:
        return dict(known), {}
    table = _json(f"{_ZZZ_TABLES}/FileCfg/ItemTemplateTb.json", timeout=90) or {}
    text = _json(f"{_ZZZ_TABLES}/TextMap/TextMap_PTTemplateTb.json", timeout=240) or {}
    names, texts = dict(known), {}
    for row in next(iter(table.values()), []) if isinstance(table, dict) else []:
        values = list(row.values())
        item_id = str(values[0]) if values else ""
        if item_id not in missing:
            continue
        strings = [v for v in values if isinstance(v, str)]
        name_key = next((v for v in strings if v.endswith(("_name", "_Name"))), next(iter(strings), ""))
        desc_key = next((v for v in strings if v.endswith(("_des", "_desc", "_Desc"))), "")
        if text.get(name_key):
            names[item_id] = str(text[name_key]).strip()
            texts[item_id] = str(text.get(desc_key) or "")
    return names, texts


def _fetch_zzz(saved: Dict[str, Any]) -> Dict[str, Any]:
    manifest = _required("versão", (_json(f"{_ZZZ}/manifest.json") or {}).get("zzz"))
    base = f"{_ZZZ}/zzz/{manifest.get('live') or manifest['latest']}"
    raw_items = _required("itens", _json(f"{base}/en/item.json"))
    avatars = _required("agentes", _json(f"{base}/character.json"))
    engines = _required("motores", _json(f"{base}/weapon.json"))
    rules = _RULES["zzz"]
    characters, arms = dict(saved.get("characters") or {}), dict(saved.get("weapons") or {})

    roles: Dict[str, str] = {}
    payloads: Dict[str, Any] = {}

    def fetch_all(kind: str, ids: List[str]) -> None:
        with ThreadPoolExecutor(max_workers=8) as pool:
            for item_id, payload in zip(ids, pool.map(lambda i: _json(f"{base}/en/{kind}/{i}.json"), ids)):
                payloads[f"{kind}:{item_id}"] = payload

    fetch_all("character", _pending(characters, avatars))
    fetch_all("weapon", _pending(arms, engines))

    def engine_phases(data: Dict[str, Any]) -> List[Dict[str, int]]:
        # "10:12000,101014:4|10:28000,101024:12|..." — uma fase a cada 10 níveis
        return [
            {pair.split(":")[0]: int(pair.split(":")[1]) for pair in phase.split(",") if ":" in pair}
            for phase in str(data.get("materials") or "").split("|")
            if phase
        ]

    for key, payload in payloads.items():
        if not payload:
            continue
        if key.startswith("character:"):
            groups = [("seal", [p.get("materials") for p in payload["level"].values()])]
            groups.append(("talent", [m for s in payload["skill"].values() for m in (s.get("material") or {}).values()]))
            groups.append(("boss", list((payload["passive"].get("materials") or {}).values())))
        else:
            groups = [("weapon", engine_phases(payload))]
        for role, costs in groups:
            for item_id in {i for cost in costs for i in (cost or {})}:
                rarity = int((raw_items.get(item_id) or {}).get("rank") or 0)
                final = "weekly" if role == "boss" and rarity >= 4 else role
                roles[item_id] = "crown" if item_id == rules["crown"] else final

    exp_ids = [str(i) for ids in rules["exp_items"].values() for i in ids]
    known = {i: row["name"] for i, row in (saved.get("items") or {}).items() if row.get("name")}
    known.update({i: row["name"] for i, row in arms.items() if row.get("name")})
    wanted = {*roles, *exp_ids, rules["coin"], *(str(i) for i in engines)}
    names, texts = _zzz_names_pt(wanted, known)
    catalog = {
        **(saved.get("items") or {}),
        **{
            item_id: {
                "name": names.get(item_id) or (raw_items.get(item_id) or {}).get("name") or "",
                "name_en": (raw_items.get(item_id) or {}).get("name") or "",
                "rarity": int((raw_items.get(item_id) or {}).get("rank") or 0),
                "icon": _ZZZ_ICON.format(
                    os.path.splitext(os.path.basename((raw_items.get(item_id) or {}).get("icon") or ""))[0]
                ),
                "role": roles.get(item_id, "other"),
            }
            for item_id in {*roles, *exp_ids, rules["coin"]}
            if item_id in raw_items
        },
    }
    builder = _Builder("zzz", saved, catalog)
    order = ("basic", "special", "dodge", "chain", "core", "assist")  # mesma ordem da ficha do HoYoLAB

    def build_character(_cid: str, data: Dict[str, Any]) -> Dict[str, Any]:
        tokens: Dict[str, str] = {}
        phases = [(p["level_max"], p.get("materials"), 0) for p in data["level"].values()]
        skills = []
        for name in order:
            source = data["passive"].get("materials") if name == "core" else data["skill"][name].get("material")
            # A chave é o nível de partida: o custo de "1" leva do nível 1 ao 2
            levels = {int(level) + 1: (cost, 0) for level, cost in (source or {}).items() if cost}
            skills.append({"name": name, "cost": builder.skill(levels, tokens), "max": max(levels)})
        bonus: Dict[str, Dict[str, int]] = {}
        for rank, cinema in (data.get("talent") or {}).items():
            extra = re.search(r"Lv\. \+(\d+)", re.sub(r"<[^>]+>", "", str(cinema.get("desc") or "")))
            if extra:
                bonus[str(rank)] = {str(i): int(extra.group(1)) for i, n in enumerate(order) if n != "core"}
        return {
            "name": data["name"],
            "rarity": int(data["rarity"]) + 1,
            "ascension": builder.ascension(phases, tokens),
            "skills": skills,
            "bonus": bonus,
            "mats": tokens,
        }

    def build_weapon(wid: str, data: Dict[str, Any]) -> Dict[str, Any]:
        tokens: Dict[str, str] = {}
        phases = [((i + 1) * 10, cost, 0) for i, cost in enumerate(engine_phases(data))]
        return {
            "name": names.get(wid) or data["name"],
            "name_en": data["name"],
            "rarity": int(data["rarity"]) + 1,
            "ascension": builder.ascension(phases, tokens),
            "mats": tokens,
        }

    characters.update(_collect(_pending(characters, avatars), lambda i: payloads.get(f"character:{i}"), build_character))
    arms.update(_collect(_pending(arms, engines), lambda i: payloads.get(f"weapon:{i}"), build_weapon))

    exp = dict(saved.get("exp") or {})
    sample = next((p for k, p in payloads.items() if p and k.startswith("character:")), None)
    max_level = int(saved.get("max_level") or 0)
    if sample:
        max_level = max(int(p["level_max"]) for p in sample["level"].values())
        exp["character"] = _exp_steps(dict(enumerate(sample["level_exp"], start=1)), max_level, "agente")
    exp["weapon"] = dict(exp.get("weapon") or {})
    for key, payload in payloads.items():
        if payload and key.startswith("weapon:") and payload.get("level"):
            rows = {int(level) + 1: int(row.get("exp") or 0) for level, row in payload["level"].items()}
            # O nível 0 da tabela é o 1 da tela; os últimos degraus vêm sem EXP
            steps = [rows[level] for level in sorted(rows) if rows[level]][: max_level - 1]
            if len(steps) == max_level - 1:
                exp["weapon"].setdefault(str(int(payload["rarity"]) + 1), steps)
    exp_items = {
        kind: [[i, _exp_value(texts.get(str(i)))] for i in ids] for kind, ids in rules["exp_items"].items()
    }
    if not all(value for rows in exp_items.values() for _i, value in rows):
        exp_items = saved.get("exp_items") or exp_items
    return {
        "max_level": max_level,
        "exp": exp,
        "exp_items": exp_items,
        "catalog": catalog,
        "builder": builder,
        "characters": characters,
        "weapons": arms,
        "sources": [_ZZZ, _ZZZ_TABLES],
    }


_FETCHERS = {"genshin": _fetch_genshin, "hsr": _fetch_hsr, "zzz": _fetch_zzz}


def _fetch_energy(game_id: str, saved: Dict[str, Any]) -> Dict[str, Any]:
    """Energia média por unidade de material. Campo que sumiu da página mantém o último valor lido."""
    found = dict((saved or {}).get("raw") or {})
    for url, fields in _ENERGY_PAGES[game_id]:
        page = _get([url])
        for field, (pattern, convert) in fields.items():
            match = re.search(pattern, page.text) if page is not None else None
            value = convert(float(match.group(1).replace(",", ""))) if match else 0
            low, high = _ENERGY_BOUNDS.get(field, _ENERGY_BOUNDS_DEFAULT)
            if low <= value <= high:
                found[field] = value
            else:
                logger.warning("[PROGRESSO] Rendimento '%s' de %s não lido em %s.", field, game_id, url)

    per_unit: Dict[str, float] = {k: found[k] for k in ("boss", "exp", "coin") if k in found}
    if game_id == "genshin" and "top" in found:
        # 3 de uma raridade viram 1 da seguinte: o custo cai por 3 a cada degrau
        per_unit.update({f"talent{r}": found["top"] / 3 ** (4 - r) for r in (2, 3, 4)})
        per_unit.update({f"weapon{r}": found["top"] / 3 ** (4 - r) for r in (2, 3, 4, 5)})
    if game_id == "hsr" and "piece" in found:
        per_unit["talent"] = found["piece"]
    if game_id == "zzz":
        per_unit.update({f"seal{r}": found[f"seal{r}"] for r in (1, 2, 3) if f"seal{r}" in found})
        for role in ("talent", "weapon"):
            if f"{role}_score" in found:
                per_unit.update({f"{role}{r}": found[f"{role}_score"] * r for r in (1, 2, 3)})
    return {
        "estimated": True,
        "sources": [url for url, _fields in _ENERGY_PAGES[game_id]],
        "run_cost": _RULES[game_id]["run_cost"],
        "per_unit": {k: round(v, 8) for k, v in sorted(per_unit.items())},
        "raw": found,
    }


def _validate(game_id: str, payload: Dict[str, Any], saved: Dict[str, Any]) -> None:
    if len(payload["exp"].get("character") or []) != payload["max_level"] - 1:
        raise IncompleteSourceError("tabela de EXP incompleta")
    if not all(value for rows in payload["exp_items"].values() for _item, value in rows):
        raise IncompleteSourceError("item de EXP sem valor")
    for kind in ("characters", "weapons"):
        known = sum(1 for entry in (saved.get(kind) or {}).values() if entry.get("mats"))
        if not payload[kind] or len(payload[kind]) < known:
            raise IncompleteSourceError(f"{kind} encolheu")
    groups: Dict[Tuple[int, str], int] = {}
    for entry in payload["characters"].values():
        key = (entry["rarity"], entry["ascension"])
        groups[key] = groups.get(key, 0) + 1
    for rarity in {r for r, _t in groups}:
        rows = sorted((count for (r, _t), count in groups.items() if r == rarity), reverse=True)
        if len(rows) > 1:
            logger.info("[PROGRESSO] %s %s★ tem %s moldes de ascensão: %s", game_id, rarity, len(rows), rows)


def sync_progression(games: Optional[List[str]] = None, force: bool = False) -> Dict[str, Any]:
    """Atualiza os arquivos de custo. Personagem já salvo não é baixado de novo; falha mantém o arquivo anterior."""
    summary: Dict[str, Any] = {}
    for game_id in games or GAMES:
        if game_id not in _FETCHERS:
            continue
        saved = load_saved_progression(game_id)
        stamp = saved.get("updated_at")
        if stamp and not force:
            age = datetime.now(timezone.utc) - datetime.fromisoformat(stamp)
            if age.total_seconds() < _REFRESH_SECONDS:
                summary[game_id] = "cached"
                continue
        try:
            fetched = _FETCHERS[game_id]({} if force else saved)
            builder: _Builder = fetched.pop("builder")
            catalog = fetched.pop("catalog")
            extra = [str(i) for rows in fetched["exp_items"].values() for i, _value in rows] + [builder.coin]
            items = {**builder.items, **{i: {**catalog[i], "role": "exp"} for i in extra if i in catalog}}
            if builder.coin in items:
                items[builder.coin]["role"] = "coin"
            for domain in fetched.get("domains") or []:
                items.update({i: catalog[i] for i in domain["items"] if i in catalog})
            rules = _RULES[game_id]
            payload = {
                "schema": SCHEMA_VERSION,
                "game_id": game_id,
                "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                **fetched,
                "coin": {"item": rules["coin"], "per_exp": rules["coin_per_exp"]},
                "energy": _fetch_energy(game_id, saved.get("energy") or {}),
                "items": dict(sorted(items.items(), key=lambda kv: int(kv[0]))),
                "templates": builder.templates,
            }
            _validate(game_id, payload, saved)
        except Exception as exc:  # rede ou estrutura externa: o arquivo salvo continua valendo
            logger.warning("[PROGRESSO] %s não atualizado: %s", game_id, exc)
            summary[game_id] = "kept"
            continue
        atomic_write_json(_path(game_id), payload, indent=1)
        summary[game_id] = {"characters": len(payload["characters"]), "weapons": len(payload["weapons"])}
    return summary
